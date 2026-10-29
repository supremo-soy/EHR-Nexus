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
import com.example.ehrnexus.ui.state.ClinicStaffState
import com.google.gson.JsonObject

@OptIn(ExperimentalMaterial3Api::class)
@Composable fun StaffManagementScreen(onBack:()->Unit={},onNavigate:(String)->Unit,@Suppress("UNUSED_PARAMETER") onLogout:()->Unit,onReauthenticate:()->Unit={}) {
    val store=doctorStore()?:return;val context=LocalContext.current
    val model=doctorModel(store,"clinic-staff"){ClinicStaffState(store,RetrofitClient.getInstance(context).getApiService())}
    if(!model.current())return
    LaunchedEffect(model){model.load()};DoctorReadLifecycle(model,{model.pause()},{model.load()})
    var confirmation by remember {mutableStateOf<Pair<String,JsonObject?>?>(null)}
    Scaffold(topBar={NativeAppBar("Clinic staff",onBack=onBack)}) {padding->
        LazyColumn(Modifier.fillMaxSize().padding(padding),contentPadding=PaddingValues(20.dp),verticalArrangement=Arrangement.spacedBy(16.dp)) {
            item {CarePageIntro("Your clinic team","Better care, together","Manage your roster and private invitations.",Icons.Default.Groups)}
            item {
                DoctorPanel {
                WorkflowStatus(model.busy,model.message)
                Text("Manage invitations for your clinics. Each secretary privately sets their own password and activates their account.")
                OutlinedButton(onClick={model.load()},enabled=!model.busy){Text("Refresh roster and invitations")}
                TextButton(onClick=onReauthenticate,enabled=!model.busy){Text("Confirm sign-in for sensitive actions")}
                TextButton(onClick={onNavigate("document_approvals")}){Text("Open document approvals")}
                if(!model.emailConfigured && model.ready)Text("Email is not configured on the server. Existing staff remain available; invite and resend are unavailable.")
                model.pending?.let {command->
                    Text("Retained ${command.text("kind")} command",style=MaterialTheme.typography.titleMedium)
                    RecordFields(command.getAsJsonObject("body"),listOf("f_name","m_name","l_name","email","clinic","action","expectedRevision"))
                    OutlinedButton(onClick={model.check()},enabled=!model.busy){Text("Check current invitation")}
                    Button(onClick={confirmation="retry" to null},enabled=model.ready && !model.busy){Text("Review unchanged retry")}
                    if(command.text("kind")!="create" && model.observed!=null)TextButton(onClick={confirmation="acknowledge" to null},enabled=!model.busy){Text("Acknowledge changed server state")}
                    if(model.rejected && command.text("kind")=="create")TextButton(onClick={confirmation="release" to null},enabled=!model.busy){Text("Review known rejection before correcting")}
                }
                model.observed?.let {RecordFields(it,listOf("email","clinic","state","revision","deliveryState","expiresAt"))}
                }
            }
            if(model.pending==null)item {DoctorCard(Modifier.fillMaxWidth()){Column(Modifier.padding(16.dp),verticalArrangement=Arrangement.spacedBy(8.dp)) {
                Text("Invite a secretary",style=MaterialTheme.typography.titleMedium)
                WorkflowField("First name",model.first,150,model.editable,valid=model.first.isBlank() || AccountInput.text(model.first,150,true)){model.first=it}
                WorkflowField("Middle name (optional)",model.middle,150,model.editable){model.middle=it}
                WorkflowField("Last name",model.last,150,model.editable,valid=model.last.isBlank() || AccountInput.text(model.last,150,true)){model.last=it}
                WorkflowField("Invitation email",model.email,254,model.editable,valid=model.email.isBlank() || AccountInput.email(model.email)){model.email=it}
                DoctorChoices("Your clinic",model.clinic,model.clinics,model.editable){model.clinic=it}
                Text("Invitations expire after 48 hours; setup links can expire sooner. Sending an invitation does not grant active access.")
                Button(onClick={confirmation="create" to null},enabled=model.editable && model.emailConfigured && AccountInput.text(model.first,150,true) && AccountInput.text(model.last,150,true) && AccountInput.email(model.email) && model.clinic in model.clinics){Text("Review invitation")}
            }}}
            item {Text("Clinic roster · ${model.staff.size} loaded",style=MaterialTheme.typography.titleLarge);Text("Pending invitations and active account states are separate.")}
            if(model.ready && model.staff.isEmpty())item {Text("No clinic staff returned.")}
            items(model.staff,key={"staff:${it.recordId()}"}) {row->DoctorCard(Modifier.fillMaxWidth()){Column(Modifier.padding(16.dp)){RecordFields(row,listOf("name","email","clinic","isActive","invitationPending"))}}}
            item {Text("Invitations · ${model.invitations.size} loaded",style=MaterialTheme.typography.titleLarge)}
            if(model.ready && model.invitations.isEmpty())item {Text("No invitations returned.")}
            items(model.invitations,key={"invitation:${it.recordId()}"}) {row->DoctorCard(Modifier.fillMaxWidth()){Column(Modifier.padding(16.dp),verticalArrangement=Arrangement.spacedBy(8.dp)) {
                RecordFields(row,listOf("name","email","clinic","state","deliveryState","expiresAt","revision"))
                if(ClinicManagement.flag(row,"canResend"))OutlinedButton(onClick={confirmation="resend" to row},enabled=model.ready && !model.busy && model.pending==null && model.emailConfigured){Text("Review resend")}
                if(ClinicManagement.flag(row,"canRevoke"))TextButton(onClick={confirmation="revoke" to row},enabled=model.ready && !model.busy && model.pending==null){Text("Cancel invitation")}
            }}}
        }
    }
    confirmation?.let {(action,row)->AlertDialog(onDismissRequest={confirmation=null},title={Text(when(action){"revoke"->"Cancel this invitation?";"resend"->"Resend this invitation?";"create"->"Send this private invitation?";else->"Review retained invitation command"})},text={Column {
        if(row!=null)RecordFields(row,listOf("email","clinic","state","revision","deliveryState","expiresAt"))
        else if(action=="create"){Text("${model.first} ${model.middle} ${model.last}");Text(model.email.trim());Text(model.clinic)}
        Text(when(action){"resend"->"Resending rotates setup credentials and extends expiry. Do not resend again after an uncertain response.";"revoke"->"Cancellation blocks invitation activation. It does not remove an already active secretary account.";"retry"->"Retry the exact retained command. Resend/cancel may require recent password confirmation. No action is replayed automatically.";"acknowledge"->"Clear the retained action only after a fresh read confirms a changed revision. Email delivery is not inferred.";"release"->"Release only a known rejected create command whose exact invitation remains absent.";else->"The recipient chooses their own password. Email outcome and activation state are shown separately."})
    }},confirmButton={TextButton(onClick={confirmation=null;when(action){"create"->model.invite();"retry"->model.retry();"acknowledge"->model.acknowledgeChanged();"release"->model.releaseRejected();else->model.action(requireNotNull(row),action)}}){Text("Confirm")}},dismissButton={TextButton(onClick={confirmation=null}){Text("Go back")}})}
}
