package com.example.ehrnexus.ui.screens.doctor

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import com.example.ehrnexus.data.api.*
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.*
import com.example.ehrnexus.ui.state.*
import com.example.ehrnexus.ui.components.DoctorPanel
import com.google.gson.*
import java.io.IOException
import kotlinx.coroutines.delay

class DiagnosticPatientInputState(store:SessionManager,api:EhrApiService):DoctorOwnedState(store,api) {
    var patientId by mutableStateOf("");var patient by mutableStateOf<JsonObject?>(null);private set
    var form by mutableStateOf(JsonObject());private set
    fun load()=act {val saved=api.getChartPatient(patientId.trim()).requiredBody();guard();if(saved.recordId()==null)throw IOException();patient=saved;form=JsonObject()}
    fun field(key:String,value:String){if(current() && !busy)form=form.deepCopy().apply {if(value.isEmpty())remove(key) else addProperty(key,value)}}
    override fun onCleared(){patientId="";patient=null;form=JsonObject()}
}

@Composable internal fun DiagnosticPatientAnalysisDialog(onDismiss:()->Unit) {
    val store=doctorStore()?:return;val context=LocalContext.current
    val model=doctorModel(store,"diagnostic-patient-input"){DiagnosticPatientInputState(store,RetrofitClient.getInstance(context).getApiService())}
    if(!model.current())return
    var switch by remember {mutableStateOf(false)};var choose by remember {mutableStateOf(false)};var chosenName by remember {mutableStateOf<String?>(null)}
    AlertDialog(onDismissRequest=onDismiss,title={Text("Patient analysis and evidence")},text={Column(Modifier.verticalScroll(rememberScrollState()),verticalArrangement=Arrangement.spacedBy(12.dp)) {
        WorkflowStatus(model.busy,model.message)
        OutlinedButton(onClick={choose=true},enabled=!model.busy){Text("Choose patient")};Text(chosenName?:model.patient?.text("name")?:"No patient selected")
        OutlinedButton(onClick={if(model.patient!=null)switch=true else model.load()},enabled=!model.busy && model.patientId.trim().isNotEmpty()){Text("Load authorized patient")}
        model.patient?.let {patient->
            RecordFields(patient,listOf("id","name","mrn","dob","ageProvenance","sexAtBirth","isPregnant","cardiovascularInputs"))
            Text("These inputs are for optional analysis only. They do not save a consultation, diagnosis or prescription. In a consultation, use its AI support step to analyze that visit's current inputs.")
            listOf("subjective" to "Current symptoms / subjective notes","objective" to "Current examination / objective notes","bp" to "Current BP (mmHg)","hr" to "Current pulse (beats/min)","temp" to "Current temperature (C)","rr" to "Current respiratory rate (breaths/min)","spo2" to "Current SpO2 (%)").forEach {(key,label)->WorkflowField(label,WorkspaceDraft.value(model.form,key),if(key in listOf("subjective","objective"))20000 else 100,!model.busy){model.field(key,it)}}
            DiagnosticAnalysisPanel(requireNotNull(patient.recordId()),DiagnosticWorkflow.analysisCurrent(model.form,patient),"standalone")
        }
    }},confirmButton={TextButton(onClick=onDismiss){Text("Close; retain submitted request")}})
    if(choose)DoctorPatientPicker("analysis",{patient->model.patientId=patient.id;chosenName=listOfNotNull(patient.displayName,patient.mrn?.let {"MRN $it"}).joinToString(" | ")},{choose=false})
    if(switch)AlertDialog(onDismissRequest={switch=false},title={Text("Load this patient and replace analysis inputs?")},text={Text("Unsubmitted standalone text will be replaced. Submitted requests remain encrypted under their original patient and can be checked by loading that patient again.")},confirmButton={TextButton(onClick={switch=false;model.load()}){Text("Load patient")}},dismissButton={TextButton(onClick={switch=false}){Text("Cancel")}})
}

@Composable internal fun DiagnosticAnalysisPanel(patientId:String,currentInput:JsonObject,editor:String) {
    val store=doctorStore()?:return;val context=LocalContext.current
    val model=doctorModel(store,"diagnostic-analysis:$editor:$patientId"){DiagnosticAnalysisState(store,RetrofitClient.getInstance(context).getApiService(),patientId,editor)}
    if(!model.current())return
    var confirm by remember {mutableStateOf<String?>(null)}
    var feedbackReview by remember {mutableStateOf<JsonObject?>(null)}
    LaunchedEffect(model){model.start()}
    LaunchedEffect(currentInput.toString()){model.bind(currentInput)}
    LaunchedEffect(currentInput.toString(),model.recoveryBlocked) { delay(350);model.analyzeAutomatically() }
    LaunchedEffect(model.taskId,model.busy,model.inputsMatch,model.automaticState) {
        if(model.taskId!=null && !model.busy && model.inputsMatch && model.automaticState in listOf("loading","pending"))model.resume()
    }
    DoctorReadLifecycle(model,{model.pause()})
    Column(Modifier.fillMaxWidth(),verticalArrangement=Arrangement.spacedBy(8.dp)) {
        Text("Finding-based suggestions",style=MaterialTheme.typography.titleLarge)
        Text("Uses Subjective and Objective notes. Your Assessment is preserved separately.")
        WorkflowStatus(model.busy,model.message)
        if(model.recoveryBlocked)Text("Recovery is blocked. No replacement analysis will be submitted from this editor.",color=MaterialTheme.colorScheme.error)
        OutlinedButton(onClick={model.runAgain()},enabled=!model.busy && !model.recoveryBlocked,modifier=Modifier.fillMaxWidth()){Text(if(model.automaticState=="pending")"Check existing job" else "Run again")}
        when(model.automaticState) {
            "loading" -> Text("Analyzing documented findings. You can continue to Assessment & Plan.")
            "pending" -> Text("Calculation is still queued or running. The existing job is being checked.")
            "missing-findings" -> DoctorPanel("Add findings to use diagnostic support") {
                Text("An Assessment alone does not generate a ranking. Record symptoms and examination findings in Clinical Notes (S&O), or continue with your own assessment.")
            }
            "error" -> Text("Analysis could not complete. Review the notes, then run it again.",color=MaterialTheme.colorScheme.error)
            "historical" -> Text("The displayed result is based on earlier inputs. Update the notes and run a fresh analysis.",color=MaterialTheme.colorScheme.error)
        }
        if(model.command!=null && !model.inputsMatch)Text("The retained task uses earlier inputs. Its evidence is historical and review controls are disabled.",color=MaterialTheme.colorScheme.error)
        if(model.command!=null){
            if(model.taskId==null)TextButton(onClick={confirm="retry"},enabled=!model.busy && !model.recoveryBlocked){Text("Retry exact retained submission")}
        }
        model.context?.let {RecordFields(it,listOf("contextCurrent","engineCurrent","inputFingerprint","policy"))}
        if(model.rejectedOperation!=null)TextButton(onClick={confirm="release"},enabled=!model.busy){Text("Release known rejected request for correction")}
        if(model.reviewIds.size()>0)Text("${model.reviewIds.size()} saved interpretation reviews are available for the next explicit analysis.")
        if(model.pendingReview!=null){Text("Finding correction is unconfirmed; exact correction and request key are retained.");TextButton(onClick={confirm="finding"},enabled=!model.busy){Text("Retry exact finding correction")}}
        if(model.pendingFeedback!=null){Text("Feedback is unconfirmed; exact prediction-linked request is retained.");TextButton(onClick={confirm="feedback"},enabled=!model.busy){Text("Retry exact feedback")}}
        model.results?.let {results->
            val ranked=results.filter {it.isJsonObject && it.asJsonObject["rankingScore"]?.isJsonNull==false}
            if(model.automaticState=="success" && ranked.isEmpty())DoctorPanel("Analysis complete: no supported finding matches") {Text("The current rules did not produce a ranking from the documented findings. This does not rule out a condition. Continue with clinician assessment or revise the notes.")}
            ranked.forEachIndexed {index,value->if(value.isJsonObject){val prediction=value.asJsonObject
                OutlinedCard(Modifier.fillMaxWidth()){Column(Modifier.padding(12.dp),verticalArrangement=Arrangement.spacedBy(8.dp)) {
                    Text(prediction.text("condition")?:"Diagnostic result ${index+1}",style=MaterialTheme.typography.titleMedium)
                    Text("Ranking score ${prediction["rankingScore"]}; not a probability${prediction.text("icd10Code")?.let {" / ICD-10 $it"}.orEmpty()}")
                    Text(prediction.text("summary")?:"No summary returned.")
                    prediction["evidence"]?.let {Text("Evidence: ${recordDisplayText(it)}",style=MaterialTheme.typography.bodySmall)}
                    var full by remember(model.taskId,index){mutableStateOf(false)}
                    TextButton(onClick={full=!full}){Text(if(full)"Hide evidence and calculator details" else "Evidence and calculator details")}
                    if(full)Text(recordDisplayText(prediction))
                    if(index==0)prediction["findingEvidence"]?.takeIf {it.isJsonArray}?.asJsonArray?.forEach {item->if(item.isJsonObject){val finding=item.asJsonObject
                        Text(recordDisplayText(finding))
                        TextButton(onClick={model.chooseFinding(finding)},enabled=model.resultCurrent && !model.busy && model.pendingReview==null && !finding.text("findingId").isNullOrBlank()){Text("Correct this source interpretation")}
                    }}
                    TextButton(onClick={model.choosePrediction(prediction)},enabled=model.resultCurrent && !model.busy && model.pendingFeedback==null && DiagnosticWorkflow.reviewable(prediction)){Text("Record prediction-linked clinician feedback")}
                }}
            }}
        }
        Text("Signed amendments exclude affected historical notes from ranking pending clinician review. Coverage, abstention, source limitations and risk eligibility are shown in the stored result; no missing fact is a negative finding.")
        TextButton(onClick={model.loadFeedback()},enabled=!model.busy){Text("Load my latest feedback (bounded to 100 account records)")}
        model.feedbackRows.forEach {value->if(value.isJsonObject){val row=value.asJsonObject
            OutlinedCard(Modifier.fillMaxWidth()){Column(Modifier.padding(12.dp)) {
                RecordFields(row,listOf("id","condition","action","notes","metadata","reviewStatus","outcome","reviewReason","reviewedBy","reviewedAt","trainingEligible"))
                if(row.text("reviewStatus")=="pending-clinician-review" && row["predictionLinked"]?.let {runCatching {it.asBoolean}.getOrDefault(false)}==true)TextButton(onClick={feedbackReview=row;model.outcome="";model.outcomeReason=""},enabled=!model.busy && !model.reviewRequired){Text("Review recorded clinical outcome")}
            }}
        }}
    }
    model.finding?.let {finding->AlertDialog(onDismissRequest={if(!model.busy && model.pendingReview==null)model.dismissFinding()},title={Text("Correct source interpretation")},text={Column(Modifier.verticalScroll(rememberScrollState())) {
        Text(recordDisplayText(finding));DiagnosticWorkflow.interpretations.forEach {(key,values)->DoctorChoices(key,model.corrected.text(key).orEmpty(),values,!model.busy && model.pendingReview==null){model.interpretation(key,it)}}
        WorkflowField("Correction rationale (10-1000 characters)",model.reason,1000,!model.busy && model.pendingReview==null){model.reason=it}
        WorkflowStatus(model.busy,model.message);Text("This appends a traceable interpretation review. It does not edit the original notes or automatically run another analysis.")
    }},confirmButton={TextButton(onClick={confirm="finding"},enabled=!model.busy && (model.pendingReview!=null || model.resultCurrent && model.reason.trim().length>=10)){Text("Review correction")}},dismissButton={TextButton(onClick={model.dismissFinding()},enabled=!model.busy){Text("Close; retain submitted request")}}) }
    model.selectedPrediction?.let {prediction->AlertDialog(onDismissRequest={if(!model.busy)model.dismissPrediction()},title={Text("Prediction-linked feedback")},text={Column(Modifier.verticalScroll(rememberScrollState())) {
        RecordFields(prediction,listOf("condition","predictionId","contextHash"));DoctorChoices("Feedback action",model.feedbackAction,listOf("accepted","rejected","modified"),!model.busy && model.pendingFeedback==null){model.feedbackAction=it}
        WorkflowField("Clinical feedback (10-2000 characters)",model.feedbackNotes,2000,!model.busy && model.pendingFeedback==null){model.feedbackNotes=it}
        WorkflowStatus(model.busy,model.message);Text("Feedback is stored for clinician review and offline evaluation only.")
    }},confirmButton={TextButton(onClick={confirm="feedback"},enabled=!model.busy && (model.pendingFeedback!=null || model.resultCurrent && model.feedbackNotes.trim().length>=10)){Text("Review feedback")}},dismissButton={TextButton(onClick={model.dismissPrediction()},enabled=!model.busy){Text("Close; retain submitted request")}})}
    feedbackReview?.let {row->AlertDialog(onDismissRequest={feedbackReview=null},title={Text("Review clinical outcome")},text={Column {
        RecordFields(row,listOf("id","condition","metadata","notes"));WorkflowField("Observed outcome",model.outcome,2000,!model.busy){model.outcome=it};WorkflowField("Specific rationale",model.outcomeReason,2000,!model.busy){model.outcomeReason=it}
        Text("This records offline evaluation evidence. Training and release approval remain disabled.")
    }},confirmButton={TextButton(onClick={feedbackReview=null;model.reviewFeedback(row)},enabled=!model.busy && model.outcome.trim().isNotEmpty() && model.outcomeReason.trim().length>=10){Text("Record outcome review")}},dismissButton={TextButton(onClick={feedbackReview=null}){Text("Cancel")}})}
    confirm?.let {action->AlertDialog(onDismissRequest={confirm=null},title={Text(when(action){"new"->"Request analysis of these current inputs?";"retry"->"Retry the exact retained analysis request?";"finding"->"Save this source interpretation correction?";"release"->"Release the known rejected request?";else->"Save this prediction-linked feedback?"})},text={Text(when(action){"new"->"The server assembles authorized chart, verified labs and signed history. This creates decision support only. It does not sign or modify clinical records.";"release"->"Only a known server rejection can be released. Unconfirmed and conflicted requests stay retained for review.";else->"The retained request key and content are reused. An unconfirmed result is never treated as permission to create a duplicate request."})},confirmButton={TextButton(onClick={confirm=null;when(action){"new"->model.newAnalysis();"retry"->model.retrySubmission();"finding"->model.saveFinding();"release"->model.releaseRejected();else->model.feedback()}},enabled=!model.busy){Text("Confirm")}},dismissButton={TextButton(onClick={confirm=null}){Text("Cancel")}})}
}
