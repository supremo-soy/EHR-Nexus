package com.example.ehrnexus.data.model

import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

enum class ClinicalOrderKind(val key: String, val displayLabel: String) {
    PRESCRIPTION("prescription", "Prescription"),
    LABORATORY("laboratory", "Laboratory request"),
    IMAGING("imaging", "Imaging"),
    REFERRAL("referral", "Referral"),
    OTHER("other", "Other");

    companion object {
        fun fromType(rawType: String?): ClinicalOrderKind {
            val key = rawType?.trim()?.lowercase().orEmpty()
            return when {
                key in listOf("prescription", "medication") -> PRESCRIPTION
                key in listOf("laboratory request", "laboratory", "lab", "lab test") -> LABORATORY
                key in listOf("imaging", "radiology", "imaging request") -> IMAGING
                key in listOf("referral", "specialist referral") -> REFERRAL
                else -> OTHER
            }
        }
    }
}

enum class ClinicalOrderBucket(val key: String, val label: String) {
    OPEN("open", "Open"),
    SUBMITTED("submitted", "Awaiting review"),
    COMPLETED("completed", "Completed"),
    CANCELLED("cancelled", "Cancelled"),
    OTHER("other", "Other");
}

data class PresentedClinicalOrder(
    val raw: ClinicalOrder,
    val id: String,
    val patient: String,
    val patientId: String?,
    val details: String,
    val medications: List<OrderMedication>,
    val kind: ClinicalOrderKind,
    val type: String,
    val status: String,
    val label: String,
    val bucket: ClinicalOrderBucket,
    val closed: Boolean,
    val attached: Boolean,
    val day: String,
    val timeMillis: Long,
    val priority: String,
    val urgent: Boolean,
    val canUpload: Boolean,
    val canManage: Boolean,
    val doctorName: String?,
    val doctorId: String?,
    val pdfUrl: String?,
    val documentStatus: String?,
    val resultId: String?,
    val resultUrl: String?,
    val revision: Int,
    val search: String
) {
    fun canGenerate(currentDoctorId: String?): Boolean {
        return kind == ClinicalOrderKind.PRESCRIPTION &&
            bucket != ClinicalOrderBucket.CANCELLED &&
            documentStatus?.lowercase() in setOf("pending", "failed", "processing", "ready") &&
            (doctorId.isNullOrBlank() || currentDoctorId.isNullOrBlank() || doctorId == currentDoctorId)
    }
}

fun parseOrderDateToMillis(order: ClinicalOrder): Long {
    fun extractMillis(value: Any?): Long {
        when (value) {
            is Map<*, *> -> {
                val seconds = (value["_seconds"] as? Number)?.toLong()
                    ?: (value["seconds"] as? Number)?.toLong() ?: 0L
                val nanos = (value["_nanoseconds"] as? Number)?.toLong()
                    ?: (value["nanoseconds"] as? Number)?.toLong() ?: 0L
                if (seconds > 0) return seconds * 1000L + (nanos / 1_000_000L)
            }
            is Number -> {
                val n = value.toLong()
                return if (n in 1..99_999_999_999L) n * 1000L else if (n > 0) n else 0L
            }
            is String -> {
                val str = value.trim()
                if (str.isNotBlank() && !str.equals("N/A", ignoreCase = true) && !str.equals("null", ignoreCase = true)) {
                    val parsedCatch = runCatching {
                        java.time.Instant.parse(str).toEpochMilli()
                    }.getOrNull() ?: runCatching {
                        java.time.OffsetDateTime.parse(str).toInstant().toEpochMilli()
                    }.getOrNull() ?: runCatching {
                        java.time.ZonedDateTime.parse(str).toInstant().toEpochMilli()
                    }.getOrNull() ?: runCatching {
                        val zone = java.time.ZoneId.of("Asia/Manila")
                        if (str.length >= 10 && str.matches(Regex("^\\d{4}-\\d{2}-\\d{2}.*"))) {
                            val localDate = java.time.LocalDate.parse(str.substring(0, 10))
                            localDate.atStartOfDay(zone).toInstant().toEpochMilli()
                        } else null
                    }.getOrNull() ?: runCatching {
                        val formats = listOf(
                            SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss.SSS", Locale.US),
                            SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss", Locale.US),
                            SimpleDateFormat("yyyy-MM-dd", Locale.US),
                            SimpleDateFormat("MMM d, yyyy", Locale.US),
                            SimpleDateFormat("MMM dd, yyyy", Locale.US),
                            SimpleDateFormat("MM/dd/yyyy", Locale.US)
                        )
                        var result: Long? = null
                        for (sdf in formats) {
                            try {
                                val d = sdf.parse(str)
                                if (d != null) { result = d.time; break }
                            } catch (_: Exception) {}
                        }
                        result
                    }.getOrNull()
                    if (parsedCatch != null && parsedCatch > 0L) return parsedCatch
                }
            }
            else -> {}
        }
        return 0L
    }

    val createdMillis = extractMillis(order.createdAt)
    val dateMillis = extractMillis(order.date)

    return when {
        createdMillis > 0L && dateMillis > 0L -> maxOf(createdMillis, dateMillis)
        createdMillis > 0L -> createdMillis
        dateMillis > 0L -> dateMillis
        else -> 0L
    }
}

fun formatOrderDay(order: ClinicalOrder, millis: Long): String {
    val zone = java.time.ZoneId.of("Asia/Manila")
    val formatter = java.time.format.DateTimeFormatter.ofPattern("MMM d, yyyy", Locale.ENGLISH)

    if (millis > 0L) {
        val zdt = java.time.Instant.ofEpochMilli(millis).atZone(zone)
        return zdt.format(formatter)
    }

    val candidates = listOf(order.date, order.createdAt)
    for (cand in candidates) {
        if (cand is String) {
            val s = cand.trim()
            if (s.isNotBlank() && !s.equals("N/A", ignoreCase = true) && !s.equals("null", ignoreCase = true)) {
                val parsed = runCatching {
                    if (s.length >= 10 && s.matches(Regex("^\\d{4}-\\d{2}-\\d{2}.*"))) {
                        java.time.LocalDate.parse(s.substring(0, 10)).format(formatter)
                    } else null
                }.getOrNull()
                if (parsed != null) return parsed
            }
        }
    }

    return "Date not recorded"
}

fun presentClinicalOrder(order: ClinicalOrder): PresentedClinicalOrder {
    val rawType = order.type?.trim().orEmpty()
    val kind = ClinicalOrderKind.fromType(rawType)
    val displayType = when (kind) {
        ClinicalOrderKind.PRESCRIPTION -> "Prescription"
        ClinicalOrderKind.LABORATORY -> "Laboratory request"
        ClinicalOrderKind.IMAGING -> "Imaging"
        ClinicalOrderKind.REFERRAL -> "Referral"
        ClinicalOrderKind.OTHER -> if (rawType.isNotBlank()) rawType else "Type not recorded"
    }

    val status = order.status?.trim()?.lowercase().orEmpty()
    val closed = status in listOf("completed", "cancelled", "canceled")
    val attached = !order.resultUrl.isNullOrBlank() || !order.resultId.isNullOrBlank()

    val bucket = when {
        status in listOf("cancelled", "canceled") -> ClinicalOrderBucket.CANCELLED
        status == "completed" -> ClinicalOrderBucket.COMPLETED
        status == "submitted" || (kind == ClinicalOrderKind.LABORATORY && attached) -> ClinicalOrderBucket.SUBMITTED
        status in listOf("pending", "processing") -> ClinicalOrderBucket.OPEN
        else -> ClinicalOrderBucket.OTHER
    }

    val statusLabel = when {
        bucket == ClinicalOrderBucket.SUBMITTED -> "Submitted for review"
        status == "pending" -> "Pending"
        status == "processing" -> "In progress"
        status == "completed" -> "Completed"
        status in listOf("cancelled", "canceled") -> "Cancelled"
        status == "draft" -> "Draft"
        status == "unsigned" -> "Unsigned"
        status.isNotBlank() -> status.replaceFirstChar { it.uppercase() }
        else -> "Status not recorded"
    }

    val rawPriority = order.priority?.trim()?.lowercase().orEmpty()
    val priority = when (rawPriority) {
        "stat" -> "STAT"
        "urgent" -> "Urgent"
        "routine" -> "Routine"
        else -> if (order.priority.isNullOrBlank()) "Not recorded" else order.priority
    }
    val urgent = rawPriority in listOf("stat", "urgent") && !closed

    val meds = order.medications ?: emptyList()
    val details = when {
        !order.details.isNullOrBlank() -> order.details.trim()
        meds.isNotEmpty() -> meds.mapNotNull { it.name?.takeIf { n -> n.isNotBlank() } }.joinToString(", ").ifBlank { "Details not recorded" }
        else -> "Details not recorded"
    }

    val patientName = order.patient?.trim()?.takeIf { it.isNotBlank() } ?: "Unknown Patient"
    val millis = parseOrderDateToMillis(order)
    val day = formatOrderDay(order, millis)

    val canUpload = kind == ClinicalOrderKind.LABORATORY && !attached && status in listOf("pending", "processing")
    val canManage = kind != ClinicalOrderKind.PRESCRIPTION && !closed && !attached && status in listOf("pending", "processing")

    val searchTokens = mutableListOf(patientName, details, displayType, statusLabel)
    meds.forEach { item ->
        item.name?.let { searchTokens.add(it) }
        item.genericName?.let { searchTokens.add(it) }
        item.sig?.let { searchTokens.add(it) }
    }
    val searchString = searchTokens.joinToString(" ").lowercase()

    return PresentedClinicalOrder(
        raw = order,
        id = order.id.orEmpty(),
        patient = patientName,
        patientId = order.patientId,
        details = details,
        medications = meds,
        kind = kind,
        type = displayType,
        status = status,
        label = statusLabel,
        bucket = bucket,
        closed = closed,
        attached = attached,
        day = day,
        timeMillis = millis,
        priority = priority,
        urgent = urgent,
        canUpload = canUpload,
        canManage = canManage,
        doctorName = order.doctorName,
        doctorId = order.rawDoctorId(),
        pdfUrl = order.pdfUrl,
        documentStatus = order.documentStatus,
        resultId = order.resultId,
        resultUrl = order.resultUrl,
        revision = order.revision ?: 0,
        search = searchString
    )
}

private fun ClinicalOrder.rawDoctorId(): String? {
    return prescriptionSnapshot?.get("doctorId") as? String
}

fun filterAndSortClinicalOrders(
    orders: List<PresentedClinicalOrder>,
    view: String,
    query: String,
    type: String,
    priority: String,
    sort: String
): List<PresentedClinicalOrder> {
    val cleanQuery = query.trim().lowercase()

    val filtered = orders.filter { row ->
        val matchesView = when (view) {
            "all" -> true
            "urgent" -> row.urgent
            "open" -> row.bucket == ClinicalOrderBucket.OPEN
            "submitted" -> row.bucket == ClinicalOrderBucket.SUBMITTED
            "completed" -> row.bucket == ClinicalOrderBucket.COMPLETED
            "cancelled" -> row.bucket == ClinicalOrderBucket.CANCELLED
            else -> row.bucket.key == view
        }

        val matchesSearch = cleanQuery.isEmpty() || row.search.contains(cleanQuery)

        val matchesType = when (type) {
            "all" -> true
            "prescription" -> row.kind == ClinicalOrderKind.PRESCRIPTION
            "laboratory" -> row.kind == ClinicalOrderKind.LABORATORY
            "imaging" -> row.kind == ClinicalOrderKind.IMAGING
            "referral" -> row.kind == ClinicalOrderKind.REFERRAL
            "other" -> row.kind == ClinicalOrderKind.OTHER
            else -> row.kind.key == type.lowercase()
        }

        val matchesPriority = when (priority) {
            "all" -> true
            "STAT" -> row.priority.equals("STAT", ignoreCase = true)
            "Urgent" -> row.priority.equals("Urgent", ignoreCase = true)
            "Routine" -> row.priority.equals("Routine", ignoreCase = true)
            else -> row.priority.equals(priority, ignoreCase = true)
        }

        matchesView && matchesSearch && matchesType && matchesPriority
    }

    val priorityRank: (PresentedClinicalOrder) -> Int = { row ->
        when (row.priority.uppercase()) {
            "STAT" -> 0
            "URGENT" -> 1
            "ROUTINE" -> 2
            else -> 3
        }
    }

    return filtered.sortedWith { a, b ->
        val primary = when (sort) {
            "oldest" -> {
                if (a.timeMillis != 0L && b.timeMillis != 0L) a.timeMillis.compareTo(b.timeMillis)
                else if (a.timeMillis != 0L) -1
                else if (b.timeMillis != 0L) 1
                else a.id.compareTo(b.id)
            }
            "patient" -> a.patient.compareTo(b.patient, ignoreCase = true)
            "priority" -> priorityRank(a).compareTo(priorityRank(b))
            else -> { // "newest" default
                if (a.timeMillis != 0L && b.timeMillis != 0L) b.timeMillis.compareTo(a.timeMillis)
                else if (a.timeMillis != 0L) -1
                else if (b.timeMillis != 0L) 1
                else b.id.compareTo(a.id)
            }
        }
        if (primary != 0) primary else a.id.compareTo(b.id)
    }
}

