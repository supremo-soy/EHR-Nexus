package com.example.ehrnexus.data.model

import com.google.gson.JsonObject
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.util.Locale

data class RequestHistoryEntry(
    val status: String,
    val event: String?,
    val actorName: String?,
    val role: String?,
    val at: String?,
    val formattedAt: String?,
    val dueDate: String?,
    val reason: String?
)

data class DoctorApprovalAction(
    val label: String,
    val action: String,
    val mode: String,
    val isPrimary: Boolean,
    val isDanger: Boolean = false
)

data class PresentedDocumentRequest(
    val id: String,
    val patient: String,
    val patientId: String?,
    val type: String,
    val reason: String?,
    val date: String?,
    val rawDate: String?,
    val dueDate: String?,
    val formattedDueDate: String?,
    val status: String,
    val statusLabel: String,
    val assignedDoctorId: String?,
    val assignedDoctorName: String?,
    val draftSource: JsonObject?,
    val draftDigest: String?,
    val draftFileUrl: String?,
    val finalFileUrl: String?,
    val finalDigest: String?,
    val fileUrl: String?,
    val revision: Int,
    val declineReason: String?,
    val approval: JsonObject?,
    val history: List<RequestHistoryEntry>,
    val isOverdue: Boolean,
    val lateCompletion: Boolean,
    val turnaroundHours: Double?,
    val searchContent: String,
    val raw: JsonObject
)

data class ApprovalQueueMetrics(
    val openCount: Int,
    val overdueCount: Int,
    val releasedCount: Int,
    val averageTurnaroundText: String
)

object DocumentApprovalPresentation {

    private val MANILA_ZONE = ZoneId.of("Asia/Manila")

    val allStatuses = listOf(
        "All",
        "Pending Review",
        "Processing",
        "Awaiting Doctor Approval",
        "Approved",
        "Released",
        "Declined"
    )

    fun statusLabel(status: String): String = when (status) {
        "Processing" -> "In progress"
        "Approved" -> "Ready for release"
        else -> status
    }

    fun requestDate(value: String?): String {
        if (value.isNullOrBlank()) return "Date not recorded"
        return runCatching {
            val instant = runCatching { Instant.parse(value) }.getOrNull()
            if (instant != null) {
                instant.atZone(MANILA_ZONE).format(DateTimeFormatter.ofPattern("MMM d, yyyy", Locale.ENGLISH))
            } else {
                val date = LocalDate.parse(value)
                date.format(DateTimeFormatter.ofPattern("MMM d, yyyy", Locale.ENGLISH))
            }
        }.getOrDefault("Date not recorded")
    }

    fun requestDateTime(value: String?): String {
        if (value.isNullOrBlank()) return ""
        return runCatching {
            val instant = Instant.parse(value)
            instant.atZone(MANILA_ZONE).format(DateTimeFormatter.ofPattern("MMM d, yyyy, h:mm a", Locale.ENGLISH))
        }.getOrDefault(value)
    }

    fun presentRequest(row: JsonObject): PresentedDocumentRequest {
        val id = row.text("id").orEmpty()
        val patient = row.text("patient").orEmpty().ifBlank { "Patient name unavailable" }
        val patientId = row.text("patientId")
        val type = row.text("type").orEmpty().ifBlank { "Document Request" }
        val reason = row.text("reason")?.trim().takeIf { !it.isNullOrBlank() }
        val rawDate = row.text("date")
        val dateDisplay = requestDate(rawDate)
        val rawDueDate = row.text("dueDate")
        val dueDisplay = rawDueDate?.let { requestDate(it) }
        val status = row.text("status").orEmpty().ifBlank { "Unknown" }
        val statusDisp = statusLabel(status)
        val doctorId = row.text("assignedDoctorId")
        val doctorName = row.text("assignedDoctorName")
        val draftSource = row.getAsJsonObject("draftSource")
        val draftDigest = row.text("draftDigest")
        val draftFileUrl = row.text("draftFileUrl")
        val finalFileUrl = row.text("finalFileUrl")
        val finalDigest = row.text("finalDigest")
        val fileUrl = row.text("fileUrl")
        val rev = row.get("revision")?.asInt ?: 0
        val declineReason = row.text("declineReason")
        val approval = row.getAsJsonObject("approval")

        val trackingObj = row.getAsJsonObject("tracking")
        val isOverdue = trackingObj?.get("overdue")?.asBoolean == true
        val lateCompletion = trackingObj?.get("lateCompletion")?.asBoolean == true
        val turnaroundHours = trackingObj?.get("turnaroundHours")?.asDouble

        val historyList = mutableListOf<RequestHistoryEntry>()
        val historyArr = row.getAsJsonArray("history")
        if (historyArr != null) {
            for (elem in historyArr) {
                if (elem.isJsonObject) {
                    val entryObj = elem.asJsonObject
                    val rawStatus = entryObj.text("status").orEmpty()
                    historyList.add(
                        RequestHistoryEntry(
                            status = rawStatus,
                            event = entryObj.text("event") ?: statusLabel(rawStatus),
                            actorName = entryObj.text("actorName"),
                            role = entryObj.text("role"),
                            at = entryObj.text("at"),
                            formattedAt = requestDateTime(entryObj.text("at")),
                            dueDate = entryObj.text("dueDate"),
                            reason = entryObj.text("reason")
                        )
                    )
                }
            }
        }

        val searchContent = listOf(patient, type, reason.orEmpty(), status, doctorName.orEmpty())
            .joinToString(" ")
            .lowercase(Locale.ENGLISH)

        return PresentedDocumentRequest(
            id = id,
            patient = patient,
            patientId = patientId,
            type = type,
            reason = reason,
            date = dateDisplay,
            rawDate = rawDate,
            dueDate = rawDueDate,
            formattedDueDate = dueDisplay,
            status = status,
            statusLabel = statusDisp,
            assignedDoctorId = doctorId,
            assignedDoctorName = doctorName,
            draftSource = draftSource,
            draftDigest = draftDigest,
            draftFileUrl = draftFileUrl,
            finalFileUrl = finalFileUrl,
            finalDigest = finalDigest,
            fileUrl = fileUrl,
            revision = rev,
            declineReason = declineReason,
            approval = approval,
            history = historyList,
            isOverdue = isOverdue,
            lateCompletion = lateCompletion,
            turnaroundHours = turnaroundHours,
            searchContent = searchContent,
            raw = row
        )
    }

    fun actionsFor(row: PresentedDocumentRequest): List<DoctorApprovalAction> {
        val actions = mutableListOf<DoctorApprovalAction>()
        if (row.status == "Awaiting Doctor Approval") {
            if (row.draftSource != null) {
                actions.add(DoctorApprovalAction("Sign generated draft", "finalize", mode = "finalize", isPrimary = true))
                actions.add(DoctorApprovalAction("Review & sign", "approve", mode = "approve", isPrimary = false))
            } else {
                actions.add(DoctorApprovalAction("Review & sign", "approve", mode = "approve", isPrimary = true))
            }
            actions.add(DoctorApprovalAction("Return for changes", "return", mode = "return", isPrimary = false))
            actions.add(DoctorApprovalAction("Decline", "decline", mode = "decline", isPrimary = false, isDanger = true))
        } else if (row.status == "Released" && !row.fileUrl.isNullOrBlank()) {
            actions.add(DoctorApprovalAction("Download document", "download", mode = "download", isPrimary = true))
        }
        actions.add(DoctorApprovalAction("View request history", "history", mode = "history", isPrimary = false))
        return actions
    }

    fun filterRequests(
        rows: List<PresentedDocumentRequest>,
        search: String,
        statusFilter: String = "All",
        overdueOnly: Boolean = false
    ): List<PresentedDocumentRequest> {
        val query = search.trim().lowercase(Locale.ENGLISH)
        return rows.filter { row ->
            val matchesStatus = (statusFilter == "All" || row.status == statusFilter)
            val matchesOverdue = !overdueOnly || row.isOverdue
            val matchesSearch = query.isEmpty() || row.searchContent.contains(query)
            matchesStatus && matchesOverdue && matchesSearch
        }.sortedWith(
            compareByDescending<PresentedDocumentRequest> { it.isOverdue }
                .thenByDescending { it.rawDate.orEmpty() }
                .thenBy { it.patient }
        )
    }

    fun queueMetrics(rows: List<PresentedDocumentRequest>): ApprovalQueueMetrics {
        val open = rows.filter { it.status !in listOf("Released", "Declined") }
        val overdue = open.count { it.isOverdue }
        val released = rows.filter { it.status == "Released" }
        val completedHours = released.mapNotNull { it.turnaroundHours }.filter { it.isFinite() }
        val meanHours = if (completedHours.isNotEmpty()) completedHours.sum() / completedHours.size else null
        val averageText = when {
            meanHours == null -> "—"
            meanHours < 1.0 -> "${Math.round(meanHours * 60)} min"
            else -> "%.1f h".format(Locale.ENGLISH, meanHours)
        }
        return ApprovalQueueMetrics(
            openCount = open.size,
            overdueCount = overdue,
            releasedCount = released.size,
            averageTurnaroundText = averageText
        )
    }
}

