package com.example.ehrnexus.ui.screens.doctor

import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*

import com.example.ehrnexus.ui.components.*
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import com.example.ehrnexus.data.api.*
import com.example.ehrnexus.data.model.*
import com.example.ehrnexus.ui.state.*
import com.google.gson.*

@OptIn(ExperimentalMaterial3Api::class)
@Composable fun DiagnosticsScreen(onBack:()->Unit,onNavigate:(String)->Unit,onLogout:()->Unit) {
    val store=doctorStore()?:return;val context=LocalContext.current
    val model=doctorModel(store,"diagnostic-directory"){DiagnosticDirectoryState(store,RetrofitClient.getInstance(context).getApiService())}
    if(!model.current())return
    val page by model.pager.pages.collectAsState();var selected by remember {mutableStateOf<String?>(null)}
    var analyze by remember {mutableStateOf(false)};var pickFilter by remember {mutableStateOf(false)};var filterName by remember {mutableStateOf<String?>(null)}
    LaunchedEffect(model){model.start()};DoctorReadLifecycle(model,{model.pause()})
    Scaffold(topBar={NativeAppBar("Diagnostics",onBack=onBack)}){padding->
        LazyColumn(Modifier.fillMaxSize().padding(padding),contentPadding=PaddingValues(20.dp),verticalArrangement=Arrangement.spacedBy(16.dp)) {
            item {CarePageIntro("Clinical evidence","A clearer picture","Review source documents and saved observations.",Icons.Default.Science)}
            item {
                DoctorPanel {
                Text("Original documents, extraction and verified observations have separate review states. OCR and patient uploads do not verify themselves.")
                OutlinedButton(onClick={pickFilter=true},enabled=!page.busy){Text("Filter by patient")};Text(filterName?:if(model.patientFilter.isBlank())"All authorized patients" else "Selected patient");if(model.patientFilter.isNotBlank())TextButton(onClick={model.patientFilter="";filterName=null},enabled=!page.busy){Text("Clear patient filter")}
                DoctorChoices("Saved status",model.status,listOf("all","submitted","extracted","verified")){model.status=it}
                Button(onClick={model.apply()}){Text("Apply filter / refresh")}
                Text("${page.loadedCount} records loaded${if(page.hasMore)"; more available" else ""}")
                WorkflowStatus(page.busy,page.error)
                OutlinedButton(onClick={analyze=true}){Text("Open patient analysis and evidence")}
                if(page.started && !page.busy && page.items.isEmpty())Text("No diagnostic documents returned for the loaded scope.")
                }
            }
            items(page.items,key={requireNotNull(it.recordId())}) {row->DoctorCard(Modifier.fillMaxWidth()){Column(Modifier.padding(16.dp),verticalArrangement=Arrangement.spacedBy(8.dp)) {
                Text(row.text("patient")?:"Patient assignment not recorded",style=MaterialTheme.typography.titleMedium)
                RecordFields(row,listOf("test","documentCategory","state","processingState","documentReviewState","observationVerificationState","revision","reportedAt","sourceIdentityReview"))
                Button(onClick={selected=row.recordId()}){Text("Read original / review observations")}
            }}}
            if(page.hasMore || page.error!=null)item{OutlinedButton(onClick={model.more()},enabled=!page.busy){Text(if(page.error!=null)"Retry page" else "Load more")}}
        }
    }
    selected?.let {id->DiagnosticSourceDialog(id){selected=null}}
    if(pickFilter)DoctorPatientPicker("diagnostic-filter",{patient->model.patientFilter=patient.id;filterName=listOfNotNull(patient.displayName,patient.mrn?.let {"MRN $it"}).joinToString(" | ")},{pickFilter=false})
    if(analyze)DiagnosticPatientAnalysisDialog{analyze=false}
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable internal fun DiagnosticSourceDialog(id:String,onDismiss:()->Unit) {
    var pickAssignment by remember {mutableStateOf(false)};var assignmentName by remember {mutableStateOf<String?>(null)}
    val store=doctorStore()?:return;val context=LocalContext.current
    val model=doctorModel(store,"diagnostic-source:$id"){DiagnosticSourceState(store,RetrofitClient.getInstance(context).getApiService(),id)}
    if(!model.current())return
    var confirm by remember {mutableStateOf<String?>(null)};var original by remember {mutableStateOf(false)}
    LaunchedEffect(model){model.start()}
    fun leave(){if(model.dirty)confirm="leave" else onDismiss()}
    BackHandler{leave()}
    Dialog(onDismissRequest={if(!model.busy)leave()},properties=DialogProperties(usePlatformDefaultWidth=false)) {
        Surface(Modifier.fillMaxSize(),color=MaterialTheme.colorScheme.surface){Column(Modifier.padding(16.dp)) {
            Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceBetween){Text("Review diagnostic source",style=MaterialTheme.typography.titleLarge);TextButton(onClick={leave()},enabled=!model.busy){Text("Close")}}
            WorkflowStatus(model.busy,model.message)
            LazyColumn(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(12.dp)) {
                item {
                    TextButton(onClick={model.reload()},enabled=!model.busy){Text("Reload latest source; retain open edits")}
                    if(model.dirty || model.changed || model.reviewRequired)OutlinedButton(onClick={confirm="replace"},enabled=!model.busy){Text("Replace open edits with latest saved observations")}
                    if(model.changed || model.reviewRequired)Text("The source or write outcome needs review. Open edits remain retained; no clinical text is merged.",color=MaterialTheme.colorScheme.error)
                    model.row?.let {row->
                        RecordFields(row,listOf("id","patient","patientId","test","documentCategory","state","revision","reportedAt","collectedAt","specimen","submissionNotes","intakeState","processingState","processingGeneration","processingTaskId","processingMessage","observationRevision","observationVerificationState","documentReviewState","replacementReason","replacedBy","sourceIdentityReview","ocrProvenance"))
                        model.scan?.let {RecordFields(it,listOf("scanState","retryable","message"))}
                        if(!row.text("fileUrl").isNullOrBlank())Button(onClick={original=true},enabled=!model.busy){Text("Open protected original")}
                        if(model.legacy)Text("This is an older read-only report. Reimport its original as a patient-assigned canonical report before clinical verification.")
                        if(model.reading)Text("Reading is still queued or running. Verification is blocked until it finishes.")
                        if(model.multiplePatients)Text("Multiple patient labels were detected. Request separate patient documents before verification.",color=MaterialTheme.colorScheme.error)
                        if(row.text("patientId").isNullOrBlank() && !model.legacy && model.laboratory){
                            OutlinedButton(onClick={pickAssignment=true},enabled=model.editable){Text("Choose patient for this source")};Text(assignmentName?:if(model.patientId.isBlank())"No patient selected" else "Patient selected; confirm identity before verification")
                            TextButton(onClick={model.checkPatient()},enabled=model.editable && model.patientId.trim().isNotEmpty()){Text("Check patient identity")}
                            model.assigned?.let {RecordFields(it,listOf("id","name","mrn","dob","ageProvenance"))}
                        }
                        if(row.text("patientId").isNullOrBlank() && !model.laboratory)Text("Patient assignment must be resolved through clinic intake before this original can be reviewed.")
                    }
                }
                item {
                    Text("Source observations",style=MaterialTheme.typography.titleMedium)
                    Text("Missing units, source ranges and flags stay missing. Confirm the report patient and date against the original before verification.")
                    if(model.changed)model.row?.let {Text("Latest saved observations: ${recordDisplayText(it["biomarkers"])}")}
                    DiagnosticWorkflow.issues(model.rows).forEach {Text(it,color=MaterialTheme.colorScheme.error)}
                    if(model.laboratory)OutlinedButton(onClick={model.add()},enabled=model.editable && model.rows.size()<300){Text("Add observation from original")}
                    else Text("This category supports original-document review. It is not a laboratory observation editor.")
                }
                items(model.rows.size()) {index->val observation=model.rows[index]
                    DoctorCard(Modifier.fillMaxWidth()){Column(Modifier.padding(12.dp)) {
                        Text("Observation ${index+1}");Text(recordDisplayText(observation))
                        if(observation.isJsonObject && model.laboratory)TextButton(onClick={model.editing=index},enabled=model.editable){Text("Correct observation ${index+1}")}
                        if(model.laboratory)TextButton(onClick={model.remove(index)},enabled=model.editable){Text("Remove observation ${index+1} from proposed values")}
                    }}
                }
                item {
                    if(model.laboratory)WorkflowField("Clinical source review notes",model.notes,20000,model.editable){model.updateNotes(it)}
                    Row {Checkbox(model.sourceCompared,{model.sourceCompared=it},enabled=model.editable && model.clean && (model.row?.text("fileUrl").isNullOrBlank() || model.originalOpened));Text("I confirmed the patient and date and compared values, units, flags and reference intervals with the source.")}
                    if(model.laboratory)Button(onClick={confirm="verify"},enabled=model.editable && model.clean && !model.reading && !model.multiplePatients && model.sourceCompared && DiagnosticWorkflow.issues(model.rows).isEmpty() && model.patientId.isNotBlank()){Text("Review and verify clinical observations")}
                    if(model.laboratory)OutlinedButton(onClick={confirm="save"},enabled=model.editable && model.clean && !model.reading && DiagnosticWorkflow.issues(model.rows).isEmpty()){Text("Save corrections as unverified extraction")}
                    Text("Verified observations are immutable and may be used in calculations. Submit a separate corrected report for later corrections.")
                    Text("Document review does not verify observations.")
                    OutlinedButton(onClick={confirm="document"},enabled=model.editable && model.clean && !model.dirty && model.sourceCompared && model.originalOpened && !model.row?.text("fileUrl").isNullOrBlank()){Text("Mark original document reviewed only")}
                    WorkflowField("Replacement reason shown to patient",model.reason,2000,model.editable){model.reason=it}
                    TextButton(onClick={confirm="replacement"},enabled=model.editable && !model.dirty && model.reason.trim().isNotEmpty() && !model.row?.text("patientId").isNullOrBlank()){Text("Request replacement document")}
                    TextButton(onClick={confirm="retry"},enabled=model.editable && model.clean && !model.dirty && model.row?.text("processingState") in listOf("failed","not-started","partially-extracted") && model.row?.text("documentCategory").let {it==null || it=="laboratory"}){Text("Retry reading existing original")}
                    Text("Intake confirmation is a Secretary/Administrator permission. The Doctor portal keeps its existing clinical-review permissions.")
                }
            }
        }}
    }
    if(original)ProtectedDocumentDialog("document",id,onViewed={model.markOpened()}){original=false}
    model.editing?.let {index->if(index in 0 until model.rows.size() && model.rows[index].isJsonObject){val observation=model.rows[index].asJsonObject
        AlertDialog(onDismissRequest={model.editing=null},title={Text("Correct source observation ${index+1}")},text={Column(Modifier.verticalScroll(rememberScrollState())) {
            listOf("name" to "Test name","value" to "Source result","unit" to "Unit as printed","referenceRange" to "Source reference interval","status" to "Source flag").forEach {(key,label)->
                val item=observation[key]
                if(item!=null && !item.isJsonNull && !item.isJsonPrimitive){Text("$label: ${recordDisplayText(item)}");TextButton(onClick={model.edit(index,key,null)},enabled=model.editable){Text("Deliberately replace structured $label")}}
                else WorkflowField(label,item?.takeIf {it.isJsonPrimitive}?.asString.orEmpty(),20000,model.editable){model.edit(index,key,if(it.isEmpty() && key !in listOf("name","value"))JsonNull.INSTANCE else JsonPrimitive(it));if(key=="unit")model.edit(index,"units",null);if(key=="referenceRange")model.edit(index,"ref",null)}
            }
            Text("Original method/source text and other supported metadata are retained.")
        }},confirmButton={TextButton(onClick={model.editing=null}){Text("Done reviewing proposed changes")}})
    }}
    if(pickAssignment)DoctorPatientPicker("source-assignment:$id",{patient->model.assignInput(patient.id);assignmentName=listOfNotNull(patient.displayName,patient.mrn?.let {"MRN $it"}).joinToString(" | ")},{pickAssignment=false})
    confirm?.let {action->AlertDialog(onDismissRequest={confirm=null},title={Text(when(action){"verify"->"Verify these source observations?";"save"->"Save unverified corrections?";"replace"->"Replace open edits with saved observations?";"leave"->"Leave without saving open source edits?";"retry"->"Queue reading of this same source?";"replacement"->"Request a replacement?";else->"Mark original reviewed?"})},text={Text(if(action=="verify")"This makes the reviewed observations available to clinical calculations. The server rechecks version, patient identity and original source." else "Review the displayed source and current server state. No failed write is replayed automatically.")},confirmButton={TextButton(onClick={confirm=null;when(action){"verify"->model.review(true);"save"->model.review(false);"replace"->model.useLatest();"leave"->onDismiss();"retry"->model.retryReading();"replacement"->model.document("replacement-requested");else->model.document("reviewed")}},enabled=!model.busy){Text("Confirm")}},dismissButton={TextButton(onClick={confirm=null}){Text("Cancel")}})}
}
