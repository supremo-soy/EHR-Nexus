package com.example.ehrnexus.ui.screens.doctor

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import com.example.ehrnexus.data.api.RetrofitClient
import com.example.ehrnexus.data.model.*
import com.example.ehrnexus.ui.state.*

@Composable internal fun SignedVisitDialog(id:String,onDismiss:()->Unit) {
    val store=doctorStore()?:return;val context=LocalContext.current
    val model=doctorModel(store,"signed-visit:$id"){SignedClinicalState(store,RetrofitClient.getInstance(context).getApiService(),id)}
    if(!model.current())return
    var confirm by remember {mutableStateOf(false)}
    LaunchedEffect(model){model.load()}
    AlertDialog(onDismissRequest={if(!model.busy)onDismiss()},title={Text("Saved visit and amendments")},text={Column(Modifier.verticalScroll(rememberScrollState()),verticalArrangement=Arrangement.spacedBy(8.dp)) {
        WorkflowStatus(model.busy,model.message);TextButton(onClick={model.load()},enabled=!model.busy){Text("Reload signed record")}
        model.record?.let {detail->val record=detail.getAsJsonObject("consultation")
            Text("Original signed notes are immutable. Addenda retain their own author and signing time.")
            RecordFields(record,listOf("id","date","patient","doctorName","status","finalizedAt","finalizedBy","revision","soap","finalDiagnosis","clinicalSnapshot","vitalSnapshotSource","clinicalSnapshotReviewedBy","clinicalSnapshotReviewedAt","encounterAge","ageProvenance","aiData","addenda"))
            detail["orders"]?.takeIf {it.isJsonArray}?.asJsonArray?.forEach {if(it.isJsonObject)SavedRecord(it.asJsonObject,documentKind="order")}
            if(record.text("status")=="Finalized" && record.text("doctorId")==store.getUserId()){
                WorkflowField("Append a signed clinical addendum",model.pending?.text("text")?:model.text,20000,!model.busy && model.pending==null && !model.blocked){model.text=it}
                if(model.pending!=null)Text("An addendum request is unconfirmed. Its exact text and key are retained securely. Explicit retry uses that same request.")
                if(model.rejected)TextButton(onClick={model.reviseRejected()},enabled=!model.busy){Text("Revise the rejected addendum text")}
                Button(onClick={confirm=true},enabled=!model.busy && !model.blocked && (model.pending!=null || model.text.trim().isNotEmpty())){Text(if(model.pending==null)"Review addendum" else "Retry exact addendum")}
            }
        }
    }},confirmButton={TextButton(onClick=onDismiss,enabled=!model.busy){Text("Close")}})
    if(confirm)AlertDialog(onDismissRequest={confirm=false},title={Text("Sign this addendum?")},text={Text(model.pending?.text("text")?:model.text)},confirmButton={TextButton(onClick={confirm=false;model.append()}){Text("Sign addendum")}},dismissButton={TextButton(onClick={confirm=false}){Text("Cancel")}})
}

@Composable internal fun ClinicalOrderDialog(id:String,onDismiss:()->Unit) {
    val store=doctorStore()?:return;val context=LocalContext.current
    val model=doctorModel(store,"order-detail:$id"){ClinicalOrderState(store,RetrofitClient.getInstance(context).getApiService(),id)}
    if(!model.current())return
    var confirm by remember {mutableStateOf<String?>(null)};var document by remember {mutableStateOf(false)}
    var resultDocument by remember {mutableStateOf<String?>(null)}
    LaunchedEffect(model){model.load()}
    AlertDialog(onDismissRequest={if(!model.busy)onDismiss()},title={Text("Clinical order")},text={Column(Modifier.verticalScroll(rememberScrollState()),verticalArrangement=Arrangement.spacedBy(8.dp)) {
        WorkflowStatus(model.busy,model.message)
        TextButton(onClick={model.load()},enabled=!model.busy){Text("Reload authoritative order status")}
        if(model.reviewRequired)Text("A change is unconfirmed or conflicted. Reload before another action; no request is repeated automatically.")
        model.order?.let {row->
            RecordFields(row,listOf("id","patient","type","status","revision","date","doctorName","details","medications","prescriptionId","prescriptionSnapshot","documentStatus","resultId","consultationId"))
            row.text("resultId")?.takeIf {value->com.google.gson.JsonObject().apply {addProperty("id",value)}.recordId()!=null}?.let {result->TextButton(onClick={resultDocument=result},enabled=!model.busy){Text("Open linked result original")}}
            if(row.text("type")?.equals("Prescription",true)==true){
                when(row.text("documentStatus")){
                    "ready"->Button(onClick={document=true},enabled=!model.busy){Text("Open protected prescription")}
                    "pending","failed"->OutlinedButton(onClick={confirm="generate"},enabled=!model.busy && !model.reviewRequired){Text("Generate / retry signed document")}
                    "requires-review"->Text("Frozen prescription metadata requires clinician correction/reissue. Repeated generation cannot repair signed content.")
                    else->Text("Document is queued, processing, or unavailable. Reload status before acting.")
                }
            }
            if(model.mayChange){
                TextButton(onClick={confirm="processing"},enabled=!model.busy && !model.reviewRequired && row.text("status")!="processing"){Text("Mark processing")}
                TextButton(onClick={confirm="cancelled"},enabled=!model.busy && !model.reviewRequired){Text("Cancel request")}
            }
        }
    }},confirmButton={TextButton(onClick=onDismiss,enabled=!model.busy){Text("Close")}})
    confirm?.let {action->AlertDialog(onDismissRequest={confirm=null},title={Text(if(action=="generate")"Generate the frozen signed document?" else "Change order status to $action?")},text={Text("The server rechecks this exact record and its current state. Signed prescription content is retained.")},confirmButton={TextButton(onClick={confirm=null;if(action=="generate")model.generate() else model.status(action)}){Text("Confirm")}},dismissButton={TextButton(onClick={confirm=null}){Text("Cancel")}})}
    if(document)ProtectedDocumentDialog("order",id){document=false}
    resultDocument?.let {result->ProtectedDocumentDialog("document",result){resultDocument=null}}
}
