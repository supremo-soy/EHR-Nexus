package com.example.ehrnexus.ui.screens.doctor

import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*

import com.example.ehrnexus.ui.components.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import com.example.ehrnexus.data.api.*
import com.example.ehrnexus.data.model.*
import com.example.ehrnexus.ui.state.*
import com.google.gson.JsonObject

@OptIn(ExperimentalMaterial3Api::class)
@Composable fun DoctorChartScreen(patientId:String,onBack:()->Unit,onStartUnscheduled:(String,String,String?)->Unit,onQueue:()->Unit,initialSection:String="Overview",focusId:String?=null) {
    val store=doctorStore()?:return;val context=LocalContext.current
    val model=doctorModel(store,"chart:$patientId"){DoctorChartState(store,RetrofitClient.getInstance(context).getApiService(),patientId)}
    if(!model.current())return
    var edit by remember {mutableStateOf(false)};var reload by remember {mutableStateOf(false)}
    var reconcile by remember {mutableStateOf<JsonObject?>(null)};var status by remember {mutableStateOf("Completed")}
    LaunchedEffect(model){model.start()};DoctorReadLifecycle(model,{model.pause()})
    LaunchedEffect(model.patient,model.busy){model.applyInitialSection(initialSection)}
    val row=model.patient;val pager=model.rows.value
    val page=pager?.pages?.collectAsState()?.value
    Scaffold(topBar={NativeAppBar("Patient chart",onBack=onBack)}) {padding->
        LazyColumn(Modifier.fillMaxSize().padding(padding),contentPadding=PaddingValues(20.dp),verticalArrangement=Arrangement.spacedBy(16.dp)) {
            item {CarePageIntro("Patient story","Connected care history","Review context, visits and saved clinical records.",Icons.Default.FolderShared)}
            item {
                DoctorPanel {
                WorkflowStatus(model.busy,model.message)
                focusId?.let {Text("Opened from a linked clinical record.")}
                if(model.reviewRequired)Text("Review current server values before another change. No failed change is retried automatically.")
                OutlinedButton(onClick={reload=true},enabled=!model.busy){Text("Reload chart")}
                if(row!=null){Text(row.text("name")?:"Patient",style=MaterialTheme.typography.headlineSmall);row.text("mrn")?.let {Text("Medical record number: $it")}
                    DoctorChoices("Chart section",model.tab,listOf("Overview","Visits","Medications","Orders","Documents"),!model.busy){model.select(it)} }
                }
            }
            if(row!=null && model.tab=="Overview")item {
                RecordFields(row,listOf("mrn","f_name","m_name","l_name","dob","age","ageProvenance","gender","sexAtBirth","status","contactNumber","email","address","emergencyContact",
                    "allergyStatus","allergies","allergyDetails","activeProblems","chronicConditions","bloodType","medicalHistory","vitals","isPregnant","cardiovascularInputs"))
                TextButton(onClick={model.beginField();edit=true},enabled=!model.busy && !model.reviewRequired && !row.text("version").isNullOrBlank()){Text("Edit permitted patient information")}
                Text("For a scheduled booking, use the queue to retain its appointment link.")
                OutlinedButton(onClick=onQueue){Text("Open consultation queue")}
                TextButton(onClick={model.startUnscheduled(onStartUnscheduled)},enabled=!model.busy && !model.reviewRequired){Text("Start unscheduled visit")}
            }
            if(page!=null) {
                item {Text("${page.loadedCount} ${model.tab.lowercase()} loaded");WorkflowStatus(page.busy,page.error);if(page.started && page.items.isEmpty() && !page.hasMore)Text("No records returned for this section.")
                    if(focusId!=null && page.started && page.items.none {it.recordId()==focusId})Text("The requested reference is not in the loaded records. Load more or refresh; another record will not be substituted.")
                    if(model.tab=="Orders")Text("Orders are limited to those assigned to you or unassigned clinic orders.")}
                items(page.items.sortedBy {if(it.recordId()==focusId)0 else 1},key={requireNotNull(it.recordId())}) {item->
                    SavedRecord(item,initialExpanded=item.recordId()==focusId,documentKind=when(model.tab){"Orders"->"order";"Documents"->"document";else->null},signedVisit=model.tab=="Visits")
                    if(model.tab=="Medications" && item.text("status")?.equals("Active",true)==true)TextButton(onClick={reconcile=item},enabled=!model.busy && !model.reviewRequired){Text("Reconcile medication status")}
                }
                if(page.hasMore || page.error!=null)item {OutlinedButton(onClick={model.more()},enabled=!page.busy){Text(if(page.error!=null)"Retry page" else "Load more")}}
            }
        }
    }
    if(reload)AlertDialog(onDismissRequest={reload=false},title={Text("Reload chart values?")},text={Text("Current server information replaces the loaded chart. Unsubmitted edit text remains until you change it.")},confirmButton={TextButton(onClick={reload=false;model.reload()}){Text("Reload")}},dismissButton={TextButton(onClick={reload=false}){Text("Cancel")}})
    if(edit)AlertDialog(onDismissRequest={if(!model.busy)edit=false},title={Text("Update patient information")},text={Column {
        DoctorChoices("Field",model.field,listOf("address","contactNumber","email","activeProblems","chronicConditions","bloodType","sexAtBirth","isPregnant"),!model.busy){model.field=it;model.beginField()}
        Text("Only this field is changed. Lists use one entry per line; pregnancy uses true or false. Missing values stay unknown.")
        WorkflowField("Value",model.value,4000,!model.busy && !model.unknown && model.fieldReadable,valid=model.fieldReadable && runCatching {chartPatch(model.field,model.value,model.unknown)}.isSuccess){model.value=it}
        Row {Checkbox(model.unknown,{model.unknown=it},enabled=!model.busy && model.fieldReadable);Text("Explicitly clear this field to unknown")}
        WorkflowStatus(model.busy,model.message)
    }},confirmButton={TextButton(onClick={model.edit()},enabled=!model.busy && !model.reviewRequired && model.fieldReadable && runCatching {chartPatch(model.field,model.value,model.unknown)}.isSuccess){Text("Save field")}},dismissButton={TextButton(onClick={edit=false},enabled=!model.busy){Text("Done")}})
    reconcile?.let {medication->AlertDialog(onDismissRequest={if(!model.busy)reconcile=null},title={Text("Reconcile medication")},text={Column {
        Text("${medication.text("name")?:"Medication"}. The signed prescription stays unchanged.")
        DoctorChoices("New ledger status",status,listOf("Completed","Discontinued"),!model.busy){status=it}
        WorkflowField("Clinical reconciliation reason",model.reason,2000,!model.busy){model.reason=it}
        WorkflowStatus(model.busy,model.message)
    }},confirmButton={TextButton(onClick={model.reconcile(medication,status);reconcile=null},enabled=!model.busy && !model.reviewRequired && model.reason.trim().isNotEmpty()){Text("Confirm status change")}},dismissButton={TextButton(onClick={reconcile=null},enabled=!model.busy){Text("Cancel")}})}
}
