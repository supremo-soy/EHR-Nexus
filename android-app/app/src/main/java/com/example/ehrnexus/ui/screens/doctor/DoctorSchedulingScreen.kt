package com.example.ehrnexus.ui.screens.doctor

import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*

import com.example.ehrnexus.ui.components.*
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
import com.example.ehrnexus.data.api.*
import com.example.ehrnexus.data.model.*
import com.example.ehrnexus.ui.state.*

@OptIn(ExperimentalMaterial3Api::class)
@Composable fun SchedulingScreen(onBack:()->Unit={},onNavigate:(String)->Unit,onLogout:()->Unit) {
    val store=doctorStore()?:return;val context=LocalContext.current
    val model=doctorModel(store,"scheduling"){DoctorSchedulingState(store,RetrofitClient.getInstance(context).getApiService())}
    val directory=doctorModel(store,"booking-patients"){DoctorDirectoryState(store,RetrofitClient.getInstance(context).getApiService())}
    if(!model.current() || !directory.current())return
    var picker by remember {mutableStateOf(false)};var action by remember {mutableStateOf<String?>(null)};var reload by remember {mutableStateOf(false)}
    val page by model.pager.pages.collectAsState();val patients by directory.pager.pages.collectAsState()
    LaunchedEffect(model){model.start()};DoctorReadLifecycle(model,{model.pause();directory.pause()},{model.refresh()})
    val selected=model.selected
    val controlsEnabled=!model.busy && !model.recoveryError && model.pending==null && !model.reviewRequired
    val formEnabled=controlsEnabled && (selected==null || DoctorBookingPolicy.changeAllowed(selected))
    Scaffold(topBar={NativeAppBar("Schedule",onBack=onBack)}) {padding->
        LazyColumn(Modifier.fillMaxSize().padding(padding),contentPadding=PaddingValues(20.dp),verticalArrangement=Arrangement.spacedBy(16.dp)) {
            item {CarePageIntro("Your clinic day","Make room for care","Review appointments and plan the day ahead.",Icons.Default.CalendarToday)}
            item {
                DoctorPanel {
                Text("Clinic timezone: Asia/Manila")
                WorkflowStatus(model.busy,model.message)
                OutlinedButton(onClick={model.loadContext()},enabled=!model.busy){Text("Refresh doctor and clinic context")}
                WorkflowField("Schedule date (YYYY-MM-DD)",model.day,10,valid=DoctorBookingPolicy.date(model.day)){model.day=it}
                Row {Checkbox(model.limitDate,{model.limitDate=it});Text("Limit list to this clinic date")}
                DoctorChoices("Booking status",model.statusFilter,listOf("all","pending","awaiting_payment","confirmed","completed","cancelled","declined")){model.statusFilter=it}
                OutlinedButton(onClick={model.refresh()},enabled=!model.busy && (!model.limitDate || DoctorBookingPolicy.date(model.day))){Text("Apply schedule filters / refresh")}
                Text("${page.loadedCount} bookings loaded for the selected scope");WorkflowStatus(page.busy,page.error)
                TextButton(onClick={onNavigate("consultations")}){Text("Open consultation queue")}
                }
            }
            items(page.items,key={requireNotNull(it.id)}) {row->
                DoctorCard(Modifier.fillMaxWidth()){Column(Modifier.padding(16.dp)) {
                    Row(verticalAlignment=androidx.compose.ui.Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)) {CareIcon(Icons.Default.CalendarToday,tone=2);Text(row.displayPatientName,style=MaterialTheme.typography.titleMedium,fontWeight=androidx.compose.ui.text.font.FontWeight.Bold,modifier=Modifier.weight(1f))}
                    Text("${appointmentClinicDate(row.date)?:"Date needs review"} · ${row.time?:"Time unavailable"}")
                    Text("Booking: ${row.status?:"Unavailable"} · Payment: ${row.paymentStatus?:"Not recorded"}")
                    TextButton(onClick={model.choose(row)},enabled=!model.busy && model.pending==null){Text("Review booking")}
                }}
            }
            if(page.hasMore || page.error!=null)item {OutlinedButton(onClick={model.more()},enabled=!page.busy){Text(if(page.error!=null)"Retry page" else "Load more")}}
            item {
                HorizontalDivider();Text(if(selected==null)"Create a clinic booking" else "Review selected booking",style=MaterialTheme.typography.titleLarge)
                if(model.pending!=null){
                    Text("A submitted command is retained securely. Its outcome must be checked before creating a replacement.")
                    OutlinedButton(onClick={model.checkPending()},enabled=!model.busy){Text("Check saved booking")}
                    TextButton(onClick={model.create()},enabled=!model.busy && !model.recoveryError){Text("Retry the same booking command")}
                    if(model.knownRejected)TextButton(onClick={model.releaseRejected()},enabled=!model.busy){Text("Verify rejected command before editing")}
                } else if(selected==null) {
                    Text(model.selectedPatient?.displayName?:"Choose a registered active patient.")
                    OutlinedButton(onClick={directory.start();picker=true},enabled=formEnabled){Text("Choose patient")}
                } else {
                    Text(selected.displayPatientName);Text("Selected booking: ${appointmentClinicDate(selected.date)?:"Date needs review"} at ${selected.time?:"Time unavailable"}")
                    Text("Current status: ${selected.status} · revision ${selected.revision}")
                    Text("Payment: ${selected.paymentStatus?:"Not recorded"}; due ${selected.paymentDueAt?:"Not set"}")
                    Text(DoctorBookingPolicy.preview(selected,"reschedule"))
                    OutlinedButton(onClick={reload=true},enabled=!model.busy){Text("Reload selected booking values")}
                    if(!DoctorBookingPolicy.closed(selected)) {
                        if(selected.status?.lowercase() in listOf("pending","pending approval","awaiting_payment"))OutlinedButton(onClick={action="confirm"},enabled=controlsEnabled){Text("Approve / confirm request")}
                        TextButton(onClick={action="cancel"},enabled=formEnabled && DoctorBookingPolicy.changeAllowed(selected)){Text("Cancel booking")}
                        TextButton(onClick={action="decline"},enabled=formEnabled && DoctorBookingPolicy.changeAllowed(selected)){Text("Decline request")}
                    }
                    TextButton(onClick={model.resetForm()},enabled=controlsEnabled){Text("Start a new booking form")}
                }
                WorkflowField("Visit date (YYYY-MM-DD)",model.date,10,formEnabled,DoctorBookingPolicy.date(model.date)){model.date=it;model.formChanged()}
                DoctorChoices("Clinic",model.clinic,model.doctor?.clinics().orEmpty(),formEnabled && selected?.paymentVersion!=1){model.clinic=it;model.formChanged()}
                WorkflowField("Duration in minutes (5–240)",model.duration,3,formEnabled && selected?.paymentVersion!=1,valid=(model.duration.toIntOrNull()?:0) in 5..240,numeric=true){model.duration=it;model.formChanged()}
                if(selected==null)WorkflowField("Visit reason",model.reason,2000,formEnabled){model.reason=it}
                OutlinedButton(onClick={model.availability()},enabled=formEnabled && model.doctor!=null && DoctorBookingPolicy.date(model.date) && (model.duration.toIntOrNull()?:0) in 5..240 && (selected==null || DoctorBookingPolicy.changeAllowed(selected))){Text("Load available slots")}
                if(model.slotsFor==model.slotKey()) {
                    if(model.slots.isEmpty())Text("No available slots were returned for this clinic, date and duration.")
                    DoctorChoices("Available start time",model.time,model.slots,formEnabled){model.time=it}
                }
                if(selected==null)Button(onClick={action="create"},enabled=formEnabled && model.selectedPatient!=null && model.slotsFor==model.slotKey() && model.time in model.slots){Text("Review new booking")}
                else Button(onClick={action="reschedule"},enabled=formEnabled && DoctorBookingPolicy.changeAllowed(selected) && model.slotsFor==model.slotKey() && model.time in model.slots){Text("Review reschedule")}
                TextButton(onClick=onLogout,enabled=!model.busy){Text("Sign out")}
            }
        }
    }
    if(picker)AlertDialog(onDismissRequest={picker=false;directory.pause()},title={Text("Choose active patient")},text={Column {
        WorkflowField("Name starts with",directory.search,100){directory.search=it}
        OutlinedButton(onClick={directory.status="Active";directory.apply()}){Text("Search registered patients")}
        WorkflowStatus(patients.busy,patients.error)
        LazyColumn(Modifier.heightIn(max=300.dp)) {items(patients.items,key={requireNotNull(it.id)}){patient->
            TextButton(onClick={model.selectedPatient=patient;picker=false;directory.pause()},enabled=patient.status?.equals("Active",true)==true){Text(patient.displayName)}
        }}
        if(patients.hasMore || patients.error!=null)TextButton(onClick={directory.more()},enabled=!patients.busy){Text("Load more / retry")}
    }},confirmButton={TextButton(onClick={picker=false;directory.pause()}){Text("Close")}})
    if(reload && selected!=null)AlertDialog(onDismissRequest={reload=false},title={Text("Replace booking edits with server values?")},confirmButton={TextButton(onClick={reload=false;model.choose(selected)}){Text("Reload")}},dismissButton={TextButton(onClick={reload=false}){Text("Keep edits")}})
    action?.let {choice->AlertDialog(onDismissRequest={action=null},title={Text("Confirm $choice")},text={Column(Modifier.verticalScroll(rememberScrollState())) {
        Text(if(choice=="create")"Create one pending clinic booking for ${model.selectedPatient?.displayName}, ${model.date} at ${model.time}, ${model.duration} minutes, ${model.clinic}." else DoctorBookingPolicy.preview(requireNotNull(selected),choice))
        if(choice!="create" && selected!=null)Text("${selected.displayPatientName}: ${appointmentClinicDate(selected.date)?:"Date needs review"} at ${selected.time?:"Time unavailable"}; current booking status ${selected.status}.")
        if(choice=="reschedule")Text("Proposed visit: ${model.date} at ${model.time}, ${model.duration} minutes, ${model.clinic}. Payment deadlines and eligibility remain controlled by the clinic policy.")
        Text("Only the server response confirms the resulting booking and payment state.")
    }},confirmButton={TextButton(onClick={action=null;if(choice=="create")model.create() else model.change(choice)},enabled=!model.busy){Text("Confirm")}},dismissButton={TextButton(onClick={action=null}){Text("Cancel")}})}
}
