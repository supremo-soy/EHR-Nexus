package com.example.ehrnexus.ui.screens.doctor

import com.example.ehrnexus.ui.theme.Tone

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.rememberLazyListState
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
import com.example.ehrnexus.data.model.*
import com.example.ehrnexus.ui.components.NativeAppBar
import com.example.ehrnexus.ui.components.SignatureDialog
import com.example.ehrnexus.ui.state.WorkspaceEditorState
import com.google.gson.*

// Visual colors matching frontend web
private val WebBlue: Color @androidx.compose.runtime.Composable @androidx.compose.runtime.ReadOnlyComposable get() = Tone.accent
private val WebBlueLight: Color @androidx.compose.runtime.Composable @androidx.compose.runtime.ReadOnlyComposable get() = Tone.infoContainer
private val WebBlueBorder: Color @androidx.compose.runtime.Composable @androidx.compose.runtime.ReadOnlyComposable get() = Tone.infoBorder
private val WebEmerald: Color @androidx.compose.runtime.Composable @androidx.compose.runtime.ReadOnlyComposable get() = Tone.success
private val WebEmeraldLight: Color @androidx.compose.runtime.Composable @androidx.compose.runtime.ReadOnlyComposable get() = Tone.successContainer
private val WebAmber: Color @androidx.compose.runtime.Composable @androidx.compose.runtime.ReadOnlyComposable get() = Tone.muted
private val WebAmberLight: Color @androidx.compose.runtime.Composable @androidx.compose.runtime.ReadOnlyComposable get() = Tone.sunken
private val WebPurple: Color @androidx.compose.runtime.Composable @androidx.compose.runtime.ReadOnlyComposable get() = Tone.violet
private val WebPurpleLight: Color @androidx.compose.runtime.Composable @androidx.compose.runtime.ReadOnlyComposable get() = Tone.violetContainer
private val WebRose: Color @androidx.compose.runtime.Composable @androidx.compose.runtime.ReadOnlyComposable get() = Tone.problem
private val WebRoseLight: Color @androidx.compose.runtime.Composable @androidx.compose.runtime.ReadOnlyComposable get() = Tone.problemContainer
private val CardBorder: Color @androidx.compose.runtime.Composable @androidx.compose.runtime.ReadOnlyComposable get() = Tone.line
private val SlateText: Color @androidx.compose.runtime.Composable @androidx.compose.runtime.ReadOnlyComposable get() = Tone.ink
private val SlateMuted: Color @androidx.compose.runtime.Composable @androidx.compose.runtime.ReadOnlyComposable get() = Tone.muted

private val workspaceSteps = linkedMapOf(
    "Overview" to "Overview",
    "Notes" to "Clinical Notes (S&O)",
    "AI support" to "AI support (optional)",
    "Assessment" to "Assessment & Plan",
    "Rx & labs" to "Rx prescriptions & labs",
    "Summary" to "Summary",
    "Follow-up" to "Follow-up & finalization"
)

private val booleanOptions = listOf(
    "Unchanged" to null,
    "Unknown" to JsonNull.INSTANCE,
    "No" to JsonPrimitive(false),
    "Yes" to JsonPrimitive(true)
)

@Composable
private fun WorkspaceDisclosure(title: String, content: @Composable ColumnScope.() -> Unit) {
    var expanded by remember { mutableStateOf(false) }
    OutlinedButton(
        onClick = { expanded = !expanded },
        shape = RoundedCornerShape(12.dp),
        border = BorderStroke(1.dp, CardBorder),
        colors = ButtonDefaults.outlinedButtonColors(containerColor = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.25f)),
        contentPadding = PaddingValues(14.dp),
        modifier = Modifier.fillMaxWidth().heightIn(min = 50.dp)
    ) {
        Text(title, Modifier.weight(1f), style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.SemiBold)
        Icon(if (expanded) Icons.Default.ExpandLess else Icons.Default.ExpandMore, if (expanded) "Collapse $title" else "Expand $title")
    }
    if (expanded) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(vertical = 4.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
            content = content
        )
    }
}

@Composable
private fun WorkspaceChoice(
    model: WorkspaceEditorState,
    key: String,
    label: String,
    options: List<Pair<String, JsonElement?>>
) {
    val current = model.form[key]
    val selected = options.firstOrNull { (_, value) -> if (value == null) current == null else current == value }?.first ?: "Stored value needs review"
    DoctorChoices(label, selected, options.map { it.first }, model.editable) { name ->
        model.set(key, options.first { it.first == name }.second)
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ConsultationScreen(
    patientId: String,
    appointmentId: String? = null,
    patientName: String,
    onBack: () -> Unit,
    onConsultationComplete: () -> Unit,
    onDiagnostics: () -> Unit = {}
) {
    val store = doctorStore() ?: return
    val context = LocalContext.current
    val model = doctorModel(store, "workspace:$patientId:${appointmentId.orEmpty()}") {
        WorkspaceEditorState(store, RetrofitClient.getInstance(context).getApiService(), patientId, appointmentId)
    }
    if (!model.current()) return

    var confirm by remember { mutableStateOf<String?>(null) }
    var leave by remember { mutableStateOf(false) }
    var leaveAfterSave by remember { mutableStateOf(false) }
    var showServer by remember { mutableStateOf(false) }
    var labEditor by remember { mutableStateOf(false) }
    var labIndex by remember { mutableStateOf<Int?>(null) }
    var previewRx by remember { mutableStateOf(false) }

    val scrollState = rememberLazyListState()
    LaunchedEffect(model.step) {
        scrollState.scrollToItem(0)
        if (model.step == "Follow-up" && model.report == null && !model.busy && runCatching { WorkspaceDraft.medications(model.form).size() > 0 }.getOrDefault(false)) {
            model.review()
        }
    }
    LaunchedEffect(model) { model.start() }
    LaunchedEffect(model.busy) {
        if (leaveAfterSave && !model.busy) {
            leaveAfterSave = false
            if (!model.dirty && model.pending == null && model.ready) onBack()
        }
    }
    LaunchedEffect(model.confirmed) {
        if (model.confirmed != null) {
            onConsultationComplete()
        }
    }
    BackHandler(model.dirty || model.pending != null) { leave = true }

    val issues = runCatching { WorkspaceDraft.issuesWithContext(model.form, model.patient) }
        .getOrElse { listOf("Stored draft structure needs clinical review before signing.") }

    // Dynamic completed steps indicator
    val completedSteps = remember(model.form, issues) {
        val completed = mutableSetOf<String>()
        if (model.historyLoaded || model.visits.isNotEmpty()) completed.add("Overview")
        val s = WorkspaceDraft.value(model.form, "subjective")
        val o = WorkspaceDraft.value(model.form, "objective")
        if (s.isNotBlank() && o.isNotBlank()) completed.add("Notes")
        val a = WorkspaceDraft.value(model.form, "assessment")
        val p = WorkspaceDraft.value(model.form, "plan")
        val d = WorkspaceDraft.value(model.form, "finalDiagnosis")
        if (a.isNotBlank() && p.isNotBlank() && d.isNotBlank()) completed.add("Assessment")
        val meds = model.form["ordersMeds"]?.takeIf { it.isJsonArray }?.asJsonArray
        val labs = model.form["ordersLabs"]?.takeIf { it.isJsonArray }?.asJsonArray
        if ((meds != null && meds.size() > 0) || (labs != null && labs.size() > 0)) completed.add("Rx & labs")
        if (issues.isEmpty() && a.isNotBlank() && p.isNotBlank() && d.isNotBlank()) completed.add("Summary")
        completed
    }

    val activeDraft = remember(model.form) {
        listOf("subjective", "objective", "assessment", "plan", "finalDiagnosis").any {
            WorkspaceDraft.value(model.form, it).isNotBlank()
        }
    }

    // Step navigation mapping
    val nextStep = when (model.step) {
        "Overview" -> "Notes"
        "Notes" -> "AI support"
        "AI support" -> "Assessment"
        "Assessment" -> "Rx & labs"
        "Rx & labs" -> "Summary"
        "Summary" -> "Follow-up"
        else -> null
    }
    val previousStep = when (model.step) {
        "Notes" -> "Overview"
        "AI support" -> "Notes"
        "Assessment" -> "AI support"
        "Rx & labs" -> "Assessment"
        "Summary" -> "Rx & labs"
        "Follow-up" -> "Summary"
        else -> null
    }

    val slotReady = WorkspaceDraft.value(model.form, "followUpInterval").isBlank() ||
            (model.followSlotKey == WorkspaceDraft.value(model.form, "followUpDate") &&
                    WorkspaceDraft.value(model.form, "followUpTime") in model.followSlots)

    Scaffold(
        containerColor = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.2f),
        topBar = {
            Surface(shadowElevation = 2.dp) {
                Column {
                    NativeAppBar(
                        title = patientName,
                        onBack = {
                            if (model.dirty || model.pending != null) leave = true else onBack()
                        },
                        actions = {
                            OutlinedButton(
                                onClick = { model.save() },
                                enabled = !model.busy,
                                shape = RoundedCornerShape(10.dp),
                                contentPadding = PaddingValues(horizontal = 12.dp, vertical = 4.dp),
                                colors = ButtonDefaults.outlinedButtonColors(
                                    containerColor = if (model.dirty) WebBlueLight else MaterialTheme.colorScheme.surface,
                                    contentColor = if (model.dirty) WebBlue else SlateMuted
                                ),
                                border = BorderStroke(1.dp, if (model.dirty) WebBlue else CardBorder),
                                modifier = Modifier.padding(end = 6.dp)
                            ) {
                                Icon(Icons.Default.Save, contentDescription = null, modifier = Modifier.size(15.dp), tint = if (model.dirty) WebBlue else SlateMuted)
                                Spacer(Modifier.width(4.dp))
                                Text(
                                    text = if (model.busy) "Saving…" else if (model.dirty) "Save" else "Saved",
                                    fontSize = 12.sp,
                                    fontWeight = FontWeight.SemiBold,
                                    color = if (model.dirty) WebBlue else SlateMuted
                                )
                            }
                        }
                    )
                    // Horizontal 7-step tabs
                    ConsultationStepTabs(
                        currentStepKey = model.step,
                        completedSteps = completedSteps,
                        onStepClick = { stepKey ->
                            if (!model.busy) model.navigate(stepKey)
                        }
                    )
                }
            }
        },
        bottomBar = {
            ConsultationNavigationFooter(
                onBack = if (previousStep != null) ({ model.navigate(previousStep) }) else null,
                backLabel = if (model.step == "Follow-up") "Back to summary" else "Back",
                onContinue = when {
                    model.step == "Follow-up" -> ({ confirm = "sign" })
                    nextStep != null -> ({ model.navigate(nextStep) })
                    else -> null
                },
                continueLabel = when (model.step) {
                    "Overview" -> if (activeDraft) "Continue notes" else "Begin visit"
                    "Notes" -> "To AI Support"
                    "AI support" -> "To Assessment"
                    "Assessment" -> "To Orders & Labs"
                    "Rx & labs" -> "To Summary"
                    "Summary" -> "To Follow-up"
                    "Follow-up" -> "Complete Session & Finalize"
                    else -> "Continue"
                },
                continueEnabled = when (model.step) {
                    "Summary" -> issues.isEmpty()
                    "Follow-up" -> model.editable && issues.isEmpty() && model.reviewReady && slotReady
                    else -> !model.busy
                },
                isFinalStep = model.step == "Follow-up",
                isBusy = model.busy
            )
        }
    ) { padding ->
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .imePadding(),
            state = scrollState,
            contentPadding = PaddingValues(16.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            // Step Header & Intro
            item {
                ConsultationIntro(
                    step = model.step,
                    index = consultationStepsList.indexOfFirst { it.key == model.step }.coerceAtLeast(0)
                )
            }

            // Workflow status & Server draft notifications (if any)
            if (model.busy || model.message != null || model.recoverable != null || model.pending != null || model.confirmed != null) {
                item {
                    ConsultationPanel {
                        WorkflowStatus(model.busy, model.message)
                        if (!model.initializedComplete) {
                            OutlinedButton(onClick = { model.load() }, enabled = !model.busy) {
                                Text("Retry loading patient and signing recovery")
                            }
                        }
                        if (model.recoveryBlocked) {
                            Text(
                                "Local signing recovery could not be read safely. Review the private server draft before creating any replacement request.",
                                color = MaterialTheme.colorScheme.error
                            )
                        }
                        if (model.recoverable != null) {
                            Surface(
                                shape = RoundedCornerShape(10.dp),
                                color = WebAmberLight,
                                border = BorderStroke(1.dp, WebAmber.copy(alpha = 0.4f)),
                                modifier = Modifier.fillMaxWidth()
                            ) {
                                Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                    Text(
                                        "A private ${model.recoverable?.text("draftOrigin") ?: "server"} draft is available (Saved: ${model.savedAt ?: "time not recorded"}).",
                                        style = MaterialTheme.typography.bodySmall,
                                        fontWeight = FontWeight.SemiBold,
                                        color = WebAmber
                                    )
                                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                        TextButton(onClick = { showServer = true }) { Text("Review") }
                                        OutlinedButton(
                                            onClick = { confirm = "restore" },
                                            enabled = !model.busy && model.pending == null && !model.recoveryBlocked
                                        ) { Text("Restore") }
                                        TextButton(
                                            onClick = { confirm = "discard" },
                                            enabled = !model.busy && model.pending == null && !model.recoveryBlocked && model.recoverable?.has("completionCommand") != true
                                        ) { Text("Discard") }
                                    }
                                }
                            }
                        }
                        if (model.pending != null) {
                            Surface(
                                shape = RoundedCornerShape(10.dp),
                                color = WebAmberLight,
                                border = BorderStroke(1.dp, WebAmber.copy(alpha = 0.4f)),
                                modifier = Modifier.fillMaxWidth()
                            ) {
                                Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                    Text(
                                        "A signing request is pending. Its exact inputs are locked; do not create a second request.",
                                        style = MaterialTheme.typography.bodySmall,
                                        fontWeight = FontWeight.Bold,
                                        color = WebAmber
                                    )
                                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                        OutlinedButton(onClick = { model.check() }, enabled = !model.busy && model.initializedComplete) {
                                            Text("Check status")
                                        }
                                        TextButton(onClick = { model.preservePending() }, enabled = !model.busy && model.initializedComplete) {
                                            Text("Reconcile")
                                        }
                                        Button(
                                            onClick = { model.sign() },
                                            enabled = !model.busy && model.confirmed == null && model.ready && model.recoverable == null
                                        ) {
                                            Text("Retry unchanged request")
                                        }
                                    }
                                }
                            }
                        }
                        if (model.confirmed != null) {
                            Surface(
                                shape = RoundedCornerShape(12.dp),
                                color = WebEmeraldLight,
                                border = BorderStroke(1.dp, WebEmerald.copy(alpha = 0.4f)),
                                modifier = Modifier.fillMaxWidth()
                            ) {
                                Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                        Icon(Icons.Default.CheckCircle, null, tint = WebEmerald, modifier = Modifier.size(24.dp))
                                        Text("Encounter signing confirmed", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold, color = WebEmerald)
                                    }
                                    RecordFields(model.confirmed!!, listOf("consultationId", "orderIds", "followUpId", "documentStatus", "revision"))
                                    Button(
                                        onClick = onConsultationComplete,
                                        colors = ButtonDefaults.buttonColors(containerColor = WebEmerald),
                                        modifier = Modifier.fillMaxWidth()
                                    ) {
                                        Text("Done", fontWeight = FontWeight.Bold)
                                    }
                                }
                            }
                        }
                    }
                }
            }

            // -----------------------------------------------------------------
            // STEP 1: OVERVIEW (Matching WorkspaceOverview.jsx)
            // -----------------------------------------------------------------
            if (model.step == "Overview") {
                // 2 Context Cards: Allergy History & Recorded Problems
                item {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(12.dp)
                    ) {
                        // Allergy History Card
                        Card(
                            modifier = Modifier.weight(1f),
                            shape = RoundedCornerShape(16.dp),
                            colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
                            border = BorderStroke(1.dp, CardBorder)
                        ) {
                            Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                    Text("Allergy history", style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                                }
                                val allergies = model.patient?.let { recordDisplayText(it.get("allergies")) }.orEmpty()
                                Text(
                                    text = if (allergies.isNotBlank()) allergies else "No known allergies",
                                    style = MaterialTheme.typography.bodySmall,
                                    color = if (allergies.isNotBlank()) SlateText else SlateMuted
                                )
                                Text(
                                    "Confirm the recorded history in Clinical notes.",
                                    fontSize = 10.sp,
                                    color = SlateMuted
                                )
                            }
                        }

                        // Recorded Problems Card
                        Card(
                            modifier = Modifier.weight(1f),
                            shape = RoundedCornerShape(16.dp),
                            colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
                            border = BorderStroke(1.dp, CardBorder)
                        ) {
                            Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                    Text("Recorded problems", style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                                }
                                val problems = model.patient?.let { recordDisplayText(it.get("activeProblems")) }.orEmpty()
                                Text(
                                    text = if (problems.isNotBlank()) problems else "No problem entries recorded.",
                                    style = MaterialTheme.typography.bodySmall,
                                    color = if (problems.isNotBlank()) SlateText else SlateMuted
                                )
                            }
                        }
                    }
                }

                // Expandable Patient Medical Background
                item {
                    WorkspaceDisclosure("Patient medical background & vitals context") {
                        model.patient?.let { patient ->
                            RecordFields(patient, listOf("sexAtBirth", "allergyStatus", "allergyDetails", "chronicConditions", "medicalHistory"))
                            HorizontalDivider(color = CardBorder.copy(alpha = 0.5f))
                            Text("Previous recorded vitals context", style = MaterialTheme.typography.labelMedium, fontWeight = FontWeight.SemiBold)
                            Text(recordDisplayText(patient["vitals"]), style = MaterialTheme.typography.bodySmall, color = SlateMuted)
                        }
                    }
                }

                // Clinical History Section
                item {
                    Card(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(16.dp),
                        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
                        border = BorderStroke(1.dp, CardBorder)
                    ) {
                        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.SpaceBetween
                            ) {
                                Row(
                                    modifier = Modifier.weight(1f),
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                                ) {
                                    Icon(Icons.Default.CalendarToday, null, tint = WebBlue, modifier = Modifier.size(20.dp))
                                    Column {
                                        Text("Clinical History", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                                        Text("Signed consultations with doctor & clinic date", style = MaterialTheme.typography.bodySmall, color = SlateMuted)
                                    }
                                }
                                Surface(
                                    onClick = { model.history() },
                                    enabled = !model.busy,
                                    shape = RoundedCornerShape(8.dp),
                                    border = BorderStroke(1.dp, CardBorder),
                                    color = MaterialTheme.colorScheme.surface,
                                    modifier = Modifier.size(36.dp)
                                ) {
                                    Box(contentAlignment = Alignment.Center) {
                                        Icon(
                                            imageVector = Icons.Default.Refresh,
                                            contentDescription = "Refresh history",
                                            tint = WebBlue,
                                            modifier = Modifier.size(18.dp)
                                        )
                                    }
                                }
                            }

                            if (model.historyLoaded && model.visits.isEmpty()) {
                                Surface(
                                    shape = RoundedCornerShape(10.dp),
                                    color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.3f),
                                    modifier = Modifier.fillMaxWidth()
                                ) {
                                    Text(
                                        "No signed consultation history is available.",
                                        style = MaterialTheme.typography.bodySmall,
                                        color = SlateMuted,
                                        modifier = Modifier.padding(16.dp)
                                    )
                                }
                            }

                            model.visits.filter { it.status == "Finalized" || it.finalizedAt != null }.forEach { visit ->
                                Surface(
                                    shape = RoundedCornerShape(12.dp),
                                    color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.25f),
                                    border = BorderStroke(1.dp, CardBorder),
                                    modifier = Modifier.fillMaxWidth()
                                ) {
                                    Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                                        Row(
                                            modifier = Modifier.fillMaxWidth(),
                                            horizontalArrangement = Arrangement.SpaceBetween,
                                            verticalAlignment = Alignment.CenterVertically
                                        ) {
                                            Text(
                                                text = visit.displayDate.ifBlank { "Date not recorded" },
                                                style = MaterialTheme.typography.labelSmall,
                                                fontWeight = FontWeight.Bold,
                                                color = WebBlue
                                            )
                                            Text(
                                                text = visit.doctorName ?: "Doctor not recorded",
                                                style = MaterialTheme.typography.labelSmall,
                                                color = SlateMuted
                                            )
                                        }
                                        Text(
                                            text = visit.finalDiagnosis ?: "Signed consultation",
                                            style = MaterialTheme.typography.titleSmall,
                                            fontWeight = FontWeight.SemiBold
                                        )
                                        WorkspaceDisclosure("View recorded notes & measurements") {
                                            Text("SOAP: ${recordDisplayText(com.google.gson.Gson().toJsonTree(visit.soap))}", style = MaterialTheme.typography.bodySmall)
                                            Text("Measurements: ${recordDisplayText(com.google.gson.Gson().toJsonTree(visit.clinicalSnapshot))}", style = MaterialTheme.typography.bodySmall)
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }

            // -----------------------------------------------------------------
            // STEP 2: CLINICAL NOTES (S&O) (Matching WorkspaceConsultation.jsx)
            // -----------------------------------------------------------------
            if (model.step == "Notes") {
                // Vitals & Measurements Grid with auto BMI calculation
                item {
                    val bp = WorkspaceDraft.value(model.form, "bp")
                    val hr = WorkspaceDraft.value(model.form, "hr")
                    val temp = WorkspaceDraft.value(model.form, "temp")
                    val tempUnit = WorkspaceDraft.value(model.form, "temperatureUnit").ifBlank { "C" }
                    val weight = WorkspaceDraft.value(model.form, "weight")
                    val height = WorkspaceDraft.value(model.form, "height")

                    VitalsMeasurementGrid(
                        bp = bp,
                        onBpChange = { model.text("bp", it) },
                        hr = hr,
                        onHrChange = { model.text("hr", it) },
                        temp = temp,
                        onTempChange = { model.text("temp", it) },
                        tempUnit = tempUnit,
                        onTempUnitChange = { model.set("temperatureUnit", JsonPrimitive(it)) },
                        weight = weight,
                        onWeightChange = { model.text("weight", it) },
                        height = height,
                        onHeightChange = { model.text("height", it) },
                        enabled = model.editable
                    )
                }

                // Expandable Additional Assessment (RR, SpO2, AVPU, etc.)
                item {
                    WorkspaceDisclosure("Additional clinical measurements (optional)") {
                        listOf("rr" to "Respiratory rate (breaths/min)", "spo2" to "SpO2 (%)").forEach { (key, label) ->
                            WorkflowField(label, WorkspaceDraft.value(model.form, key), 100, model.editable, numeric = true) { model.text(key, it) }
                        }
                        WorkspaceChoice(
                            model, "supplementalOxygen", "Supplemental oxygen",
                            listOf("Not recorded" to null, "Air" to JsonPrimitive(false), "Supplemental oxygen" to JsonPrimitive(true))
                        )
                        WorkspaceChoice(
                            model, "consciousness", "Consciousness",
                            listOf("Not recorded" to null) + listOf("A", "C", "V", "P", "U").map { it to JsonPrimitive(it) }
                        )
                        WorkspaceChoice(
                            model, "spo2Scale", "SpO2 scale",
                            listOf("Not recorded" to null, "Scale 1" to JsonPrimitive(1), "Scale 2" to JsonPrimitive(2))
                        )
                        if (WorkspaceDraft.value(model.form, "spo2Scale") == "2") {
                            WorkspaceChoice(model, "hypercapnicRespiratoryFailure", "Confirmed hypercapnic failure", booleanOptions)
                            WorkspaceChoice(model, "scale2Authorized", "Qualified clinician authorizes scale 2", booleanOptions)
                        }
                        WorkspaceChoice(
                            model, "sexAtBirth", "Recorded sex at birth",
                            listOf("Unchanged" to null) + listOf("unknown", "female", "male", "other").map { it to JsonPrimitive(it) }
                        )
                        WorkspaceChoice(model, "isPregnant", "Pregnancy status", booleanOptions)
                    }
                }

                // Expandable Cardiovascular Risk Inputs
                item {
                    WorkspaceDisclosure("Cardiovascular risk inputs (optional)") {
                        Text("Cardiovascular context — unknown is not No", style = MaterialTheme.typography.bodySmall, color = SlateMuted)
                        listOf("isSmoker" to "Current smoker", "hasDiabetes" to "Documented diabetes", "onBpMeds" to "On BP meds", "hasASCVD" to "Has ASCVD").forEach { (key, label) ->
                            val current = (WorkspaceDraft.withPatientContext(model.form, model.patient)["cardiovascularInputs"] ?: model.patient?.get("cardiovascularInputs"))?.takeIf { it.isJsonObject }?.asJsonObject
                            val selected = when (current?.get(key)?.takeIf { it.isJsonPrimitive && it.asJsonPrimitive.isBoolean }?.asBoolean) {
                                true -> "Yes"
                                false -> "No"
                                else -> "Unknown"
                            }
                            DoctorChoices(label, selected, listOf("Unknown", "No", "Yes"), model.editable) { choice ->
                                val updated = current?.deepCopy() ?: JsonObject()
                                updated.add(key, if (choice == "Unknown") JsonNull.INSTANCE else JsonPrimitive(choice == "Yes"))
                                model.set("cardiovascularInputs", updated)
                            }
                        }
                    }
                }

                // Expandable Allergy Review
                item {
                    WorkspaceDisclosure("Allergy review & problem list") {
                        WorkflowField("Allergy substances (comma-separated)", WorkspaceDraft.value(model.form, "allergies"), 4000, model.editable) { model.text("allergies", it) }
                        WorkspaceChoice(
                            model, "allergyStatus", "Allergy history status",
                            listOf("Unchanged" to null) + listOf("unknown", "known", "none-known").map { it to JsonPrimitive(it) }
                        )
                        val reactions = if (model.form.has("allergyDetails")) model.form["allergyDetails"] else model.patient?.get("allergyDetails")
                        reactions?.takeIf { it.isJsonArray }?.asJsonArray?.forEachIndexed { index, reaction ->
                            Text(recordDisplayText(reaction), style = MaterialTheme.typography.bodySmall)
                            TextButton(onClick = { model.removeAllergy(index) }, enabled = model.editable) { Text("Remove reaction ${index + 1}") }
                        }
                        WorkflowField("Add allergy substance", model.allergySubstance, 2000, model.editable) { model.allergySubstance = it }
                        WorkflowField("Observed reaction", model.allergyReaction, 2000, model.editable) { model.allergyReaction = it }
                        DoctorChoices("Reaction severity", model.allergySeverity, listOf("unknown", "mild", "moderate", "severe"), model.editable) { model.allergySeverity = it }
                        OutlinedButton(onClick = { model.addAllergy() }, enabled = model.editable && model.allergySubstance.trim().isNotEmpty()) {
                            Text("Add reviewed reaction")
                        }
                        WorkflowField("Current active problems (comma-separated)", WorkspaceDraft.value(model.form, "problems"), 4000, model.editable) { model.text("problems", it) }
                    }
                }

                // Expandable Patient Laboratory Findings & OCR Biomarkers
                item {
                    WorkspaceDisclosure("Patient Laboratory Findings & OCR Biomarkers") {
                        // Stacked full-width actions: side by side they squeeze each other on a phone.
                        Column(modifier = Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            OutlinedButton(onClick = { model.laboratory() }, enabled = !model.busy, modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)) {
                                Icon(Icons.Default.Refresh, null, modifier = Modifier.size(16.dp))
                                Spacer(Modifier.width(6.dp))
                                Text(if (model.labsLoaded) "Refresh labs" else "Load laboratory findings", maxLines = 1)
                            }
                            if (model.labReports.isNotEmpty()) {
                                Button(
                                    onClick = { model.insertLabs(model.labReports) },
                                    enabled = model.editable,
                                    colors = ButtonDefaults.buttonColors(containerColor = WebBlue),
                                    modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)
                                ) {
                                    Icon(Icons.Default.Add, null, modifier = Modifier.size(16.dp))
                                    Spacer(Modifier.width(6.dp))
                                    Text("Insert all into Objective (${model.labReports.size})", maxLines = 1)
                                }
                            }
                        }

                        if (model.labsLoaded && model.labReports.isEmpty()) {
                            Text("No laboratory reports recorded.", style = MaterialTheme.typography.bodySmall, color = SlateMuted)
                        }

                        model.labReports.forEach { row ->
                            Card(
                                modifier = Modifier.fillMaxWidth(),
                                shape = RoundedCornerShape(10.dp),
                                colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
                                border = BorderStroke(1.dp, CardBorder)
                            ) {
                                Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                                    Row(
                                        modifier = Modifier.fillMaxWidth(),
                                        horizontalArrangement = Arrangement.SpaceBetween,
                                        verticalAlignment = Alignment.CenterVertically
                                    ) {
                                        Text(row.text("test") ?: "Laboratory report", style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                                        TextButton(onClick = { model.insertLabs(listOf(row)) }, enabled = model.editable) {
                                            Text("Insert into Objective", fontSize = 12.sp)
                                        }
                                    }
                                    Text(recordDisplayText(row), style = MaterialTheme.typography.bodySmall, color = SlateMuted)
                                }
                            }
                        }
                    }
                }

                // Subjective [S] Note Card
                item {
                    NoteSectionCard(
                        badgeLetter = "S",
                        badgeColor = WebBlue,
                        title = "SUBJECTIVE / SYMPTOMS",
                        subtitle = "Patient chief complaints, history of present illness, and review of systems."
                    ) {
                        MacroChipsRow(
                            macros = listOf(".ros", ".htn", ".dm"),
                            enabled = model.editable,
                            onMacroClick = { macro ->
                                val existing = WorkspaceDraft.value(model.form, "subjective")
                                val macroText = workspaceMacros[macro].orEmpty()
                                val updated = if (existing.isNotBlank()) "$existing<br/>$macroText" else macroText
                                model.text("subjective", updated)
                            }
                        )
                        WorkspaceNoteEditor(
                            label = "Subjective notes",
                            value = WorkspaceDraft.value(model.form, "subjective"),
                            enabled = model.editable,
                            macros = emptyList()
                        ) { model.text("subjective", it) }
                    }
                }

                // Objective [O] Note Card
                item {
                    NoteSectionCard(
                        badgeLetter = "O",
                        badgeColor = Tone.teal, // Teal
                        title = "OBJECTIVE / EXAMINATION",
                        subtitle = "Physical exam findings, vital sign observations, and diagnostic data."
                    ) {
                        MacroChipsRow(
                            macros = listOf(".normal", ".exam", ".resp", ".cardio"),
                            enabled = model.editable,
                            onMacroClick = { macro ->
                                val existing = WorkspaceDraft.value(model.form, "objective")
                                val macroText = workspaceMacros[macro].orEmpty()
                                val updated = if (existing.isNotBlank()) "$existing<br/>$macroText" else macroText
                                model.text("objective", updated)
                            }
                        )
                        WorkspaceNoteEditor(
                            label = "Objective notes",
                            value = WorkspaceDraft.value(model.form, "objective"),
                            enabled = model.editable,
                            macros = emptyList()
                        ) { model.text("objective", it) }
                    }
                }
            }

            // -----------------------------------------------------------------
            // STEP 3: AI SUPPORT (Matching DiagnosticEngine.jsx)
            // -----------------------------------------------------------------
            if (model.step == "AI support") {
                item {
                    // Clinical Support Notice Banner
                    Surface(
                        shape = RoundedCornerShape(12.dp),
                        color = WebBlueLight,
                        border = BorderStroke(1.dp, WebBlueBorder),
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Row(
                            modifier = Modifier.padding(14.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(10.dp)
                        ) {
                            Icon(Icons.Default.Psychology, null, tint = WebBlue, modifier = Modifier.size(24.dp))
                            Text(
                                "AI support is optional. Clinical notes, prescribing review and signing can proceed without AI. No suggestion is automatically a diagnosis or prescription.",
                                style = MaterialTheme.typography.bodySmall,
                                color = SlateText
                            )
                        }
                    }
                }

                item {
                    if (model.initializedComplete && model.pending == null) {
                        model.patient?.recordId()?.let { id ->
                            DiagnosticAnalysisPanel(
                                id,
                                DiagnosticWorkflow.analysisCurrent(model.form, model.patient),
                                "workspace:${appointmentId.orEmpty()}"
                            )
                        }
                    }
                }

                item {
                    WorkspaceCoding(model)
                }
            }

            // -----------------------------------------------------------------
            // STEP 4: ASSESSMENT & PLAN (Matching WorkspaceAssessment.jsx)
            // -----------------------------------------------------------------
            if (model.step == "Assessment") {
                // Assessment [A]
                item {
                    NoteSectionCard(
                        badgeLetter = "A",
                        badgeColor = WebAmber,
                        title = "ASSESSMENT",
                        subtitle = "Diagnosis or differential diagnoses based on findings. Edit as necessary."
                    ) {
                        WorkspaceNoteEditor(
                            label = "Assessment notes",
                            value = WorkspaceDraft.value(model.form, "assessment"),
                            enabled = model.editable,
                            macros = emptyList()
                        ) { model.text("assessment", it) }
                    }
                }

                // Plan [P]
                item {
                    NoteSectionCard(
                        badgeLetter = "P",
                        badgeColor = WebPurple,
                        title = "PLAN",
                        subtitle = "Treatments, medications, testing, and follow-up instructions."
                    ) {
                        WorkspaceNoteEditor(
                            label = "Management plan",
                            value = WorkspaceDraft.value(model.form, "plan"),
                            enabled = model.editable,
                            macros = emptyList()
                        ) { model.text("plan", it) }
                    }
                }

                // Final Diagnosis Card
                item {
                    NoteSectionCard(
                        badgeLetter = "✓",
                        badgeColor = WebEmerald,
                        title = "FINAL DIAGNOSIS",
                        subtitle = "The official diagnosis for this consultation.",
                        isFinalDiagnosis = true
                    ) {
                        val currentDiagnosis = WorkspaceDraft.value(model.form, "finalDiagnosis")
                        OutlinedTextField(
                            value = currentDiagnosis,
                            onValueChange = { model.text("finalDiagnosis", it) },
                            enabled = model.editable,
                            placeholder = { Text("e.g. Essential Hypertension, Community-Acquired Pneumonia") },
                            modifier = Modifier.fillMaxWidth(),
                            shape = RoundedCornerShape(10.dp),
                            singleLine = true,
                            textStyle = MaterialTheme.typography.bodyLarge.copy(fontWeight = FontWeight.Bold)
                        )
                    }
                }
            }

            // -----------------------------------------------------------------
            // STEP 5: RX PRECRIPTIONS & LABS (Matching WorkspaceOrders.jsx)
            // -----------------------------------------------------------------
            if (model.step == "Rx & labs") {
                // Prescriptions Card
                item {
                    Card(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(16.dp),
                        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
                        border = BorderStroke(1.dp, CardBorder)
                    ) {
                        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.SpaceBetween
                            ) {
                                Row(
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                                    modifier = Modifier.weight(1f, fill = false)
                                ) {
                                    Icon(Icons.Default.Medication, null, tint = WebBlue, modifier = Modifier.size(20.dp))
                                    Text("Rx Prescriptions", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                                }
                                OutlinedButton(
                                    onClick = { model.beginMedication() },
                                    enabled = model.editable,
                                    shape = RoundedCornerShape(8.dp),
                                    contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp),
                                    colors = ButtonDefaults.outlinedButtonColors(
                                        containerColor = WebBlueLight,
                                        contentColor = WebBlue
                                    ),
                                    border = BorderStroke(1.dp, WebBlue.copy(alpha = 0.4f))
                                ) {
                                    Icon(Icons.Default.Add, null, modifier = Modifier.size(14.dp))
                                    Spacer(Modifier.width(4.dp))
                                    Text("Add New", fontSize = 12.sp, fontWeight = FontWeight.Bold)
                                }
                            }

                            // Dedicated full-width Prescription Note Pad preview button matching web WorkspaceOrders.jsx
                            OutlinedButton(
                                onClick = { previewRx = true },
                                modifier = Modifier.fillMaxWidth(),
                                shape = RoundedCornerShape(10.dp),
                                colors = ButtonDefaults.outlinedButtonColors(
                                    containerColor = WebBlueLight,
                                    contentColor = WebBlue
                                ),
                                border = BorderStroke(1.dp, WebBlue.copy(alpha = 0.35f)),
                                contentPadding = PaddingValues(vertical = 10.dp)
                            ) {
                                Icon(Icons.Default.Description, contentDescription = null, modifier = Modifier.size(16.dp))
                                Spacer(Modifier.width(8.dp))
                                Text("Preview Rx prescription", fontSize = 13.sp, fontWeight = FontWeight.SemiBold)
                            }

                            val meds = model.form["ordersMeds"]?.takeIf { it.isJsonArray }?.asJsonArray
                            if (meds == null || meds.size() == 0) {
                                Surface(
                                    shape = RoundedCornerShape(10.dp),
                                    color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.3f),
                                    modifier = Modifier.fillMaxWidth()
                                ) {
                                    Text(
                                        "No medications ordered yet.",
                                        style = MaterialTheme.typography.bodySmall,
                                        color = SlateMuted,
                                        modifier = Modifier.padding(14.dp)
                                    )
                                }
                            } else {
                                meds.forEachIndexed { index, med ->
                                    if (med.isJsonObject) {
                                        val m = med.asJsonObject
                                        PrescriptionItemCard(
                                            medName = WorkspaceDraft.value(m, "name"),
                                            dosage = WorkspaceDraft.value(m, "dosage"),
                                            frequency = WorkspaceDraft.value(m, "frequency"),
                                            duration = WorkspaceDraft.value(m, "duration"),
                                            quantity = WorkspaceDraft.value(m, "quantity").takeIf { it.isNotBlank() },
                                            sig = WorkspaceDraft.value(m, "sig").takeIf { it.isNotBlank() },
                                            enabled = model.editable,
                                            onEdit = { model.beginMedication(index) },
                                            onDelete = { model.removeProposal("ordersMeds", index) }
                                        )
                                    }
                                }
                            }
                        }
                    }
                }

                // Prescribing Conflicts Warning (if report has conflicts)
                model.report?.getAsJsonArray("conflicts")?.forEach { conflict ->
                    item {
                        val text = recordDisplayText(conflict)
                        ConflictAlertBanner(
                            title = "Prescribing Safety Notice",
                            description = text,
                            isCritical = text.contains("CRITICAL", ignoreCase = true)
                        )
                    }
                }

                // Laboratory Requests Card
                item {
                    Card(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(16.dp),
                        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
                        border = BorderStroke(1.dp, CardBorder)
                    ) {
                        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.SpaceBetween
                            ) {
                                Row(
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                                    modifier = Modifier.weight(1f, fill = false)
                                ) {
                                    Icon(Icons.Default.Science, null, tint = WebPurple, modifier = Modifier.size(20.dp))
                                    Text("Laboratory Requests", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                                }
                                OutlinedButton(
                                    onClick = {
                                        labIndex = null
                                        model.labName = ""
                                        model.labPriority = "Routine"
                                        labEditor = true
                                    },
                                    enabled = model.editable,
                                    shape = RoundedCornerShape(8.dp),
                                    contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp),
                                    colors = ButtonDefaults.outlinedButtonColors(
                                        containerColor = WebPurpleLight,
                                        contentColor = WebPurple
                                    ),
                                    border = BorderStroke(1.dp, WebPurple.copy(alpha = 0.4f))
                                ) {
                                    Icon(Icons.Default.Add, null, modifier = Modifier.size(14.dp))
                                    Spacer(Modifier.width(4.dp))
                                    Text("Add New", fontSize = 12.sp, fontWeight = FontWeight.Bold)
                                }
                            }

                            val labs = model.form["ordersLabs"]?.takeIf { it.isJsonArray }?.asJsonArray
                            if (labs == null || labs.size() == 0) {
                                Surface(
                                    shape = RoundedCornerShape(10.dp),
                                    color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.3f),
                                    modifier = Modifier.fillMaxWidth()
                                ) {
                                    Text(
                                        "No laboratory requests ordered yet.",
                                        style = MaterialTheme.typography.bodySmall,
                                        color = SlateMuted,
                                        modifier = Modifier.padding(14.dp)
                                    )
                                }
                            } else {
                                labs.forEachIndexed { index, lab ->
                                    if (lab.isJsonObject) {
                                        val l = lab.asJsonObject
                                        val name = WorkspaceDraft.value(l, "name")
                                        val priority = WorkspaceDraft.value(l, "priority").ifBlank { "Routine" }
                                        LabOrderItemCard(
                                            testName = name,
                                            priority = priority,
                                            enabled = model.editable,
                                            onEdit = {
                                                labIndex = index
                                                model.labName = name
                                                model.labPriority = priority
                                                labEditor = true
                                            },
                                            onDelete = { model.removeProposal("ordersLabs", index) }
                                        )
                                    }
                                }
                            }
                        }
                    }
                }
            }

            // -----------------------------------------------------------------
            // STEP 6: SUMMARY (Matching WorkspaceSummary.jsx)
            // -----------------------------------------------------------------
            if (model.step == "Summary") {
                // Overview Banner
                item {
                    Card(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(16.dp),
                        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
                        border = BorderStroke(1.dp, CardBorder)
                    ) {
                        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                            Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                                Row(
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                                ) {
                                    Icon(
                                        Icons.Default.CheckCircle,
                                        null,
                                        tint = if (issues.isEmpty()) WebEmerald else WebAmber,
                                        modifier = Modifier.size(20.dp)
                                    )
                                    Text(
                                        text = if (issues.isEmpty()) "Inputs complete for follow-up" else "${issues.size} items need attention",
                                        style = MaterialTheme.typography.titleMedium,
                                        fontWeight = FontWeight.Bold,
                                        color = if (issues.isEmpty()) WebEmerald else WebAmber
                                    )
                                }
                                Surface(
                                    shape = RoundedCornerShape(6.dp),
                                    color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f)
                                ) {
                                    Text(
                                        "Unsigned draft",
                                        fontSize = 11.sp,
                                        fontWeight = FontWeight.Medium,
                                        color = SlateMuted,
                                        modifier = Modifier.padding(horizontal = 8.dp, vertical = 3.dp)
                                    )
                                }
                            }

                            // Statistics row
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.spacedBy(16.dp)
                            ) {
                                val notesCount = listOf("subjective", "objective", "assessment", "plan").count {
                                    WorkspaceDraft.value(model.form, it).isNotBlank()
                                }
                                Text("$notesCount / 4 notes entered", style = MaterialTheme.typography.bodySmall, color = SlateMuted)
                                val medsCount = model.form["ordersMeds"]?.takeIf { it.isJsonArray }?.asJsonArray?.size() ?: 0
                                Text("$medsCount prescriptions", style = MaterialTheme.typography.bodySmall, color = SlateMuted)
                                val labsCount = model.form["ordersLabs"]?.takeIf { it.isJsonArray }?.asJsonArray?.size() ?: 0
                                Text("$labsCount lab requests", style = MaterialTheme.typography.bodySmall, color = SlateMuted)
                            }

                            // Issues alert list
                            if (issues.isNotEmpty()) {
                                HorizontalDivider(color = CardBorder.copy(alpha = 0.5f))
                                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                    issues.forEach { issue ->
                                        Row(
                                            modifier = Modifier.fillMaxWidth(),
                                            horizontalArrangement = Arrangement.SpaceBetween,
                                            verticalAlignment = Alignment.CenterVertically
                                        ) {
                                            Text("• $issue", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error, modifier = Modifier.weight(1f))
                                            val target = when {
                                                issue.contains("Prescription", ignoreCase = true) || issue.contains("lab request", ignoreCase = true) -> "Rx & labs"
                                                listOf("assessment", "plan", "finalDiagnosis").any { issue.contains(it, ignoreCase = true) } -> "Assessment"
                                                else -> "Notes"
                                            }
                                            TextButton(onClick = { model.navigate(target) }) {
                                                Text("Fix", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = WebBlue)
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                // Summary Section 1: Vitals & measurements
                item {
                    SummarySectionCard("Vitals & measurements", icon = null, onEdit = { model.navigate("Notes") }) {
                        listOf(
                            "Blood pressure (mmHg)" to WorkspaceDraft.value(model.form, "bp"),
                            "Heart rate (bpm)" to WorkspaceDraft.value(model.form, "hr"),
                            "Temperature" to "${WorkspaceDraft.value(model.form, "temp")} °${WorkspaceDraft.value(model.form, "temperatureUnit").ifBlank { "C" }}",
                            "Weight (kg)" to WorkspaceDraft.value(model.form, "weight"),
                            "Height (cm)" to WorkspaceDraft.value(model.form, "height")
                        ).forEach { (label, value) ->
                            ConsultationFact(label, value.ifBlank { "Not entered" })
                        }
                    }
                }

                // Summary Section 2: Clinical notes (S&O)
                item {
                    SummarySectionCard("Clinical notes (S&O)", Icons.Default.EditNote, onEdit = { model.navigate("Notes") }) {
                        ConsultationFact("Subjective / symptoms", WorkspaceDraft.value(model.form, "subjective").ifBlank { "Not entered" })
                        ConsultationFact("Objective / examination", WorkspaceDraft.value(model.form, "objective").ifBlank { "Not entered" })
                    }
                }

                // Summary Section 3: Diagnosis, assessment & plan
                item {
                    SummarySectionCard("Diagnosis, assessment & plan", Icons.Default.Assignment, onEdit = { model.navigate("Assessment") }) {
                        ConsultationFact("Final Diagnosis", WorkspaceDraft.value(model.form, "finalDiagnosis").ifBlank { "Not entered" })
                        ConsultationFact("Assessment", WorkspaceDraft.value(model.form, "assessment").ifBlank { "Not entered" })
                        ConsultationFact("Care plan", WorkspaceDraft.value(model.form, "plan").ifBlank { "Not entered" })
                    }
                }

                // Summary Section 4: Prescriptions
                item {
                    SummarySectionCard("Prescriptions", Icons.Default.Medication, onEdit = { model.navigate("Rx & labs") }) {
                        val meds = model.form["ordersMeds"]?.takeIf { it.isJsonArray }?.asJsonArray
                        if (meds == null || meds.size() == 0) {
                            Text("No prescriptions ordered.", style = MaterialTheme.typography.bodySmall, color = SlateMuted)
                        } else {
                            meds.forEachIndexed { i, m ->
                                if (m.isJsonObject) {
                                    val obj = m.asJsonObject
                                    val name = WorkspaceDraft.value(obj, "name")
                                    val dosage = WorkspaceDraft.value(obj, "dosage")
                                    val freq = WorkspaceDraft.value(obj, "frequency")
                                    val dur = WorkspaceDraft.value(obj, "duration")
                                    val sig = WorkspaceDraft.value(obj, "sig")
                                    val parts = listOfNotNull(
                                        dosage.takeIf { it.isNotBlank() },
                                        sig.takeIf { it.isNotBlank() } ?: listOfNotNull(freq.takeIf { it.isNotBlank() }, dur.takeIf { it.isNotBlank() }).joinToString(" for ").takeIf { it.isNotBlank() }
                                    ).joinToString(" · ")
                                    ConsultationFact(name.ifBlank { "Prescription ${i + 1}" }, parts.ifBlank { "Prescribed" })
                                } else {
                                    ConsultationFact("Prescription ${i + 1}", recordDisplayText(m))
                                }
                            }
                            Spacer(Modifier.height(4.dp))
                            TextButton(
                                onClick = { previewRx = true },
                                modifier = Modifier.fillMaxWidth()
                            ) {
                                Icon(Icons.Default.Visibility, null, modifier = Modifier.size(16.dp), tint = WebBlue)
                                Spacer(Modifier.width(6.dp))
                                Text("Preview prescription", fontSize = 12.sp, color = WebBlue, fontWeight = FontWeight.SemiBold)
                            }
                        }
                    }
                }

                // Summary Section 5: Laboratory requests
                item {
                    SummarySectionCard("Laboratory requests", Icons.Default.Science, onEdit = { model.navigate("Rx & labs") }) {
                        val labs = model.form["ordersLabs"]?.takeIf { it.isJsonArray }?.asJsonArray
                        if (labs == null || labs.size() == 0) {
                            Text("No laboratory requests ordered.", style = MaterialTheme.typography.bodySmall, color = SlateMuted)
                        } else {
                            labs.forEachIndexed { i, l ->
                                if (l.isJsonObject) {
                                    val obj = l.asJsonObject
                                    val name = WorkspaceDraft.value(obj, "name")
                                    val priority = WorkspaceDraft.value(obj, "priority").ifBlank { "Routine" }
                                    ConsultationFact(name.ifBlank { "Lab request ${i + 1}" }, "Priority: $priority")
                                } else {
                                    ConsultationFact("Lab request ${i + 1}", recordDisplayText(l))
                                }
                            }
                        }
                    }
                }
            }

            // -----------------------------------------------------------------
            // STEP 7: FOLLOW-UP & FINALIZE (Matching WorkspaceFollowUp.jsx)
            // -----------------------------------------------------------------
            if (model.step == "Follow-up") {
                // Recorded Diagnosis Banner
                item {
                    Card(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(16.dp),
                        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
                        border = BorderStroke(1.dp, CardBorder)
                    ) {
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(16.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.SpaceBetween
                        ) {
                            Column(modifier = Modifier.weight(1f)) {
                                Text("Recorded diagnosis", style = MaterialTheme.typography.labelSmall, color = SlateMuted)
                                Text(
                                    text = WorkspaceDraft.value(model.form, "finalDiagnosis").ifBlank { "Not entered" },
                                    style = MaterialTheme.typography.titleMedium,
                                    fontWeight = FontWeight.Bold
                                )
                            }
                            TextButton(onClick = { model.navigate("Summary") }) {
                                Icon(Icons.Default.Edit, null, modifier = Modifier.size(14.dp))
                                Spacer(Modifier.width(4.dp))
                                Text("Review all inputs", fontSize = 12.sp)
                            }
                        }
                    }
                }

                // Follow-up Appointment Card
                item {
                    Card(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(16.dp),
                        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
                        border = BorderStroke(1.dp, CardBorder)
                    ) {
                        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                Icon(Icons.Default.CalendarToday, null, tint = WebBlue, modifier = Modifier.size(20.dp))
                                Text("Follow-up appointment", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                            }
                            Text("Choose a return interval and an available 30-minute slot (Asia/Manila).", style = MaterialTheme.typography.bodySmall, color = SlateMuted)

                            val intervals = linkedMapOf(
                                "" to "No follow-up scheduled",
                                "1w" to "In 1 week",
                                "2w" to "In 2 weeks",
                                "1m" to "In 1 month",
                                "3m" to "In 3 months",
                                "custom" to "Choose a specific date"
                            )
                            val selectedInterval = intervals[WorkspaceDraft.value(model.form, "followUpInterval")] ?: "Review saved interval"
                            DoctorChoices("Return interval", selectedInterval, intervals.values.toList(), model.editable) { label ->
                                model.followInterval(intervals.entries.first { it.value == label }.key)
                            }

                            if (WorkspaceDraft.value(model.form, "followUpInterval").isNotBlank()) {
                                WorkflowField("Follow-up date (YYYY-MM-DD)", WorkspaceDraft.value(model.form, "followUpDate"), 10, model.editable) {
                                    model.text("followUpDate", it)
                                }
                                OutlinedButton(
                                    onClick = { model.slots() },
                                    enabled = model.editable && DoctorBookingPolicy.date(WorkspaceDraft.value(model.form, "followUpDate")),
                                    modifier = Modifier.fillMaxWidth()
                                ) {
                                    Icon(Icons.Default.AccessTime, null, modifier = Modifier.size(16.dp))
                                    Spacer(Modifier.width(6.dp))
                                    Text("Load available follow-up times")
                                }

                                if (model.followSlots.isNotEmpty()) {
                                    Text("Available 30-minute times:", style = MaterialTheme.typography.labelSmall, fontWeight = FontWeight.Bold)
                                    Row(
                                        modifier = Modifier
                                            .fillMaxWidth()
                                            .horizontalScroll(rememberScrollState()),
                                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                                    ) {
                                        model.followSlots.forEach { slot ->
                                            val isSelected = WorkspaceDraft.value(model.form, "followUpTime") == slot
                                            FilterChip(
                                                selected = isSelected,
                                                onClick = { model.text("followUpTime", slot) },
                                                label = { Text(slot, fontSize = 12.sp, fontWeight = if (isSelected) FontWeight.Bold else FontWeight.Normal) },
                                                colors = FilterChipDefaults.filterChipColors(
                                                    selectedContainerColor = WebBlue,
                                                    selectedLabelColor = Color.White
                                                )
                                            )
                                        }
                                    }
                                } else if (model.followSlotKey != null) {
                                    Text("No slots returned for this date.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error)
                                }
                            }
                        }
                    }
                }

                // Proposed Prescriptions & Review (if meds ordered and on Follow-up, matching web WorkspaceFollowUp.jsx)
                if (model.pending == null && runCatching { WorkspaceDraft.medications(model.form).size() > 0 }.getOrDefault(false)) {
                    // Proposed prescriptions Card
                    item {
                        Card(
                            modifier = Modifier.fillMaxWidth(),
                            shape = RoundedCornerShape(16.dp),
                            colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
                            border = BorderStroke(1.dp, CardBorder)
                        ) {
                            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    Icon(Icons.Default.Medication, null, tint = WebBlue, modifier = Modifier.size(20.dp))
                                    Text("Proposed prescriptions", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                                }
                                Text("Unsigned orders. Use Summary to change medication instructions.", style = MaterialTheme.typography.bodySmall, color = SlateMuted)

                                val meds = model.form["ordersMeds"]?.takeIf { it.isJsonArray }?.asJsonArray
                                if (meds != null && meds.size() > 0) {
                                    HorizontalDivider(color = CardBorder.copy(alpha = 0.5f))
                                    meds.forEachIndexed { index, m ->
                                        if (index > 0) HorizontalDivider(color = CardBorder.copy(alpha = 0.3f))
                                        if (m.isJsonObject) {
                                            val obj = m.asJsonObject
                                            val name = WorkspaceDraft.value(obj, "name")
                                            val dosage = WorkspaceDraft.value(obj, "dosage")
                                            val freq = WorkspaceDraft.value(obj, "frequency")
                                            val dur = WorkspaceDraft.value(obj, "duration")
                                            Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                                                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                                    Text(name.ifBlank { "Prescription ${index + 1}" }, style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.SemiBold)
                                                    if (dosage.isNotBlank()) {
                                                        Text(dosage, style = MaterialTheme.typography.bodyMedium, color = SlateMuted)
                                                    }
                                                }
                                                val schedule = listOfNotNull(freq.takeIf { it.isNotBlank() }, dur.takeIf { it.isNotBlank() }).joinToString(" / ")
                                                if (schedule.isNotBlank()) {
                                                    Text(schedule, style = MaterialTheme.typography.bodySmall, color = SlateMuted)
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }

                    // Review proposed prescriptions Card (Photo 3 design)
                    item {
                        ReviewProposedPrescriptionsCard(model)
                    }
                }

                // Finalization Status & Validation Messages
                item {
                    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        if (!slotReady && WorkspaceDraft.value(model.form, "followUpInterval").isNotBlank()) {
                            Text("Choose an available follow-up time before signing.", color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
                        }
                        if (issues.isNotEmpty()) {
                            Text("Complete highlighted items in Summary before signing.", color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
                        }
                        if (!model.reviewReady && runCatching { WorkspaceDraft.medications(model.form).size() > 0 }.getOrDefault(false)) {
                            Text("Complete the prescribing review and rationale before signing.", color = WebAmber, style = MaterialTheme.typography.bodySmall)
                        }
                        Text(
                            "Signing saves the visit, issues orders, and books any selected follow-up.",
                            style = MaterialTheme.typography.bodySmall,
                            color = SlateMuted
                        )
                    }
                }
            }

            // Bottom spacer for comfortable scrolling room above bottom navigation
            item {
                Spacer(Modifier.height(80.dp))
            }
        }
    }

    // Medication Editor Bottom Sheet
    model.editingMedication?.let { med ->
        ModalBottomSheet(onDismissRequest = { model.editingMedication = null }) {
            Column(
                Modifier
                    .fillMaxWidth()
                    .imePadding()
                    .verticalScroll(rememberScrollState())
                    .padding(20.dp),
                verticalArrangement = Arrangement.spacedBy(16.dp)
            ) {
                Text("Prescription regimen", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
                listOf("name" to "Medication name", "dosage" to "Dose / strength").forEach { (key, label) ->
                    WorkflowField(label, WorkspaceDraft.value(med, key), 2000, model.editable) {
                        model.medicationField(key, if (it.isEmpty()) null else JsonPrimitive(it))
                    }
                }
                DoctorChoices(
                    "Frequency",
                    WorkspaceDraft.value(med, "frequency").ifBlank { "Select frequency" },
                    listOf("Once daily", "Twice daily", "Three times daily", "Four times daily", "Every 4 hours", "Every 6 hours", "Every 8 hours", "As needed (PRN)"),
                    model.editable
                ) { model.medicationField("frequency", JsonPrimitive(it)) }

                DoctorChoices(
                    "Duration",
                    WorkspaceDraft.value(med, "duration").ifBlank { "Select duration" },
                    listOf("5 days", "7 days", "10 days", "14 days", "30 days", "60 days", "90 days", "Ongoing"),
                    model.editable
                ) { model.medicationField("duration", JsonPrimitive(it)) }

                WorkspaceDisclosure("Additional prescription details (optional)") {
                    listOf("sig" to "Additional instructions", "genericName" to "Generic name").forEach { (key, label) ->
                        WorkflowField(label, WorkspaceDraft.value(med, key), 2000, model.editable) {
                            model.medicationField(key, if (it.isEmpty()) null else JsonPrimitive(it))
                        }
                    }
                    val ingredients = med["ingredients"]?.takeIf { it.isJsonArray }?.asJsonArray?.joinToString(", ") { recordDisplayText(it) }.orEmpty()
                    WorkflowField("Ingredients (comma-separated)", ingredients, 2000, model.editable) {
                        model.medicationField(
                            "ingredients",
                            if (it.isEmpty()) null
                            else JsonArray().apply { it.split(',').map { it.trim() }.filter { it.isNotEmpty() }.forEach { add(it) } }
                        )
                    }
                    val quantity = WorkspaceDraft.value(med, "quantity")
                    WorkflowField(
                        "Quantity (optional, positive number)",
                        quantity,
                        20,
                        model.editable,
                        valid = quantity.isBlank() || quantity.toDoubleOrNull()?.let { it.isFinite() && it > 0 } == true,
                        numeric = true
                    ) { model.medicationField("quantity", if (it.isEmpty()) null else JsonPrimitive(it)) }
                }

                Button(
                    onClick = { model.acceptMedication() },
                    enabled = model.editable && listOf("name", "dosage", "frequency", "duration").all { WorkspaceDraft.value(med, it).isNotBlank() } &&
                            WorkspaceDraft.value(med, "quantity").let { it.isBlank() || it.toDoubleOrNull()?.let { it.isFinite() && it > 0 } == true },
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text("Save Prescription")
                }
                TextButton(onClick = { model.editingMedication = null }, modifier = Modifier.fillMaxWidth()) {
                    Text("Cancel")
                }
            }
        }
    }

    // Lab Request Editor Bottom Sheet
    if (labEditor) {
        ModalBottomSheet(onDismissRequest = { labEditor = false }) {
            Column(
                Modifier
                    .fillMaxWidth()
                    .imePadding()
                    .verticalScroll(rememberScrollState())
                    .padding(20.dp),
                verticalArrangement = Arrangement.spacedBy(16.dp)
            ) {
                Text("Laboratory request", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
                WorkflowField("Laboratory test name", model.labName, 1000, model.editable) { model.labName = it }
                DoctorChoices("Priority", model.labPriority, listOf("Routine", "Stat"), model.editable) { model.labPriority = it }
                Button(
                    onClick = {
                        val index = labIndex
                        if (index == null) model.addLab()
                        else {
                            val rows = model.form.getAsJsonArray("ordersLabs").deepCopy()
                            rows[index].asJsonObject.apply {
                                addProperty("name", model.labName.trim())
                                addProperty("priority", model.labPriority)
                            }
                            model.putArray("ordersLabs", rows)
                        }
                        labEditor = false
                    },
                    enabled = model.editable && model.labName.isNotBlank(),
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text("Save Laboratory Request")
                }
                TextButton(onClick = { labEditor = false }, modifier = Modifier.fillMaxWidth()) {
                    Text("Cancel")
                }
            }
        }
    }

    // Preview Rx: unsigned server PDF in the signed prescription layout (same as web)
    if (previewRx) {
        val meds = model.form["ordersMeds"]?.takeIf { it.isJsonArray }?.asJsonArray
        if (meds == null || meds.size() == 0) AlertDialog(
            onDismissRequest = { previewRx = false },
            confirmButton = { TextButton(onClick = { previewRx = false }) { Text("OK") } },
            title = { Text("Nothing to preview yet") },
            text = { Text("Add a medicine first to preview the prescription.") }
        ) else ProtectedDocumentDialog(
            kind = "rx-draft",
            id = model.patient?.recordId() ?: patientId,
            draftMedications = meds,
            onDismiss = { previewRx = false }
        )
    }

    if (showServer) {
        AlertDialog(
            onDismissRequest = { showServer = false },
            title = { Text("Private server draft · review only") },
            text = { Text(recordDisplayText(model.recoverable), Modifier.verticalScroll(rememberScrollState())) },
            confirmButton = { TextButton(onClick = { showServer = false }) { Text("Close") } }
        )
    }

    confirm?.let { action ->
        AlertDialog(
            onDismissRequest = { confirm = null },
            title = {
                Text(
                    when (action) {
                        "restore" -> "Replace open inputs with the server draft?"
                        "discard" -> "Discard this unsigned private draft?"
                        "revise" -> "Review receipt before revising?"
                        else -> "Sign this reviewed consultation?"
                    }
                )
            },
            text = {
                Text(
                    when (action) {
                        "restore" -> "Open edits will be replaced. No notes will be merged."
                        "discard" -> "The unsigned server draft and open inputs will be cleared using its current revision. Signed encounters are not deleted."
                        "revise" -> "The request must have a known rejection and no confirmed receipt. A fresh prescribing review will be required."
                        else -> "The displayed notes, measurements, prescriptions, and selected follow-up will be submitted as one immutable signed encounter. Make sure you reviewed them in Summary."
                    }
                )
            },
            confirmButton = {
                TextButton(
                    onClick = {
                        confirm = null
                        when (action) {
                            "restore" -> model.restore()
                            "discard" -> model.discard()
                            "revise" -> model.reviseRejected()
                            else -> model.sign()
                        }
                    },
                    enabled = !model.busy
                ) { Text("Confirm") }
            },
            dismissButton = { TextButton(onClick = { confirm = null }) { Text("Cancel") } }
        )
    }

    if (leave) {
        AlertDialog(
            onDismissRequest = { leave = false },
            title = { Text(if (model.pending != null) "Leave with signing unconfirmed?" else "Unsaved encounter changes") },
            text = {
                Text(
                    if (model.pending != null) "The exact signing request stays retained for recovery. Do not create another request for this visit."
                    else "Save the private draft before leaving, or deliberately leave without saving open edits."
                )
            },
            confirmButton = {
                TextButton(
                    onClick = {
                        leave = false
                        if (model.pending != null) onBack()
                        else {
                            leaveAfterSave = true
                            model.save()
                        }
                    },
                    enabled = !model.busy && (model.pending != null || model.editable)
                ) {
                    Text(if (model.pending != null) "Leave and retain request" else "Save draft and leave")
                }
            },
            dismissButton = {
                TextButton(onClick = { leave = false; onBack() }, enabled = !model.busy) {
                    Text(if (model.pending != null) "Leave" else "Leave without saving")
                }
            }
        )
    }
}

@Composable
private fun ReviewProposedPrescriptionsCard(model: WorkspaceEditorState) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        border = BorderStroke(1.dp, CardBorder)
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp)
        ) {
            // Header: Green ShieldCheck + Title + Refresh Button (Matching Web PrescribingReview.jsx)
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    modifier = Modifier.weight(1f, fill = false)
                ) {
                    Icon(
                        Icons.Default.Security,
                        contentDescription = null,
                        tint = WebEmerald,
                        modifier = Modifier.size(20.dp)
                    )
                    Text(
                        text = "Review proposed prescriptions",
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.Bold
                    )
                }
                Spacer(Modifier.width(8.dp))
                OutlinedButton(
                    onClick = { model.review() },
                    enabled = model.editable && !model.busy,
                    shape = RoundedCornerShape(8.dp),
                    contentPadding = PaddingValues(horizontal = 10.dp, vertical = 6.dp),
                    border = BorderStroke(1.dp, CardBorder)
                ) {
                    Icon(
                        Icons.Default.Refresh,
                        contentDescription = null,
                        modifier = Modifier.size(14.dp),
                        tint = MaterialTheme.colorScheme.onSurface
                    )
                    Spacer(Modifier.width(4.dp))
                    Text(
                        text = "Refresh record",
                        fontSize = 12.sp,
                        fontWeight = FontWeight.SemiBold,
                        color = MaterialTheme.colorScheme.onSurface,
                        maxLines = 1,
                        softWrap = false
                    )
                }
            }

            // Loading / Empty / Loaded States
            if (model.report == null) {
                if (model.busy) {
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        modifier = Modifier.padding(vertical = 12.dp)
                    ) {
                        CircularProgressIndicator(
                            modifier = Modifier.size(18.dp),
                            strokeWidth = 2.dp,
                            color = WebBlue
                        )
                        Text(
                            "Loading the current medication and allergy record...",
                            style = MaterialTheme.typography.bodySmall,
                            color = SlateMuted
                        )
                    }
                } else {
                    Column(
                        verticalArrangement = Arrangement.spacedBy(8.dp),
                        modifier = Modifier.padding(vertical = 8.dp)
                    ) {
                        Text(
                            "Prescribing safety review is required before signing. Tap 'Refresh record' to evaluate interactions and allergies.",
                            style = MaterialTheme.typography.bodySmall,
                            color = SlateMuted
                        )
                        Button(
                            onClick = { model.review() },
                            enabled = model.editable,
                            shape = RoundedCornerShape(8.dp),
                            colors = ButtonDefaults.buttonColors(containerColor = WebBlue)
                        ) {
                            Icon(Icons.Default.Refresh, null, modifier = Modifier.size(14.dp), tint = Color.White)
                            Spacer(Modifier.width(6.dp))
                            Text("Run Prescribing Review", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = Color.White)
                        }
                    }
                }
            } else {
                val report = model.report!!

                // Coverage subtitle
                val coverage = report.text("coverage") ?: "Limited ingredient-pair and allergy screening; dosing, pregnancy, renal/hepatic adjustment and the full interaction formulary are not validated."
                Text(
                    text = coverage,
                    style = MaterialTheme.typography.bodySmall,
                    color = SlateMuted,
                    lineHeight = 18.sp
                )

                // Active medications container
                val activeMeds = remember(report) {
                    val arr = report.getAsJsonArray("activeMedications")
                    arr?.mapNotNull { item ->
                        if (item.isJsonObject) {
                            val obj = item.asJsonObject
                            val name = obj.text("name") ?: ""
                            val dosage = obj.text("dosage") ?: ""
                            "$name $dosage".trim().takeIf { it.isNotBlank() }
                        } else if (item.isJsonPrimitive) {
                            item.asString.takeIf { it.isNotBlank() }
                        } else null
                    } ?: emptyList()
                }
                Surface(
                    shape = RoundedCornerShape(12.dp),
                    color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f),
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text(
                        text = "Active medications: " + if (activeMeds.isNotEmpty()) activeMeds.joinToString(", ") else "No active medication entries recorded",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurface,
                        modifier = Modifier.padding(12.dp)
                    )
                }

                // Finished courses and names read as generics (brands, corrected spellings)
                val finishedCourses = remember(report) { runCatching { report.get("finishedCourses")?.asInt ?: 0 }.getOrDefault(0) }
                if (finishedCourses > 0) {
                    Text(
                        text = "$finishedCourses finished ${if (finishedCourses == 1) "course is" else "courses are"} hidden (duration has ended).",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
                val interpreted = remember(report) {
                    report.getAsJsonArray("interpretedNames")?.mapNotNull { item ->
                        val obj = item.takeIf { it.isJsonObject }?.asJsonObject ?: return@mapNotNull null
                        val entered = obj.text("entered") ?: return@mapNotNull null
                        val readAs = obj.getAsJsonArray("readAs")?.mapNotNull { it.takeIf { e -> e.isJsonPrimitive }?.asString } ?: emptyList()
                        val kind = if (obj.text("kind") == "brand") "Brand name" else "Spelling corrected"
                        Triple(entered, readAs.joinToString(" + "), kind)
                    } ?: emptyList()
                }
                if (interpreted.isNotEmpty()) {
                    Surface(
                        shape = RoundedCornerShape(12.dp),
                        border = BorderStroke(1.dp, CardBorder),
                        color = MaterialTheme.colorScheme.surface,
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            Text("Read as generic names", style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.SemiBold)
                            Text("Brand names and likely misspellings were screened as the ingredients below. Confirm each is the intended product.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            interpreted.forEach { (entered, readAs, kind) ->
                                Text("$entered → $readAs ($kind)", style = MaterialTheme.typography.bodyMedium)
                            }
                        }
                    }
                }

                // Unsupported ingredients container (if any)
                val unsupp = remember(report) {
                    val arr = report.getAsJsonArray("unsupportedIngredients")
                    arr?.mapNotNull { item ->
                        if (item.isJsonPrimitive) item.asString.takeIf { it.isNotBlank() }
                        else if (item.isJsonObject) item.asJsonObject.text("name")
                        else null
                    } ?: emptyList()
                }
                if (unsupp.isNotEmpty()) {
                    Surface(
                        shape = RoundedCornerShape(12.dp),
                        color = Tone.reviewContainer,
                        border = BorderStroke(1.dp, Tone.reviewBorder),
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Text(
                            text = "Unsupported ingredients: ${unsupp.joinToString(", ")}. Consult a current drug reference.",
                            style = MaterialTheme.typography.bodyMedium,
                            color = Tone.review,
                            modifier = Modifier.padding(12.dp)
                        )
                    }
                }

                // Acknowledgment Checkbox Card 1: Coverage
                Surface(
                    shape = RoundedCornerShape(12.dp),
                    border = BorderStroke(1.dp, CardBorder),
                    color = MaterialTheme.colorScheme.surface,
                    modifier = Modifier
                        .fillMaxWidth()
                        .clickable(enabled = model.editable) { model.coverage = !model.coverage }
                ) {
                    Row(
                        modifier = Modifier.padding(12.dp),
                        verticalAlignment = Alignment.Top
                    ) {
                        Checkbox(
                            checked = model.coverage,
                            onCheckedChange = null,
                            enabled = model.editable,
                            colors = CheckboxDefaults.colors(checkedColor = WebBlue)
                        )
                        Spacer(Modifier.width(8.dp))
                        Text(
                            text = "I reviewed the regimen and acknowledge the limited screening coverage.",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurface,
                            modifier = Modifier
                                .weight(1f)
                                .padding(top = 2.dp)
                        )
                    }
                }

                // Acknowledgment Checkbox Card 2: Unknown allergy (if allergy status is unknown)
                val allergyUnknown = report.text("allergyStatus") == "unknown" || report["allergyHistoryProvided"]?.asBoolean != true
                if (allergyUnknown) {
                    Surface(
                        shape = RoundedCornerShape(12.dp),
                        border = BorderStroke(1.dp, Tone.line),
                        color = Tone.sunken,
                        modifier = Modifier
                            .fillMaxWidth()
                            .clickable(enabled = model.editable) { model.unknownAllergy = !model.unknownAllergy }
                    ) {
                        Row(
                            modifier = Modifier.padding(12.dp),
                            verticalAlignment = Alignment.Top
                        ) {
                            Checkbox(
                                checked = model.unknownAllergy,
                                onCheckedChange = null,
                                enabled = model.editable,
                                colors = CheckboxDefaults.colors(checkedColor = WebBlue)
                            )
                            Spacer(Modifier.width(8.dp))
                            Text(
                                text = "Allergy history remains unknown. I reviewed and documented this uncertainty.",
                                style = MaterialTheme.typography.bodySmall,
                                color = Tone.ink,
                                modifier = Modifier
                                    .weight(1f)
                                    .padding(top = 2.dp)
                            )
                        }
                    }
                }

                // Conflicts list
                val conflicts = report.getAsJsonArray("conflicts")
                conflicts?.forEach { cElem ->
                    if (cElem.isJsonObject) {
                        val c = cElem.asJsonObject
                        val id = c.text("id") ?: ""
                        val severity = c.text("severity")?.uppercase() ?: "MODERATE"
                        val title = c.text("title") ?: ""
                        val description = c.text("description") ?: ""
                        val isOverridden = id in model.overrides

                        Surface(
                            shape = RoundedCornerShape(12.dp),
                            border = BorderStroke(1.dp, Tone.line),
                            color = Tone.sunken,
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Column(
                                modifier = Modifier.padding(14.dp),
                                verticalArrangement = Arrangement.spacedBy(6.dp)
                            ) {
                                Text(
                                    text = "$severity: $title",
                                    style = MaterialTheme.typography.bodyMedium,
                                    fontWeight = FontWeight.Bold,
                                    color = Tone.ink
                                )
                                Text(
                                    text = description,
                                    style = MaterialTheme.typography.bodySmall,
                                    color = Tone.ink,
                                    lineHeight = 18.sp
                                )
                                Row(
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .clickable(enabled = model.editable) {
                                            model.overrides = if (isOverridden) model.overrides - id else model.overrides + id
                                        },
                                    verticalAlignment = Alignment.CenterVertically
                                ) {
                                    Checkbox(
                                        checked = isOverridden,
                                        onCheckedChange = null,
                                        enabled = model.editable,
                                        colors = CheckboxDefaults.colors(checkedColor = WebBlue)
                                    )
                                    Spacer(Modifier.width(8.dp))
                                    Text(
                                        text = "I reviewed this conflict and explicitly override it for the documented reason.",
                                        style = MaterialTheme.typography.bodySmall,
                                        color = Tone.ink,
                                        modifier = Modifier.weight(1f)
                                    )
                                }
                            }
                        }
                    }
                }

                // Clinical review rationale (required)
                Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text(
                        text = "Clinical review rationale (required)",
                        style = MaterialTheme.typography.titleSmall,
                        fontWeight = FontWeight.SemiBold
                    )
                    OutlinedTextField(
                        value = model.rationale,
                        onValueChange = { model.rationale = it },
                        placeholder = {
                            Text(
                                "Document your review of the regimen and any uncertainty or overrides.",
                                fontSize = 13.sp,
                                color = SlateMuted
                            )
                        },
                        minLines = 3,
                        maxLines = 6,
                        modifier = Modifier.fillMaxWidth(),
                        enabled = model.editable,
                        shape = RoundedCornerShape(12.dp),
                        colors = OutlinedTextFieldDefaults.colors(
                            focusedBorderColor = WebBlue,
                            unfocusedBorderColor = CardBorder
                        )
                    )
                    val charCount = model.rationale.trim().length
                    Text(
                        text = "At least 10 characters. $charCount entered.",
                        style = MaterialTheme.typography.bodySmall,
                        color = if (charCount >= 10) SlateMuted else if (charCount > 0) WebAmber else SlateMuted
                    )
                }

                // Disclaimer note
                Text(
                    text = "Signing rechecks the current record. A changed medication or allergy history requires a fresh review.",
                    style = MaterialTheme.typography.bodySmall,
                    color = SlateMuted,
                    lineHeight = 16.sp
                )
            }
        }
    }
}
