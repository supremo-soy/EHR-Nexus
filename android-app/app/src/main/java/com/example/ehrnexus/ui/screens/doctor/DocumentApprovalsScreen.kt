package com.example.ehrnexus.ui.screens.doctor

import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*

import com.example.ehrnexus.ui.components.*
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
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

@OptIn(ExperimentalMaterial3Api::class)
@Composable fun DocumentApprovalsScreen(onBack:()->Unit,onReauthenticate:()->Unit={}) {
    val store=doctorStore()?:return;val context=LocalContext.current
    val model=doctorModel(store,"document-approval-queue"){DoctorApprovalQueueState(store,RetrofitClient.getInstance(context).getApiService())}
    if(!model.current())return
    val page by model.pager.pages.collectAsState();var selected by remember {mutableStateOf<String?>(null)}
    LaunchedEffect(model){model.start()};DoctorReadLifecycle(model,{model.pause()},{model.refresh()})
    Scaffold(topBar={NativeAppBar("Document approvals",onBack=onBack)}) {padding->
        LazyColumn(Modifier.fillMaxSize().padding(padding),contentPadding=PaddingValues(20.dp),verticalArrangement=Arrangement.spacedBy(16.dp)) {
            item {CarePageIntro("Your review desk","The next step in their care","Review the documents assigned to you.",Icons.Default.FactCheck)}
            item {
                DoctorPanel {
                Text("Requests assigned to you. Preparation and release remain front-desk duties.")
                WorkflowStatus(page.busy,page.error)
                WorkflowField("Search loaded requests",model.search,200,!page.busy){model.search=it}
                DoctorChoices("Status",model.status,listOf("all","Awaiting Doctor Approval","Processing","Approved","Released","Declined"),!page.busy){model.status=it;model.refresh()}
                OutlinedButton(onClick={model.refresh()},enabled=!page.busy){Text("Refresh current queue")}
                Text("${page.loadedCount} loaded requests${if(page.hasMore)"; more pages available" else ""}. Search applies to loaded records.")
                if(page.started && page.items.isEmpty() && !page.busy)Text("No assigned requests returned.")
                }
            }
            items(page.items.filter {PatientRecords.matches(it,model.search)},key={requireNotNull(it.recordId())}) {row->DoctorCard(Modifier.fillMaxWidth()){Column(Modifier.padding(16.dp),verticalArrangement=Arrangement.spacedBy(8.dp)) {
                RecordFields(row,listOf("patient","type","status","dueDate","assignedDoctorName","reason"))
                Button(onClick={selected=row.recordId()}){Text(if(row.text("status")=="Awaiting Doctor Approval")"Review prepared document" else "View request history")}
            }}}
            if(page.hasMore || page.error!=null)item {OutlinedButton(onClick={model.more()},enabled=!page.busy){Text(if(page.error!=null)"Retry page" else "Load more")}}
        }
    }
    selected?.let {id->DoctorApprovalDialog(id,onReauthenticate){selected=null;model.refresh()}}
}

@Composable private fun DoctorApprovalDialog(id:String,onReauthenticate:()->Unit,close:()->Unit) {
    val store=doctorStore()?:return;val context=LocalContext.current
    val model=doctorModel(store,"document-approval:$id"){DoctorApprovalState(store,RetrofitClient.getInstance(context).getApiService(),context.applicationContext,id)}
    if(!model.current())return
    var preview by remember {mutableStateOf<Triple<String,String,String>?>(null)}
    var confirmation by remember {mutableStateOf<String?>(null)}
    var selectedUri by remember {mutableStateOf<android.net.Uri?>(null)}
    val picker=rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()){uri->selectedUri=uri}
    LaunchedEffect(selectedUri,model.ready,model.busy){val uri=selectedUri;if(uri!=null && model.ready && !model.busy){selectedUri=null;model.choosePdf(uri)}}
    LaunchedEffect(model){model.load()};DoctorReadLifecycle(model,{model.pause()},{model.load()})
    Dialog(onDismissRequest={if(!model.busy)close()},properties=DialogProperties(usePlatformDefaultWidth=false)) {
        Surface(Modifier.fillMaxSize(),color=MaterialTheme.colorScheme.surface){Column(Modifier.padding(16.dp)) {
            Text("Assigned document review",style=MaterialTheme.typography.titleLarge)
            Column(Modifier.weight(1f).verticalScroll(rememberScrollState()),verticalArrangement=Arrangement.spacedBy(12.dp)) {
                WorkflowStatus(model.busy,model.message)
                OutlinedButton(onClick={model.load()},enabled=!model.busy){Text("Refresh request and signing profile")}
                TextButton(onClick=onReauthenticate,enabled=!model.busy){Text("Confirm sign-in if requested")}
                model.row?.let {row->
                    RecordFields(row,listOf("patient","type","status","revision","reason","dueDate","draftSource","assignedDoctorName","history","approval","releasedAt"))
                    model.review?.getAsJsonObject("signer")?.let {Text("Signing profile",style=MaterialTheme.typography.titleMedium);RecordFields(it,listOf("name","license","signatureAvailable"))}
                    model.review?.get("source")?.takeIf {it.isJsonObject}?.asJsonObject?.let {Text("Current source record",style=MaterialTheme.typography.titleMedium);RecordFields(it,listOf("patientName","date","lines"))}
                    if(!model.sourceCurrent)Text("The source changed or is unavailable. Return the request to the front desk for a new draft.")
                    row.text("draftFileUrl")?.let {Button(onClick={preview=Triple("approval-draft",id,row.text("draftDigest").orEmpty())},enabled=!model.busy){Text("Open exact prepared draft")}}
                    row.text("finalFileUrl")?.let {Button(onClick={preview=Triple("approval-final",id,row.text("finalDigest").orEmpty())},enabled=!model.busy){Text("Open exact approved final")}}
                    if(model.pending==null && row.text("status")=="Awaiting Doctor Approval") {
                        Text("Review the prepared document and source. Refreshing or leaving clears your review acknowledgement.")
                        WorkflowField("Reason for returning or declining",model.reason,3000,model.actionable){model.reason=it}
                        OutlinedButton(onClick={confirmation="return"},enabled=model.actionable && model.reason.isNotBlank()){Text("Return for corrections")}
                        TextButton(onClick={confirmation="decline"},enabled=model.actionable && model.reason.isNotBlank()){Text("Decline this request")}
                        if(model.review?.let {ClinicManagement.flag(it,"canGenerateFinal")}==true && model.upload==null) {
                            WorkflowField("Clinician statement for the signed final document",model.statement,6000,model.actionable){model.statement=it;model.acknowledged=false}
                            Text("Signing creates a final PDF from this source and statement using your saved signature/license, then approves it. It does not release the document.")
                        }
                        if(model.upload==null)OutlinedButton(onClick={picker.launch(arrayOf("application/pdf"))},enabled=model.actionable && model.sourceCurrent){Text("Choose an already signed final PDF instead")}
                        model.upload?.let {original->
                            Text("A signed PDF is retained for this request revision. An uncertain upload must reuse this reference.")
                            OutlinedButton(onClick={model.uploadPdf()},enabled=!model.busy){Text("Upload / recover the same signed PDF")}
                            OutlinedButton(onClick={model.checkScan()},enabled=!model.busy){Text("Check upload security scan")}
                            model.scan?.let {scan->RecordFields(scan,listOf("scanState","message"));if(ClinicManagement.flag(scan,"retryable"))TextButton(onClick={model.retryScan()},enabled=!model.busy){Text("Request scan retry")}}
                            if(original.get("attempted")?.asBoolean!=true)TextButton(onClick={model.removeUnsent()},enabled=!model.busy){Text("Remove unsent selection")}
                            original.getAsJsonObject("receipt")?.text("filename")?.let {filename->Button(onClick={preview=Triple("approval-upload",filename,original.text("sha256").orEmpty())},enabled=!model.busy && model.scan?.text("scanState")=="clean"){Text("Review cleared signed final PDF")}}
                        }
                        Row {Checkbox(model.acknowledged,{model.acknowledged=it},enabled=model.actionable && model.viewedDigest==row.text("draftDigest"));Text("I reviewed this exact draft/source and confirm the clinical statement or signed final document.")}
                        if(model.upload==null)Button(onClick={confirmation="finalize"},enabled=model.actionable && model.acknowledged && model.statement.isNotBlank() && model.review?.let {ClinicManagement.flag(it,"canGenerateFinal")}==true){Text("Review signing and approval")}
                        else Button(onClick={confirmation="approve"},enabled=model.actionable && model.sourceCurrent && model.acknowledged && model.scan?.text("scanState")=="clean" && model.viewedSignedDigest==model.upload?.text("sha256")){Text("Review approval of signed PDF")}
                    }
                }
                model.pending?.let {pending->
                    Text("Retained action: ${pending.text("kind")}");RecordFields(pending.getAsJsonObject("body"),listOf("expectedRevision","reason","statement"))
                    OutlinedButton(onClick={model.check()},enabled=!model.busy){Text("Check current server state")}
                    TextButton(onClick={confirmation="acknowledge"},enabled=!model.busy){Text("Review changed state or known rejection")}
                    Button(onClick={confirmation="retry"},enabled=!model.busy){Text("Review retry of unchanged action")}
                }
                Text("An assigned Doctor approves or returns a request. Clinic staff release the approved version afterward.")
            }
            TextButton(onClick=close,enabled=!model.busy){Text("Close; retain unresolved actions")}
        }}
    }
    preview?.let {(kind,record,digest)->ProtectedDocumentDialog(kind,record,onViewed={if(kind=="approval-draft")model.viewed(digest) else if(kind=="approval-upload")model.viewedSigned(digest)},onDismiss={preview=null})}
    confirmation?.let {action->AlertDialog(onDismissRequest={confirmation=null},title={Text(when(action){"return"->"Return this request?";"decline"->"Decline and close this request?";"finalize"->"Sign and approve this final document?";"approve"->"Approve this signed final PDF?";else->"Review retained action"})},text={Column {
        Text("Patient: ${model.row?.text("patient")?:"Confirm the patient above"}")
        Text(when(action){"finalize"->model.statement;"return","decline"->model.reason;"approve"->"The cleared signed PDF you reviewed will be bound to this exact approval.";"retry"->"Retry only the exact retained action. The server revision must still match. A changed result requires acknowledgement instead.";else->"Read current status/history first. Clear the retained action only after a fresh read confirms a changed request/profile/source or a known rejection. An unchanged unknown result stays retained. Review the current version again before any new action."})
        if(action=="decline")Text("This closes the request. The Patient can see the decline reason in its history.")
        Text("Approval does not release the document to the Patient.")
    }},confirmButton={TextButton(onClick={confirmation=null;when(action){"retry"->model.retry();"acknowledge"->model.acknowledgeChanged();else->model.actOnRequest(action)}}){Text("Confirm")}},dismissButton={TextButton(onClick={confirmation=null}){Text("Go back")}})}
}
