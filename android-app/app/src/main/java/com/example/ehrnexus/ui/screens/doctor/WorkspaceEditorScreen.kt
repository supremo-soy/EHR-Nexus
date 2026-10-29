package com.example.ehrnexus.ui.screens.doctor

import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*

import com.example.ehrnexus.ui.components.*
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import com.example.ehrnexus.data.api.*
import com.example.ehrnexus.data.model.*
import com.example.ehrnexus.ui.state.WorkspaceEditorState
import com.example.ehrnexus.ui.components.SignatureDialog
import com.google.gson.*

@Composable private fun WorkspaceValue(model:WorkspaceEditorState,key:String,label:String,numeric:Boolean=false,maximum:Int=20000) {
    val item=model.form[key]
    if(item?.isJsonPrimitive==true && item.asJsonPrimitive.isString && key in WorkspaceDraft.notes && Regex("<[^>]*>").containsMatchIn(item.asString)){
        Text("$label (saved formatted text)");Text(recordDisplayText(item))
        TextButton(onClick={model.text(key,clinicalText(item))},enabled=model.editable){Text("Convert formatting to editable plain text")}
    } else if(item!=null && !item.isJsonPrimitive && !item.isJsonNull){
        Text("$label: ${recordDisplayText(item)}");Text("Stored structured value retained unchanged. Replace it deliberately if remeasured.")
        TextButton(onClick={model.set(key,null)},enabled=model.editable){Text("Replace $label with a new entry")}
    } else WorkflowField(label,WorkspaceDraft.value(model.form,key),maximum,model.editable,numeric=numeric){model.text(key,it)}
}
@Composable private fun WorkspaceChoice(model:WorkspaceEditorState,key:String,label:String,options:List<Pair<String,JsonElement?>>) {
    val current=model.form[key]
    val selected=options.firstOrNull {(_,value)->if(value==null)current==null else current==value}?.first?:"Stored value needs review"
    DoctorChoices(label,selected,options.map {it.first},model.editable){name->model.set(key,options.first {it.first==name}.second)}
}
private val booleanOptions=listOf("Unchanged" to null,"Unknown" to JsonNull.INSTANCE,"No" to JsonPrimitive(false),"Yes" to JsonPrimitive(true))

@OptIn(ExperimentalMaterial3Api::class)
@Composable fun ConsultationScreen(patientId:String,appointmentId:String?=null,patientName:String,onBack:()->Unit,onConsultationComplete:()->Unit,onDiagnostics:()->Unit={}) {
    val store=doctorStore()?:return;val context=LocalContext.current
    val model=doctorModel(store,"workspace:$patientId:${appointmentId.orEmpty()}"){WorkspaceEditorState(store,RetrofitClient.getInstance(context).getApiService(),patientId,appointmentId)}
    if(!model.current())return
    var confirm by remember {mutableStateOf<String?>(null)};var leave by remember {mutableStateOf(false)};var leaveAfterSave by remember {mutableStateOf(false)}
    var showServer by remember {mutableStateOf(false)};var signature by remember {mutableStateOf(false)}
    LaunchedEffect(model){model.start()}
    LaunchedEffect(model.busy){if(leaveAfterSave && !model.busy){leaveAfterSave=false;if(!model.dirty && model.pending==null && model.ready)onBack()}}
    BackHandler(model.dirty || model.pending!=null){leave=true}
    val issues=runCatching {WorkspaceDraft.issuesWithContext(model.form,model.patient)}.getOrElse {listOf("Stored draft structure needs clinical review before signing.")}
    Scaffold(topBar={NativeAppBar(patientName,onBack={if(model.dirty || model.pending!=null)leave=true else onBack()})}) {padding->
        LazyColumn(Modifier.fillMaxSize().padding(padding),contentPadding=PaddingValues(20.dp),verticalArrangement=Arrangement.spacedBy(16.dp)) {
            item {CarePageIntro("Consultation workspace","Care, thoughtfully recorded","Review each step before signing this encounter.",Icons.Default.MedicalServices)}
            item {
                Text(if(appointmentId==null)"Unscheduled encounter" else "Linked scheduled encounter")
                WorkflowStatus(model.busy,model.message)
                if(!model.initializedComplete)OutlinedButton(onClick={model.load()},enabled=!model.busy){Text("Retry loading patient and signing recovery")}
                Text("Private draft revision: ${model.revision?.toString()?:"Not confirmed"}${if(model.dirty)" · unsaved edits" else ""}")
                if(model.recoveryBlocked)Text("Local signing recovery could not be read safely. Review the private server draft before creating any replacement request.")
                if(model.recoverable!=null){
                    Text("A private ${model.recoverable?.text("draftOrigin")?:"web or earlier-client"} draft is available. Saved: ${model.savedAt?:"time not recorded"}.")
                    TextButton(onClick={showServer=true}){Text("Review server draft")}
                    OutlinedButton(onClick={confirm="restore"},enabled=!model.busy && model.pending==null && !model.recoveryBlocked){Text("Restore server draft")}
                    TextButton(onClick={confirm="discard"},enabled=!model.busy && model.pending==null && !model.recoveryBlocked && model.recoverable?.has("completionCommand")!=true){Text("Discard unsigned draft")}
                }
                Button(onClick={model.save()},enabled=model.editable){Text("Save private draft")}
                TextButton(onClick={model.inspectServer()},enabled=!model.busy && model.initializedComplete){Text("Reload server draft for review")}
                if(model.pending!=null){
                    Text("A signing request is pending. Its exact inputs are locked; do not create a second request.")
                    OutlinedButton(onClick={model.check()},enabled=!model.busy && model.initializedComplete){Text("Check signing status")}
                    TextButton(onClick={model.preservePending()},enabled=!model.busy && model.initializedComplete){Text("Reconcile exact request with private draft")}
                    Button(onClick={model.sign()},enabled=!model.busy && model.confirmed==null && model.ready && model.recoverable==null){Text("Retry unchanged signing request")}
                    if(model.knownRejected)TextButton(onClick={confirm="revise"},enabled=!model.busy){Text("Review rejected request before revising")}
                }
                if(model.confirmed!=null){Text("Encounter signing confirmed",style=MaterialTheme.typography.titleLarge);RecordFields(model.confirmed!!,listOf("consultationId","orderIds","followUpId","documentStatus","revision"));Button(onClick=onConsultationComplete){Text("Done")}}
                DoctorChoices("Consultation step",model.step,listOf("Overview","Notes","AI support","Assessment","Rx & labs","Summary","Follow-up"),!model.busy){model.step=it}
            }
            if(model.step=="Overview")item {
                DoctorPanel("Patient context",Icons.Default.Person) {
                model.patient?.let {RecordFields(it,listOf("name","dob","age","ageProvenance","sexAtBirth","allergyStatus","allergies","allergyDetails","chronicConditions","activeProblems","vitals","medicalHistory"))}
                Text("Previous-record measurements are context, not measurements for this visit. Age and demographic edits use the patient chart.")
                }
            }
            if(model.step=="Notes")item {
                DoctorPanel("Clinical notes and measurements",Icons.Default.EditNote) {
                WorkspaceValue(model,"subjective","Subjective / symptoms");WorkspaceValue(model,"objective","Objective / examination")
                Text("Current visit measurements — leave blank if unmeasured",style=MaterialTheme.typography.titleMedium)
                listOf("bp" to "Blood pressure (mmHg)","hr" to "Heart rate (beats/min)","temp" to "Measured temperature","weight" to "Weight (kg)","height" to "Height (cm)","rr" to "Respiratory rate (breaths/min)","spo2" to "SpO2 (%)").forEach {(key,label)->WorkspaceValue(model,key,label,key!="bp",100)}
                WorkspaceChoice(model,"temperatureUnit","Temperature unit",listOf("Celsius" to JsonPrimitive("C"),"Fahrenheit" to JsonPrimitive("F")))
                WorkspaceChoice(model,"supplementalOxygen","Supplemental oxygen",listOf("Not recorded" to null,"Air" to JsonPrimitive(false),"Supplemental oxygen" to JsonPrimitive(true)))
                WorkspaceChoice(model,"consciousness","Consciousness",listOf("Not recorded" to null)+listOf("A","C","V","P","U").map {it to JsonPrimitive(it)})
                if(model.form.has("mentalStatus"))WorkspaceValue(model,"mentalStatus","Retained mental status",maximum=2000)
                WorkspaceChoice(model,"spo2Scale","SpO2 scale",listOf("Not recorded" to null,"Scale 1" to JsonPrimitive(1),"Scale 2" to JsonPrimitive(2)))
                if(WorkspaceDraft.value(model.form,"spo2Scale")=="2"){
                    WorkspaceChoice(model,"hypercapnicRespiratoryFailure","Confirmed hypercapnic respiratory failure",booleanOptions)
                    WorkspaceChoice(model,"scale2Authorized","Qualified clinician authorizes scale 2",booleanOptions)
                }
                WorkspaceChoice(model,"sexAtBirth","Recorded sex at birth",listOf("Unchanged" to null)+listOf("unknown","female","male","other").map {it to JsonPrimitive(it)})
                WorkspaceChoice(model,"isPregnant","Pregnancy status",booleanOptions)
                Text("Cardiovascular context — unknown is not No",style=MaterialTheme.typography.titleMedium)
                listOf("isSmoker","hasDiabetes","onBpMeds","hasASCVD").forEach {key->
                    val current=(WorkspaceDraft.withPatientContext(model.form,model.patient)["cardiovascularInputs"]?:model.patient?.get("cardiovascularInputs"))?.takeIf {it.isJsonObject}?.asJsonObject
                    val selected=when(current?.get(key)?.takeIf {it.isJsonPrimitive && it.asJsonPrimitive.isBoolean}?.asBoolean){true->"Yes";false->"No";else->"Unknown"}
                    DoctorChoices(key,selected,listOf("Unknown","No","Yes"),model.editable){choice->val updated=current?.deepCopy()?:JsonObject();updated.add(key,if(choice=="Unknown")JsonNull.INSTANCE else JsonPrimitive(choice=="Yes"));model.set("cardiovascularInputs",updated)}
                }
                val cardio=(WorkspaceDraft.withPatientContext(model.form,model.patient)["cardiovascularInputs"]?:model.patient?.get("cardiovascularInputs"))?.takeIf {it.isJsonObject}?.asJsonObject
                DoctorChoices("Historical PCE cohort",cardio?.text("pceCohort")?:"Unchanged",listOf("Unchanged","not-applicable","white","black"),model.editable){value->val next=cardio?.deepCopy()?:JsonObject();if(value=="Unchanged")next.remove("pceCohort") else next.addProperty("pceCohort",value);model.set("cardiovascularInputs",next)}
                Text("PCE is historical context. PREVENT-ASCVD is not implemented. No risk model is enabled by these controls.")
                WorkspaceValue(model,"allergies","Allergy substances (comma-separated; omit to retain prior history)",maximum=4000)
                WorkspaceChoice(model,"allergyStatus","Allergy history",listOf("Unchanged" to null)+listOf("unknown","known","none-known").map {it to JsonPrimitive(it)})
                model.form["allergyDetails"]?.let {Text("Stored allergy reactions / severity: ${recordDisplayText(it)}. Retained unchanged unless reviewed in the patient chart.")}
                Text("Existing allergy reactions: ${recordDisplayText(model.patient?.get("allergyDetails"))}")
                val reactions=if(model.form.has("allergyDetails"))model.form["allergyDetails"] else model.patient?.get("allergyDetails")
                reactions?.takeIf {it.isJsonArray}?.asJsonArray?.forEachIndexed {index,reaction->Text(recordDisplayText(reaction));TextButton(onClick={model.removeAllergy(index)},enabled=model.editable){Text("Remove reaction ${index+1} from proposed history")}}
                WorkflowField("Allergy substance",model.allergySubstance,2000,model.editable){model.allergySubstance=it}
                WorkflowField("Observed allergy reaction",model.allergyReaction,2000,model.editable){model.allergyReaction=it}
                DoctorChoices("Recorded reaction severity",model.allergySeverity,listOf("unknown","mild","moderate","severe"),model.editable){model.allergySeverity=it}
                OutlinedButton(onClick={model.addAllergy()},enabled=model.editable && model.allergySubstance.trim().isNotEmpty()){Text("Add reviewed allergy reaction")}
                TextButton(onClick={model.set("allergyDetails",JsonArray())},enabled=model.editable){Text("Propose clearing recorded allergy reactions after review")}
                if(model.form.has("allergyDetails"))TextButton(onClick={model.set("allergyDetails",null)},enabled=model.editable){Text("Retain prior allergy reactions instead")}
                WorkspaceValue(model,"problems","Current active problems (comma-separated)",maximum=4000)
                }
            }
            if(model.step=="AI support")item {
                DoctorPanel("Optional clinical support",Icons.Default.Psychology) {
                Text("AI support is optional. Clinical notes, prescribing review and signing can proceed without AI. No suggestion is automatically a diagnosis or prescription.")
                if(model.initializedComplete && model.pending==null)model.patient?.recordId()?.let {id->DiagnosticAnalysisPanel(id,DiagnosticWorkflow.analysisCurrent(model.form,model.patient),"workspace:${appointmentId.orEmpty()}")}
                OutlinedButton(onClick=onDiagnostics,enabled=!model.busy){Text("Open source documents in Diagnostics with this draft retained")}
                }
            }
            if(model.step=="Assessment")item {DoctorPanel("Assessment and care plan",Icons.Default.Assignment){WorkspaceValue(model,"finalDiagnosis","Clinician diagnosis");WorkspaceValue(model,"assessment","Assessment");WorkspaceValue(model,"plan","Care plan")}}
            if(model.step=="Rx & labs")item {
                DoctorPanel("Prescriptions and investigations",Icons.Default.Medication) {
                Text("Proposed prescriptions",style=MaterialTheme.typography.titleLarge)
                model.form["ordersMeds"]?.takeIf {it.isJsonArray}?.asJsonArray?.forEachIndexed {index,med->
                    Text(recordDisplayText(med));if(med.isJsonObject){TextButton(onClick={model.beginMedication(index)},enabled=model.editable){Text("Edit prescription ${index+1}")}}
                    TextButton(onClick={model.removeProposal("ordersMeds",index)},enabled=model.editable){Text("Remove prescription ${index+1}")}
                }
                OutlinedButton(onClick={model.beginMedication()},enabled=model.editable){Text("Add prescription")}
                Text("Lab requests",style=MaterialTheme.typography.titleLarge)
                model.form["ordersLabs"]?.takeIf {it.isJsonArray}?.asJsonArray?.forEachIndexed {index,lab->Text(recordDisplayText(lab));TextButton(onClick={model.removeProposal("ordersLabs",index)},enabled=model.editable){Text("Remove lab ${index+1}")}}
                WorkflowField("Test name",model.labName,1000,model.editable){model.labName=it}
                DoctorChoices("Priority",model.labPriority,listOf("Routine","Stat"),model.editable){model.labPriority=it}
                Button(onClick={model.addLab()},enabled=model.editable && model.labName.trim().isNotEmpty()){Text("Add lab request")}
                }
            }
            if(model.step=="Summary")item {
                DoctorPanel("Review before signing",Icons.Default.FactCheck) {
                Text("Review the exact visit before signing",style=MaterialTheme.typography.titleLarge)
                RecordFields(model.pending?:model.form,listOf("soap","subjective","objective","assessment","plan","finalDiagnosis","patientUpdate","medications","labs","ordersMeds","ordersLabs","followUp","followUpDate","followUpTime"))
                if(model.pending==null){Text("Current-visit changes: ${runCatching {recordDisplayText(WorkspaceDraft.patientUpdate(WorkspaceDraft.withPatientContext(model.form,model.patient)))}.getOrDefault("Stored structure needs review")}");issues.forEach {Text(it,color=MaterialTheme.colorScheme.error)}}
                if(WorkspaceDraft.unsupported(model.form).isNotEmpty())Text("Unsupported content is retained. Resolve it in the web workspace before signing: ${WorkspaceDraft.unsupported(model.form).joinToString()}")
                if(model.pending==null && runCatching {WorkspaceDraft.medications(model.form).size()>0}.getOrDefault(false))PrescribingPanel(model)
                }
            }
            if(model.step=="Follow-up")item {
                DoctorPanel("Follow-up and signature",Icons.Default.EventAvailable) {
                Text("Follow-up uses the doctor's configured clinic and a 30-minute visit.")
                DoctorChoices("Follow-up",if(WorkspaceDraft.value(model.form,"followUpInterval").isBlank())"None" else WorkspaceDraft.value(model.form,"followUpInterval"),listOf("None","custom"),model.editable){model.text("followUpInterval",if(it=="None")"" else it)}
                if(WorkspaceDraft.value(model.form,"followUpInterval").isNotBlank()){
                    if(WorkspaceDraft.value(model.form,"followUpInterval")!="custom")Text("A relative follow-up interval is saved. Choose an explicit date and review available slots before signing.")
                    WorkspaceValue(model,"followUpDate","Follow-up date (YYYY-MM-DD)",maximum=10)
                    OutlinedButton(onClick={model.slots()},enabled=model.editable && DoctorBookingPolicy.date(WorkspaceDraft.value(model.form,"followUpDate"))){Text("Load available follow-up slots")}
                    DoctorChoices("Available follow-up time",WorkspaceDraft.value(model.form,"followUpTime"),model.followSlots,model.editable){model.text("followUpTime",it)}
                    if(model.followSlotKey!=null && model.followSlots.isEmpty())Text("No slots returned for this date.")
                }
                Text("Doctor signature: ${if(model.professional==null)"Profile not confirmed" else if(model.professional?.signatureUrl.isNullOrBlank())"Not recorded" else "Saved in professional profile"}")
                if(model.signatureNeedsReview)Text("Signature save is unconfirmed. Reload the profile signature before signing.")
                TextButton(onClick={model.refreshSignature()},enabled=!model.busy){Text("Reload profile signature")}
                OutlinedButton(onClick={signature=true},enabled=model.editable && !model.professional?.version.isNullOrBlank()){Text("Draw / update profile signature")}
                Text("A saved profile signature is frozen into newly signed prescriptions. Existing signed documents remain unchanged.")
                Button(onClick={confirm="sign"},enabled=model.editable && issues.isEmpty() && model.reviewReady && !model.signatureNeedsReview){Text("Review and sign encounter")}
                Text("Signing rechecks prescribing context, visit eligibility and follow-up availability on the server.")
                }
            }
            item {Spacer(Modifier.height(24.dp))}
        }
    }
    if(signature)SignatureDialog(onDismiss={signature=false},onSignatureConfirmed={signature=false;model.saveSignature(it)})
    model.editingMedication?.let {med->AlertDialog(onDismissRequest={if(!model.busy)model.editingMedication=null},title={Text("Prescription regimen")},text={Column(Modifier.verticalScroll(rememberScrollState())) {
        listOf("name" to "Medication name","dosage" to "Dose / strength","frequency" to "Frequency","duration" to "Duration","sig" to "Additional instructions","genericName" to "Generic name").forEach {(key,label)->WorkflowField(label,WorkspaceDraft.value(med,key),2000,model.editable){model.medicationField(key,if(it.isEmpty())null else JsonPrimitive(it))}}
        val ingredients=med["ingredients"]?.takeIf {it.isJsonArray}?.asJsonArray?.joinToString(", "){recordDisplayText(it)}.orEmpty()
        WorkflowField("Ingredients (comma-separated)",ingredients,2000,model.editable){model.medicationField("ingredients",if(it.isEmpty())null else JsonArray().apply {it.split(',').map {it.trim()}.filter {it.isNotEmpty()}.forEach {add(it)}})}
        val quantity=WorkspaceDraft.value(med,"quantity")
        WorkflowField("Quantity (optional, positive number)",quantity,20,model.editable,valid=quantity.isBlank() || quantity.toDoubleOrNull()?.let {it.isFinite() && it>0}==true,numeric=true){model.medicationField("quantity",if(it.isEmpty())null else JsonPrimitive(it))}
        Text("These same fields are used for prescribing review, signing and the prescription document.")
    }},confirmButton={TextButton(onClick={model.acceptMedication()},enabled=model.editable && listOf("name","dosage","frequency","duration").all {WorkspaceDraft.value(med,it).isNotBlank()} && WorkspaceDraft.value(med,"quantity").let {it.isBlank() || it.toDoubleOrNull()?.let {it.isFinite() && it>0}==true}){Text("Save proposal")}},dismissButton={TextButton(onClick={model.editingMedication=null}){Text("Cancel")}})}
    if(showServer)AlertDialog(onDismissRequest={showServer=false},title={Text("Private server draft · review only")},text={Text(recordDisplayText(model.recoverable),Modifier.verticalScroll(rememberScrollState()))},confirmButton={TextButton(onClick={showServer=false}){Text("Close")}})
    confirm?.let {action->AlertDialog(onDismissRequest={confirm=null},title={Text(when(action){"restore"->"Replace open inputs with the server draft?";"discard"->"Discard this unsigned private draft?";"revise"->"Review receipt before revising?";else->"Sign this reviewed encounter?"})},text={Text(when(action){"restore"->"Open edits will be replaced. No notes will be merged.";"discard"->"The unsigned server draft and open inputs will be cleared using its current revision. Signed encounters are not deleted.";"revise"->"The request must have a known rejection and no confirmed receipt. A fresh prescribing review will be required.";else->"The displayed notes, current-visit facts, prescriptions and selected follow-up will be submitted as one immutable command. Confirm them in Summary first."})},confirmButton={TextButton(onClick={confirm=null;when(action){"restore"->model.restore();"discard"->model.discard();"revise"->model.reviseRejected();else->model.sign()}},enabled=!model.busy){Text("Confirm")}},dismissButton={TextButton(onClick={confirm=null}){Text("Cancel")}})}
    if(leave)AlertDialog(onDismissRequest={leave=false},title={Text(if(model.pending!=null)"Leave with signing unconfirmed?" else "Unsaved encounter changes")},text={Text(if(model.pending!=null)"The exact signing request stays retained for recovery. Do not create another request for this visit." else "Save the private draft before leaving, or deliberately leave without saving open edits.")},confirmButton={TextButton(onClick={leave=false;if(model.pending!=null)onBack() else {leaveAfterSave=true;model.save()}},enabled=!model.busy && (model.pending!=null || model.editable)){Text(if(model.pending!=null)"Leave and retain request" else "Save draft and leave")}},dismissButton={TextButton(onClick={leave=false;onBack()},enabled=!model.busy){Text(if(model.pending!=null)"Leave" else "Leave without saving")}})
}

@Composable private fun PrescribingPanel(model:WorkspaceEditorState) {
    Text("Prescribing review",style=MaterialTheme.typography.titleLarge)
    OutlinedButton(onClick={model.review()},enabled=model.editable){Text("Refresh medication and allergy record")}
    model.report?.let {report->
        RecordFields(report,listOf("coverage","activeMedications","unsupportedIngredients","allergyStatus"))
        Row {Checkbox(model.coverage,{model.coverage=it},enabled=model.editable);Text("I acknowledge limited screening coverage and reviewed a current drug reference.")}
        if(report["allergyHistoryProvided"]?.asBoolean!=true)Row {Checkbox(model.unknownAllergy,{model.unknownAllergy=it},enabled=model.editable);Text("Allergy history remains unknown. I reviewed and documented this uncertainty.")}
        report.getAsJsonArray("conflicts").forEach {conflict->
            Text(recordDisplayText(conflict));val id=conflict.asJsonObject.text("id")
            if(id!=null)Row {Checkbox(id in model.overrides,{model.overrides=if(it)model.overrides+id else model.overrides-id},enabled=model.editable);Text("I explicitly override this conflict for the documented clinical reason.")}
        }
        WorkflowField("Clinical review rationale (at least 10 characters)",model.rationale,20000,model.editable,valid=model.rationale.trim().length>=10){model.rationale=it}
    }
}
