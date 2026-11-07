package com.example.ehrnexus.data.model

import com.google.gson.JsonObject
import java.time.Instant
import java.time.ZoneId
import java.time.ZonedDateTime
import java.time.format.DateTimeFormatter
import java.util.Locale

object FeedbackPresentation {
    private val MANILA_ZONE = ZoneId.of("Asia/Manila")
    private val DATE_FORMAT = DateTimeFormatter.ofPattern("MMM d, yyyy", Locale.US)
    private val TIME_FORMAT = DateTimeFormatter.ofPattern("h:mm a", Locale.US)

    /**
     * Replicates web feedbackStatus:
     * - 'clinician-reviewed' -> 'reviewed'
     * - predictionLinked && 'pending-clinician-review' -> 'pending'
     * - !predictionLinked -> 'legacy'
     * - otherwise -> 'other'
     */
    fun status(row: JsonObject): String {
        val reviewStatus = row.text("reviewStatus")
        val predictionLinked = row.get("predictionLinked")?.takeIf { !it.isJsonNull }?.asBoolean ?: false
        return when {
            reviewStatus == "clinician-reviewed" -> "reviewed"
            predictionLinked && reviewStatus == "pending-clinician-review" -> "pending"
            !predictionLinked -> "legacy"
            else -> "other"
        }
    }

    fun statusLabel(status: String): String = when (status) {
        "pending" -> "Awaiting review"
        "reviewed" -> "Reviewed"
        "legacy" -> "Needs reconciliation"
        else -> "Review status unavailable"
    }

    fun actionLabel(action: String?): String = when (action?.lowercase()) {
        "accepted" -> "Accepted suggestion"
        "rejected" -> "Rejected suggestion"
        "modified" -> "Modified suggestion"
        else -> "Action not recorded"
    }

    fun patientLabel(row: JsonObject): String {
        val name = row.text("patientName")
        val id = row.text("patientId")
        return when {
            !name.isNullOrBlank() -> name
            !id.isNullOrBlank() -> "Patient name unavailable"
            else -> "Patient not linked"
        }
    }

    fun feedbackDate(value: String?): Pair<String, String> {
        if (value.isNullOrBlank()) return "Date not recorded" to ""
        return runCatching {
            val zdt = if (value.contains('T') || value.endsWith("Z")) {
                Instant.parse(value).atZone(MANILA_ZONE)
            } else {
                ZonedDateTime.parse(value).withZoneSameInstant(MANILA_ZONE)
            }
            zdt.format(DATE_FORMAT) to zdt.format(TIME_FORMAT)
        }.getOrElse {
            runCatching {
                val instant = Instant.ofEpochMilli(value.toLong())
                val zdt = instant.atZone(MANILA_ZONE)
                zdt.format(DATE_FORMAT) to zdt.format(TIME_FORMAT)
            }.getOrDefault("Date not recorded" to "")
        }
    }

    fun validateReview(outcome: String, reason: String): String? {
        val trimmedOutcome = outcome.trim()
        val trimmedReason = reason.trim()
        return when {
            trimmedOutcome.isEmpty() -> "Add a reviewed clinical outcome."
            trimmedReason.length < 10 -> "Review rationale must be at least 10 characters."
            else -> null
        }
    }
}

