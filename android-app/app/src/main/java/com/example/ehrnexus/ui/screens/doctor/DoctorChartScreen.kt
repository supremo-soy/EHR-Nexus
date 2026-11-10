package com.example.ehrnexus.ui.screens.doctor

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowForward
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.ehrnexus.data.api.*
import com.example.ehrnexus.data.model.*
import com.example.ehrnexus.ui.components.*
import com.example.ehrnexus.ui.screens.patient.ManilaZone
import com.example.ehrnexus.ui.screens.patient.cleanClinicalText
import com.example.ehrnexus.ui.screens.patient.clinicRecordDay
import com.example.ehrnexus.ui.screens.patient.formatClinicDate
import com.example.ehrnexus.ui.screens.patient.patientEncounterDay
import com.example.ehrnexus.ui.state.*
import com.google.gson.JsonElement
import com.google.gson.JsonObject
import java.time.LocalDate
import java.time.OffsetDateTime
import java.util.Locale

private data class PatientVital(val label: String, val value: String, val unit: String)

private fun parseVitals(patient: JsonObject): List<PatientVital> {
    val vitalsObj = patient.get("vitals")?.takeIf { it.isJsonObject }?.asJsonObject

    // BP
    val bpRaw = vitalsObj?.text("bp") ?: patient.text("bp") ?: ""
    val bpMatch = Regex("""^(\d{2,3})\s*/\s*(\d{2,3})(?:\s*mmhg)?$""", RegexOption.IGNORE_CASE).find(bpRaw.trim())
    val bpVal = if (bpMatch != null) "${bpMatch.groupValues[1]}/${bpMatch.groupValues[2]}" else bpRaw.trim().ifBlank { "Not recorded" }
    val bpUnit = if (bpMatch != null || (bpVal != "Not recorded" && !bpVal.contains("mmhg", ignoreCase = true))) "mmHg" else ""

    // HR
    val hrRaw = vitalsObj?.text("hr") ?: patient.text("hr") ?: ""
    val hrVal = hrRaw.replace(Regex("""(?i)\s*bpm|\s*beats/min"""), "").trim().ifBlank { "Not recorded" }
    val hrUnit = if (hrVal != "Not recorded") "bpm" else ""

    // Temp
    val tempRaw = vitalsObj?.text("temp") ?: patient.text("temp") ?: ""
    val tempClean = tempRaw.replace(Regex("""(?i)\s*°?[cf]"""), "").trim().ifBlank { "Not recorded" }
    val tempUnit = if (tempClean != "Not recorded") (if (tempRaw.contains("f", ignoreCase = true)) "°F" else "°C") else ""

    // Weight
    val weightRaw = vitalsObj?.text("weight") ?: patient.text("weight") ?: ""
    val weightClean = weightRaw.replace(Regex("""(?i)\s*(kg|lbs?|pounds?)"""), "").trim().ifBlank { "Not recorded" }
    val weightUnit = if (weightClean != "Not recorded") (if (weightRaw.contains("lb", ignoreCase = true)) "lb" else "kg") else ""

    return listOf(
        PatientVital("Blood pressure", bpVal, bpUnit),
        PatientVital("Heart rate", hrVal, hrUnit),
        PatientVital("Temperature", tempClean, tempUnit),
        PatientVital("Weight", weightClean, weightUnit)
    )
}

private fun parseList(element: JsonElement?): List<String> {
    if (element == null || element.isJsonNull) return emptyList()
    if (element.isJsonArray) {
        return element.asJsonArray.mapNotNull { if (it.isJsonPrimitive) it.asString.trim() else null }.filter { it.isNotBlank() }
    }
    if (element.isJsonPrimitive) {
        return element.asString.split("[\n,]+".toRegex()).map { it.trim() }.filter { it.isNotBlank() }
    }
    return emptyList()
}

@Composable
private fun VitalMetricCard(
    vital: PatientVital,
    modifier: Modifier = Modifier
) {
    OutlinedCard(
        modifier = modifier,
        shape = RoundedCornerShape(12.dp),
        colors = CardDefaults.outlinedCardColors(containerColor = MaterialTheme.colorScheme.surface)
    ) {
        Column(
            modifier = Modifier.padding(12.dp),
            verticalArrangement = Arrangement.spacedBy(2.dp)
        ) {
            Text(
                text = vital.label,
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                maxLines = 1
            )
            Row(
                verticalAlignment = Alignment.Bottom,
                horizontalArrangement = Arrangement.spacedBy(3.dp)
            ) {
                Text(
                    text = vital.value,
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.Bold,
                    color = if (vital.value == "Not recorded") MaterialTheme.colorScheme.onSurfaceVariant else MaterialTheme.colorScheme.onSurface
                )
                if (vital.unit.isNotBlank()) {
                    Text(
                        text = vital.unit,
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.padding(bottom = 1.dp)
                    )
                }
            }
        }
    }
}

@Suppress("UNUSED_PARAMETER")
@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
fun DoctorChartScreen(
    patientId: String,
    onBack: () -> Unit,
    onStartUnscheduled: (String, String, String?) -> Unit,
    onQueue: () -> Unit,
    initialSection: String = "Visits",
    focusId: String? = null
) {
    val store = doctorStore() ?: return
    val context = LocalContext.current
    val model = doctorModel(store, "chart:$patientId") { DoctorChartState(store, RetrofitClient.getInstance(context).getApiService(), patientId) }
    if (!model.current()) return

    var edit by remember { mutableStateOf(false) }
    var reload by remember { mutableStateOf(false) }
    var reconcile by remember { mutableStateOf<JsonObject?>(null) }
    var status by remember { mutableStateOf("Completed") }
    var searchEncounter by remember { mutableStateOf("") }

    LaunchedEffect(model) { model.start() }
    DoctorReadLifecycle(model, { model.pause() })
    LaunchedEffect(model.patient, model.busy) {
        model.applyInitialSection(if (initialSection == "Overview") "Visits" else initialSection)
    }

    val row = model.patient
    val pager = model.rows.value
    val page = pager?.pages?.collectAsState()?.value

    val rawItems = page?.items.orEmpty()
    val filteredItems = remember(rawItems, searchEncounter, model.tab) {
        val query = searchEncounter.trim().lowercase(Locale.ENGLISH)
        val items = if (query.isBlank()) rawItems
        else rawItems.filter { item ->
            val doctor = extractEncounterDoctor(item).lowercase(Locale.ENGLISH)
            val diagnosis = (item.text("finalDiagnosis") ?: item.text("diagnosis") ?: "").lowercase(Locale.ENGLISH)
            val type = (item.text("type") ?: "").lowercase(Locale.ENGLISH)
            val date = (item.text("date") ?: item.text("encounterDate") ?: "").lowercase(Locale.ENGLISH)
            val formattedDate = formatEncounterDay(item).lowercase(Locale.ENGLISH)
            val notes = extractEncounterNotes(item).joinToString(" ") { it.text }.lowercase(Locale.ENGLISH)
            val addenda = extractEncounterAddenda(item).joinToString(" ") { it.text }.lowercase(Locale.ENGLISH)
            doctor.contains(query) || diagnosis.contains(query) || type.contains(query) ||
                date.contains(query) || formattedDate.contains(query) ||
                notes.contains(query) || addenda.contains(query)
        }
        if (model.tab == "Visits") {
            items.sortedWith(compareByDescending { if (it.recordId() == focusId) Long.MAX_VALUE else getEncounterSortMillis(it) })
        } else {
            items.sortedBy { if (it.recordId() == focusId) 0 else 1 }
        }
    }

    Scaffold(
        topBar = {
            NativeAppBar(
                title = "Patient record",
                onBack = onBack,
                onRefresh = { model.reload() }
            )
        }
    ) { padding ->
        if (row == null && model.busy) {
            Box(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(padding),
                contentAlignment = Alignment.Center
            ) {
                CircularProgressIndicator()
            }
        } else if (row == null) {
            Box(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(padding)
                    .padding(24.dp),
                contentAlignment = Alignment.Center
            ) {
                Column(
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Text("Patient record unavailable", fontWeight = FontWeight.Bold)
                    Text(model.message ?: "Could not load patient information.", style = MaterialTheme.typography.bodySmall)
                    OutlinedButton(onClick = { model.reload() }) { Text("Retry") }
                }
            }
        } else {
            val name = row.text("name") ?: listOfNotNull(row.text("f_name"), row.text("l_name")).joinToString(" ").ifBlank { "Patient" }
            val mrn = row.text("mrn") ?: row.text("patientId")
            val dob = row.text("dob")
            val age = row.text("age") ?: "Age not confirmed"
            val genderRaw = row.text("gender") ?: row.text("sexAtBirth") ?: "Gender not recorded"
            val gender = when (genderRaw.lowercase()) {
                "male" -> "Male"
                "female" -> "Female"
                "other" -> "Other"
                else -> genderRaw
            }
            val initials = name.split("\\s+".toRegex()).take(2).mapNotNull { it.firstOrNull()?.uppercase() }.joinToString("").ifBlank { "PT" }
            val vitals = remember(row) { parseVitals(row) }
            val problems = remember(row) { parseList(row.get("activeProblems")).ifEmpty { parseList(row.get("chronicConditions")) } }
            val rawAllergies = remember(row) { parseList(row.get("allergies")) }
            val listedAllergies = remember(rawAllergies) {
                rawAllergies.filter { !it.matches(Regex("""(?i)^(none known|none|nka|unknown|not recorded)$""")) }
            }
            val allergyStatus = row.text("allergyStatus")
            val allergiesEmptyMsg = if (allergyStatus == "none-known") "No known allergies recorded." else "Allergy status not recorded."

            LazyColumn(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(padding),
                contentPadding = PaddingValues(start = 20.dp, end = 20.dp, top = 8.dp, bottom = 48.dp),
                verticalArrangement = Arrangement.spacedBy(16.dp)
            ) {
                // 1. Patient Identity Header Card (Matches Web Header)
                item {
                    ElevatedCard(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(16.dp),
                        colors = CardDefaults.elevatedCardColors(containerColor = MaterialTheme.colorScheme.surface),
                        elevation = CardDefaults.elevatedCardElevation(defaultElevation = 1.dp)
                    ) {
                        Row(
                            modifier = Modifier.padding(16.dp),
                            horizontalArrangement = Arrangement.spacedBy(14.dp),
                            verticalAlignment = Alignment.Top
                        ) {
                            Surface(
                                shape = RoundedCornerShape(16.dp),
                                color = MaterialTheme.colorScheme.primaryContainer.copy(alpha = 0.5f),
                                modifier = Modifier.size(56.dp)
                            ) {
                                Box(contentAlignment = Alignment.Center) {
                                    Text(
                                        text = initials,
                                        fontSize = 18.sp,
                                        fontWeight = FontWeight.Bold,
                                        color = MaterialTheme.colorScheme.primary
                                    )
                                }
                            }
                            Column(modifier = Modifier.weight(1f)) {
                                Text(
                                    text = name,
                                    style = MaterialTheme.typography.titleLarge,
                                    fontWeight = FontWeight.Bold
                                )
                                Text(
                                    text = "$age · $gender",
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                    modifier = Modifier.padding(top = 2.dp)
                                )
                                if (!dob.isNullOrBlank()) {
                                    Text(
                                        text = "DOB: ${formatClinicDate(dob)}",
                                        style = MaterialTheme.typography.labelSmall,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                                        modifier = Modifier.padding(top = 2.dp)
                                    )
                                }
                                if (!mrn.isNullOrBlank()) {
                                    Text(
                                        text = "MRN: $mrn",
                                        style = MaterialTheme.typography.labelSmall,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                                        modifier = Modifier.padding(top = 1.dp)
                                    )
                                }
                            }
                        }
                    }
                }

                // 2. Recorded Vital Signs (Matches Web Vitals 4-grid)
                item {
                    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            Icon(
                                imageVector = Icons.Default.FavoriteBorder,
                                contentDescription = null,
                                tint = MaterialTheme.colorScheme.primary,
                                modifier = Modifier.size(18.dp)
                            )
                            Text(
                                text = "Recorded vital signs",
                                style = MaterialTheme.typography.titleSmall,
                                fontWeight = FontWeight.Bold
                            )
                        }

                        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            VitalMetricCard(vital = vitals[0], modifier = Modifier.weight(1f))
                            VitalMetricCard(vital = vitals[1], modifier = Modifier.weight(1f))
                        }
                        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            VitalMetricCard(vital = vitals[2], modifier = Modifier.weight(1f))
                            VitalMetricCard(vital = vitals[3], modifier = Modifier.weight(1f))
                        }
                    }
                }

                // 3. Active Problems & Allergies Cards
                item {
                    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                        // Active problems card
                        OutlinedCard(
                            modifier = Modifier.fillMaxWidth(),
                            shape = RoundedCornerShape(14.dp),
                            colors = CardDefaults.outlinedCardColors(containerColor = MaterialTheme.colorScheme.surface)
                        ) {
                            Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                Row(
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                                ) {
                                    Icon(Icons.Default.Description, contentDescription = null, tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(17.dp))
                                    Text("Active problems", style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                                }
                                if (problems.isNotEmpty()) {
                                    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                                        problems.forEach { p ->
                                            Text("• $p", style = MaterialTheme.typography.bodySmall)
                                        }
                                    }
                                } else {
                                    Text("No active problems recorded.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                }
                            }
                        }

                        // Allergies card
                        OutlinedCard(
                            modifier = Modifier.fillMaxWidth(),
                            shape = RoundedCornerShape(14.dp),
                            colors = CardDefaults.outlinedCardColors(containerColor = MaterialTheme.colorScheme.surface)
                        ) {
                            Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                Row(
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                                ) {
                                    Icon(Icons.Default.WarningAmber, contentDescription = null, tint = MaterialTheme.colorScheme.error, modifier = Modifier.size(17.dp))
                                    Text("Allergies", style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.error)
                                }
                                if (listedAllergies.isNotEmpty()) {
                                    FlowRow(
                                        horizontalArrangement = Arrangement.spacedBy(6.dp),
                                        verticalArrangement = Arrangement.spacedBy(6.dp)
                                    ) {
                                        listedAllergies.forEach { item ->
                                            Surface(
                                                shape = RoundedCornerShape(8.dp),
                                                border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.error.copy(alpha = 0.5f)),
                                                color = MaterialTheme.colorScheme.errorContainer.copy(alpha = 0.25f)
                                            ) {
                                                Text(
                                                    text = item,
                                                    style = MaterialTheme.typography.bodySmall,
                                                    fontWeight = FontWeight.SemiBold,
                                                    color = MaterialTheme.colorScheme.error,
                                                    modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp)
                                                )
                                            }
                                        }
                                    }
                                } else {
                                    Text(allergiesEmptyMsg, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                }
                            }
                        }
                    }
                }

                // 6. Section Status Banner
                item {
                    WorkflowStatus(model.busy, model.message)
                    if (model.reviewRequired) {
                        Text(
                            text = "Review current server values before another change. No failed change is retried automatically.",
                            color = MaterialTheme.colorScheme.error,
                            style = MaterialTheme.typography.bodySmall
                        )
                    }
                }

                // 7. Dynamic Section Content (Visits, Medications, Orders, Documents)
                if (model.tab == "Visits") {
                    item {
                        Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Row(
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                                ) {
                                    Icon(Icons.Default.CalendarToday, contentDescription = null, tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(17.dp))
                                    Text("Encounter history", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                                }
                                TextButton(
                                    onClick = { model.reload() },
                                    enabled = !model.busy && page?.busy != true,
                                    contentPadding = PaddingValues(horizontal = 8.dp, vertical = 4.dp)
                                ) {
                                    Icon(Icons.Default.Refresh, contentDescription = null, modifier = Modifier.size(14.dp))
                                    Spacer(Modifier.width(4.dp))
                                    Text("Reload", fontSize = 12.sp)
                                }
                            }
                            Text(
                                text = "Newest recorded dates first. Select a visit to read its notes.",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )

                            if (page != null && page.items.isNotEmpty()) {
                                OutlinedTextField(
                                    value = searchEncounter,
                                    onValueChange = { searchEncounter = it },
                                    placeholder = { Text("Search doctor, date, diagnosis, or notes...") },
                                    leadingIcon = { Icon(Icons.Default.Search, contentDescription = null) },
                                    trailingIcon = {
                                        if (searchEncounter.isNotEmpty()) {
                                            IconButton(onClick = { searchEncounter = "" }) {
                                                Icon(Icons.Default.Clear, contentDescription = "Clear search")
                                            }
                                        }
                                    },
                                    singleLine = true,
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .padding(top = 4.dp),
                                    shape = RoundedCornerShape(12.dp)
                                )
                            }
                        }
                    }
                }

                if (page != null) {
                    if (page.started && filteredItems.isEmpty() && !page.hasMore) {
                        item {
                            Text(
                                text = if (searchEncounter.isNotBlank()) "No matching encounters found."
                                       else "No ${model.tab.lowercase()} recorded for this patient.",
                                style = MaterialTheme.typography.bodyMedium,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                    }

                    items(filteredItems, key = { it.recordId() ?: it.hashCode().toString() }) { item ->
                        if (model.tab == "Visits") {
                            DoctorEncounterCard(
                                item = item,
                                initialExpanded = item.recordId() == focusId
                            )
                        } else {
                            SavedRecord(
                                row = item,
                                initialExpanded = item.recordId() == focusId,
                                documentKind = when (model.tab) {
                                    "Orders" -> "order"
                                    "Documents" -> "document"
                                    else -> null
                                },
                                signedVisit = false
                            )
                            if (model.tab == "Medications" && item.text("status")?.equals("Active", true) == true) {
                                TextButton(onClick = { reconcile = item }, enabled = !model.busy && !model.reviewRequired) {
                                    Text("Reconcile medication status")
                                }
                            }
                        }
                    }

                    if (page.hasMore || page.error != null) {
                        item {
                            OutlinedButton(
                                onClick = { model.more() },
                                enabled = !page.busy,
                                modifier = Modifier.fillMaxWidth().heightIn(min = 44.dp),
                                shape = RoundedCornerShape(12.dp)
                            ) {
                                Text(if (page.error != null) "Retry page" else "Load more ${model.tab.lowercase()}")
                            }
                        }
                    }
                }
            }
        }
    }

    if (reload) {
        AlertDialog(
            onDismissRequest = { reload = false },
            title = { Text("Reload record?") },
            text = { Text("Current server information replaces the loaded record. Unsubmitted edit text remains until you change it.") },
            confirmButton = { TextButton(onClick = { reload = false; model.reload() }) { Text("Reload") } },
            dismissButton = { TextButton(onClick = { reload = false }) { Text("Cancel") } }
        )
    }

    if (edit) {
        AlertDialog(
            onDismissRequest = { if (!model.busy) edit = false },
            title = { Text("Update patient information") },
            text = {
                Column {
                    DoctorChoices("Field", model.field, listOf("address", "contactNumber", "email", "activeProblems", "chronicConditions", "bloodType", "sexAtBirth", "isPregnant"), !model.busy) {
                        model.field = it
                        model.beginField()
                    }
                    Text("Only this field is changed. Lists use one entry per line; pregnancy uses true or false. Missing values stay unknown.")
                    WorkflowField("Value", model.value, 4000, !model.busy && !model.unknown && model.fieldReadable, valid = model.fieldReadable && runCatching { chartPatch(model.field, model.value, model.unknown) }.isSuccess) {
                        model.value = it
                    }
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Checkbox(model.unknown, { model.unknown = it }, enabled = !model.busy && model.fieldReadable)
                        Text("Explicitly clear this field to unknown")
                    }
                    WorkflowStatus(model.busy, model.message)
                }
            },
            confirmButton = {
                TextButton(
                    onClick = { model.edit() },
                    enabled = !model.busy && !model.reviewRequired && model.fieldReadable && runCatching { chartPatch(model.field, model.value, model.unknown) }.isSuccess
                ) {
                    Text("Save field")
                }
            },
            dismissButton = {
                TextButton(onClick = { edit = false }, enabled = !model.busy) { Text("Done") }
            }
        )
    }

    reconcile?.let { medication ->
        AlertDialog(
            onDismissRequest = { if (!model.busy) reconcile = null },
            title = { Text("Reconcile medication") },
            text = {
                Column {
                    Text("${medication.text("name") ?: "Medication"}. The signed prescription stays unchanged.")
                    DoctorChoices("New ledger status", status, listOf("Completed", "Discontinued"), !model.busy) { status = it }
                    WorkflowField("Clinical reconciliation reason", model.reason, 2000, !model.busy) { model.reason = it }
                    WorkflowStatus(model.busy, model.message)
                }
            },
            confirmButton = {
                TextButton(
                    onClick = { model.reconcile(medication, status); reconcile = null },
                    enabled = !model.busy && !model.reviewRequired && model.reason.trim().isNotEmpty()
                ) {
                    Text("Confirm status change")
                }
            },
            dismissButton = {
                TextButton(onClick = { reconcile = null }, enabled = !model.busy) { Text("Cancel") }
            }
        )
    }
}

internal data class EncounterSoapNote(val key: String, val title: String, val text: String)
internal data class EncounterAddendum(val text: String, val date: String)

internal fun extractEncounterDoctor(row: JsonObject): String {
    val raw = listOf(
        row.text("doctorName"),
        row.text("doctor"),
        row.text("finalizedBy"),
        row.text("createdByName")
    ).mapNotNull { it?.let { cleanClinicalText(it) }?.trim() }
        .firstOrNull { it.isNotBlank() }

    if (raw.isNullOrBlank()) return "Clinician not recorded"
    val lower = raw.lowercase(Locale.ENGLISH)
    if (lower in listOf("unknown", "none", "unknown doctor", "clinician not recorded", "patient name unavailable") ||
        raw.contains("@") || raw.matches(Regex("^[A-Za-z0-9_-]{20,}$"))) {
        return "Clinician not recorded"
    }
    return raw
}

internal fun formatEncounterDay(row: JsonObject): String {
    val day = patientEncounterDay(row).ifBlank {
        clinicRecordDay(row.text("date")).ifBlank {
            clinicRecordDay(row.text("created_at"))
        }
    }
    return if (day.isNotEmpty()) {
        formatClinicDate(day)
    } else {
        val rawDate = row.text("encounterDate") ?: row.text("date") ?: row.text("created_at")
        formatClinicDate(rawDate)
    }
}

internal fun extractEncounterNotes(row: JsonObject): List<EncounterSoapNote> {
    val soap = row.get("soap")?.takeIf { it.isJsonObject }?.asJsonObject
    val defs = listOf(
        "subjective" to "History / symptoms",
        "objective" to "Examination / findings",
        "assessment" to "Assessment",
        "plan" to "Care plan"
    )
    val notes = if (soap != null) {
        defs.mapNotNull { (key, title) ->
            val raw = soap.get(key)?.let { el ->
                if (el.isJsonPrimitive && el.asJsonPrimitive.isString) cleanClinicalText(el.asString)
                else if (el.isJsonObject) cleanClinicalText(el.asJsonObject.text("text") ?: el.asJsonObject.text("value"))
                else null
            }?.trim()
            if (!raw.isNullOrBlank()) EncounterSoapNote(key, title, raw) else null
        }
    } else emptyList()

    if (notes.isNotEmpty()) return notes

    val snapshot = row.get("clinicalSnapshot")?.takeIf { it.isJsonObject }?.asJsonObject
    val snapshotNotes = snapshot?.get("notes")?.takeIf { it.isJsonObject }?.asJsonObject
    if (snapshotNotes != null) {
        return defs.mapNotNull { (key, title) ->
            val raw = snapshotNotes.text(key)?.let { cleanClinicalText(it) }?.trim()
            if (!raw.isNullOrBlank()) EncounterSoapNote(key, title, raw) else null
        }
    }
    return emptyList()
}

internal fun extractEncounterAddenda(row: JsonObject): List<EncounterAddendum> {
    val arr = row.get("addenda")?.takeIf { it.isJsonArray }?.asJsonArray ?: return emptyList()
    return arr.mapNotNull { el ->
        val obj = el.takeIf { it.isJsonObject }?.asJsonObject ?: return@mapNotNull null
        val text = cleanClinicalText(obj.text("text")).trim()
        if (text.isBlank()) return@mapNotNull null
        val rawDate = obj.text("signedAt") ?: obj.text("created_at") ?: obj.text("date")
        val day = clinicRecordDay(rawDate).ifBlank { rawDate }
        val dateStr = formatClinicDate(day)
        EncounterAddendum(text, dateStr)
    }
}

internal fun getEncounterSortMillis(item: JsonObject): Long {
    val dateStr = item.text("encounterDate") ?: item.text("date") ?: item.text("created_at") ?: item.text("finalizedAt")
    if (dateStr.isNullOrBlank()) return 0L
    val clean = dateStr.trim()
    return runCatching {
        if (clean.matches(Regex(".*T.*(?:Z|[+-][0-9]{2}:?[0-9]{2})$", RegexOption.IGNORE_CASE))) {
            val offset = clean.replace(Regex("([+-][0-9]{2})([0-9]{2})$"), "$1:$2")
            OffsetDateTime.parse(offset).toInstant().toEpochMilli()
        } else if (clean.matches(Regex("^[0-9]{4}-[0-9]{2}-[0-9]{2}.*"))) {
            LocalDate.parse(clean.take(10)).atStartOfDay(ManilaZone).toInstant().toEpochMilli()
        } else {
            val day = clinicRecordDay(clean)
            if (day.isNotEmpty()) {
                LocalDate.parse(day).atStartOfDay(ManilaZone).toInstant().toEpochMilli()
            } else 0L
        }
    }.getOrDefault(0L)
}

@Composable
private fun DoctorEncounterCard(
    item: JsonObject,
    initialExpanded: Boolean = false
) {
    var expanded by remember(item.recordId()) { mutableStateOf(initialExpanded) }
    var openFullVisit by remember(item.recordId()) { mutableStateOf(false) }

    val rawStatus = item.text("status")?.trim()?.lowercase(Locale.ENGLISH) ?: ""
    val statusLabel = when (rawStatus) {
        "finalized" -> "Finalized"
        "draft" -> "Draft"
        "completed" -> "Completed"
        "pending" -> "Pending"
        "cancelled", "canceled" -> "Cancelled"
        "in progress", "in-progress" -> "In progress"
        else -> item.text("status")?.trim()?.ifBlank { null } ?: "Status not recorded"
    }
    val isDraft = rawStatus in listOf("draft", "pending", "in progress", "in-progress")

    val displayDate = formatEncounterDay(item)
    val type = cleanClinicalText(item.text("type")).ifBlank { "Consultation" }
    val doctor = extractEncounterDoctor(item)
    val diagnosis = cleanClinicalText(item.text("finalDiagnosis") ?: item.text("diagnosis"))
    val notes = remember(item) { extractEncounterNotes(item) }
    val addenda = remember(item) { extractEncounterAddenda(item) }

    Surface(
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(14.dp)),
        shape = RoundedCornerShape(14.dp),
        border = BorderStroke(1.dp, Color(0xFFE2E8F0)),
        color = Color.White
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(14.dp)
        ) {
            // Header: Collapsed summary view matching Web (Photo 4)
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .clickable { expanded = !expanded },
                verticalAlignment = Alignment.Top
            ) {
                // Calendar icon container
                Box(
                    modifier = Modifier
                        .size(40.dp)
                        .clip(RoundedCornerShape(10.dp))
                        .background(Color(0xFFEFF6FF)),
                    contentAlignment = Alignment.Center
                ) {
                    Icon(
                        imageVector = Icons.Default.CalendarToday,
                        contentDescription = null,
                        modifier = Modifier.size(18.dp),
                        tint = Color(0xFF2563EB)
                    )
                }

                Spacer(Modifier.width(12.dp))

                // Middle summary text
                Column(
                    modifier = Modifier.weight(1f)
                ) {
                    // Top line: Date and Status pill
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text(
                            text = displayDate,
                            fontSize = 14.sp,
                            fontWeight = FontWeight.SemiBold,
                            color = Color(0xFF0F172A)
                        )

                        // Status pill badge
                        Surface(
                            shape = RoundedCornerShape(12.dp),
                            border = BorderStroke(
                                1.dp,
                                if (isDraft) Color(0xFFFDE68A) else Color(0xFFE2E8F0)
                            ),
                            color = if (isDraft) Color(0xFFFFFBEB) else Color(0xFFF8FAFC)
                        ) {
                            Text(
                                text = statusLabel,
                                fontSize = 10.sp,
                                fontWeight = FontWeight.Medium,
                                color = if (isDraft) Color(0xFFB45309) else Color(0xFF475569),
                                modifier = Modifier.padding(horizontal = 8.dp, vertical = 2.dp)
                            )
                        }
                    }

                    // Encounter Type
                    Text(
                        text = type,
                        fontSize = 13.sp,
                        color = Color(0xFF1E293B),
                        modifier = Modifier.padding(top = 2.dp)
                    )

                    // Doctor row
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        modifier = Modifier.padding(top = 3.dp)
                    ) {
                        Icon(
                            imageVector = Icons.Default.Person,
                            contentDescription = null,
                            modifier = Modifier.size(13.dp),
                            tint = Color(0xFF64748B)
                        )
                        Spacer(Modifier.width(4.dp))
                        Text(
                            text = doctor,
                            fontSize = 12.sp,
                            color = Color(0xFF64748B)
                        )
                    }

                    // Toggle text
                    Text(
                        text = if (expanded) "Hide encounter details" else "Read encounter details",
                        fontSize = 11.sp,
                        color = Color(0xFF64748B),
                        modifier = Modifier.padding(top = 6.dp)
                    )
                }

                Spacer(Modifier.width(8.dp))

                // Chevron icon
                Icon(
                    imageVector = if (expanded) Icons.Default.KeyboardArrowUp else Icons.Default.KeyboardArrowDown,
                    contentDescription = null,
                    tint = Color(0xFF94A3B8),
                    modifier = Modifier
                        .size(20.dp)
                        .padding(top = 2.dp)
                )
            }

            // Expanded view (Photo 5)
            if (expanded) {
                HorizontalDivider(
                    modifier = Modifier.padding(top = 12.dp, bottom = 12.dp),
                    color = Color(0xFFF1F5F9),
                    thickness = 1.dp
                )

                if (isDraft) {
                    Text(
                        text = "This encounter is still in progress. Its notes have not been finalized.",
                        fontSize = 12.sp,
                        color = Color(0xFFB45309),
                        modifier = Modifier.padding(bottom = 10.dp)
                    )
                }

                // Recorded diagnosis card
                if (diagnosis.isNotBlank()) {
                    Surface(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(bottom = 10.dp),
                        shape = RoundedCornerShape(10.dp),
                        border = BorderStroke(1.dp, Color(0xFFE2E8F0)),
                        color = Color.White
                    ) {
                        Column(modifier = Modifier.padding(12.dp)) {
                            Text(
                                text = "Recorded diagnosis",
                                fontSize = 11.sp,
                                fontWeight = FontWeight.Medium,
                                color = Color(0xFF64748B)
                            )
                            Spacer(Modifier.height(4.dp))
                            Text(
                                text = diagnosis,
                                fontSize = 13.sp,
                                fontWeight = FontWeight.SemiBold,
                                color = Color(0xFF0F172A),
                                lineHeight = 18.sp
                            )
                        }
                    }
                }

                // SOAP clinical notes mini cards
                if (notes.isNotEmpty()) {
                    Column(
                        modifier = Modifier.fillMaxWidth(),
                        verticalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        notes.forEach { note ->
                            EncounterMiniNoteCard(note = note)
                        }
                    }
                } else {
                    Text(
                        text = "No clinical notes recorded for this encounter.",
                        fontSize = 12.sp,
                        color = Color(0xFF64748B),
                        modifier = Modifier.padding(vertical = 4.dp)
                    )
                }

                // Recorded addenda
                if (addenda.isNotEmpty()) {
                    Text(
                        text = "Recorded addenda",
                        fontSize = 12.sp,
                        fontWeight = FontWeight.SemiBold,
                        color = Color(0xFF0F172A),
                        modifier = Modifier.padding(top = 8.dp, bottom = 6.dp)
                    )
                    Column(
                        modifier = Modifier.fillMaxWidth(),
                        verticalArrangement = Arrangement.spacedBy(6.dp)
                    ) {
                        addenda.forEach { addendum ->
                            Surface(
                                modifier = Modifier.fillMaxWidth(),
                                shape = RoundedCornerShape(10.dp),
                                border = BorderStroke(1.dp, Color(0xFFE2E8F0)),
                                color = Color(0xFFF8FAFC)
                            ) {
                                Column(modifier = Modifier.padding(10.dp)) {
                                    Text(
                                        text = addendum.date.ifBlank { "Date not recorded" },
                                        fontSize = 11.sp,
                                        color = Color(0xFF64748B)
                                    )
                                    Spacer(Modifier.height(4.dp))
                                    Text(
                                        text = addendum.text,
                                        fontSize = 13.sp,
                                        lineHeight = 19.sp,
                                        color = Color(0xFF334155)
                                    )
                                }
                            }
                        }
                    }
                }

                // Read full visit / append addendum link
                val recordId = item.recordId()
                if (!recordId.isNullOrBlank()) {
                    TextButton(
                        onClick = { openFullVisit = true },
                        contentPadding = PaddingValues(0.dp),
                        modifier = Modifier.padding(top = 4.dp)
                    ) {
                        Text(
                            text = "Read full visit / append addendum",
                            fontSize = 12.sp,
                            fontWeight = FontWeight.SemiBold,
                            color = MaterialTheme.colorScheme.primary
                        )
                    }
                }
            }
        }
    }

    if (openFullVisit) {
        item.recordId()?.let { id ->
            SignedVisitDialog(id = id) { openFullVisit = false }
        }
    }
}

@Composable
private fun EncounterMiniNoteCard(note: EncounterSoapNote) {
    var noteOpen by remember { mutableStateOf(true) }

    Surface(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(12.dp),
        border = BorderStroke(1.dp, Color(0xFFE2E8F0)),
        color = Color.White
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(12.dp)
        ) {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .clickable { noteOpen = !noteOpen },
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = note.title,
                    fontSize = 12.sp,
                    fontWeight = FontWeight.SemiBold,
                    color = Color(0xFF0F172A)
                )

                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(4.dp)
                ) {
                    Text(
                        text = if (noteOpen) "Collapse note" else "Read full note",
                        fontSize = 11.sp,
                        color = Color(0xFF64748B)
                    )
                    Icon(
                        imageVector = if (noteOpen) Icons.Default.KeyboardArrowUp else Icons.Default.KeyboardArrowDown,
                        contentDescription = null,
                        modifier = Modifier.size(14.dp),
                        tint = Color(0xFF94A3B8)
                    )
                }
            }

            if (!noteOpen) {
                Text(
                    text = note.text,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                    fontSize = 13.sp,
                    lineHeight = 18.sp,
                    color = Color(0xFF64748B),
                    modifier = Modifier.padding(top = 6.dp)
                )
            } else {
                HorizontalDivider(
                    modifier = Modifier.padding(vertical = 8.dp),
                    color = Color(0xFFF1F5F9),
                    thickness = 1.dp
                )
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .heightIn(min = 36.dp, max = 150.dp)
                        .verticalScroll(rememberScrollState())
                ) {
                    Text(
                        text = note.text,
                        fontSize = 13.sp,
                        lineHeight = 19.sp,
                        color = Color(0xFF334155)
                    )
                }
            }
        }
    }
}
