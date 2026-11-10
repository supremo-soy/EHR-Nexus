package com.example.ehrnexus.ui.screens.doctor

import androidx.activity.compose.BackHandler
import com.example.ehrnexus.data.api.loadConsultations

import android.widget.Toast
import androidx.compose.animation.*
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.ehrnexus.data.api.RetrofitClient
import com.example.ehrnexus.data.api.WebFeature
import com.example.ehrnexus.ui.components.WebHandoffCard
import com.example.ehrnexus.data.model.*
import com.example.ehrnexus.ui.components.SignatureDialog
import com.example.ehrnexus.ui.theme.*
import kotlinx.coroutines.launch
import java.text.SimpleDateFormat
import java.util.*

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun LegacyConsultationScreen(
    patientId: String,
    appointmentId: String? = null,
    patientName: String,
    onBack: () -> Unit,
    onConsultationComplete: () -> Unit
) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val api = remember { RetrofitClient.getInstance(context).getApiService() }

    // Active Level / Step: 0 to 5
    // 0: Overview, 1: Notes (S&O), 2: AI Diagnostics, 3: Assessment, 4: Orders & Labs, 5: Follow-up & Finalize
    var currentStep by remember { mutableIntStateOf(0) }

    // Shared State across all 6 levels
    var patientData by remember { mutableStateOf<Patient?>(null) }
    var pastConsultations by remember { mutableStateOf<List<ConsultationHistoryItem>>(emptyList()) }
    var isPatientLoading by remember { mutableStateOf(true) }

    // Level 2: Vitals & S&O Notes
    var bloodPressure by remember { mutableStateOf("") }
    var heartRate by remember { mutableStateOf("") }
    var temperature by remember { mutableStateOf("") }
    var weight by remember { mutableStateOf("") }
    var oxygenSaturation by remember { mutableStateOf("") }
    var clinicalInputs by remember { mutableStateOf<Map<String, Any?>>(emptyMap()) }

    var subjective by remember { mutableStateOf("") }
    var objective by remember { mutableStateOf("") }

    // Level 3: AI Diagnostics
    var isAiAnalyzing by remember { mutableStateOf(false) }
    var aiCorrelations by remember { mutableStateOf<List<AiCorrelationItem>>(emptyList()) }
    var cdsCards by remember { mutableStateOf<List<CdsCard>>(emptyList()) }

    // Level 4: Assessment & Plan
    var finalDiagnosis by remember { mutableStateOf("") }
    var assessment by remember { mutableStateOf("") }
    var plan by remember { mutableStateOf("") }

    // Level 5: Prescriptions & Labs
    val prescriptions = remember { mutableStateListOf<PrescriptionItem>() }
    var newMedName by remember { mutableStateOf("") }
    var newMedDosage by remember { mutableStateOf("") }
    var newMedFrequency by remember { mutableStateOf("Once daily") }
    var newMedDuration by remember { mutableStateOf("7 days") }

    val labRequests = remember { mutableStateListOf<LabOrderItem>() }
    var newLabName by remember { mutableStateOf("") }
    var newLabPriority by remember { mutableStateOf("Routine") }

    // Level 6: Follow-up & Signature
    var followUpInterval by remember { mutableStateOf("None") } // "None", "1w", "2w", "1m", "3m"
    var signatureDataUrl by remember { mutableStateOf<String?>(null) }
    var showSignatureDialog by remember { mutableStateOf(false) }

    var followUpTime by remember { mutableStateOf("") }
    var pendingCompletion by remember { mutableStateOf<CompleteEncounterRequest?>(null) }
    var draftRevision by remember { mutableIntStateOf(0) }
    var draftReady by remember { mutableStateOf(false) }
    var draftConflict by remember { mutableStateOf(false) }
    var isSubmitting by remember { mutableStateOf(false) }

    var prescribingReport by remember { mutableStateOf<Map<String, Any?>?>(null) }
    var prescribingReason by remember { mutableStateOf("") }
    var coverageAcknowledged by remember { mutableStateOf(false) }
    var unknownAllergiesAcknowledged by remember { mutableStateOf(false) }
    var overrideConflicts by remember { mutableStateOf<Set<String>>(emptySet()) }
    var reviewError by remember { mutableStateOf("") }
    var reviewing by remember { mutableStateOf(false) }
    LaunchedEffect(prescriptions.toList()) {
        prescribingReport = null
        coverageAcknowledged = false
        unknownAllergiesAcknowledged = false
        overrideConflicts = emptySet()
    }

    // Load Patient Profile & Past Consultations on Start
    LaunchedEffect(patientId) {
        isPatientLoading = true
        try {
            val pRes = api.getPatientById(patientId)
            if (pRes.isSuccessful && pRes.body() != null) {
                patientData = pRes.body()

            }

            val draftResponse = api.getClinicalDraft(patientId)
            if (!draftResponse.isSuccessful) error("Private draft is unavailable. Reload before signing.")
            draftRevision = draftResponse.body()?.revision ?: 0
            if (draftResponse.body()?.draft != null && draftResponse.body()?.draft?.formData?.completionCommand == null) error("A web clinical draft exists. Restore or discard it in the web portal first.")
            draftResponse.body()?.draft?.formData?.completionCommand?.let { savedCommand ->
                val recovered = ClinicalPayloads.recover(savedCommand)
                if (recovered.patientId != patientData?.id && recovered.patientId != patientId) error("Recovered request belongs to another patient.")
                pendingCompletion = recovered
                prescriptions.clear()
                prescriptions.addAll(recovered.medications.map { PrescriptionItem(it.name.orEmpty(), it.dosage.orEmpty(), it.frequency.orEmpty(), it.duration.orEmpty()) })
                labRequests.clear()
                labRequests.addAll(recovered.labs)
                subjective = recovered.soap.subjective.orEmpty()
                objective = recovered.soap.objective.orEmpty()
                assessment = recovered.soap.assessment.orEmpty()
                plan = recovered.soap.plan.orEmpty()
                finalDiagnosis = recovered.finalDiagnosis
                currentStep = 5
                Toast.makeText(context, "A signing request was recovered. Review it and retry to confirm its outcome.", Toast.LENGTH_LONG).show()
            }
            draftReady = true
            val cRes = api.loadConsultations(patientId)
            if (cRes.isSuccessful) {
                pastConsultations = cRes.body() ?: emptyList()
            }
        } catch (e: Exception) {
            Toast.makeText(context, "Unable to load patient or draft. Reopen the encounter before signing.", Toast.LENGTH_LONG).show()
        } finally {
            isPatientLoading = false
        }
    }

    // Auto-populate AI correlations based on subjective/objective complaints
    fun runAiDiagnostics() {
        isAiAnalyzing = true
        scope.launch {
            try {
                // CDS Hooks
                try {
                    val cdsRes = api.getCDSHooks(mapOf("patientId" to patientId))
                    if (cdsRes.isSuccessful && cdsRes.body() != null) {
                        val cards = (cdsRes.body()?.get("cards") as? List<*>)?.mapNotNull { item ->
                            val map = item as? Map<*, *>
                            if (map != null) {
                                CdsCard(
                                    summary = map["summary"] as? String,
                                    detail = map["detail"] as? String,
                                    indicator = (map["indicator"] as? String) ?: "info"
                                )
                            } else null
                        } ?: emptyList()
                        cdsCards = cards
                    }
                } catch (e: Exception) {
                    // Non-fatal
                }

                // AI Diagnostics Correlation
                val payload = mapOf(
                    "patient" to mapOf(
                        "id" to patientId,
                        "name" to patientName,
                        "age" to (patientData?.age ?: "--"),
                        "gender" to (patientData?.gender ?: "--")
                    ),
                    "history" to pastConsultations.map { mapOf("soap" to it.soap) },
                    "current" to (ClinicalPayloads.analysis(mapOf(
                        "bp" to bloodPressure,
                        "hr" to heartRate,
                        "temp" to temperature, "spo2" to oxygenSaturation, "temperatureUnit" to "C"
                    ), clinicalInputs) + mapOf("subjective" to subjective, "objective" to objective))
                )

                val corrRes = api.correlateDiagnostics(payload)
                if (!corrRes.isSuccessful) error("Diagnostic service unavailable")
                var result = corrRes.body() ?: error("No diagnostic response")
                if (result["status"] == "accepted") {
                    val taskId = result["taskId"] as? String ?: error("No diagnostic task")
                    var finished = false
                    for (attempt in 0 until 40) {
                        kotlinx.coroutines.delay(500)
                        val task = api.getTaskStatus(taskId)
                        if (!task.isSuccessful) error("Unable to read diagnostic task")
                        val state = task.body() ?: error("No task response")
                        if (state["status"] == "FAILED") error("Diagnostic analysis failed")
                        if (state["status"] == "SUCCESS") {
                            result = mapOf("correlations" to state["result"])
                            finished = true
                            break
                        }
                    }
                    if (!finished) error("Diagnostic analysis timed out; retry")
                }
                aiCorrelations = (result["correlations"] as? List<*>)?.mapNotNull { row ->
                    val values = row as? Map<*, *> ?: return@mapNotNull null
                    AiCorrelationItem(condition = values["condition"] as? String,
                        rankingScore = (values["rankingScore"] as? Number)?.toDouble(),
                        icd10Code = values["icd10Code"] as? String, snomedCode = values["snomedCode"] as? String,
                        summary = values["summary"] as? String, confidence = values["confidence"] as? String,
                        provenance = values["provenance"] as? Map<String, Any?>,
                        news2Risk = values["news2Risk"] as? Map<String, Any?>, qsofaRisk = values["qsofaRisk"] as? Map<String, Any?>, ascvdRisk = values["ascvdRisk"] as? Map<String, Any?>)
                } ?: emptyList()
            } catch (e: Exception) {
                aiCorrelations = listOf(AiCorrelationItem(condition = "Diagnostic analysis unavailable", summary = com.example.ehrnexus.data.api.safeFailureMessage(e, "Use clinician assessment; the server analysis could not complete.")))
            } finally {
                isAiAnalyzing = false
            }
        }
    }

    if (showSignatureDialog) {
        SignatureDialog(
            onDismiss = { showSignatureDialog = false },
            onSignatureConfirmed = { base64 ->
                signatureDataUrl = base64
                showSignatureDialog = false
            }
        )
    }

    var showExitConfirmDialog by remember { mutableStateOf(false) }

    fun attemptConsultationExit() {
        val hasUnsavedWork = currentStep > 0 ||
                subjective.isNotBlank() ||
                objective.isNotBlank() ||
                assessment.isNotBlank() ||
                plan.isNotBlank() ||
                finalDiagnosis.isNotBlank() ||
                prescriptions.isNotEmpty() ||
                labRequests.isNotEmpty()
        if (hasUnsavedWork) {
            showExitConfirmDialog = true
        } else {
            onBack()
        }
    }

    BackHandler(enabled = true) {
        if (currentStep > 0) {
            currentStep -= 1
        } else {
            attemptConsultationExit()
        }
    }

    if (showExitConfirmDialog) {
        AlertDialog(
            onDismissRequest = { showExitConfirmDialog = false },
            title = { Text("Leave active consultation?") },
            text = { Text("Your unsaved encounter notes and selections on this device will be discarded if you leave without finalizing.") },
            confirmButton = {
                TextButton(onClick = {
                    showExitConfirmDialog = false
                    onBack()
                }) {
                    Text("Discard and leave", color = MaterialTheme.colorScheme.error)
                }
            },
            dismissButton = {
                TextButton(onClick = { showExitConfirmDialog = false }) {
                    Text("Keep editing")
                }
            }
        )
    }

    val stepTitles = listOf(
        "Overview",
        "Notes (S&O)",
        "AI Diagnostics",
        "Assessment",
        "Orders & Labs",
        "Follow-up"
    )

    Scaffold(
        topBar = {
            TopAppBar(
                title = {
                    Column {
                        Text(
                            text = patientName,
                            fontSize = 18.sp,
                            fontWeight = FontWeight.Bold,
                            color = TextDark
                        )
                        Text(
                            text = "Level ${currentStep + 1} of 6: ${stepTitles[currentStep]}",
                            fontSize = 12.sp,
                            color = PrimaryBlue,
                            fontWeight = FontWeight.SemiBold
                        )
                    }
                },
                navigationIcon = {
                    IconButton(onClick = { attemptConsultationExit() }) {
                        Icon(Icons.Default.ArrowBack, contentDescription = "Back", tint = PrimaryBlue)
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(containerColor = SurfaceWhite)
            )
        },
        containerColor = BackgroundSlate
    ) { paddingValues ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(paddingValues)
        ) {
            if(draftConflict) WebHandoffCard(WebFeature.DOCTOR_WORKSPACE,"Draft changed on another device","Your current inputs remain on this screen. Signing is blocked. Reopen the encounter in the web portal to review the saved draft; no automatic merge or overwrite was performed.")
            // 6-Level Horizontal Workflow Stepper
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .background(SurfaceWhite)
                    .padding(horizontal = 12.dp, vertical = 8.dp)
            ) {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .horizontalScroll(rememberScrollState()),
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    stepTitles.forEachIndexed { index, title ->
                        val isCurrent = currentStep == index
                        val isPassed = currentStep > index

                        Box(
                            modifier = Modifier
                                .clip(RoundedCornerShape(20.dp))
                                .background(
                                    when {
                                        isCurrent -> PrimaryBlue
                                        isPassed -> Color(0xFFDCFCE7)
                                        else -> Color(0xFFF1F5F9)
                                    }
                                )
                                .clickable { currentStep = index }
                                .padding(horizontal = 12.dp, vertical = 6.dp)
                        ) {
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                if (isPassed) {
                                    Icon(
                                        Icons.Default.Check,
                                        contentDescription = null,
                                        modifier = Modifier.size(14.dp),
                                        tint = Color(0xFF15803D)
                                    )
                                    Spacer(modifier = Modifier.width(4.dp))
                                }
                                Text(
                                    text = "${index + 1}. $title",
                                    fontSize = 12.sp,
                                    fontWeight = if (isCurrent) FontWeight.Bold else FontWeight.Medium,
                                    color = when {
                                        isCurrent -> SurfaceWhite
                                        isPassed -> Color(0xFF15803D)
                                        else -> TextMuted
                                    }
                                )
                            }
                        }
                    }
                }
            }

            HorizontalDivider(color = BorderSlate)

            // Step Content Body
            Box(
                modifier = Modifier
                    .weight(1f)
                    .fillMaxWidth()
            ) {
                when (currentStep) {
                    0 -> Step1Overview(
                        patient = patientData,
                        pastConsultations = pastConsultations,
                        isLoading = isPatientLoading,
                        onProceed = { currentStep = 1 }
                    )
                    1 -> Step2ClinicalNotes(
                        bp = bloodPressure, onBpChange = { bloodPressure = it },
                        hr = heartRate, onHrChange = { heartRate = it },
                        temp = temperature, onTempChange = { temperature = it },
                        weight = weight, onWeightChange = { weight = it },
                        o2 = oxygenSaturation, onO2Change = { oxygenSaturation = it },
                        clinicalFields = {
                            Phase3ClinicalInputs(oxygenSaturation, { oxygenSaturation = it }, clinicalInputs, { clinicalInputs = it })
                        },
                        subjective = subjective, onSubjectiveChange = { subjective = it },
                        objective = objective, onObjectiveChange = { objective = it },
                        onProceed = {
                            runAiDiagnostics()
                            currentStep = 2
                        },
                        onBack = { currentStep = 0 }
                    )
                    2 -> Step3AiDiagnostics(
                        isAnalyzing = isAiAnalyzing,
                        correlations = aiCorrelations,
                        cdsCards = cdsCards,
                        onRunDiagnostics = { runAiDiagnostics() },
                        onAddMed = { medName ->
                            if (prescriptions.none { it.medication.equals(medName, ignoreCase = true) }) {
                                prescriptions.add(PrescriptionItem(medication = medName, dosage = "", frequency = "", duration = ""))
                                Toast.makeText(context, "$medName added to orders", Toast.LENGTH_SHORT).show()
                            }
                        },
                        onAddLab = { labName ->
                            if (labRequests.none { it.name.equals(labName, ignoreCase = true) }) {
                                labRequests.add(LabOrderItem(name = labName, priority = "Routine"))
                                Toast.makeText(context, "$labName added to lab requests", Toast.LENGTH_SHORT).show()
                            }
                        },
                        onAdoptAi = { item ->
                            finalDiagnosis = item.condition ?: finalDiagnosis
                            if (assessment.isBlank()) {
                                assessment = "Diagnosis: ${item.condition}. ${item.summary.orEmpty()}"
                            }
                            if (plan.isBlank() && !item.recommendedMeds.isNullOrEmpty()) {
                                plan = "Suggested treatment: ${item.recommendedMeds.joinToString(", ")}. Follow standard care protocol."
                            }
                            Toast.makeText(context, "AI recommendations copied to Assessment & Plan", Toast.LENGTH_SHORT).show()
                            currentStep = 3
                        },
                        onProceed = { currentStep = 3 },
                        onBack = { currentStep = 1 }
                    )
                    3 -> Step4AssessmentPlan(
                        finalDiagnosis = finalDiagnosis, onDiagnosisChange = { finalDiagnosis = it },
                        assessment = assessment, onAssessmentChange = { assessment = it },
                        plan = plan, onPlanChange = { plan = it },
                        aiCorrelations = aiCorrelations,
                        onProceed = {
                            if (finalDiagnosis.isBlank()) {
                                Toast.makeText(context, "Please specify a diagnosis", Toast.LENGTH_SHORT).show()
                            } else {
                                currentStep = 4
                            }
                        },
                        onBack = { currentStep = 2 }
                    )
                    4 -> Step5OrdersLabs(
                        patientAllergies = patientData?.allergies ?: emptyList(),
                        prescriptions = prescriptions,
                        newMedName = newMedName, onNewMedNameChange = { newMedName = it },
                        newMedDosage = newMedDosage, onNewMedDosageChange = { newMedDosage = it },
                        newMedFrequency = newMedFrequency, onNewMedFrequencyChange = { newMedFrequency = it },
                        newMedDuration = newMedDuration, onNewMedDurationChange = { newMedDuration = it },
                        onAddPrescription = {
                            if (newMedName.isNotBlank() && newMedDosage.isNotBlank()) {
                                prescriptions.add(
                                    PrescriptionItem(
                                        medication = newMedName.trim(),
                                        dosage = newMedDosage.trim(),
                                        frequency = newMedFrequency,
                                        duration = newMedDuration
                                    )
                                )
                                newMedName = ""
                                newMedDosage = ""
                            }
                        },
                        onRemovePrescription = { prescriptions.remove(it) },
                        labRequests = labRequests,
                        newLabName = newLabName, onNewLabNameChange = { newLabName = it },
                        newLabPriority = newLabPriority, onNewLabPriorityChange = { newLabPriority = it },
                        onAddLab = {
                            if (newLabName.isNotBlank()) {
                                labRequests.add(LabOrderItem(name = newLabName.trim(), priority = newLabPriority))
                                newLabName = ""
                            }
                        },
                        onRemoveLab = { labRequests.remove(it) },
                        onProceed = { currentStep = 5 },
                        onBack = { currentStep = 3 }
                    )
                    5 -> Step6FollowUpFinalize(
                        patientName = patientName,
                        finalDiagnosis = finalDiagnosis,
                        bp = bloodPressure,
                        hr = heartRate,
                        temp = temperature,
                        prescriptions = prescriptions,
                        labRequests = labRequests,
                        recoveredFollowUp = pendingCompletion?.followUp?.let { "${it.date} ${it.time} (Asia/Manila)" },
                        followUpTime = followUpTime,
                        onFollowUpTimeChange = { followUpTime = it },
                        followUpInterval = followUpInterval,
                        onFollowUpChange = { followUpInterval = it },
                        signatureDataUrl = signatureDataUrl,
                        onOpenSignature = { showSignatureDialog = true },
                        isSubmitting = isSubmitting,
                        prescribingReview = {
                            if (prescriptions.isNotEmpty() && pendingCompletion == null) {
                                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                    Text("Prescribing review", fontWeight = FontWeight.Bold)
                                    Button(enabled = !reviewing, onClick = {
                                        reviewing = true
                                        prescribingReport = null
                                        scope.launch {
                                            try {
                                                val meds = prescriptions.map { OrderMedication(it.medication, it.dosage, it.frequency, it.duration) }
                                                val response = api.reviewPrescribing(mapOf("patientId" to patientId, "new_medications" to meds, "patientUpdate" to ClinicalPayloads.patientUpdate(mapOf("bp" to bloodPressure, "hr" to heartRate, "temp" to temperature, "weight" to weight, "spo2" to oxygenSaturation), clinicalInputs)))
                                                if (!response.isSuccessful) error("Prescribing review unavailable; signing blocked")
                                                prescribingReport = response.body()
                                                coverageAcknowledged = false
                                                unknownAllergiesAcknowledged = false
                                                overrideConflicts = emptySet()
                                                reviewError = ""
                                            } catch (e: Exception) { reviewError = com.example.ehrnexus.data.api.safeFailureMessage(e, "Review could not complete. Refresh before continuing.") }
                                            finally { reviewing = false }
                                        }
                                    }) { Text(if (reviewing) "Loading review..." else "Refresh medication and allergy review") }
                                    if (reviewError.isNotBlank()) Text(reviewError)
                                    prescribingReport?.let { report ->
                                        Text(report["coverage"] as? String ?: "Limited screening; no safety guarantee")
                                        val active = (report["activeMedications"] as? List<*>)?.mapNotNull { (it as? Map<*, *>)?.get("name")?.toString() }.orEmpty()
                                        Text("Recorded active medications: ${active.joinToString().ifBlank { "No active entries recorded" }}")
                                        val unsupported = (report["unsupportedIngredients"] as? List<*>).orEmpty()
                                        if (unsupported.isNotEmpty()) Text("Unsupported ingredients: ${unsupported.joinToString()}. Consult a current drug reference.")
                                        Row(verticalAlignment = Alignment.CenterVertically) {
                                            Checkbox(checked = coverageAcknowledged, onCheckedChange = { coverageAcknowledged = it })
                                            Text("I reviewed the regimen and limited screening coverage.")
                                        }
                                        if (report["allergyStatus"] == "unknown") Row(verticalAlignment = Alignment.CenterVertically) {
                                            Checkbox(checked = unknownAllergiesAcknowledged, onCheckedChange = { unknownAllergiesAcknowledged = it })
                                            Text("I reviewed the uncertainty in the unrecorded allergy history.")
                                        }
                                        (report["conflicts"] as? List<*>)?.forEach { conflict ->
                                            val entry = conflict as? Map<*, *>
                                            val conflictId = entry?.get("id") as? String
                                            Text("${entry?.get("title")}: ${entry?.get("description")}")
                                            if (conflictId != null) Row(verticalAlignment = Alignment.CenterVertically) {
                                                Checkbox(checked = conflictId in overrideConflicts, onCheckedChange = { checked ->
                                                    overrideConflicts = if (checked) overrideConflicts + conflictId else overrideConflicts - conflictId
                                                })
                                                Text("Explicitly override this conflict for the documented reason.")
                                            }
                                        }
                                        OutlinedTextField(value = prescribingReason, onValueChange = { prescribingReason = it }, label = { Text("Clinical review rationale (required)") })
                                    }
                                }
                            } else if (pendingCompletion != null) Text("A saved signing command is pending. Retry it unchanged.")
                        },
                        onFinalize = {
                            isSubmitting = true
                            scope.launch {
                                try {
                                    if (!draftReady) error("Private draft recovery must complete before signing.")
                                    // 1. Build combined objective notes with vitals
                                    val vitalsList = listOfNotNull(
                                        bloodPressure.takeIf { it.isNotBlank() }?.let { "BP: $it" },
                                        heartRate.takeIf { it.isNotBlank() }?.let { "HR: $it bpm" },
                                        temperature.takeIf { it.isNotBlank() }?.let { "Temp: $it °C" },
                                        weight.takeIf { it.isNotBlank() }?.let { "Weight: $it kg" },
                                        oxygenSaturation.takeIf { it.isNotBlank() }?.let { "SpO2: $it" }
                                    )
                                    val vitalsSummary = if (vitalsList.isNotEmpty()) "Vitals: ${vitalsList.joinToString(", ")}" else ""
                                    val finalObjective = listOfNotNull(
                                        vitalsSummary.takeIf { it.isNotBlank() },
                                        objective.takeIf { it.isNotBlank() }
                                    ).joinToString("\n")

                                    if (pendingCompletion == null && followUpInterval != "None" && followUpTime.isBlank()) error("Select a follow-up time (HH:mm).")
                                    val followUp = if (followUpInterval != "None") {
                                        val cal = Calendar.getInstance(TimeZone.getTimeZone("Asia/Manila"))
                                        when (followUpInterval) {
                                            "1w" -> cal.add(Calendar.DAY_OF_YEAR, 7)
                                            "2w" -> cal.add(Calendar.DAY_OF_YEAR, 14)
                                            "1m" -> cal.add(Calendar.MONTH, 1)
                                            "3m" -> cal.add(Calendar.MONTH, 3)
                                        }
                                        val sdf = SimpleDateFormat("yyyy-MM-dd", Locale.US).apply { timeZone = TimeZone.getTimeZone("Asia/Manila") }
                                        FollowUpBooking(sdf.format(cal.time), followUpTime)
                                    } else null
                                    val medicationApproval = if (prescriptions.isNotEmpty() && pendingCompletion == null) {
                                        val report = prescribingReport ?: error("Refresh the prescribing review before signing")
                                        if (!coverageAcknowledged || prescribingReason.trim().length < 10) error("Acknowledge coverage and document the clinical rationale")
                                        mapOf<String, Any?>("fingerprint" to report["fingerprint"], "coverageAcknowledged" to coverageAcknowledged,
                                            "unknownAllergiesAcknowledged" to unknownAllergiesAcknowledged, "overrideConflictIds" to overrideConflicts.toList(), "reason" to prescribingReason.trim())
                                    } else null
                                    val command = pendingCompletion ?: CompleteEncounterRequest(
                                        idempotencyKey = UUID.randomUUID().toString(), patientId = patientId, appointmentId = appointmentId,
                                        finalDiagnosis = finalDiagnosis,
                                        soap = SoapNotes(subjective, finalObjective, assessment, plan),
                                        medications = prescriptions.map { OrderMedication(it.medication, it.dosage, it.frequency, it.duration) },
                                        labs = labRequests.toList(), followUp = followUp, medicationReview = medicationApproval,
                                        patientUpdate = ClinicalPayloads.patientUpdate(mapOf("bp" to bloodPressure, "hr" to heartRate, "temp" to temperature, "weight" to weight, "spo2" to oxygenSaturation), clinicalInputs)
                                    )
                                    pendingCompletion = command
                                    val saved = api.saveClinicalDraft(patientId, mapOf("formData" to mapOf("completionCommand" to command), "expectedRevision" to draftRevision))
                                    if(saved.code()==409) { draftConflict=true;draftReady=false }
                                    if (!saved.isSuccessful) error(if (saved.code() == 409) "Draft changed on another device. Reopen the encounter to review it." else "Unable to preserve the signing request. Retry after draft access is restored.")
                                    draftRevision = saved.body()?.revision ?: (draftRevision + 1)
                                    val response = api.completeEncounter(command)
                                    if (!response.isSuccessful) {
                                        // Preserve the exact pending command until its outcome is known.
                                        if(response.code()==409) { draftConflict=true;draftReady=false }
                                        throw com.example.ehrnexus.data.api.SafeApiException(response.code(), response.headers()["X-Request-ID"])
                                    }
                                    if (response.body()?.completion?.status != "Finalized") error("Signing was not acknowledged. Retry.")
                                    // Cleanup failure cannot undo the authoritative signed result.
                                    runCatching { api.deleteClinicalDraft(patientId, draftRevision).also { cleared ->
                                                if (cleared.isSuccessful) draftRevision = cleared.body()?.revision ?: (draftRevision + 1)
                                            } }
                                    Toast.makeText(context, "Encounter signed and records saved. Prescription PDF can be generated from Orders.", Toast.LENGTH_LONG).show()
                                    onConsultationComplete()
                                } catch (e: Exception) {
                                    Toast.makeText(context, com.example.ehrnexus.data.api.safeFailureMessage(e, "Signing was not confirmed. Refresh before retrying the same request."), Toast.LENGTH_LONG).show()
                                } finally {
                                    isSubmitting = false
                                }
                            }
                        },
                        onBack = { currentStep = 4 }
                    )
                }
            }
        }
    }
}

// -------------------------------------------------------------
// LEVEL 1: PATIENT OVERVIEW
// -------------------------------------------------------------
@Composable
private fun Step1Overview(
    patient: Patient?,
    pastConsultations: List<ConsultationHistoryItem>,
    isLoading: Boolean,
    onProceed: () -> Unit
) {
    if (isLoading) {
        Box(modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
            CircularProgressIndicator(color = PrimaryBlue)
        }
        return
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp)
    ) {
        // Demographics Card
        Card(
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(16.dp),
            colors = CardDefaults.cardColors(containerColor = SurfaceWhite),
            elevation = CardDefaults.cardElevation(defaultElevation = 1.dp)
        ) {
            Column(modifier = Modifier.padding(16.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Box(
                        modifier = Modifier
                            .size(50.dp)
                            .clip(CircleShape)
                            .background(Color(0xFFEFF6FF)),
                        contentAlignment = Alignment.Center
                    ) {
                        Icon(Icons.Default.Person, contentDescription = null, tint = PrimaryBlue, modifier = Modifier.size(28.dp))
                    }
                    Spacer(modifier = Modifier.width(12.dp))
                    Column {
                        Text(text = patient?.displayName ?: "Patient", fontSize = 18.sp, fontWeight = FontWeight.Bold, color = TextDark)
                        Text(text = "Age: ${patient?.ageDisplay} • Gender: ${patient?.gender ?: "--"} • Blood: ${patient?.bloodType ?: "Unknown"}", fontSize = 13.sp, color = TextMuted)
                    }
                }
            }
        }

        // Allergies Alert
        val allergies = patient?.allergies ?: emptyList()
        Card(
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(16.dp),
            colors = CardDefaults.cardColors(containerColor = if (allergies.isNotEmpty()) Color(0xFFFFF1F2) else Color(0xFFF0FDF4)),
            border = androidx.compose.foundation.BorderStroke(1.dp, if (allergies.isNotEmpty()) Color(0xFFFECDD3) else Color(0xFFBBF7D0))
        ) {
            Row(
                modifier = Modifier.padding(16.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Icon(
                    if (allergies.isNotEmpty()) Icons.Default.Warning else Icons.Default.CheckCircle,
                    contentDescription = null,
                    tint = if (allergies.isNotEmpty()) Color(0xFFE11D48) else Color(0xFF16A34A),
                    modifier = Modifier.size(24.dp)
                )
                Spacer(modifier = Modifier.width(12.dp))
                Column {
                    Text(
                        text = if (allergies.isNotEmpty()) "Active Allergies" else if (patient?.allergyStatus == "none-known") "No Known Drug Allergies (recorded)" else "Allergy status unrecorded",
                        fontWeight = FontWeight.Bold,
                        fontSize = 14.sp,
                        color = if (allergies.isNotEmpty()) Color(0xFF9F1239) else Color(0xFF166534)
                    )
                    Text(
                        text = if (allergies.isNotEmpty()) allergies.joinToString(", ") else if (patient?.allergyStatus == "none-known") "No known allergies explicitly recorded." else "Allergy history must be confirmed.",
                        fontSize = 12.sp,
                        color = if (allergies.isNotEmpty()) Color(0xFFBE123C) else Color(0xFF15803D)
                    )
                }
            }
        }

        // Baseline Vitals Card
        Card(
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(16.dp),
            colors = CardDefaults.cardColors(containerColor = SurfaceWhite),
            elevation = CardDefaults.cardElevation(defaultElevation = 1.dp)
        ) {
            Column(modifier = Modifier.padding(16.dp)) {
                Text(text = "Baseline Vitals", fontWeight = FontWeight.Bold, fontSize = 14.sp, color = TextDark)
                Spacer(modifier = Modifier.height(10.dp))
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    VitalsMiniItem(label = "BP", value = patient?.vitals?.get("bp")?.toString() ?: "Unrecorded")
                    VitalsMiniItem(label = "HR", value = "${patient?.vitals?.get("hr")?.toString() ?: "Unrecorded"} bpm")
                    VitalsMiniItem(label = "Temp", value = patient?.vitals?.get("temp")?.toString() ?: "Unrecorded")
                    VitalsMiniItem(label = "Weight", value = patient?.vitals?.get("weight")?.toString() ?: "Unrecorded")
                }
            }
        }

        // Past Consultations Timeline
        Card(
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(16.dp),
            colors = CardDefaults.cardColors(containerColor = SurfaceWhite),
            elevation = CardDefaults.cardElevation(defaultElevation = 1.dp)
        ) {
            Column(modifier = Modifier.padding(16.dp)) {
                Text(text = "Past Encounters (${pastConsultations.size})", fontWeight = FontWeight.Bold, fontSize = 14.sp, color = TextDark)
                Spacer(modifier = Modifier.height(10.dp))

                if (pastConsultations.isEmpty()) {
                    Text(text = "No previous consultation records on file.", fontSize = 12.sp, color = TextMuted)
                } else {
                    pastConsultations.take(3).forEach { past ->
                        Column(modifier = Modifier.padding(vertical = 6.dp)) {
                            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                Text(text = past.displayDate, fontWeight = FontWeight.Bold, fontSize = 13.sp, color = PrimaryBlue)
                                Text(text = past.displayStatus, fontSize = 11.sp, color = TextMuted)
                            }
                            if (!past.finalDiagnosis.isNullOrBlank()) {
                                Text(text = "Diagnosis: ${past.finalDiagnosis}", fontSize = 12.sp, fontWeight = FontWeight.SemiBold, color = TextDark)
                            }
                            if (!past.soap?.cleanSubjective().isNullOrBlank()) {
                                Text(text = "S: ${past.soap?.cleanSubjective()}", fontSize = 12.sp, color = TextMuted, maxLines = 1)
                            }
                            if (past.amendmentSummary.isNotBlank()) {
                                Text(past.amendmentSummary, fontSize = 12.sp, color = TextDark)
                            }
                            HorizontalDivider(modifier = Modifier.padding(top = 6.dp), color = BorderSlate.copy(alpha = 0.5f))
                        }
                    }
                }
            }
        }

        Spacer(modifier = Modifier.height(8.dp))

        Button(
            onClick = onProceed,
            modifier = Modifier
                .fillMaxWidth()
                .height(52.dp),
            shape = RoundedCornerShape(12.dp),
            colors = ButtonDefaults.buttonColors(containerColor = PrimaryBlue)
        ) {
            Text(text = "Begin Clinical Notes (S&O)", fontWeight = FontWeight.Bold, fontSize = 15.sp)
            Spacer(modifier = Modifier.width(8.dp))
            Icon(Icons.Default.ArrowForward, contentDescription = null, modifier = Modifier.size(18.dp))
        }
    }
}

@Composable
private fun VitalsMiniItem(label: String, value: String) {
    Column(horizontalAlignment = Alignment.CenterHorizontally) {
        Text(text = label, fontSize = 11.sp, fontWeight = FontWeight.Bold, color = TextMuted)
        Spacer(modifier = Modifier.height(2.dp))
        Text(text = value, fontSize = 13.sp, fontWeight = FontWeight.Bold, color = TextDark)
    }
}

// -------------------------------------------------------------
// LEVEL 2: CLINICAL NOTES (S&O)
// -------------------------------------------------------------
@Composable
private fun Step2ClinicalNotes(
    bp: String, onBpChange: (String) -> Unit,
    hr: String, onHrChange: (String) -> Unit,
    temp: String, onTempChange: (String) -> Unit,
    weight: String, onWeightChange: (String) -> Unit,
    o2: String, onO2Change: (String) -> Unit,
    subjective: String, onSubjectiveChange: (String) -> Unit,
    objective: String, onObjectiveChange: (String) -> Unit,
    onProceed: () -> Unit,
    onBack: () -> Unit,
    clinicalFields: @Composable () -> Unit
) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp)
    ) {
        // Vitals Input Card
        Card(
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(16.dp),
            colors = CardDefaults.cardColors(containerColor = SurfaceWhite),
            elevation = CardDefaults.cardElevation(defaultElevation = 1.dp)
        ) {
            Column(modifier = Modifier.padding(16.dp)) {
                Text(text = "Current Vitals & Measurements", fontWeight = FontWeight.Bold, fontSize = 14.sp, color = TextDark)
                Spacer(modifier = Modifier.height(12.dp))
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedTextField(
                        value = bp, onValueChange = onBpChange,
                        label = { Text("BP (120/80)") },
                        modifier = Modifier.weight(1f),
                        singleLine = true,
                        shape = RoundedCornerShape(8.dp)
                    )
                    OutlinedTextField(
                        value = hr, onValueChange = onHrChange,
                        label = { Text("HR (bpm)") },
                        modifier = Modifier.weight(1f),
                        singleLine = true,
                        shape = RoundedCornerShape(8.dp)
                    )
                }
                Spacer(modifier = Modifier.height(8.dp))
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedTextField(
                        value = temp, onValueChange = onTempChange,
                        label = { Text("Temp (°C)") },
                        modifier = Modifier.weight(1f),
                        singleLine = true,
                        shape = RoundedCornerShape(8.dp)
                    )
                    OutlinedTextField(
                        value = weight, onValueChange = onWeightChange,
                        label = { Text("Weight (kg)") },
                        modifier = Modifier.weight(1f),
                        singleLine = true,
                        shape = RoundedCornerShape(8.dp)
                    )
                }
            }
        }

        clinicalFields()

        // Subjective (Chief Complaint & HPI)
        Card(
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(16.dp),
            colors = CardDefaults.cardColors(containerColor = SurfaceWhite),
            elevation = CardDefaults.cardElevation(defaultElevation = 1.dp)
        ) {
            Column(modifier = Modifier.padding(16.dp)) {
                Text(text = "Subjective (Chief Complaint & HPI)", fontWeight = FontWeight.Bold, fontSize = 14.sp, color = TextDark)
                Spacer(modifier = Modifier.height(8.dp))
                OutlinedTextField(
                    value = subjective,
                    onValueChange = onSubjectiveChange,
                    placeholder = { Text("E.g. Fever for 3 days, cough with phlegm, chest tightness, sore throat...", fontSize = 13.sp) },
                    modifier = Modifier.fillMaxWidth(),
                    minLines = 4,
                    shape = RoundedCornerShape(10.dp)
                )
            }
        }

        // Objective (Physical Exam)
        Card(
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(16.dp),
            colors = CardDefaults.cardColors(containerColor = SurfaceWhite),
            elevation = CardDefaults.cardElevation(defaultElevation = 1.dp)
        ) {
            Column(modifier = Modifier.padding(16.dp)) {
                Text(text = "Objective (Physical Examination)", fontWeight = FontWeight.Bold, fontSize = 14.sp, color = TextDark)
                Spacer(modifier = Modifier.height(8.dp))
                OutlinedTextField(
                    value = objective,
                    onValueChange = onObjectiveChange,
                    placeholder = { Text("E.g. Clear breath sounds, throat mildly erythematous, no lymphadenopathy...", fontSize = 13.sp) },
                    modifier = Modifier.fillMaxWidth(),
                    minLines = 4,
                    shape = RoundedCornerShape(10.dp)
                )
            }
        }

        // Navigation Buttons
        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            OutlinedButton(
                onClick = onBack,
                modifier = Modifier
                    .weight(1f)
                    .height(50.dp),
                shape = RoundedCornerShape(12.dp)
            ) {
                Text("Back")
            }

            Button(
                onClick = onProceed,
                modifier = Modifier
                    .weight(2f)
                    .height(50.dp),
                shape = RoundedCornerShape(12.dp),
                colors = ButtonDefaults.buttonColors(containerColor = PrimaryBlue)
            ) {
                Text("Proceed to Diagnostics", fontWeight = FontWeight.Bold)
                Spacer(modifier = Modifier.width(6.dp))
                Icon(Icons.Default.ArrowForward, contentDescription = null, modifier = Modifier.size(16.dp))
            }
        }
    }
}

// -------------------------------------------------------------
// LEVEL 3: DIAGNOSTIC ENGINE (AI)
// -------------------------------------------------------------
@Composable
private fun Step3AiDiagnostics(
    isAnalyzing: Boolean,
    correlations: List<AiCorrelationItem>,
    cdsCards: List<CdsCard>,
    onRunDiagnostics: () -> Unit,
    onAddMed: (String) -> Unit,
    onAddLab: (String) -> Unit,
    onAdoptAi: (AiCorrelationItem) -> Unit,
    onProceed: () -> Unit,
    onBack: () -> Unit
) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp)
    ) {
        // AI Diagnostic Header Banner
        Card(
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(16.dp),
            colors = CardDefaults.cardColors(containerColor = Color(0xFFEFF6FF)),
            border = androidx.compose.foundation.BorderStroke(1.dp, Color(0xFFBFDBFE))
        ) {
            Row(modifier = Modifier.padding(16.dp), verticalAlignment = Alignment.CenterVertically) {
                Icon(Icons.Default.Psychology, contentDescription = null, tint = PrimaryBlue, modifier = Modifier.size(28.dp))
                Spacer(modifier = Modifier.width(12.dp))
                Column(modifier = Modifier.weight(1f)) {
                    Text(text = "Clinical AI Diagnostic Engine", fontWeight = FontWeight.Bold, fontSize = 15.sp, color = PrimaryBlue)
                    Text(text = "Differential diagnoses and safety analysis based on clinical complaints.", fontSize = 12.sp, color = TextMuted)
                }
                IconButton(onClick = onRunDiagnostics) {
                    Icon(Icons.Default.Refresh, contentDescription = "Re-analyze", tint = PrimaryBlue)
                }
            }
        }

        // CDS Cards if any
        if (cdsCards.isNotEmpty()) {
            cdsCards.forEach { card ->
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(14.dp),
                    colors = CardDefaults.cardColors(containerColor = Color(0xFFFEF3C7)),
                    border = androidx.compose.foundation.BorderStroke(1.dp, Color(0xFFFDE68A))
                ) {
                    Row(modifier = Modifier.padding(14.dp), verticalAlignment = Alignment.Top) {
                        Icon(Icons.Default.Warning, contentDescription = null, tint = Color(0xFFD97706), modifier = Modifier.size(20.dp))
                        Spacer(modifier = Modifier.width(10.dp))
                        Column {
                            Text(text = card.summary ?: "Clinical Alert", fontWeight = FontWeight.Bold, fontSize = 13.sp, color = Color(0xFF92400E))
                            Text(text = card.detail ?: "", fontSize = 12.sp, color = Color(0xFFB45309))
                        }
                    }
                }
            }
        }

        if (isAnalyzing) {
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(32.dp),
                contentAlignment = Alignment.Center
            ) {
                Column(horizontalAlignment = Alignment.CenterHorizontally) {
                    CircularProgressIndicator(color = PrimaryBlue)
                    Spacer(modifier = Modifier.height(10.dp))
                    Text(text = "Analyzing clinical features & ICD-10...", fontSize = 13.sp, color = TextMuted)
                }
            }
        } else {
            correlations.forEach { item ->
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(16.dp),
                    colors = CardDefaults.cardColors(containerColor = SurfaceWhite),
                    elevation = CardDefaults.cardElevation(defaultElevation = 1.dp)
                ) {
                    Column(modifier = Modifier.padding(16.dp)) {
                        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                            Text(text = item.condition ?: "Condition", fontWeight = FontWeight.Bold, fontSize = 16.sp, color = TextDark)
                            if (item.displayProbability.isNotBlank()) {
                                Box(
                                    modifier = Modifier
                                        .background(Color(0xFFEFF6FF), shape = RoundedCornerShape(8.dp))
                                        .padding(horizontal = 8.dp, vertical = 4.dp)
                                ) {
                                    Text(text = item.displayProbability, color = PrimaryBlue, fontWeight = FontWeight.Bold, fontSize = 12.sp)
                                }
                            }
                        }

                        Spacer(modifier = Modifier.height(4.dp))
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            if (!item.icd10Code.isNullOrBlank()) {
                                Text(text = "ICD-10: ${item.icd10Code}", fontSize = 11.sp, color = TextMuted, fontWeight = FontWeight.SemiBold)
                            }
                            if (!item.snomedCode.isNullOrBlank()) {
                                Text(text = "SNOMED: ${item.snomedCode}", fontSize = 11.sp, color = TextMuted, fontWeight = FontWeight.SemiBold)
                            }
                        }

                        if (!item.summary.isNullOrBlank()) {
                            Spacer(modifier = Modifier.height(8.dp))
                            Text(text = item.summary, fontSize = 13.sp, color = Color(0xFF334155))
                        }

                        item.provenance?.let { p ->
                            Text("Engine ${p["engineVersion"]}; ${p["executionPath"]}. Clinical validation pending. ML: ${p["mlStatus"]}. ${p["mlReason"]}", fontSize = 12.sp)
                        }
                        listOf("NEWS2" to item.news2Risk, "qSOFA" to item.qsofaRisk, "2013 PCE" to item.ascvdRisk).forEach { (name, risk) ->
                            risk?.let { Text("$name: ${it["score"] ?: "Incomplete"}; ${it["category"]}. ${it["protocol"] ?: ""}", fontSize = 12.sp) }
                        }

                        // Suggested Medications
                        if (!item.recommendedMeds.isNullOrEmpty()) {
                            Spacer(modifier = Modifier.height(10.dp))
                            Text(text = "Suggested Medications:", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = TextDark)
                            Spacer(modifier = Modifier.height(4.dp))
                            Row(modifier = Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                item.recommendedMeds.forEach { med ->
                                    Button(
                                        onClick = { onAddMed(med) },
                                        contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp),
                                        colors = ButtonDefaults.buttonColors(containerColor = Color(0xFFF1F5F9)),
                                        shape = RoundedCornerShape(8.dp)
                                    ) {
                                        Icon(Icons.Default.Add, contentDescription = null, tint = PrimaryBlue, modifier = Modifier.size(12.dp))
                                        Spacer(modifier = Modifier.width(4.dp))
                                        Text(text = med, fontSize = 11.sp, color = PrimaryBlue, fontWeight = FontWeight.Bold)
                                    }
                                }
                            }
                        }

                        // Suggested Labs
                        if (!item.recommendedLabs.isNullOrEmpty()) {
                            Spacer(modifier = Modifier.height(8.dp))
                            Text(text = "Suggested Lab Tests:", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = TextDark)
                            Spacer(modifier = Modifier.height(4.dp))
                            Row(modifier = Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                item.recommendedLabs.forEach { lab ->
                                    Button(
                                        onClick = { onAddLab(lab) },
                                        contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp),
                                        colors = ButtonDefaults.buttonColors(containerColor = Color(0xFFF3E8FF)),
                                        shape = RoundedCornerShape(8.dp)
                                    ) {
                                        Icon(Icons.Default.Add, contentDescription = null, tint = Color(0xFF7E22CE), modifier = Modifier.size(12.dp))
                                        Spacer(modifier = Modifier.width(4.dp))
                                        Text(text = lab, fontSize = 11.sp, color = Color(0xFF7E22CE), fontWeight = FontWeight.Bold)
                                    }
                                }
                            }
                        }

                        Spacer(modifier = Modifier.height(12.dp))
                        Button(
                            onClick = { onAdoptAi(item) },
                            colors = ButtonDefaults.buttonColors(containerColor = PrimaryBlue),
                            shape = RoundedCornerShape(8.dp),
                            contentPadding = PaddingValues(horizontal = 12.dp, vertical = 6.dp)
                        ) {
                            Text(text = "Adopt as Diagnosis & Plan", fontSize = 12.sp, fontWeight = FontWeight.Bold)
                        }
                    }
                }
            }
        }

        // Navigation Buttons
        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            OutlinedButton(
                onClick = onBack,
                modifier = Modifier
                    .weight(1f)
                    .height(50.dp),
                shape = RoundedCornerShape(12.dp)
            ) {
                Text("Back")
            }

            Button(
                onClick = onProceed,
                modifier = Modifier
                    .weight(2f)
                    .height(50.dp),
                shape = RoundedCornerShape(12.dp),
                colors = ButtonDefaults.buttonColors(containerColor = PrimaryBlue)
            ) {
                Text("Proceed to Assessment", fontWeight = FontWeight.Bold)
                Spacer(modifier = Modifier.width(6.dp))
                Icon(Icons.Default.ArrowForward, contentDescription = null, modifier = Modifier.size(16.dp))
            }
        }
    }
}

// -------------------------------------------------------------
// LEVEL 4: ASSESSMENT & PLAN
// -------------------------------------------------------------
@Composable
private fun Step4AssessmentPlan(
    finalDiagnosis: String, onDiagnosisChange: (String) -> Unit,
    assessment: String, onAssessmentChange: (String) -> Unit,
    plan: String, onPlanChange: (String) -> Unit,
    aiCorrelations: List<AiCorrelationItem>,
    onProceed: () -> Unit,
    onBack: () -> Unit
) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp)
    ) {
        // Final Diagnosis Field
        Card(
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(16.dp),
            colors = CardDefaults.cardColors(containerColor = SurfaceWhite),
            elevation = CardDefaults.cardElevation(defaultElevation = 1.dp)
        ) {
            Column(modifier = Modifier.padding(16.dp)) {
                Text(text = "Final Clinical Diagnosis *", fontWeight = FontWeight.Bold, fontSize = 14.sp, color = TextDark)
                Spacer(modifier = Modifier.height(8.dp))
                OutlinedTextField(
                    value = finalDiagnosis,
                    onValueChange = onDiagnosisChange,
                    placeholder = { Text("E.g. Acute Bronchitis, UTI, Hypertension...") },
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(10.dp)
                )

                // Quick chips from AI suggestions
                if (aiCorrelations.isNotEmpty()) {
                    Spacer(modifier = Modifier.height(8.dp))
                    Text(text = "Quick suggestions:", fontSize = 11.sp, color = TextMuted)
                    Spacer(modifier = Modifier.height(4.dp))
                    Row(modifier = Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        aiCorrelations.forEach { item ->
                            item.condition?.let { cond ->
                                SuggestionChip(
                                    onClick = { onDiagnosisChange(cond) },
                                    label = { Text(cond, fontSize = 11.sp) }
                                )
                            }
                        }
                    }
                }
            }
        }

        // Assessment
        Card(
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(16.dp),
            colors = CardDefaults.cardColors(containerColor = SurfaceWhite),
            elevation = CardDefaults.cardElevation(defaultElevation = 1.dp)
        ) {
            Column(modifier = Modifier.padding(16.dp)) {
                Text(text = "Assessment (Synthesis & Reasoning)", fontWeight = FontWeight.Bold, fontSize = 14.sp, color = TextDark)
                Spacer(modifier = Modifier.height(8.dp))
                OutlinedTextField(
                    value = assessment,
                    onValueChange = onAssessmentChange,
                    placeholder = { Text("Clinical reasoning, severity assessment, differential rule-outs...", fontSize = 13.sp) },
                    modifier = Modifier.fillMaxWidth(),
                    minLines = 4,
                    shape = RoundedCornerShape(10.dp)
                )
            }
        }

        // Treatment Plan
        Card(
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(16.dp),
            colors = CardDefaults.cardColors(containerColor = SurfaceWhite),
            elevation = CardDefaults.cardElevation(defaultElevation = 1.dp)
        ) {
            Column(modifier = Modifier.padding(16.dp)) {
                Text(text = "Treatment Plan & Education", fontWeight = FontWeight.Bold, fontSize = 14.sp, color = TextDark)
                Spacer(modifier = Modifier.height(8.dp))
                OutlinedTextField(
                    value = plan,
                    onValueChange = onPlanChange,
                    placeholder = { Text("Supportive care, hydration, rest, red-flag return precautions...", fontSize = 13.sp) },
                    modifier = Modifier.fillMaxWidth(),
                    minLines = 4,
                    shape = RoundedCornerShape(10.dp)
                )
            }
        }

        // Navigation Buttons
        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            OutlinedButton(
                onClick = onBack,
                modifier = Modifier
                    .weight(1f)
                    .height(50.dp),
                shape = RoundedCornerShape(12.dp)
            ) {
                Text("Back")
            }

            Button(
                onClick = onProceed,
                modifier = Modifier
                    .weight(2f)
                    .height(50.dp),
                shape = RoundedCornerShape(12.dp),
                colors = ButtonDefaults.buttonColors(containerColor = PrimaryBlue)
            ) {
                Text("Proceed to Orders & Labs", fontWeight = FontWeight.Bold)
                Spacer(modifier = Modifier.width(6.dp))
                Icon(Icons.Default.ArrowForward, contentDescription = null, modifier = Modifier.size(16.dp))
            }
        }
    }
}

// -------------------------------------------------------------
// LEVEL 5: ORDERS & LABS
// -------------------------------------------------------------
@Composable
private fun Step5OrdersLabs(
    patientAllergies: List<String>,
    prescriptions: List<PrescriptionItem>,
    newMedName: String, onNewMedNameChange: (String) -> Unit,
    newMedDosage: String, onNewMedDosageChange: (String) -> Unit,
    newMedFrequency: String, onNewMedFrequencyChange: (String) -> Unit,
    newMedDuration: String, onNewMedDurationChange: (String) -> Unit,
    onAddPrescription: () -> Unit,
    onRemovePrescription: (PrescriptionItem) -> Unit,
    labRequests: List<LabOrderItem>,
    newLabName: String, onNewLabNameChange: (String) -> Unit,
    newLabPriority: String, onNewLabPriorityChange: (String) -> Unit,
    onAddLab: () -> Unit,
    onRemoveLab: (LabOrderItem) -> Unit,
    onProceed: () -> Unit,
    onBack: () -> Unit
) {
    // Check allergy conflict
    val hasAllergyConflict = remember(prescriptions, patientAllergies) {
        prescriptions.any { rx ->
            patientAllergies.any { al -> rx.medication.contains(al, ignoreCase = true) || al.contains(rx.medication, ignoreCase = true) }
        }
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp)
    ) {
        if (hasAllergyConflict) {
            Card(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(14.dp),
                colors = CardDefaults.cardColors(containerColor = Color(0xFFFFF1F2)),
                border = androidx.compose.foundation.BorderStroke(1.dp, Color(0xFFFECDD3))
            ) {
                Row(modifier = Modifier.padding(14.dp), verticalAlignment = Alignment.CenterVertically) {
                    Icon(Icons.Default.Warning, contentDescription = null, tint = Color(0xFFE11D48), modifier = Modifier.size(22.dp))
                    Spacer(modifier = Modifier.width(10.dp))
                    Text(text = "WARNING: Potential medication allergy conflict detected!", color = Color(0xFF9F1239), fontWeight = FontWeight.Bold, fontSize = 13.sp)
                }
            }
        }

        // Prescriptions Builder Card
        Card(
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(16.dp),
            colors = CardDefaults.cardColors(containerColor = SurfaceWhite),
            elevation = CardDefaults.cardElevation(defaultElevation = 1.dp)
        ) {
            Column(modifier = Modifier.padding(16.dp)) {
                Text(text = "Prescriptions (${prescriptions.size})", fontWeight = FontWeight.Bold, fontSize = 15.sp, color = TextDark)
                Spacer(modifier = Modifier.height(10.dp))

                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedTextField(
                        value = newMedName, onValueChange = onNewMedNameChange,
                        label = { Text("Medication Name") },
                        modifier = Modifier.weight(2f),
                        singleLine = true,
                        shape = RoundedCornerShape(8.dp)
                    )
                    OutlinedTextField(
                        value = newMedDosage, onValueChange = onNewMedDosageChange,
                        label = { Text("Dosage") },
                        modifier = Modifier.weight(1f),
                        singleLine = true,
                        shape = RoundedCornerShape(8.dp)
                    )
                }
                Spacer(modifier = Modifier.height(8.dp))
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedTextField(
                        value = newMedFrequency, onValueChange = onNewMedFrequencyChange,
                        label = { Text("Frequency") },
                        modifier = Modifier.weight(1f),
                        singleLine = true,
                        shape = RoundedCornerShape(8.dp)
                    )
                    OutlinedTextField(
                        value = newMedDuration, onValueChange = onNewMedDurationChange,
                        label = { Text("Duration") },
                        modifier = Modifier.weight(1f),
                        singleLine = true,
                        shape = RoundedCornerShape(8.dp)
                    )
                }
                Spacer(modifier = Modifier.height(10.dp))
                Button(
                    onClick = onAddPrescription,
                    shape = RoundedCornerShape(8.dp),
                    colors = ButtonDefaults.buttonColors(containerColor = PrimaryBlue),
                    modifier = Modifier.align(Alignment.End)
                ) {
                    Icon(Icons.Default.Add, contentDescription = null, modifier = Modifier.size(16.dp))
                    Spacer(modifier = Modifier.width(4.dp))
                    Text("Add Medication")
                }

                // Prescriptions List
                if (prescriptions.isNotEmpty()) {
                    Spacer(modifier = Modifier.height(12.dp))
                    HorizontalDivider(color = BorderSlate.copy(alpha = 0.5f))
                    Spacer(modifier = Modifier.height(8.dp))

                    prescriptions.forEach { rx ->
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(vertical = 4.dp)
                                .background(Color(0xFFF8FAFC), shape = RoundedCornerShape(8.dp))
                                .border(1.dp, BorderSlate, RoundedCornerShape(8.dp))
                                .padding(horizontal = 12.dp, vertical = 8.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.SpaceBetween
                        ) {
                            Column(modifier = Modifier.weight(1f)) {
                                Text(text = rx.medication, fontWeight = FontWeight.Bold, fontSize = 14.sp, color = TextDark)
                                Text(text = "${rx.dosage} • ${rx.frequency} • ${rx.duration}", fontSize = 12.sp, color = TextMuted)
                            }
                            IconButton(onClick = { onRemovePrescription(rx) }) {
                                Icon(Icons.Default.Delete, contentDescription = "Delete", tint = Color(0xFFEF4444), modifier = Modifier.size(18.dp))
                            }
                        }
                    }
                }
            }
        }

        // Laboratory Requests Builder Card
        Card(
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(16.dp),
            colors = CardDefaults.cardColors(containerColor = SurfaceWhite),
            elevation = CardDefaults.cardElevation(defaultElevation = 1.dp)
        ) {
            Column(modifier = Modifier.padding(16.dp)) {
                Text(text = "Laboratory Requests (${labRequests.size})", fontWeight = FontWeight.Bold, fontSize = 15.sp, color = TextDark)
                Spacer(modifier = Modifier.height(10.dp))

                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                    OutlinedTextField(
                        value = newLabName, onValueChange = onNewLabNameChange,
                        label = { Text("Test Name (e.g. CBC, Urinalysis)") },
                        modifier = Modifier.weight(2f),
                        singleLine = true,
                        shape = RoundedCornerShape(8.dp)
                    )

                    Button(
                        onClick = {
                            onNewLabPriorityChange(if (newLabPriority == "Routine") "Stat" else "Routine")
                        },
                        colors = ButtonDefaults.buttonColors(
                            containerColor = if (newLabPriority == "Stat") Color(0xFFEF4444) else Color(0xFFE2E8F0)
                        ),
                        shape = RoundedCornerShape(8.dp)
                    ) {
                        Text(
                            text = newLabPriority,
                            color = if (newLabPriority == "Stat") SurfaceWhite else TextDark,
                            fontWeight = FontWeight.Bold,
                            fontSize = 12.sp
                        )
                    }
                }

                Spacer(modifier = Modifier.height(8.dp))
                Button(
                    onClick = onAddLab,
                    shape = RoundedCornerShape(8.dp),
                    colors = ButtonDefaults.buttonColors(containerColor = Color(0xFF7E22CE)),
                    modifier = Modifier.align(Alignment.End)
                ) {
                    Icon(Icons.Default.Add, contentDescription = null, modifier = Modifier.size(16.dp))
                    Spacer(modifier = Modifier.width(4.dp))
                    Text("Order Lab Test")
                }

                // Lab Requests List
                if (labRequests.isNotEmpty()) {
                    Spacer(modifier = Modifier.height(12.dp))
                    HorizontalDivider(color = BorderSlate.copy(alpha = 0.5f))
                    Spacer(modifier = Modifier.height(8.dp))

                    labRequests.forEach { lab ->
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(vertical = 4.dp)
                                .background(Color(0xFFFAF5FF), shape = RoundedCornerShape(8.dp))
                                .border(1.dp, Color(0xFFE9D5FF), RoundedCornerShape(8.dp))
                                .padding(horizontal = 12.dp, vertical = 8.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.SpaceBetween
                        ) {
                            Column(modifier = Modifier.weight(1f)) {
                                Text(text = lab.name, fontWeight = FontWeight.Bold, fontSize = 14.sp, color = Color(0xFF581C87))
                                Text(text = "Priority: ${lab.priority}", fontSize = 12.sp, color = Color(0xFF7E22CE))
                            }
                            IconButton(onClick = { onRemoveLab(lab) }) {
                                Icon(Icons.Default.Delete, contentDescription = "Delete", tint = Color(0xFFEF4444), modifier = Modifier.size(18.dp))
                            }
                        }
                    }
                }
            }
        }

        // Navigation Buttons
        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            OutlinedButton(
                onClick = onBack,
                modifier = Modifier
                    .weight(1f)
                    .height(50.dp),
                shape = RoundedCornerShape(12.dp)
            ) {
                Text("Back")
            }

            Button(
                onClick = onProceed,
                modifier = Modifier
                    .weight(2f)
                    .height(50.dp),
                shape = RoundedCornerShape(12.dp),
                colors = ButtonDefaults.buttonColors(containerColor = PrimaryBlue)
            ) {
                Text("Proceed to Follow-up", fontWeight = FontWeight.Bold)
                Spacer(modifier = Modifier.width(6.dp))
                Icon(Icons.Default.ArrowForward, contentDescription = null, modifier = Modifier.size(16.dp))
            }
        }
    }
}

// -------------------------------------------------------------
// LEVEL 6: FOLLOW-UP & FINALIZE
// -------------------------------------------------------------
@Composable
private fun Step6FollowUpFinalize(
    patientName: String,
    finalDiagnosis: String,
    bp: String,
    hr: String,
    temp: String,
    prescriptions: List<PrescriptionItem>,
    labRequests: List<LabOrderItem>,
    followUpInterval: String,
    recoveredFollowUp: String?,
    followUpTime: String,
    onFollowUpTimeChange: (String) -> Unit,
    onFollowUpChange: (String) -> Unit,
    signatureDataUrl: String?,
    onOpenSignature: () -> Unit,
    isSubmitting: Boolean,
    onFinalize: () -> Unit,
    prescribingReview: @Composable () -> Unit,
    onBack: () -> Unit
) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp)
    ) {
        // Clinical Summary Review Card
        Card(
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(16.dp),
            colors = CardDefaults.cardColors(containerColor = SurfaceWhite),
            elevation = CardDefaults.cardElevation(defaultElevation = 1.dp)
        ) {
            Column(modifier = Modifier.padding(16.dp)) {
                Text(text = "Consultation Summary Review", fontWeight = FontWeight.Bold, fontSize = 15.sp, color = TextDark)
                Spacer(modifier = Modifier.height(10.dp))

                Text(text = "Patient: $patientName", fontSize = 14.sp, fontWeight = FontWeight.SemiBold, color = TextDark)
                Spacer(modifier = Modifier.height(4.dp))
                Text(text = "Diagnosis: ${finalDiagnosis.ifBlank { "Not specified" }}", fontSize = 14.sp, color = PrimaryBlue, fontWeight = FontWeight.Bold)

                if (bp.isNotBlank() || hr.isNotBlank() || temp.isNotBlank()) {
                    Spacer(modifier = Modifier.height(4.dp))
                    Text(text = "Vitals: BP $bp • HR $hr • Temp $temp", fontSize = 12.sp, color = TextMuted)
                }

                Spacer(modifier = Modifier.height(8.dp))
                HorizontalDivider(color = BorderSlate.copy(alpha = 0.5f))
                Spacer(modifier = Modifier.height(8.dp))

                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text(text = "Prescriptions:", fontSize = 13.sp, color = TextMuted)
                    Text(text = "${prescriptions.size} Item(s)", fontSize = 13.sp, fontWeight = FontWeight.Bold, color = TextDark)
                }
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text(text = "Laboratory Requests:", fontSize = 13.sp, color = TextMuted)
                    Text(text = "${labRequests.size} Test(s)", fontSize = 13.sp, fontWeight = FontWeight.Bold, color = TextDark)
                }
            }
        }

        // Follow-up Appointment Picker
        Card(
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(16.dp),
            colors = CardDefaults.cardColors(containerColor = SurfaceWhite),
            elevation = CardDefaults.cardElevation(defaultElevation = 1.dp)
        ) {
            Column(modifier = Modifier.padding(16.dp)) {
                recoveredFollowUp?.let { Text("Preserved follow-up booking: $it") }
                Text(text = "Schedule Follow-up Appointment", fontWeight = FontWeight.Bold, fontSize = 14.sp, color = TextDark)
                Spacer(modifier = Modifier.height(10.dp))

                if (followUpInterval != "None") OutlinedTextField(value = followUpTime, onValueChange = onFollowUpTimeChange,
                    label = { Text("Follow-up time HH:mm (Asia/Manila)") }, supportingText = { Text("Working hours and availability are checked when signing.") })
                val intervals = listOf("None", "1w", "2w", "1m", "3m")
                val intervalLabels = listOf("No Follow-up", "1 Week", "2 Weeks", "1 Month", "3 Months")

                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    intervals.forEachIndexed { idx, item ->
                        val selected = followUpInterval == item
                        Box(
                            modifier = Modifier
                                .weight(1f)
                                .clip(RoundedCornerShape(8.dp))
                                .background(if (selected) PrimaryBlue else Color(0xFFF1F5F9))
                                .clickable { onFollowUpChange(item) }
                                .padding(vertical = 8.dp),
                            contentAlignment = Alignment.Center
                        ) {
                            Text(
                                text = intervalLabels[idx],
                                fontSize = 11.sp,
                                fontWeight = if (selected) FontWeight.Bold else FontWeight.Medium,
                                color = if (selected) SurfaceWhite else TextDark
                            )
                        }
                    }
                }
            }
        }

        prescribingReview()

        // Digital Signature Card
        Card(
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(16.dp),
            colors = CardDefaults.cardColors(containerColor = SurfaceWhite),
            elevation = CardDefaults.cardElevation(defaultElevation = 1.dp)
        ) {
            Column(modifier = Modifier.padding(16.dp)) {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                    Text(text = "Doctor's Digital Signature", fontWeight = FontWeight.Bold, fontSize = 14.sp, color = TextDark)
                    Button(
                        onClick = onOpenSignature,
                        colors = ButtonDefaults.buttonColors(containerColor = Color(0xFFEFF6FF)),
                        shape = RoundedCornerShape(8.dp),
                        contentPadding = PaddingValues(horizontal = 12.dp, vertical = 6.dp)
                    ) {
                        Icon(Icons.Default.Draw, contentDescription = null, tint = PrimaryBlue, modifier = Modifier.size(16.dp))
                        Spacer(modifier = Modifier.width(4.dp))
                        Text(text = if (signatureDataUrl != null) "Re-sign" else "Sign", fontSize = 12.sp, color = PrimaryBlue, fontWeight = FontWeight.Bold)
                    }
                }

                Spacer(modifier = Modifier.height(8.dp))

                if (signatureDataUrl != null) {
                    Box(
                        modifier = Modifier
                            .fillMaxWidth()
                            .height(60.dp)
                            .background(Color(0xFFF8FAFC), shape = RoundedCornerShape(8.dp))
                            .border(1.dp, Color(0xFF86EFAC), RoundedCornerShape(8.dp)),
                        contentAlignment = Alignment.Center
                    ) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Icon(Icons.Default.CheckCircle, contentDescription = null, tint = Color(0xFF16A34A), modifier = Modifier.size(18.dp))
                            Spacer(modifier = Modifier.width(6.dp))
                            Text(text = "Digital Signature Captured & Verified", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = Color(0xFF15803D))
                        }
                    }
                } else {
                    Text(text = "Digital signature optional. Tap 'Sign' to attach signature to orders.", fontSize = 12.sp, color = TextMuted)
                }
            }
        }

        Spacer(modifier = Modifier.height(8.dp))

        // Finalize Button & Back Button
        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            OutlinedButton(
                onClick = onBack,
                modifier = Modifier
                    .weight(1f)
                    .height(52.dp),
                shape = RoundedCornerShape(12.dp)
            ) {
                Text("Back")
            }

            Button(
                onClick = onFinalize,
                modifier = Modifier
                    .weight(2f)
                    .height(52.dp),
                shape = RoundedCornerShape(12.dp),
                colors = ButtonDefaults.buttonColors(containerColor = PrimaryBlue),
                enabled = !isSubmitting
            ) {
                if (isSubmitting) {
                    CircularProgressIndicator(color = SurfaceWhite, modifier = Modifier.size(20.dp))
                } else {
                    Icon(Icons.Default.CheckCircle, contentDescription = null, modifier = Modifier.size(18.dp))
                    Spacer(modifier = Modifier.width(8.dp))
                    Text(text = "Finalize Consultation", fontWeight = FontWeight.Bold, fontSize = 15.sp)
                }
            }
        }
    }
}

@Composable
private fun Phase3ClinicalInputs(spo2: String, onSpo2Change: (String) -> Unit, values: Map<String, Any?>, onChange: (Map<String, Any?>) -> Unit) {
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Text("Current clinical inputs (unrecorded values remain unknown)", fontWeight = FontWeight.Bold)
        OutlinedTextField(value = spo2, onValueChange = onSpo2Change, label = { Text("SpO2 (%)") })
        OutlinedTextField(value = values["rr"]?.toString().orEmpty(), onValueChange = { onChange(values + ("rr" to it)) }, label = { Text("Respiratory rate (breaths/min)") })
        Phase3Choice("Supplemental oxygen", values["supplementalOxygen"], listOf("Unrecorded" to null, "Air" to false, "Oxygen" to true)) { onChange(values + ("supplementalOxygen" to it)) }
        Phase3Choice("Consciousness (ACVPU)", values["consciousness"], listOf("Unrecorded" to null, "Alert" to "A", "New confusion" to "C", "Voice" to "V", "Pain" to "P", "Unresponsive" to "U")) {
            onChange(values + ("consciousness" to it) + ("mentalStatus" to (if (it == null) null else it != "A")))
        }
        Phase3Choice("SpO2 scale", values["spo2Scale"], listOf("Unrecorded" to null, "Scale 1" to 1, "Scale 2" to 2)) { onChange(values + ("spo2Scale" to it)) }
        if (values["spo2Scale"] == 2) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Checkbox(checked = values["hypercapnicRespiratoryFailure"] == true, onCheckedChange = { onChange(values + ("hypercapnicRespiratoryFailure" to it)) })
                Text("Confirmed hypercapnic respiratory failure")
            }
            Row(verticalAlignment = Alignment.CenterVertically) {
                Checkbox(checked = values["scale2Authorized"] == true, onCheckedChange = { onChange(values + ("scale2Authorized" to it)) })
                Text("Qualified clinician authorized scale 2")
            }
        }
        Phase3Choice("Pregnancy status", values["isPregnant"], listOf("Unrecorded" to null, "No" to false, "Yes" to true)) { onChange(values + ("isPregnant" to it)) }
        Text("PCE is a historical reference. Current lipid guidance uses PREVENT-ASCVD, which is not implemented here. Complete advanced clinical inputs in the web consultation.", fontSize = 12.sp)
    }
}

@Composable
private fun Phase3Choice(label: String, value: Any?, choices: List<Pair<String, Any?>>, change: (Any?) -> Unit) {
    Text(label)
    Row(modifier = Modifier.horizontalScroll(rememberScrollState())) {
        choices.forEach { (name, choice) ->
            TextButton(onClick = { change(choice) }) { Text(if (value == choice) "[$name]" else name) }
        }
    }
}
