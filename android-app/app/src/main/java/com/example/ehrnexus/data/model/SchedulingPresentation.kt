package com.example.ehrnexus.data.model

import java.time.LocalDate
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.util.Locale

data class PresentedAppointment(
    val id: String,
    val patientId: String?,
    val patientLabel: String,
    val doctorId: String?,
    val doctorLabel: String,
    val unassigned: Boolean,
    val typeLabel: String,
    val dateKey: String,
    val timeLabel: String,
    val minutes: Int,
    val durationMinutes: Int?,
    val statusKey: String,
    val statusLabel: String,
    val reason: String?,
    val notes: String?,
    val symptoms: String?,
    val revision: Int,
    val paymentVersion: Int?,
    val paymentStatus: String?,
    val paymentDueAt: String?,
    val checkoutAttemptId: String?,
    val paidCreditMinor: Long?,
    val clinicName: String?,
    val open: Boolean,
    val searchContent: String,
    val raw: Appointment
)

data class ScheduleMetrics(
    val total: Int,
    val confirmed: Int,
    val pending: Int,
    val completed: Int
)

object SchedulingPresentation {

    private val MANILA_ZONE = ZoneId.of("Asia/Manila")
    private val MONTH_NAMES = listOf(
        "january", "february", "march", "april", "may", "june",
        "july", "august", "september", "october", "november", "december"
    )

    val scheduleStatuses: Map<String, String> = linkedMapOf(
        "pending" to "Pending",
        "awaiting_payment" to "Awaiting payment",
        "expired" to "Expired",
        "payment_review" to "Payment needs review",
        "confirmed" to "Confirmed",
        "completed" to "Completed",
        "cancelled" to "Cancelled",
        "declined" to "Declined"
    )

    fun clinicToday(): String = LocalDate.now(MANILA_ZONE).toString()

    fun appointmentDate(value: Any?): String {
        return when (value) {
            is String -> {
                val trimmed = value.trim()
                val isoMatch = Regex("^(\\d{4})-(\\d{2})-(\\d{2})(?:T.*)?$").find(trimmed)
                if (isoMatch != null) {
                    val y = isoMatch.groupValues[1]
                    val m = isoMatch.groupValues[2]
                    val d = isoMatch.groupValues[3]
                    val candidate = "$y-$m-$d"
                    return if (runCatching { LocalDate.parse(candidate).toString() == candidate }.getOrDefault(false)) candidate else ""
                }
                val slashMatch = Regex("^(\\d{1,2})/(\\d{1,2})/(\\d{4})$").find(trimmed)
                if (slashMatch != null) {
                    val m = slashMatch.groupValues[1].padStart(2, '0')
                    val d = slashMatch.groupValues[2].padStart(2, '0')
                    val y = slashMatch.groupValues[3]
                    val candidate = "$y-$m-$d"
                    return if (runCatching { LocalDate.parse(candidate).toString() == candidate }.getOrDefault(false)) candidate else ""
                }
                val dashMatch = Regex("^(\\d{1,2})-(\\d{1,2})-(\\d{4})$").find(trimmed)
                if (dashMatch != null) {
                    val m = dashMatch.groupValues[1].padStart(2, '0')
                    val d = dashMatch.groupValues[2].padStart(2, '0')
                    val y = dashMatch.groupValues[3]
                    val candidate = "$y-$m-$d"
                    return if (runCatching { LocalDate.parse(candidate).toString() == candidate }.getOrDefault(false)) candidate else ""
                }
                val legacyMatch = Regex("^([A-Za-z]+)\\s+(\\d{1,2}),?\\s+(\\d{4})$").find(trimmed)
                if (legacyMatch != null) {
                    val mName = legacyMatch.groupValues[1].lowercase(Locale.ENGLISH)
                    val mIdx = MONTH_NAMES.indexOf(mName)
                    if (mIdx >= 0) {
                        val y = legacyMatch.groupValues[3]
                        val m = (mIdx + 1).toString().padStart(2, '0')
                        val d = legacyMatch.groupValues[2].padStart(2, '0')
                        val candidate = "$y-$m-$d"
                        return if (runCatching { LocalDate.parse(candidate).toString() == candidate }.getOrDefault(false)) candidate else ""
                    }
                }
                ""
            }
            is Map<*, *> -> {
                val seconds = ((value["_seconds"] ?: value["seconds"]) as? Number)?.toLong() ?: return ""
                if (seconds > 0) {
                    runCatching {
                        java.time.Instant.ofEpochSecond(seconds).atZone(MANILA_ZONE).toLocalDate().toString()
                    }.getOrDefault("")
                } else ""
            }
            else -> ""
        }
    }

    fun displayAppointmentDate(key: String, includeWeekday: Boolean = false): String {
        if (key.isBlank()) return "Date not recorded"
        return runCatching {
            val date = LocalDate.parse(key)
            val pattern = if (includeWeekday) "EEEE, MMM d, yyyy" else "MMM d, yyyy"
            date.format(DateTimeFormatter.ofPattern(pattern, Locale.ENGLISH))
        }.getOrDefault("Date not recorded")
    }

    fun formatDisplayDate(value: String): String {
        val trimmed = value.trim()
        val canonical = appointmentDate(trimmed)
        if (canonical.isBlank()) return trimmed
        return runCatching {
            val date = LocalDate.parse(canonical)
            date.format(DateTimeFormatter.ofPattern("MM/dd/yyyy", Locale.ENGLISH))
        }.getOrDefault(trimmed)
    }

    fun appointmentTime(value: String?): Pair<String, Int> {
        val raw = value?.trim().orEmpty()
        val match = Regex("^(\\d{1,2}):(\\d{2})(?:\\s*(AM|PM))?$", RegexOption.IGNORE_CASE).find(raw)
            ?: return Pair("Time not recorded", 1440)
        var hours = match.groupValues[1].toIntOrNull() ?: return Pair("Time not recorded", 1440)
        val minutes = match.groupValues[2].toIntOrNull() ?: return Pair("Time not recorded", 1440)
        val period = match.groupValues[3].uppercase(Locale.ENGLISH)
        if (minutes > 59 || hours > (if (period.isNotEmpty()) 12 else 23) || (period.isNotEmpty() && hours < 1)) {
            return Pair("Time not recorded", 1440)
        }
        if (period.isNotEmpty()) {
            hours = (hours % 12) + (if (period == "PM") 12 else 0)
        }
        val displayHours = if (hours % 12 == 0) 12 else hours % 12
        val amPm = if (hours < 12) "AM" else "PM"
        val label = "$displayHours:${minutes.toString().padStart(2, '0')} $amPm"
        return Pair(label, hours * 60 + minutes)
    }

    fun canonicalTime(value: String?): String {
        val (_, minutes) = appointmentTime(value)
        return if (minutes < 1440) {
            "${(minutes / 60).toString().padStart(2, '0')}:${(minutes % 60).toString().padStart(2, '0')}"
        } else ""
    }

    fun displayName(values: List<String?>, ids: List<String?>, fallback: String): String {
        for (v in values) {
            if (v == null) continue
            val trimmed = v.trim()
            if (trimmed.isBlank()) continue
            if (ids.any { it?.trim() == trimmed }) continue
            if (trimmed.matches(Regex("^[A-Za-z0-9_-]{20,}$"))) continue
            val lower = trimmed.lowercase(Locale.ENGLISH)
            if (lower in listOf("unknown", "none", "unknown doctor", "unknown patient")) continue
            return trimmed
        }
        return fallback
    }

    fun presentAppointment(raw: Appointment): PresentedAppointment {
        val rawStatus = (raw.status ?: "").trim().lowercase(Locale.ENGLISH)
        val normalizedStatus = when (rawStatus) {
            "pending approval" -> "pending"
            "approved" -> "confirmed"
            "canceled" -> "cancelled"
            else -> rawStatus.ifBlank { "unknown" }
        }
        val statusDisplay = scheduleStatuses[normalizedStatus] ?: raw.status?.ifBlank { "Status not recorded" } ?: "Status not recorded"
        val pLabel = displayName(listOf(raw.patientName, raw.patient), listOf(raw.patientId), "Patient name unavailable")
        val dLabel = displayName(listOf(raw.doctorName), listOf(raw.doctorId), "Clinician not recorded")
        val isUnassigned = raw.doctorId.isNullOrBlank() || raw.doctorId in listOf("unknown", "None", "none")
        val dKey = appointmentDate(raw.date)
        val (tLabel, mins) = appointmentTime(raw.time)
        val tType = if (!raw.type.isNullOrBlank()) raw.type.trim() else "Consultation"
        val isOpen = normalizedStatus in listOf("pending", "confirmed")
        val reasonText = raw.reason?.trim().takeIf { !it.isNullOrBlank() }
        val notesText = raw.notes?.trim().takeIf { !it.isNullOrBlank() }
        val symptomsText = (raw.feeQuote?.get("symptoms") as? String)?.trim()?.takeIf { it.isNotBlank() }

        val searchContent = listOf(pLabel, dLabel, tType, reasonText.orEmpty(), notesText.orEmpty())
            .joinToString(" ")
            .lowercase(Locale.ENGLISH)

        return PresentedAppointment(
            id = raw.id.orEmpty(),
            patientId = raw.patientId,
            patientLabel = pLabel,
            doctorId = raw.doctorId,
            doctorLabel = dLabel,
            unassigned = isUnassigned,
            typeLabel = tType,
            dateKey = dKey,
            timeLabel = tLabel,
            minutes = mins,
            durationMinutes = raw.durationMinutes,
            statusKey = normalizedStatus,
            statusLabel = statusDisplay,
            reason = reasonText,
            notes = notesText,
            symptoms = symptomsText,
            revision = raw.revision ?: 0,
            paymentVersion = raw.paymentVersion,
            paymentStatus = raw.paymentStatus,
            paymentDueAt = raw.paymentDueAt,
            checkoutAttemptId = raw.checkoutAttemptId,
            paidCreditMinor = raw.paidCreditMinor,
            clinicName = (raw.feeQuote?.get("clinicName") as? String) ?: raw.clinicName,
            open = isOpen,
            searchContent = searchContent,
            raw = raw
        )
    }

    fun shiftDay(day: String, amount: Int): String {
        return runCatching {
            val date = LocalDate.parse(day)
            date.plusDays(amount.toLong()).toString()
        }.getOrDefault(day)
    }

    fun movePeriod(day: String, view: String, direction: Int): String {
        return runCatching {
            val date = LocalDate.parse(day)
            when (view) {
                "monthly" -> {
                    val originalDay = date.dayOfMonth
                    val targetMonth = date.withDayOfMonth(1).plusMonths(direction.toLong())
                    val maxDayInMonth = targetMonth.lengthOfMonth()
                    targetMonth.withDayOfMonth(minOf(originalDay, maxDayInMonth)).toString()
                }
                "weekly" -> date.plusWeeks(direction.toLong()).toString()
                else -> date.plusDays(direction.toLong()).toString()
            }
        }.getOrDefault(day)
    }

    fun periodDays(day: String, view: String): List<String> {
        return runCatching {
            val date = LocalDate.parse(day)
            when (view) {
                "daily" -> listOf(day)
                "weekly" -> {
                    val dayOfWeek = date.dayOfWeek.value % 7 // Sunday = 0
                    val sunday = date.minusDays(dayOfWeek.toLong())
                    (0..6).map { sunday.plusDays(it.toLong()).toString() }
                }
                "monthly" -> {
                    val first = date.withDayOfMonth(1)
                    val count = date.lengthOfMonth()
                    (0 until count).map { first.plusDays(it.toLong()).toString() }
                }
                else -> listOf(day)
            }
        }.getOrDefault(listOf(day))
    }

    fun calendarDays(day: String, view: String): List<String> {
        val days = periodDays(day, view)
        if (view != "monthly" || days.isEmpty()) return days
        return runCatching {
            val firstDate = LocalDate.parse(days.first())
            val startDayOfWeek = firstDate.dayOfWeek.value % 7 // Sunday = 0
            val calendarStart = firstDate.minusDays(startDayOfWeek.toLong())
            val totalCells = (Math.ceil((days.size + startDayOfWeek) / 7.0) * 7).toInt()
            (0 until totalCells).map { calendarStart.plusDays(it.toLong()).toString() }
        }.getOrDefault(days)
    }

    fun periodLabel(day: String, view: String): String {
        return runCatching {
            val date = LocalDate.parse(day)
            when (view) {
                "monthly" -> date.format(DateTimeFormatter.ofPattern("MMMM yyyy", Locale.ENGLISH))
                "weekly" -> {
                    val days = periodDays(day, "weekly")
                    val start = displayAppointmentDate(days.first())
                    val end = displayAppointmentDate(days.last())
                    "$start – $end"
                }
                else -> displayAppointmentDate(day, includeWeekday = true)
            }
        }.getOrDefault(day)
    }

    fun canEdit(row: PresentedAppointment, doctorId: String?): Boolean {
        return row.open && (row.unassigned || row.doctorId == doctorId)
    }

    // Same rule as the server and the web: the assigned doctor may consult a confirmed booking
    // on any date, including advance bookings.
    @Suppress("UNUSED_PARAMETER")
    fun canStart(row: PresentedAppointment, doctorId: String?, today: String): Boolean {
        return !row.patientId.isNullOrBlank() &&
                row.id.isNotBlank() &&
                row.statusKey == "confirmed" &&
                !row.unassigned &&
                row.doctorId == doctorId
    }

    fun filterAndSortAppointments(
        rows: List<PresentedAppointment>,
        view: String,
        day: String,
        undatedOnly: Boolean,
        query: String = "",
        statusFilter: String = "all"
    ): List<PresentedAppointment> {
        val daysInPeriod = periodDays(day, view).toSet()
        val q = query.trim().lowercase(Locale.ENGLISH)

        return rows.filter { row ->
            val matchesScope = if (undatedOnly) {
                row.dateKey.isBlank()
            } else {
                row.dateKey in daysInPeriod
            }
            val matchesStatus = (statusFilter == "all" || row.statusKey == statusFilter)
            val matchesQuery = q.isEmpty() || row.searchContent.contains(q)

            matchesScope && matchesStatus && matchesQuery
        }.sortedWith(
            compareBy<PresentedAppointment> { it.dateKey.ifBlank { "9999" } }
                .thenBy { it.minutes }
                .thenBy { it.patientLabel }
                .thenBy { it.id }
        )
    }

    fun periodMetrics(rows: List<PresentedAppointment>, periodDaysList: List<String>): ScheduleMetrics {
        val daysSet = periodDaysList.toSet()
        val inPeriod = rows.filter { it.dateKey in daysSet }
        return ScheduleMetrics(
            total = inPeriod.size,
            confirmed = inPeriod.count { it.statusKey == "confirmed" },
            pending = inPeriod.count { it.statusKey == "pending" },
            completed = inPeriod.count { it.statusKey == "completed" }
        )
    }
}

