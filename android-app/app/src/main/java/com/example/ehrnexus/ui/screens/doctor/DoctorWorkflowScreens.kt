package com.example.ehrnexus.ui.screens.doctor

import com.example.ehrnexus.ui.components.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.*
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalLifecycleOwner
import androidx.compose.ui.unit.dp
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material.icons.filled.CalendarToday
import androidx.compose.material.icons.filled.ExpandMore
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneOffset
import androidx.lifecycle.*
import androidx.lifecycle.viewmodel.compose.viewModel
import com.example.ehrnexus.data.api.*
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.*
import com.example.ehrnexus.ui.components.NewPatientDialog
import com.example.ehrnexus.ui.state.*
import com.google.gson.JsonObject

@Composable internal inline fun <reified T:ViewModel> doctorModel(store:SessionManager,tag:String,noinline factory:()->T):T = viewModel(
    key="${store.getUserId()}:${store.getBaseUrl()}:${store.snapshot().generation}:$tag",factory=object:ViewModelProvider.Factory {
        @Suppress("UNCHECKED_CAST") override fun <V:ViewModel> create(modelClass:Class<V>):V=factory() as V
    })
@Composable internal fun doctorStore():SessionManager? {
    val context=LocalContext.current;val store=remember {SessionManager(context)}
    return store.takeIf {it.isLoggedIn() && it.getUserId()!=null && it.getUserRole()=="Doctor"}
}
@Composable internal fun DoctorReadLifecycle(key:Any,pause:()->Unit,resume:()->Unit={}) {
    val owner=LocalLifecycleOwner.current
    val currentPause by rememberUpdatedState(pause);val currentResume by rememberUpdatedState(resume)
    DisposableEffect(key,owner) {
        val observer=LifecycleEventObserver {_,event->if(event==Lifecycle.Event.ON_STOP)currentPause() else if(event==Lifecycle.Event.ON_RESUME)currentResume()}
        owner.lifecycle.addObserver(observer);onDispose {owner.lifecycle.removeObserver(observer);currentPause()}
    }
}
@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable internal fun DoctorChoices(label:String,value:String,choices:List<String>,enabled:Boolean=true,change:(String)->Unit) {
    var open by remember {mutableStateOf(false)}
    Text(label,style=MaterialTheme.typography.titleSmall)
    if(choices.size<=4) {
        FlowRow(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(8.dp)) {
            choices.forEach {option->FilterChip(selected=value==option,onClick={change(option)},enabled=enabled,label={Text(option)})}
        }
    } else {
        OutlinedButton(onClick={open=true},enabled=enabled,modifier=Modifier.fillMaxWidth().heightIn(min=48.dp),shape=androidx.compose.foundation.shape.RoundedCornerShape(14.dp)) {
            Text(value,modifier=Modifier.weight(1f));Icon(Icons.Default.ExpandMore,null)
        }
        if(open)ModalBottomSheet(onDismissRequest={open=false}) {
            LazyColumn(Modifier.fillMaxWidth(),contentPadding=PaddingValues(16.dp)) {
                item {Text(label,style=MaterialTheme.typography.titleLarge,modifier=Modifier.padding(bottom=16.dp))}
                items(choices,key={it}){option->ListItem(headlineContent={Text(option)},leadingContent={RadioButton(selected=value==option,onClick={change(option);open=false},enabled=enabled)},modifier=Modifier.fillMaxWidth().clickable(enabled=enabled){change(option);open=false})}
            }
        }
    }
}
@OptIn(ExperimentalMaterial3Api::class)
@Composable internal fun WorkflowField(label:String,value:String,maximum:Int=2000,enabled:Boolean=true,valid:Boolean=true,numeric:Boolean=false,change:(String)->Unit) {
    val dateField=maximum==10 && label.contains("date",ignoreCase=true) && !numeric
    var calendar by remember {mutableStateOf(false)}
    OutlinedTextField(value,onValueChange={if(it.length<=maximum)change(it)},label={Text(label)},enabled=enabled,isError=!valid,
        supportingText={if(!valid)Text("Review $label.")},keyboardOptions=KeyboardOptions(keyboardType=if(numeric)KeyboardType.Number else KeyboardType.Text),modifier=Modifier.fillMaxWidth(),shape=androidx.compose.foundation.shape.RoundedCornerShape(14.dp),
        trailingIcon=if(dateField){{IconButton(onClick={calendar=true},enabled=enabled){Icon(Icons.Default.CalendarToday,"Choose $label")}}}else null)
    if(calendar) {
        val initial=runCatching {LocalDate.parse(value).atStartOfDay(ZoneOffset.UTC).toInstant().toEpochMilli()}.getOrNull()
        val state=rememberDatePickerState(initialSelectedDateMillis=initial)
        DatePickerDialog(onDismissRequest={calendar=false},confirmButton={TextButton(enabled=state.selectedDateMillis!=null,onClick={
            state.selectedDateMillis?.let {change(Instant.ofEpochMilli(it).atZone(ZoneOffset.UTC).toLocalDate().toString())};calendar=false
        }){Text("Choose date")}},dismissButton={TextButton(onClick={calendar=false}){Text("Cancel")}}){DatePicker(state)}
    }
}
@Composable internal fun WorkflowStatus(busy:Boolean,message:String?) {
    if(busy)LinearProgressIndicator(Modifier.fillMaxWidth())
    message?.let {Text(it,color=MaterialTheme.colorScheme.onSurface)}
}
@Composable internal fun RecordFields(record:JsonObject,keys:List<String>) {
    keys.forEach {key->if(record.has(key) && RecordPresentation.visible(key,record.get(key))){
        Column(Modifier.fillMaxWidth().padding(vertical=6.dp),verticalArrangement=Arrangement.spacedBy(4.dp)) {
            Text(key.replace(Regex("([a-z])([A-Z])"),"$1 $2").replaceFirstChar {it.uppercase()},style=MaterialTheme.typography.labelMedium,color=MaterialTheme.colorScheme.onSurfaceVariant)
            Text(recordDisplayText(record.get(key)),style=MaterialTheme.typography.bodyLarge)
        }
    }}
}
@Composable internal fun SavedRecord(row:JsonObject,initialExpanded:Boolean=false,documentKind:String?=null,signedVisit:Boolean=false) {
    var expanded by remember(row.recordId()){mutableStateOf(initialExpanded)}
    var open by remember(row.recordId()){mutableStateOf(false)}
    DoctorCard(Modifier.fillMaxWidth()) {Column(Modifier.padding(16.dp),verticalArrangement=Arrangement.spacedBy(8.dp)) {
        Row(verticalAlignment=androidx.compose.ui.Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)) {CareIcon(Icons.Default.Assignment,tone=2);Text(row.text("name")?:row.text("type")?:row.text("finalDiagnosis")?:"Saved record",style=MaterialTheme.typography.titleMedium,fontWeight=androidx.compose.ui.text.font.FontWeight.Bold,modifier=Modifier.weight(1f))}
        CareStatus(row.text("status")?:"Status unavailable")
        TextButton(onClick={expanded=!expanded}){Text(if(expanded)"Hide record" else "Read saved record")}
        if(expanded) {
            RecordFields(row,listOf("date","encounterDate","finalizedAt","doctorName","finalizedBy","revision","soap","finalDiagnosis","clinicalSnapshot","addenda",
                "details","medications","dosage","frequency","duration","sig","reconciliationReason","reconciledBy","sourceOrderId","consultationId","orderId","resultId",
                "testName","result","values","observations","verificationStatus","documentStatus","processingState","sourceFilename","sourceChecksum"))
            if(row.recordId()!=null && (documentKind!=null || signedVisit))TextButton(onClick={open=true}){Text(if(signedVisit)"Read full visit / append addendum" else if(documentKind=="order")"Open current order and document" else "Open protected original")}
        }
    }}
    if(open)row.recordId()?.let {id->when {signedVisit->SignedVisitDialog(id){open=false};documentKind=="order"->ClinicalOrderDialog(id){open=false};documentKind=="document"->DiagnosticSourceDialog(id){open=false}}}
}

@OptIn(ExperimentalMaterial3Api::class)

@Composable fun PatientListScreen(onBack:()->Unit,onOpenPatient:(String)->Unit) {
    val store=doctorStore()?:return;val context=LocalContext.current
    val model=doctorModel(store,"directory"){DoctorDirectoryState(store,RetrofitClient.getInstance(context).getApiService())}
    if(!model.current())return
    val page by model.pager.pages.collectAsState();var add by remember {mutableStateOf(false)}
    LaunchedEffect(model){model.start()};DoctorReadLifecycle(model,{model.pause()})
    Scaffold(topBar={NativeAppBar("Patients",onBack=onBack,actions={TextButton(onClick={add=true}){Text("Add patient")}})}) {padding->
        LazyColumn(Modifier.fillMaxSize().padding(padding),contentPadding=PaddingValues(20.dp),verticalArrangement=Arrangement.spacedBy(16.dp)) {
            item {CarePageIntro("Your patient directory","People at the heart of care","Find a patient and continue their story.",Icons.Default.People)}
            item {
                DoctorPanel {
                WorkflowField("Name starts with",model.search,100){model.search=it}
                DoctorChoices("Patient status",model.status,listOf("All","Active","Inactive","Archived")){model.status=it}
                DoctorChoices("Recorded gender",model.gender,listOf("All","Male","Female","Other","Unknown")){model.gender=it}
                Button(onClick={model.apply()}){Text("Apply search / refresh")}
                Text("${page.loadedCount} matching records loaded${if(page.hasMore)" · more available" else ""}")
                WorkflowStatus(page.busy,page.error)
                if(page.started && page.items.isEmpty() && !page.hasMore)Text("No matching patients.")
                }
            }
            items(page.items,key={requireNotNull(it.id)}) {patient->
                DoctorPatientCard(patient.displayName,patient.status?:"Status unavailable",patient.ageDisplay,patient.ageProvenance?:"Age unverified",patient.mrn?.let {"MRN $it"}?:"MRN not recorded") {onOpenPatient(requireNotNull(patient.id))}

            }
            if(page.hasMore || page.error!=null)item {OutlinedButton(onClick={model.more()},enabled=!page.busy){Text(if(page.error!=null)"Retry page" else "Load more")}}
        }
    }
    if(add)NewPatientDialog(onDismiss={add=false},onPatientCreated={add=false;model.apply()})
}

@Composable fun DoctorQueuePanel(onStart:(String,String,String?)->Unit,onFullQueue:(()->Unit)?=null) {
    val store=doctorStore()?:return;val context=LocalContext.current
    val preview=onFullQueue!=null
    val model=doctorModel(store,if(preview)"clinical-queue-preview" else "clinical-queue"){
        DoctorQueueState(store,RetrofitClient.getInstance(context).getApiService(),if(preview)5 else 50)
    }
    if(!model.current())return
    val page by model.pager.pages.collectAsState()
    LaunchedEffect(model){model.refreshIfStale()};DoctorReadLifecycle(model,{model.pause()},{model.refreshIfStale()})
    Column(Modifier.fillMaxWidth(),verticalArrangement=Arrangement.spacedBy(8.dp)) {
        Text("Consultation queue",style=MaterialTheme.typography.titleLarge)
        Text("Clinic date: ${model.clinicDay?:"Not confirmed"} · Asia/Manila")
        Text("${page.loadedCount} entries loaded · appointments and your saved drafts")
        WorkflowStatus(page.busy || model.busy,page.error?:model.message)
        TextButton(onClick={model.refresh()},enabled=!model.busy){Text("Refresh queue")}
        val rows=if(onFullQueue!=null)page.items.take(5) else page.items
        LazyColumn(Modifier.heightIn(max=520.dp),verticalArrangement=Arrangement.spacedBy(8.dp)){items(rows,key={it.key}) {entry->
            val appointment=entry.appointment;val draft=entry.draft
            val allowed=appointment?.canStart==true || draft?.canResume==true
            val notice=listOfNotNull(if(appointment?.needsAssignment==true)"Doctor assignment is required in scheduling." else null,if(appointment?.otherDoctor==true)"Assigned to another doctor." else null).joinToString(" ").takeIf {it.isNotBlank()}
            DoctorQueueCard(appointment?.patientName?:draft?.patientName?:"Patient",
                if(appointment!=null)"${appointment.time?:"Time not recorded"} | ${appointment.status?:"Status unavailable"}" else draft?.blockedReason?.takeIf {it.isNotBlank()}?:"Your private saved draft",
                notice,if(draft!=null)"Resume saved draft" else "Start scheduled visit",allowed && !model.busy && !page.busy && page.error==null) {model.open(entry,onStart)}

        }}
        if(page.started && page.items.isEmpty() && !page.hasMore)Text("No queue entries returned for the current clinic day.")
        if(onFullQueue!=null)TextButton(onClick=onFullQueue){Text("Open full queue and history")}
        else if(page.hasMore || page.error!=null)OutlinedButton(onClick={model.more()},enabled=!page.busy){Text(if(page.error!=null)"Retry page" else "Load more")}
    }
}
