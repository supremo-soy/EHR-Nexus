package com.example.ehrnexus.ui.state

import androidx.compose.runtime.*
import com.example.ehrnexus.data.api.*
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.*
import com.google.gson.*
import java.io.IOException

class WorkspaceEditorState(store:SessionManager,api:EhrApiService,private val requested:String,private val booking:String?):DoctorOwnedState(store,api) {
    var form by mutableStateOf(WorkspaceDraft.fresh(booking));private set
    var patient by mutableStateOf<JsonObject?>(null);private set
    var recoverable by mutableStateOf<JsonObject?>(null);private set
    var savedAt by mutableStateOf<String?>(null);private set
    var revision by mutableStateOf<Int?>(null);private set
    var ready by mutableStateOf(false);private set
    var initialized=false;private set
    var initializedComplete by mutableStateOf(false);private set
    private var localRecoveryRead=false
    var step by mutableStateOf("Overview")
    var visits by mutableStateOf<List<ConsultationHistoryItem>>(emptyList());private set
    var historyLoaded by mutableStateOf(false);private set
    var labReports by mutableStateOf<List<JsonObject>>(emptyList());private set
    var labsLoaded by mutableStateOf(false);private set
    fun laboratory()=act {
        labReports=completePages {cursor->api.getChartDocuments(pid,cursor)}.requiredBody();guard();labsLoaded=true
    }
    fun insertLabs(rows:List<JsonObject>) {
        if(!editable)return
        fun escape(value:String)=value.replace("&","&amp;").replace("<","&lt;").replace(">","&gt;").replace("\n","<br/>")
        val existing=WorkspaceDraft.value(form,"objective")
        val reports=rows.joinToString("") {row->"<p>"+escape(clinicalText(row))+"</p>"}
        val original=if(Regex("<[^>]*>").containsMatchIn(existing))existing else escape(existing)
        if(original.length+reports.length>20000){message="Objective exceeds 20,000 characters. Insert fewer reports.";return}
        text("objective",original+reports)
    }
    fun history()=act {
        visits=api.loadConsultations(pid).requiredBody();guard();historyLoaded=true
    }
    fun navigate(destination:String)=act(true) {
        if(dirty) {
            require(ready && recoverable==null && pending==null && !recoveryBlocked)
            val retained=WorkspaceDraft.withPatientContext(form,patient);saveValue(retained);form=retained
        }
        step=destination
    }
    fun followInterval(value:String)=act {
        require(ready && pending==null && recoverable==null && !recoveryBlocked)
        val today=java.time.LocalDate.parse(api.getNativeConsultationQueue().requiredBody().validate().clinicDate!!);guard()
        val date=when(value){"1w"->today.plusDays(7);"2w"->today.plusDays(14);"1m"->today.plusMonths(1);"3m"->today.plusMonths(3);else->null}
        // Persist an explicit date so the existing immutable signing contract is unchanged.
        form=WorkspaceDraft.edit(form,"followUpInterval",if(value.isBlank())null else JsonPrimitive("custom"))
        form=WorkspaceDraft.edit(form,"followUpDate",date?.let {JsonPrimitive(it.toString())})
        form=WorkspaceDraft.edit(form,"followUpTime",null);followSlotKey=null;followSlots=emptyList();dirty=true
    }
    var report by mutableStateOf<JsonObject?>(null);private set
    var coverage by mutableStateOf(false);var unknownAllergy by mutableStateOf(false)
    var overrides by mutableStateOf<Set<String>>(emptySet());var rationale by mutableStateOf("")
    var followSlots by mutableStateOf<List<String>>(emptyList());private set
    var followSlotKey by mutableStateOf<String?>(null);private set
    var professional by mutableStateOf<DoctorDetails?>(null);private set
    var signatureNeedsReview by mutableStateOf(false);private set
    var confirmed by mutableStateOf<JsonObject?>(null);private set
    var dirty by mutableStateOf(false);private set
    var knownRejected by mutableStateOf(false);private set
    private var submitted=false
    var recoveryBlocked by mutableStateOf(false);private set
    var editingMedication by mutableStateOf<JsonObject?>(null)
    var editingMedicationIndex by mutableStateOf<Int?>(null)
    var labName by mutableStateOf("");var labPriority by mutableStateOf("Routine")
    var allergySubstance by mutableStateOf("");var allergyReaction by mutableStateOf("");var allergySeverity by mutableStateOf("unknown")
    val pending:JsonObject? get()=form["completionCommand"]?.takeIf {it.isJsonObject}?.asJsonObject
    val editable get()=current() && ready && recoverable==null && pending==null && !busy && !reviewRequired && !recoveryBlocked && confirmed==null
    val reviewReady:Boolean get()=runCatching {
        if(WorkspaceDraft.medications(form).size()==0)true else report!=null && coverage && rationale.trim().length>=10 &&
            (report!!["allergyHistoryProvided"]?.asBoolean==true || unknownAllergy) && report!!.getAsJsonArray("conflicts").all {it.asJsonObject.text("id") in overrides}
    }.getOrDefault(false)
    private val pid get()=patient?.recordId()?:requested
    fun start(){if(!initialized){initialized=true;load()}}
    private suspend fun readDraft():JsonObject {
        val result=api.getWorkspaceDraft(pid).requiredBody();guard()
        val value=result["revision"]
        if(value==null || !value.isJsonPrimitive || value.asInt<0)throw IOException()
        revision=value.asInt
        return result
    }
    private fun draftForm(result:JsonObject)=result["draft"]?.takeIf {it.isJsonObject}?.asJsonObject?.get("formData")?.takeIf {it.isJsonObject}?.asJsonObject
    private suspend fun validateLink(value:JsonObject) {
        val command=value["completionCommand"]?.takeIf {it.isJsonObject}?.asJsonObject
        val linked=command?.text("appointmentId")?:value.text("appointmentId")
        if(linked.orEmpty()!=booking.orEmpty())throw WorkspaceProblemException(WorkspaceProblem.LINK)
        command?.text("patientId")?.let {source->if(api.getChartPatient(source).requiredBody().recordId()!=pid)throw WorkspaceProblemException(WorkspaceProblem.PATIENT)}
        if(booking!=null){val appointment=api.getAppointment(booking).requiredBody().checked()
            val canonical=api.getChartPatient(requireNotNull(appointment.patientId)).requiredBody().recordId()
            if(canonical!=pid || appointment.doctorId!=identity.ownerId)throw IOException()
        }
        guard()
    }
    fun load()=act {
        require(!dirty || pending!=null)
        val local=try {store.readPendingCompletion(requested).also {localRecoveryRead=true;recoveryBlocked=false}}catch(_:Exception){recoveryBlocked=true;null}
        if(local!=null){val retained=local.getAsJsonObject("form")?:throw IOException();require(retained["completionCommand"]?.isJsonObject==true);form=retained.deepCopy();knownRejected=local["knownRejected"]?.asBoolean==true;submitted=local["submitted"]?.asBoolean==true;step="Summary"}
        patient=api.getChartPatient(requested).requiredBody();guard();if(patient?.recordId()==null)throw IOException()
        val remote=readDraft()
        if(local!=null){validateLink(form);recoverable=null;ready=!recoveryBlocked}
        else {
            recoverable=draftForm(remote)?.deepCopy();ready=recoverable==null && !recoveryBlocked
            savedAt=remote["draft"]?.takeIf {it.isJsonObject}?.asJsonObject?.text("savedAt")
        }
        initializedComplete=true
        professional=api.getDoctorDetails().requiredBody();guard()
    }
    fun inspectServer()=act {
        require(initializedComplete && patient!=null && (localRecoveryRead || recoveryBlocked))
        val remote=readDraft()
        if(pending!=null){
            ready=true;recoverable=null
            message=if(WorkspaceDraft.same(draftForm(remote)?.get("completionCommand"),pending))"The server retains this exact signing command. Check its receipt before any explicit retry." else "The server draft differs or is absent. The local exact command remains locked; check its receipt and reconcile before retrying."
            return@act
        }
        recoverable=draftForm(remote)?.deepCopy();savedAt=remote["draft"]?.takeIf {it.isJsonObject}?.asJsonObject?.text("savedAt")
        ready=recoverable==null && pending==null && !recoveryBlocked;if(ready)reviewRequired=false
        message="Server draft loaded for review. Open inputs were not merged or overwritten."
    }
    fun restore()=act {
        require(pending==null && localRecoveryRead && !recoveryBlocked)
        val value=requireNotNull(recoverable);validateLink(value);form=value.deepCopy();recoverable=null;ready=true;reviewRequired=false;dirty=false
        report=null;coverage=false;overrides=emptySet();rationale="";unknownAllergy=false
        if(pending!=null){retain();step="Summary"}
        message="Draft restored. Unknown fields remain retained; unsupported clinical content blocks signing."
    }
    fun set(key:String,value:JsonElement?) {
        if(!editable)return
        form=WorkspaceDraft.edit(form,key,value);dirty=true
        if(WorkspaceDraft.reviewSensitive(key)){report=null;coverage=false;unknownAllergy=false;overrides=emptySet();rationale=""}
        if(key in listOf("followUpDate","followUpInterval")){followSlotKey=null;followSlots=emptyList();form=form.deepCopy().apply {remove("followUpTime")}}
    }
    fun text(key:String,value:String){set(key,if(value.isEmpty() && key !in listOf("allergies","problems"))null else JsonPrimitive(value))}
    fun putArray(key:String,value:JsonArray){set(key,value)}
    fun beginMedication(index:Int?=null){if(!editable)return;editingMedicationIndex=index;editingMedication=if(index==null)JsonObject().apply {addProperty("id",java.util.UUID.randomUUID().toString());addProperty("frequency","Once daily");addProperty("duration","30 days")} else form.getAsJsonArray("ordersMeds")[index].asJsonObject.deepCopy()}
    fun medicationField(key:String,value:JsonElement?){if(!editable)return;editingMedication=editingMedication?.deepCopy()?.apply {if(value==null)remove(key) else add(key,value)}}
    fun acceptMedication(){
        if(!editable)return
        val med=editingMedication?.deepCopy()?:return
        if(listOf("name","dosage","frequency","duration").any {WorkspaceDraft.value(med,it).isBlank()})return
        if(med.has("quantity") && !med["quantity"].isJsonNull){val quantity=runCatching {med["quantity"].asDouble}.getOrNull()?:return;if(!quantity.isFinite() || quantity<=0)return;med.addProperty("quantity",quantity)}
        val meds=form["ordersMeds"]?.takeIf {it.isJsonArray}?.asJsonArray?.deepCopy()?:JsonArray()
        val index=editingMedicationIndex;if(index==null)meds.add(med) else meds.set(index,med)
        putArray("ordersMeds",meds);editingMedication=null;editingMedicationIndex=null
    }
    fun removeProposal(key:String,index:Int){if(!editable)return;val values=form.getAsJsonArray(key).deepCopy();values.remove(index);putArray(key,values)}
    fun addLab(){if(!editable || labName.trim().isEmpty())return;val labs=form["ordersLabs"]?.takeIf {it.isJsonArray}?.asJsonArray?.deepCopy()?:JsonArray();labs.add(JsonObject().apply {addProperty("id",java.util.UUID.randomUUID().toString());addProperty("name",labName.trim());addProperty("priority",labPriority)});putArray("ordersLabs",labs);labName=""}
    private fun allergyRows():JsonArray? {
        val value=if(form.has("allergyDetails"))form["allergyDetails"] else patient?.get("allergyDetails")
        return if(value==null || value.isJsonNull)JsonArray() else value.takeIf {it.isJsonArray}?.asJsonArray?.deepCopy()
    }
    fun addAllergy(){
        if(!editable || allergySubstance.trim().isBlank())return
        val rows=allergyRows()?:run {message="Stored allergy reactions need chart review before editing.";return}
        if(rows.size()>=200){message="Review the existing allergy list before adding another entry.";return}
        rows.add(JsonObject().apply {addProperty("substance",allergySubstance.trim());addProperty("reaction",allergyReaction.trim());addProperty("severity",allergySeverity)})
        set("allergyDetails",rows);set("allergyStatus",JsonPrimitive("known"));allergySubstance="";allergyReaction=""
    }
    fun removeAllergy(index:Int){if(!editable)return;val rows=allergyRows()?:return;if(index !in 0 until rows.size())return;rows.remove(index);set("allergyDetails",rows)}
    private fun retain(){guard();store.savePendingCompletion(requested,JsonObject().apply {add("form",form.deepCopy());addProperty("knownRejected",knownRejected);addProperty("submitted",submitted)})}
    private suspend fun saveValue(value:JsonObject) {
        val expected=requireNotNull(revision)
        val body=JsonObject().apply {addProperty("expectedRevision",expected);add("formData",value.deepCopy())}
        require(body.toString().toByteArray().size<=128*1024){"Draft too large"}
        val saved=api.putWorkspaceDraft(pid,WorkspaceDraft.body(body)).requiredBody();guard()
        if(saved.text("status")!="success" || saved["revision"]?.asInt!=expected+1)throw IOException()
        revision=saved["revision"].asInt;savedAt=saved.text("savedAt");dirty=false
    }
    fun save()=act(true){require(ready && recoverable==null && pending==null && !recoveryBlocked);val retained=WorkspaceDraft.withPatientContext(form,patient);saveValue(retained);form=retained;message="Private draft saved. The encounter is unsigned."}
    fun discard()=act(true){
        require(pending==null && recoverable?.has("completionCommand")!=true && localRecoveryRead && !recoveryBlocked)
        api.deleteClinicalDraft(pid,requireNotNull(revision)).requiredBody().confirmed();guard()
        val remote=readDraft();if(draftForm(remote)!=null)throw IOException()
        form=WorkspaceDraft.fresh(booking);recoverable=null;ready=true;dirty=false;reviewRequired=false;message="Private draft discarded. No encounter was signed."
    }
    fun slots()=act {
        require(editable || busy && pending==null)
        val day=WorkspaceDraft.value(form,"followUpDate");require(DoctorBookingPolicy.date(day))
        val today=api.getNativeConsultationQueue().requiredBody().validate().clinicDate!!;require(day>=today)
        val result=api.getFollowUpSlots(identity.ownerId,day).requiredBody().checked();guard()
        if(day==WorkspaceDraft.value(form,"followUpDate")){followSlots=result;followSlotKey=day}
    }
    fun review()=act {
        require(pending==null && recoverable==null && ready)
        report=null;coverage=false;unknownAllergy=false;overrides=emptySet();rationale=""
        val snapshot=form.deepCopy()
        val body=JsonObject().apply {addProperty("patientId",pid);add("new_medications",WorkspaceDraft.medications(snapshot));add("patientUpdate",WorkspaceDraft.patientUpdate(WorkspaceDraft.withPatientContext(snapshot,patient)))}
        val result=api.reviewWorkspaceMedications(WorkspaceDraft.body(body)).requiredBody();guard()
        if(!WorkspaceDraft.same(snapshot,form))throw IOException()
        if(result.text("fingerprint").isNullOrBlank() || result["allergyHistoryProvided"]?.takeIf {it.isJsonPrimitive}?.asJsonPrimitive?.isBoolean!=true || listOf("activeMedications","unsupportedIngredients","conflicts").any {result[it]?.isJsonArray!=true} || result.getAsJsonArray("conflicts").any {it.isJsonObject.not() || it.asJsonObject.text("id").isNullOrBlank()})throw IOException()
        report=result;coverage=false;unknownAllergy=false;overrides=emptySet();rationale=""
    }
    fun refreshSignature()=act {professional=api.getDoctorDetails().requiredBody();guard();signatureNeedsReview=false}
    fun saveSignature(signature:String)=act {
        require(signature.length<=2800000 && signature.startsWith("data:image/"))
        signatureNeedsReview=true
        val saved=api.saveDoctorDetails(mapOf("expectedVersion" to requireNotNull(professional?.version),"signatureUrl" to signature)).requiredBody().details?:throw IOException()
        guard();professional=saved;signatureNeedsReview=false;message="Your profile signature is saved for new signed prescriptions. Existing documents are unchanged."
    }
    private suspend fun receipt():JsonObject? {
        require(initializedComplete && patient!=null)
        val command=requireNotNull(pending)
        val result=api.getCompletionStatus(WorkspaceDraft.body(JsonObject().apply {add("command",command.deepCopy())})).requiredBody();guard()
        if(result.text("status")!="success" || result.text("state") !in listOf("confirmed","unconfirmed"))throw IOException()
        if(result.text("state")=="unconfirmed")return null
        val completed=result.getAsJsonObject("completion")?:throw IOException()
        if(completed.text("status")!="Finalized" || completed.text("consultationId").isNullOrBlank())throw IOException()
        return completed
    }
    private suspend fun finish(outcome:JsonObject) {
        confirmed=outcome.deepCopy();ready=false;var cleaned=true
        runCatching {val remote=readDraft();val stored=draftForm(remote)
            if(WorkspaceDraft.same(stored,form))api.deleteClinicalDraft(pid,requireNotNull(revision)).requiredBody().confirmed()
            else if(stored!=null)cleaned=false
        }.onFailure {cleaned=false}
        runCatching {store.savePendingCompletion(requested,null)}.onFailure {cleaned=false}
        message=if(cleaned)"Encounter signing confirmed. Original notes and prescriptions are saved." else "Encounter signing confirmed. Draft cleanup is unconfirmed; review the retained draft later."
    }
    fun check()=act {val outcome=receipt();if(outcome==null)message="No finalized receipt is confirmed yet. Do not create a second signing request." else finish(outcome)}
    fun preservePending()=act {
        val outcome=receipt();if(outcome!=null){finish(outcome);return@act}
        val remote=readDraft();val value=draftForm(remote)
        val editable=form.deepCopy().apply {remove("completionCommand")}
        if(value!=null && !WorkspaceDraft.same(value,form) && !WorkspaceDraft.same(value,editable))throw WorkspaceProblemException(WorkspaceProblem.REMOTE)
        saveValue(form);message="The exact signing request is preserved in your private server draft. Use explicit retry to resolve signing."
    }
    fun sign()=act {
        require(ready && recoverable==null && !recoveryBlocked && confirmed==null)
        if(pending==null) {
            require(WorkspaceDraft.issuesWithContext(form,patient).isEmpty() && !signatureNeedsReview)
            if(WorkspaceDraft.value(form,"followUpInterval").isNotBlank())require(followSlotKey==WorkspaceDraft.value(form,"followUpDate") && WorkspaceDraft.value(form,"followUpTime") in followSlots)
            val proposed=WorkspaceDraft.withPatientContext(form,patient)
            if(WorkspaceDraft.medications(proposed).size()>0){
                require(reviewReady && !report?.text("fingerprint").isNullOrBlank())
                proposed.add("medicationReview",JsonObject().apply {addProperty("fingerprint",report!!.text("fingerprint"));addProperty("coverageAcknowledged",coverage);addProperty("unknownAllergiesAcknowledged",unknownAllergy);addProperty("reason",rationale.trim());add("overrideConflictIds",JsonArray().apply {overrides.sorted().forEach {add(it)}})})
            }
            val command=WorkspaceDraft.command(proposed,pid)
            proposed.add("completionCommand",command);val previous=form;form=proposed;knownRejected=false;submitted=false
            try {retain()}catch(_:Exception){form=previous;throw WorkspaceProblemException(WorkspaceProblem.PRESERVE)}
            try {saveValue(form)}catch(e:SafeApiException){knownRejected=e.status in setOf(400,401,403,404,409,422,428,429);retain();throw e}
        } else {
            val existing=receipt();if(existing!=null){finish(existing);return@act}
            val remote=readDraft()
            if(!WorkspaceDraft.same(draftForm(remote)?.get("completionCommand"),pending))throw WorkspaceProblemException(WorkspaceProblem.REMOTE)
        }
        guard();val command=requireNotNull(pending).deepCopy();submitted=true;retain()
        try {
            val saved=api.completeWorkspace(WorkspaceDraft.body(command)).requiredBody();guard()
            if(saved.getAsJsonObject("completion")?.text("status")!="Finalized")throw IOException()
            val outcome=receipt()?:throw IOException();finish(outcome)
        } catch(e:SafeApiException){knownRejected=e.status in setOf(400,401,403,404,409,422,428,429);retain();throw e}
    }
    fun reviseRejected()=act {
        require(knownRejected && pending!=null)
        val outcome=receipt();if(outcome!=null){finish(outcome);return@act}
        val remote=readDraft();val saved=draftForm(remote)
        if(saved?.has("completionCommand")==true && !WorkspaceDraft.same(saved,form))throw WorkspaceProblemException(WorkspaceProblem.REMOTE)
        if(saved!=null && !WorkspaceDraft.same(saved.get("completionCommand"),pending)){
            if(submitted || saved.has("completionCommand"))throw IOException()
            form=form.deepCopy().apply {remove("completionCommand");remove("medicationReview")};recoverable=saved.deepCopy();ready=false;knownRejected=false;store.savePendingCompletion(requested,null)
            message="The signing request was not sent. A different server draft needs review; open inputs are retained until you choose what to restore.";return@act
        }
        val editable=form.deepCopy().apply {remove("completionCommand");remove("medicationReview");remove("diagnosticSupport");addProperty("diagnosticInputVersion",java.util.UUID.randomUUID().toString())}
        saveValue(editable);store.savePendingCompletion(requested,null);form=editable;knownRejected=false;report=null;ready=true;reviewRequired=false;dirty=false
        message="The rejected signing request was released after receipt review. Review the edited visit and obtain a fresh prescribing review before signing."
    }
    override fun onCleared(){form=JsonObject();patient=null;visits=emptyList();labReports=emptyList();recoverable=null;report=null;rationale="";confirmed=null;editingMedication=null;labName="";allergySubstance="";allergyReaction=""}
}
