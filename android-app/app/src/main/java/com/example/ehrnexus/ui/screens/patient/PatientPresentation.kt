package com.example.ehrnexus.ui.screens.patient

import com.example.ehrnexus.ui.theme.Tone

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.HelpOutline
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.ehrnexus.data.model.Appointment
import com.example.ehrnexus.data.model.text
import com.google.gson.JsonObject
import java.text.NumberFormat
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.util.Locale

// Manila timezone is authoritative for clinic operations
val ManilaZone: ZoneId = ZoneId.of("Asia/Manila")

fun clinicToday(): String = LocalDate.now(ManilaZone).toString()

fun formatClinicDate(dateStr: String?, pattern: String = "MMM d, yyyy"): String {
    val day = clinicRecordDay(dateStr)
    return if (day.isEmpty()) "Date not recorded" else
        LocalDate.parse(day).format(DateTimeFormatter.ofPattern(pattern, Locale.ENGLISH))
}

fun formatClinicTime(timeStr: String?): String {
    if (timeStr.isNullOrBlank()) return "Time not recorded"
    val clean = timeStr.trim()
    val match = Regex("""^(\d{1,2}):(\d{2})(?:\s*(AM|PM))?$""", RegexOption.IGNORE_CASE).find(clean)
        ?: return clean
    var hours = match.groupValues[1].toIntOrNull() ?: return clean
    val minutes = match.groupValues[2].toIntOrNull() ?: return clean
    val period = match.groupValues[3].uppercase(Locale.ENGLISH)
    if (period.isNotEmpty()) {
        if (hours == 12 && period == "AM") hours = 0
        else if (hours < 12 && period == "PM") hours += 12
    }
    val h = if (hours % 12 == 0) 12 else hours % 12
    val ampm = if (hours < 12) "AM" else "PM"
    return "%d:%02d %s".format(h, minutes, ampm)
}

fun formatDoctorName(name: String?): String {
    if (name.isNullOrBlank()) return "Clinician not recorded"
    val trimmed = name.trim()
    if (trimmed.equals("Clinician not recorded", ignoreCase = true) ||
        trimmed.equals("Your care team", ignoreCase = true) ||
        trimmed.equals("Unknown Doctor", ignoreCase = true) ||
        trimmed.contains("@")) {
        return "Care team clinician"
    }
    return if (trimmed.startsWith("Dr.", ignoreCase = true) || trimmed.startsWith("Dr ", ignoreCase = true)) {
        trimmed
    } else {
        "Dr. $trimmed"
    }
}

fun formatMoney(amountMinor: Long, currency: String = "PHP"): String {
    val fmt = NumberFormat.getCurrencyInstance(Locale.forLanguageTag("en-PH"))
    fmt.currency = java.util.Currency.getInstance(currency)
    return fmt.format(amountMinor / 100.0)
}

fun appointmentDaysAway(dateStr: String?, today: String = clinicToday()): Long {
    if (dateStr.isNullOrBlank()) return -1L
    return runCatching {
        val target = LocalDate.parse(dateStr.take(10))
        val current = LocalDate.parse(today.take(10))
        java.time.temporal.ChronoUnit.DAYS.between(current, target)
    }.getOrDefault(-1L)
}

fun cleanClinicalText(value: String?): String {
    if (value.isNullOrBlank()) return ""
    return value
        .replace(Regex("""<(?:br|p|div|li|h[1-6]|tr)\s*/?>""", RegexOption.IGNORE_CASE), "\n")
        .replace(Regex("""<[^>]*>"""), "")
        .replace("&nbsp;", " ")
        .replace("&amp;", "&")
        .replace("&lt;", "<")
        .replace("&gt;", ">")
        .replace("&quot;", "\"")
        .replace(Regex("""\n\s*\n\s*\n+"""), "\n\n")
        .trim()
}

// Normalized status keys matching web patientAppointment
fun appointmentStatusKey(status: String?): String {
    val raw = status?.trim()?.lowercase(Locale.ENGLISH) ?: ""
    return when (raw) {
        "approved" -> "confirmed"
        "canceled" -> "cancelled"
        "awaiting payment" -> "awaiting_payment"
        "pending approval" -> "pending"
        else -> raw
    }
}

fun isUpcomingAppointment(apt: Appointment, today: String = clinicToday()): Boolean {
    val key = appointmentStatusKey(apt.status)
    val date = apt.displayDate
    return key in listOf("confirmed", "pending", "awaiting_payment", "payment_review") &&
            date.isNotBlank() && date >= today
}

fun isHistoricalAppointment(apt: Appointment, today: String = clinicToday()): Boolean {
    val key = appointmentStatusKey(apt.status)
    val date = apt.displayDate
    return key in listOf("completed", "cancelled", "declined", "expired") ||
            (date.isNotBlank() && date < today)
}

fun isAppointmentEditable(apt: Appointment, today: String = clinicToday()): Boolean {
    val days = appointmentDaysAway(apt.displayDate, today)
    val key = appointmentStatusKey(apt.status)
    val upcoming = isUpcomingAppointment(apt, today)
    val paid = apt.paymentStatus?.equals("paid", ignoreCase = true) == true
    val hasCheckout = !apt.checkoutAttemptId.isNullOrBlank()
    return upcoming && days >= 3 && key in listOf("pending", "confirmed") && !hasCheckout && !paid
}

data class StatusPresentation(
    val label: String,
    val containerColor: Color,
    val contentColor: Color,
    val icon: ImageVector
)

fun appointmentStatusPresentation(status: String?, palette: com.example.ehrnexus.ui.theme.StatusPalette = com.example.ehrnexus.ui.theme.LightStatusPalette): StatusPresentation {
    val key = appointmentStatusKey(status)
    return when (key) {
        "confirmed" -> StatusPresentation("Confirmed", palette.successContainer, palette.success, Icons.Default.CheckCircle)
        "pending" -> StatusPresentation("Under review", palette.neutralContainer, palette.neutral, Icons.Default.Schedule)
        "awaiting_payment" -> StatusPresentation("Awaiting payment", palette.violetContainer, palette.violet, Icons.Default.Payment)
        "payment_review" -> StatusPresentation("Payment needs review", palette.neutralContainer, palette.neutral, Icons.Default.Warning)
        "completed" -> StatusPresentation("Completed", palette.infoContainer, palette.info, Icons.Default.TaskAlt)
        "cancelled" -> StatusPresentation("Cancelled", palette.neutralContainer, palette.neutral, Icons.Default.Cancel)
        "declined" -> StatusPresentation("Declined", palette.problemContainer, palette.problem, Icons.Default.HighlightOff)
        "expired" -> StatusPresentation("Expired", palette.neutralContainer, palette.neutral, Icons.Default.HistoryToggleOff)
        else -> StatusPresentation("Status not recorded", palette.neutralContainer, palette.neutral, Icons.AutoMirrored.Filled.HelpOutline)
    }
}

@Composable
fun PatientStatusBadge(status: String?, modifier: Modifier = Modifier) {
    val pres = appointmentStatusPresentation(status, com.example.ehrnexus.ui.theme.LocalStatusPalette.current)
    Surface(
        shape = RoundedCornerShape(20.dp),
        color = pres.containerColor,
        modifier = modifier
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 10.dp, vertical = 4.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(4.dp)
        ) {
            Icon(pres.icon, contentDescription = null, tint = pres.contentColor, modifier = Modifier.size(13.dp))
            Text(pres.label, fontSize = 11.sp, fontWeight = FontWeight.SemiBold, color = pres.contentColor)
        }
    }
}

@Composable
fun PatientGenericBadge(label: String, containerColor: Color, contentColor: Color, icon: ImageVector? = null, modifier: Modifier = Modifier) {
    Surface(
        shape = RoundedCornerShape(20.dp),
        color = containerColor,
        modifier = modifier
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 10.dp, vertical = 4.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(4.dp)
        ) {
            icon?.let { Icon(it, contentDescription = null, tint = contentColor, modifier = Modifier.size(13.dp)) }
            Text(label, fontSize = 11.sp, fontWeight = FontWeight.SemiBold, color = contentColor)
        }
    }
}

fun extractRecordYear(dateStr: String?): String? {
    if (dateStr.isNullOrBlank()) return null
    val match = Regex("""\b(20\d{2})\b""").find(dateStr)
    return match?.groupValues?.get(1)
}

data class PatientVitals(
    val bloodPressure: String? = null,
    val heartRate: String? = null,
    val temperature: String? = null,
    val respiratoryRate: String? = null,
    val oxygenSaturation: String? = null
)

fun parsePatientVitals(row: JsonObject): PatientVitals? {
    val vitalsObj = row.getAsJsonObject("clinicalSnapshot")?.getAsJsonObject("vitals")
        ?: row.getAsJsonObject("vitals")
        ?: return null
    val bp = vitalsObj.text("bp")?.takeIf { it.isNotBlank() }
    val hr = vitalsObj.text("hr")?.takeIf { it.isNotBlank() }?.let { "$it beats/min" }
    val rawTemp = vitalsObj.text("temp")?.takeIf { it.isNotBlank() }
    val tempUnit = vitalsObj.text("temperatureUnit") ?: "C"
    val temp = rawTemp?.let { "$it °$tempUnit" }
    val rr = vitalsObj.text("rr")?.takeIf { it.isNotBlank() }?.let { "$it breaths/min" }
    val o2 = vitalsObj.text("spo2")?.takeIf { it.isNotBlank() }?.let { "$it%" }
    if (bp == null && hr == null && temp == null && rr == null && o2 == null) return null
    return PatientVitals(bp, hr, temp, rr, o2)
}

fun requestStatusPresentation(status: String?, palette: com.example.ehrnexus.ui.theme.StatusPalette = com.example.ehrnexus.ui.theme.LightStatusPalette): StatusPresentation {
    val key = status?.trim()?.lowercase(Locale.ENGLISH) ?: ""
    return when {
        key in listOf("released", "ready for download") ->
            StatusPresentation("Ready for download", palette.successContainer, palette.success, Icons.Default.Download)
        key in listOf("approved", "ready for release") ->
            StatusPresentation("Ready for release", palette.violetContainer, palette.violet, Icons.Default.CheckCircle)
        key in listOf("processing", "in progress", "in-progress") ->
            StatusPresentation("In progress", palette.infoContainer, palette.info, Icons.Default.Schedule)
        key in listOf("rejected", "declined", "cancelled", "canceled") ->
            StatusPresentation("Declined", palette.problemContainer, palette.problem, Icons.Default.Cancel)
        else ->
            StatusPresentation("Submitted", palette.neutralContainer, palette.neutral, Icons.Default.Pending)
    }
}
