package com.example.ehrnexus.ui.screens.patient

import com.example.ehrnexus.ui.theme.Tone

import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.ui.graphics.Color
import com.example.ehrnexus.data.model.text
import com.google.gson.JsonElement
import com.google.gson.JsonObject
import java.time.*
import java.time.format.DateTimeFormatter
import java.time.format.ResolverStyle
import java.util.Locale

// Match web recordDay: calendar dates keep their day; instants use clinic time.
fun clinicRecordDay(value: String?): String {
    val raw = value?.trim()?.takeIf { it.isNotEmpty() } ?: return ""
    return runCatching {
        when {
            Regex(".*T.*(?:Z|[+-][0-9]{2}:?[0-9]{2})$", RegexOption.IGNORE_CASE).matches(raw) -> {
                val offset = raw.replace(Regex("([+-][0-9]{2})([0-9]{2})$"), "$1:$2")
                OffsetDateTime.parse(offset).atZoneSameInstant(ManilaZone).toLocalDate()
            }
            Regex("^[A-Za-z]{3},.*").matches(raw) ->
                ZonedDateTime.parse(raw, DateTimeFormatter.RFC_1123_DATE_TIME).withZoneSameInstant(ManilaZone).toLocalDate()
            raw.matches(Regex("[0-9]{4}-[0-9]{2}-[0-9]{2}(?:T.*)?")) -> LocalDate.parse(raw.take(10))
            else -> LocalDate.parse(raw.replace(",", ""), DateTimeFormatter.ofPattern("MMMM d uuuu", Locale.ENGLISH).withResolverStyle(ResolverStyle.STRICT))
        }.toString()
    }.getOrDefault("")
}

fun patientRecordDay(value: JsonElement?): String = runCatching {
    when {
        value == null || value.isJsonNull -> ""
        value.isJsonPrimitive && value.asJsonPrimitive.isString -> clinicRecordDay(value.asString)
        value.isJsonObject -> {
            val stamp = value.asJsonObject
            val seconds = (stamp["seconds"] ?: stamp["_seconds"])?.takeIf { it.isJsonPrimitive && it.asJsonPrimitive.isNumber }?.asBigDecimal
                ?: return@runCatching ""
            Instant.ofEpochMilli(seconds.multiply(java.math.BigDecimal(1000)).longValueExact()).atZone(ManilaZone).toLocalDate().toString()
        }
        else -> ""
    }
}.getOrDefault("")

fun patientEncounterDay(row: JsonObject): String = patientRecordDay(row["encounterDate"]).ifBlank { patientRecordDay(row["date"]) }

fun patientVisitState(status: String?): String = when (status?.trim()?.lowercase(Locale.ENGLISH)) {
    "finalized" -> "finalized"
    "draft", "in progress", "in-progress", "pending" -> "progress"
    "completed" -> "completed"
    "cancelled", "canceled" -> "cancelled"
    else -> "unknown"
}

fun patientVisitStatus(status: String?, palette: com.example.ehrnexus.ui.theme.StatusPalette = com.example.ehrnexus.ui.theme.LightStatusPalette): StatusPresentation {
    val key = patientVisitState(status)
    val label = when (key) {
        "finalized" -> "Finalized"
        "progress" -> if (status?.trim()?.equals("draft", true) == true) "Draft" else "In progress"
        "completed" -> "Completed"
        "cancelled" -> "Cancelled"
        else -> "Status not recorded"
    }
    return when (key) {
        "finalized" -> StatusPresentation(label, palette.successContainer, palette.success, Icons.Default.CheckCircle)
        "progress" -> StatusPresentation(label, palette.neutralContainer, palette.neutral, Icons.Default.Schedule)
        else -> StatusPresentation(label, palette.neutralContainer, palette.neutral, Icons.Default.History)
    }
}

fun patientVisitDoctor(row: JsonObject): String {
    val name = listOf(row.text("doctorName"), row.text("doctor")).map { cleanClinicalText(it) }.firstOrNull {
        it.isNotBlank() && it != row.text("doctorId") && !it.contains('@') &&
            !it.matches(Regex("[A-Za-z0-9_-]{20,}")) &&
            it.lowercase(Locale.ENGLISH) !in listOf("unknown", "none", "unknown doctor", "clinician not recorded")
    }
    return name?.let { formatDoctorName(it) } ?: "Clinician not recorded"
}

data class PatientAddendum(val text: String, val day: String)
fun patientVisitAddenda(row: JsonObject): List<PatientAddendum> {
    if (patientVisitState(row.text("status")) != "finalized") return emptyList()
    return row["addenda"]?.takeIf { it.isJsonArray }?.asJsonArray?.mapNotNull { entry ->
        val note = entry.takeIf { it.isJsonObject }?.asJsonObject ?: return@mapNotNull null
        val text = cleanClinicalText(note.text("text")).takeIf { it.isNotBlank() } ?: return@mapNotNull null
        PatientAddendum(text, listOf("signedAt", "created_at", "date").firstNotNullOfOrNull { field -> patientRecordDay(note[field]).takeIf { it.isNotBlank() } }.orEmpty())
    }?.sortedByDescending { it.day }.orEmpty()
}

fun patientVisitMatches(row: JsonObject, search: String): Boolean {
    val clinical = if (patientVisitState(row.text("status")) == "finalized") {
        val soap = row["soap"]?.takeIf { it.isJsonObject }?.asJsonObject
        listOf(cleanClinicalText(row.text("finalDiagnosis")), cleanClinicalText(soap?.text("assessment")), cleanClinicalText(soap?.text("plan"))) + patientVisitAddenda(row).map { it.text }
    } else emptyList()
    return (listOf(patientEncounterDay(row), patientVisitDoctor(row), cleanClinicalText(row.text("type"))) + clinical)
        .joinToString(" ").contains(search.trim(), ignoreCase = true)
}

fun patientVisitNotice(status: String?): String = when (patientVisitState(status)) {
    "progress" -> "Visit notes are not finalized yet. Your doctor's signed diagnosis and care instructions will appear once the visit is finalized."
    "completed" -> "Historical completed visit. This entry retains its recorded status; finalized clinical notes are not available."
    "cancelled" -> "Cancelled visit record. Finalized clinical notes are not available for this entry."
    else -> "Visit status is not recorded. Contact your care team for questions about this entry."
}

fun patientEncounterVitals(row: JsonObject): PatientVitals? {
    if (patientVisitState(row.text("status")) != "finalized" || patientEncounterDay(row).isEmpty()) return null
    val snapshot = row["clinicalSnapshot"]?.takeIf { it.isJsonObject }?.asJsonObject ?: return null
    val vitals = snapshot["vitals"]?.takeIf { it.isJsonObject }?.asJsonObject ?: return null
    fun number(key: String) = vitals[key]?.takeIf {
        it.isJsonPrimitive && (it.asJsonPrimitive.isNumber || it.asJsonPrimitive.isString)
    }?.asString?.takeIf { it.isNotBlank() }?.toDoubleOrNull()?.takeIf { it.isFinite() }
    val bp = vitals.text("bp")?.takeIf { it.matches(Regex("[0-9]{2,3}/[0-9]{2,3}")) }?.let { "$it mmHg" }
    val hr = number("hr")?.let { "${it.toString().removeSuffix(".0")} beats/min" }
    val celsius = number("temp")?.let { when (vitals.text("temperatureUnit")) { "C" -> it; "F" -> (it - 32) * 5 / 9; else -> null } }
    val temp = celsius?.let { String.format(Locale.ENGLISH, "%.1f °C", it) }
    if (bp == null && hr == null && temp == null) return null
    return PatientVitals(bloodPressure = bp, heartRate = hr, temperature = temp)
}
