package com.example.ehrnexus.ui.state

import androidx.compose.runtime.*
import androidx.lifecycle.viewModelScope
import com.example.ehrnexus.data.api.*
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.*
import com.google.gson.*
import kotlinx.coroutines.*
import java.io.IOException
import java.util.UUID

/** Clinical data stays in memory or Keystore ciphertext, never navigation arguments/SavedState. */
class DiagnosticAnalysisState(store:SessionManager,api:EhrApiService,private val patientId:String,private val editor:String):DoctorOwnedState(store,api) {
    private val storageKey="diagnostics/$editor/$patientId"
    private var initialized by mutableStateOf(false);private var poll:Job?=null
    var command by mutableStateOf<JsonObject?>(null);private set
    var taskId by mutableStateOf<String?>(null);private set
    var task by mutableStateOf<JsonObject?>(null);private set
    var context by mutableStateOf<JsonObject?>(null);private set
    var input by mutableStateOf(JsonObject());private set
    var recoveryBlocked by mutableStateOf(false);private set
    var reviewIds by mutableStateOf(JsonArray());private set
    var pendingReview by mutableStateOf<JsonObject?>(null);private set
    var pendingFeedback by mutableStateOf<JsonObject?>(null);private set
    var feedbackRows by mutableStateOf(JsonArray());private set
    var finding by mutableStateOf<JsonObject?>(null);private set
    var corrected by mutableStateOf(JsonObject());private set
    var reason by mutableStateOf("")
    var selectedPrediction by mutableStateOf<JsonObject?>(null);private set
    var feedbackAction by mutableStateOf("accepted");var feedbackNotes by mutableStateOf("")
    var outcome by mutableStateOf("");var outcomeReason by mutableStateOf("")
    var rejectedOperation by mutableStateOf<String?>(null);private set
    var automaticState by mutableStateOf("idle");private set
    private fun hasFindings()=listOf(input.text("subjective"),input.text("objective")).any { value->
        !value.orEmpty().replace(Regex("<[^>]*>|&nbsp;|&#160;")," ").trim().isEmpty()
    }
    val inputsMatch get()=command?.get("current")?.takeIf {it.isJsonObject}?.asJsonObject?.deepCopy()?.apply {remove("findingReviewIds")}?.let {WorkspaceDraft.same(it,input)}==true
    val resultCurrent get()=current() && inputsMatch && listOf("contextCurrent","engineCurrent").all {key->context?.get(key)?.let {runCatching {it.asBoolean}.getOrDefault(false)}==true} && task?.text("status")=="SUCCESS"
    val results get()=task?.get("result")?.takeIf {it.isJsonArray}?.asJsonArray
    val mayStart get()=current() && initialized && !busy && !recoveryBlocked && pendingReview==null && pendingFeedback==null && input.keySet().isNotEmpty() && (command==null || task?.text("status") in listOf("SUCCESS","FAILED"))
    fun bind(value:JsonObject){if(!WorkspaceDraft.same(input,value)){input=value.deepCopy();context=null;finding=null;selectedPrediction=null;reason="";automaticState=if(hasFindings())"loading" else "missing-findings";if(!inputsMatch)reviewIds=JsonArray();pause()}}
    private fun envelope()=JsonObject().apply {
        command?.let {add("command",it.deepCopy())};taskId?.let {addProperty("taskId",it)};add("reviewIds",reviewIds.deepCopy())
        pendingReview?.let {add("pendingReview",it.deepCopy())};pendingFeedback?.let {add("pendingFeedback",it.deepCopy())}
    }
    private fun retain(){guard();store.savePendingCompletion(storageKey,if(command==null && pendingReview==null && pendingFeedback==null)null else envelope())}
    fun start(){if(initialized)return;initialized=true
        try {val stored=store.readPendingCompletion(storageKey)
            if(stored!=null){command=stored.getAsJsonObject("command")?.deepCopy();require(command!=null && command?.getAsJsonObject("patient")?.text("id")==patientId && !command?.text("analysisRequestId").isNullOrBlank());taskId=stored.text("taskId");pendingReview=stored.getAsJsonObject("pendingReview")?.deepCopy();pendingFeedback=stored.getAsJsonObject("pendingFeedback")?.deepCopy();reviewIds=stored["reviewIds"]?.takeIf {it.isJsonArray}?.asJsonArray?.deepCopy()?:JsonArray();message="A retained analysis request is available. Check the existing task; a new task will not start automatically."}
        }catch(_:Exception){recoveryBlocked=true;message="Private analysis recovery could not be read. Do not replace the retained request until it has been reviewed."}
    }
    fun newAnalysis()=act {
        require(!recoveryBlocked && pendingReview==null && pendingFeedback==null && (command==null || task?.text("status") in listOf("SUCCESS","FAILED")))
        require(input.text("subjective").orEmpty().isNotBlank() || input.text("objective").orEmpty().isNotBlank() || input.keySet().any {it !in listOf("subjective","objective","assessment","plan")})
        val currentInput=input.deepCopy().apply {if(reviewIds.size()>0)add("findingReviewIds",reviewIds.deepCopy())}
        val proposed=JsonObject().apply {add("patient",JsonObject().apply {addProperty("id",patientId)});add("current",currentInput);addProperty("analysisRequestId",UUID.randomUUID().toString())}
        require(proposed.toString().toByteArray().size<=128*1024)
        val old=command;val oldTask=taskId;command=proposed;taskId=null
        try {retain()}catch(e:Exception){command=old;taskId=oldTask;throw e}
        task=null;context=null;automaticState="loading";sendRetained();resume()
    }
    /** Mirrors the web workspace's debounced, finding-driven analysis request. */
    fun analyzeAutomatically(){
        if(!current() || busy || recoveryBlocked)return
        if(!hasFindings()){automaticState="missing-findings";return}
        if(command==null){newAnalysis();return}
        if(inputsMatch){
            automaticState=when(task?.text("status")){"SUCCESS"->"success";"FAILED"->"error";else->"pending"}
            if(task?.text("status") !in listOf("SUCCESS","FAILED"))resume()
            return
        }
        if(task?.text("status") in listOf("SUCCESS","FAILED")){newAnalysis()}
        else automaticState="pending"
    }
    fun runAgain(){
        if(!current() || busy || recoveryBlocked)return
        if(command==null || task?.text("status") in listOf("SUCCESS","FAILED"))newAnalysis() else check()
    }
    private suspend fun sendRetained(){
        rejectedOperation=null
        val saved=try {api.submitDiagnosticAnalysis(WorkspaceDraft.body(requireNotNull(command))).requiredBody()}catch(e:SafeApiException){if(e.status in setOf(400,403,404,422))rejectedOperation="analysis";throw e};guard()
        if(saved.text("status")!="accepted" || saved.text("taskId").isNullOrBlank())throw IOException()
        taskId=saved.text("taskId");retain();message="Analysis accepted. Check or resume polling this same task; a polling timeout does not start another analysis."
    }
    private suspend fun resolveTask():String? {
        taskId?.let {return it}
        val retained=requireNotNull(command)
        val result=api.getAnalysisRequestStatus(mapOf("patientId" to patientId,"analysisRequestId" to requireNotNull(retained.text("analysisRequestId")))).requiredBody();guard()
        require(result.text("status")=="success" && result.text("state") in listOf("confirmed","unconfirmed"))
        if(result.text("state")=="unconfirmed"){message="Task acceptance is unconfirmed. Explicit retry keeps the same request key and inputs; do not create a replacement request.";return null}
        taskId=result.text("taskId")?:throw IOException();retain();return taskId
    }
    fun retrySubmission()=act {require(command!=null && taskId==null && !recoveryBlocked);if(resolveTask()==null)sendRetained()}
    private suspend fun readTask(){
        val id=resolveTask()?:return
        context=null
        val result=DiagnosticWorkflow.task(api.readDiagnosticTask(id).requiredBody(),identity.ownerId,patientId);guard();task=result
        if(result.text("status")=="SUCCESS" && inputsMatch){
            val checked=api.checkDiagnosticContext(id,WorkspaceDraft.body(JsonObject().apply {add("current",requireNotNull(command).getAsJsonObject("current").deepCopy())})).requiredBody();guard()
            require(checked.text("status")=="success" && checked.text("taskId")==id && checked.text("patientId")==patientId && checked["contextCurrent"]?.takeIf {it.isJsonPrimitive}?.asJsonPrimitive?.isBoolean==true && checked.text("inputFingerprint")?.matches(Regex("[a-f0-9]{64}"))==true)
            context=checked
        }
        automaticState=when(result.text("status")){"SUCCESS"->if(resultCurrent)"success" else "historical";"FAILED"->"error";else->"pending"}
        message=when(result.text("status")){"SUCCESS"->if(resultCurrent)"Diagnostic support updated from the current Subjective and Objective notes." else "Historical result only: inputs, chart, verified sources or signed amendments changed. Review current inputs before a fresh analysis.";"FAILED"->"The diagnostic calculation failed. Run it again after reviewing the notes.";else->"Calculation is still queued or running."}
    }
    fun check()=act {require(command!=null && !recoveryBlocked);readTask()}
    fun resume(){if(!current() || poll?.isActive==true || command==null || recoveryBlocked)return
        poll=viewModelScope.launch {
            for (wait in listOf(0L, 4_000L, 6_000L, 8_000L)) {
                if(wait>0)delay(wait)
                if(!current() || !inputsMatch || busy)return@launch
                busy=true
                try {readTask()}catch(e:CancellationException){throw e}catch(e:Exception){if(current())message=safeFailureMessage(e,"Task status could not be checked. The same request remains retained.");return@launch}finally {if(current())busy=false}
                if(task?.text("status") in listOf("SUCCESS","FAILED"))return@launch
            }
            if(current()){automaticState="pending";message="Calculation is still queued or running. Run again to check the same task."}
        }
    }
    fun pause(){poll?.cancel();poll=null;cancelReadAction();context=null}
    fun chooseFinding(value:JsonObject){if(resultCurrent && !busy && pendingReview==null){finding=value.deepCopy();corrected=JsonObject().apply {DiagnosticWorkflow.interpretations.keys.forEach {add(it,value[it]?.deepCopy()?:JsonNull.INSTANCE)}};reason=""}}
    fun dismissFinding(){if(!busy)finding=null}
    fun interpretation(key:String,value:String){if(!busy && pendingReview==null && value in DiagnosticWorkflow.interpretations[key].orEmpty())corrected=corrected.deepCopy().apply {addProperty(key,value)}}
    private suspend fun assertCurrent(){readTask();require(resultCurrent)}
    fun saveFinding()=act {
        require(!recoveryBlocked)
        if(pendingReview==null){
            assertCurrent();val prediction=results?.firstOrNull()?.takeIf {it.isJsonObject}?.asJsonObject?:throw IOException();val selected=requireNotNull(finding)
            require(reason.trim().length in 10..1000 && DiagnosticWorkflow.interpretations.all {(key,values)->corrected.text(key) in values} && DiagnosticWorkflow.interpretations.keys.any {corrected[it]!=selected[it]})
            val body=JsonObject().apply {addProperty("findingId",selected.text("findingId"));addProperty("contextHash",prediction.text("contextHash"));add("corrected",corrected.deepCopy());addProperty("reason",reason.trim());addProperty("requestId",UUID.randomUUID().toString());addProperty("expectedInputFingerprint",context?.text("inputFingerprint"))}
            pendingReview=body;try {retain()}catch(e:Exception){pendingReview=null;throw e}
        }
        rejectedOperation=null
        val saved=try {api.correctDiagnosticFinding(requireNotNull(taskId),WorkspaceDraft.body(requireNotNull(pendingReview))).requiredBody()}catch(e:SafeApiException){if(e.status in setOf(400,403,404,422))rejectedOperation="finding";throw e};guard()
        require(saved.text("status")=="success" && saved["reviewIds"]?.isJsonArray==true && !saved.text("reviewId").isNullOrBlank())
        reviewIds=saved.getAsJsonArray("reviewIds").deepCopy();pendingReview=null;finding=null;context=null;retain()
        message="Interpretation correction saved with source and author provenance. Explicitly run a fresh analysis with these review IDs; original notes are unchanged."
    }
    fun choosePrediction(value:JsonObject){if(resultCurrent && !busy && pendingFeedback==null && DiagnosticWorkflow.reviewable(value)){selectedPrediction=value.deepCopy();feedbackNotes=""}}
    fun dismissPrediction(){if(!busy)selectedPrediction=null}
    fun feedback()=act {
        require(!recoveryBlocked)
        if(pendingFeedback==null){
            assertCurrent();val prediction=requireNotNull(selectedPrediction);require(feedbackNotes.trim().length in 10..2000)
            require(results?.any {it.isJsonObject && it.asJsonObject.text("predictionId")==prediction.text("predictionId") && it.asJsonObject.text("condition")==prediction.text("condition")}==true)
            pendingFeedback=JsonObject().apply {addProperty("patientId",patientId);addProperty("condition",prediction.text("condition"));addProperty("action",feedbackAction);addProperty("notes",feedbackNotes.trim());addProperty("requestId",UUID.randomUUID().toString());addProperty("expectedInputFingerprint",context?.text("inputFingerprint"));add("metadata",JsonObject().apply {addProperty("taskId",taskId);addProperty("predictionId",prediction.text("predictionId"))})}
            try {retain()}catch(e:Exception){pendingFeedback=null;throw e}
        }
        rejectedOperation=null
        val saved=try {api.sendDiagnosticFeedback(WorkspaceDraft.body(requireNotNull(pendingFeedback))).requiredBody()}catch(e:SafeApiException){if(e.status in setOf(400,403,404,422))rejectedOperation="feedback";throw e};guard();require(saved.text("status")=="success" && !saved.text("id").isNullOrBlank())
        pendingFeedback=null;selectedPrediction=null;feedbackNotes="";retain();message="Feedback recorded for offline clinician review. No diagnosis, treatment, training or model release was performed."
    }
    fun releaseRejected()=act {
        require(!recoveryBlocked)
        when(rejectedOperation){
            "analysis"->{require(taskId==null);if(resolveTask()!=null)throw IOException();command=null;task=null;context=null}
            "finding"->{require(pendingReview!=null);pendingReview=null;finding=null;context=null}
            "feedback"->{require(pendingFeedback!=null);pendingFeedback=null;selectedPrediction=null}
            else->throw IOException()
        }
        retain();rejectedOperation=null;message="The known rejected request was released for deliberate correction. No uncertain request was replaced."
    }
    fun loadFeedback()=act {
        val saved=api.getDiagnosticFeedback().requiredBody();guard();require(saved.text("status")=="success" && saved["feedback"]?.isJsonArray==true)
        feedbackRows=JsonArray().apply {saved.getAsJsonArray("feedback").forEach {if(it.isJsonObject && it.asJsonObject.text("doctorId")==identity.ownerId && it.asJsonObject.text("patientId")==patientId)add(it.deepCopy())}}
        reviewRequired=false
    }
    fun reviewFeedback(row:JsonObject)=act(true) {
        require(row.text("doctorId")==identity.ownerId && row.text("patientId")==patientId && row.text("reviewStatus")=="pending-clinician-review" && row["predictionLinked"]?.asBoolean==true && outcome.trim().isNotEmpty() && outcomeReason.trim().length>=10)
        val result=api.reviewDiagnosticFeedback(requireNotNull(row.recordId()),mapOf("outcome" to outcome.trim(),"reason" to outcomeReason.trim(),"expectedReviewStatus" to "pending-clinician-review")).requiredBody();guard()
        require(result.text("status")=="success" && result.text("reviewStatus")=="clinician-reviewed")
        message="Outcome review recorded for offline evaluation only. Reload feedback to inspect the authoritative state.";feedbackRows=JsonArray();outcome="";outcomeReason=""
    }
    override fun onCleared(){pause();input=JsonObject();command=null;task=null;context=null;pendingReview=null;pendingFeedback=null;finding=null;corrected=JsonObject();reason="";selectedPrediction=null;feedbackNotes="";feedbackRows=JsonArray();outcome="";outcomeReason=""}
}
