package com.example.ehrnexus.data.model

import java.time.*
import java.time.format.DateTimeFormatter
import java.util.Locale

// Same terminal states and clinician-authored diagnosis rule as the web reader.
fun activeCareOrders(rows: List<ClinicalOrder>): List<ClinicalOrder> = rows.filter {
    it.status.orEmpty().trim().lowercase(Locale.ROOT) !in setOf("completed", "cancelled", "canceled", "declined")
}.sortedByDescending { careTimestamp(it.createdAt ?: it.date) }

fun recordedDiagnosisCount(rows: List<ConsultationHistoryItem>): Int = rows.count {
    it.status.orEmpty().trim().equals("finalized", ignoreCase = true) &&
        it.finalDiagnosis.orEmpty().replace(Regex("<[^>]*>"), "")
            .replace(Regex("&nbsp;|&#160;|&#x[aA]0;"), " ").trim().isNotEmpty()
}

private fun careTimestamp(value: Any?): Long = when (value) {
    is Map<*, *> -> ((value["_seconds"] ?: value["seconds"]) as? Number)?.toLong()?.times(1000) ?: Long.MIN_VALUE
    is String -> runCatching { Instant.parse(value).toEpochMilli() }.getOrNull()
        ?: runCatching { OffsetDateTime.parse(value).toInstant().toEpochMilli() }.getOrNull()
        ?: runCatching { ZonedDateTime.parse(value, DateTimeFormatter.RFC_1123_DATE_TIME).toInstant().toEpochMilli() }.getOrNull()
        ?: runCatching { LocalDate.parse(value).atStartOfDay(ZoneId.of("Asia/Manila")).toInstant().toEpochMilli() }.getOrNull()
        ?: Long.MIN_VALUE
    else -> Long.MIN_VALUE
}

fun ClinicalOrder.documentGuidance(): String = when (documentStatus?.trim()?.lowercase(Locale.ROOT)) {
    "requires-review" -> "This saved prescription requires clinician review and correction/reissue. Retrying the PDF cannot repair its signed data."
    "pending", "queued" -> "The signed prescription is waiting for its document."
    "processing", "generating" -> "The document is being generated. Refresh its status before taking another action."
    "ready" -> "The prescription document is ready."
    "failed" -> "Document generation failed. The encounter remains signed; generation can be retried after reviewing its status."
    else -> "Document status is unconfirmed. Refresh orders before taking another action."
}
