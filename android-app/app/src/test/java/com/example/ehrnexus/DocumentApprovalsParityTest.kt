package com.example.ehrnexus

import com.example.ehrnexus.data.model.DocumentApprovalPresentation
import com.google.gson.JsonArray
import com.google.gson.JsonObject
import org.junit.Assert.*
import org.junit.Test

class DocumentApprovalsParityTest {

    private fun createRequestJson(
        id: String,
        patient: String,
        type: String = "Medical Certificate",
        status: String = "Awaiting Doctor Approval",
        date: String = "2026-10-20T08:00:00Z",
        dueDate: String? = null,
        overdue: Boolean = false,
        hasDraftSource: Boolean = false,
        fileUrl: String? = null,
        turnaroundHours: Double? = null,
        reason: String? = null
    ): JsonObject {
        return JsonObject().apply {
            addProperty("id", id)
            addProperty("patient", patient)
            addProperty("type", type)
            addProperty("status", status)
            addProperty("date", date)
            if (dueDate != null) addProperty("dueDate", dueDate)
            if (fileUrl != null) addProperty("fileUrl", fileUrl)
            if (reason != null) addProperty("reason", reason)
            if (hasDraftSource) {
                add("draftSource", JsonObject().apply {
                    addProperty("sourceType", "consultation")
                    addProperty("sourceId", "visit-01")
                })
                addProperty("draftDigest", "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef")
                addProperty("draftFileUrl", "/api/v1/upload/draft.pdf")
            }
            add("tracking", JsonObject().apply {
                addProperty("overdue", overdue)
                if (turnaroundHours != null) addProperty("turnaroundHours", turnaroundHours)
            })
            add("history", JsonArray().apply {
                add(JsonObject().apply {
                    addProperty("status", "Pending Review")
                    addProperty("at", "2026-10-20T08:00:00Z")
                    addProperty("actorName", "Patient")
                })
            })
        }
    }

    @Test
    fun statusLabelsMatchWebParity() {
        assertEquals("In progress", DocumentApprovalPresentation.statusLabel("Processing"))
        assertEquals("Ready for release", DocumentApprovalPresentation.statusLabel("Approved"))
        assertEquals("Awaiting Doctor Approval", DocumentApprovalPresentation.statusLabel("Awaiting Doctor Approval"))
        assertEquals("Released", DocumentApprovalPresentation.statusLabel("Released"))
        assertEquals("Declined", DocumentApprovalPresentation.statusLabel("Declined"))
        assertEquals("Pending Review", DocumentApprovalPresentation.statusLabel("Pending Review"))
    }

    @Test
    fun doctorActionEligibilityForDraftVsManualSign() {
        // Request with generated draftSource
        val draftReq = DocumentApprovalPresentation.presentRequest(
            createRequestJson(id = "req-01", patient = "Juan dela Cruz", hasDraftSource = true)
        )
        val draftActions = DocumentApprovalPresentation.actionsFor(draftReq)

        // Primary action must be finalize (Sign generated draft)
        val primaryDraft = draftActions.first { it.isPrimary }
        assertEquals("finalize", primaryDraft.action)
        assertEquals("Sign generated draft", primaryDraft.label)

        // Secondary actions must include approve, return, decline
        val secondaryActions = draftActions.filter { !it.isPrimary }
        val actionNames = secondaryActions.map { it.action }.toSet()
        assertTrue(actionNames.contains("approve"))
        assertTrue(actionNames.contains("return"))
        assertTrue(actionNames.contains("decline"))
        assertTrue(actionNames.contains("history"))

        // Request WITHOUT draftSource (direct signed upload workflow)
        val manualReq = DocumentApprovalPresentation.presentRequest(
            createRequestJson(id = "req-02", patient = "Maria Clara", hasDraftSource = false)
        )
        val manualActions = DocumentApprovalPresentation.actionsFor(manualReq)

        // Primary action must be approve (Review & sign)
        val primaryManual = manualActions.first { it.isPrimary }
        assertEquals("approve", primaryManual.action)
        assertEquals("Review & sign", primaryManual.label)

        // Finalize must NOT be present
        assertFalse(manualActions.any { it.action == "finalize" })
    }

    @Test
    fun releasedDocumentHasDownloadAction() {
        val releasedReq = DocumentApprovalPresentation.presentRequest(
            createRequestJson(
                id = "req-03",
                patient = "Jose Rizal",
                status = "Released",
                fileUrl = "/api/v1/upload/final.pdf"
            )
        )
        val actions = DocumentApprovalPresentation.actionsFor(releasedReq)
        val downloadAct = actions.find { it.action == "download" }
        assertNotNull(downloadAct)
        assertTrue(downloadAct!!.isPrimary)
    }

    @Test
    fun filteringAndOverdueSorting() {
        val req1 = DocumentApprovalPresentation.presentRequest(
            createRequestJson(id = "r1", patient = "Juan dela Cruz", overdue = false, date = "2026-10-20T08:00:00Z")
        )
        val req2 = DocumentApprovalPresentation.presentRequest(
            createRequestJson(id = "r2", patient = "Maria Clara", overdue = true, date = "2026-10-18T08:00:00Z")
        )
        val req3 = DocumentApprovalPresentation.presentRequest(
            createRequestJson(id = "r3", patient = "Andres Bonifacio", status = "Released", overdue = false)
        )

        val list = listOf(req1, req2, req3)

        // Overdue items sort first
        val allSorted = DocumentApprovalPresentation.filterRequests(list, search = "", statusFilter = "All")
        assertEquals(3, allSorted.size)
        assertEquals("r2", allSorted[0].id) // Overdue first

        // Filter overdue only
        val overdueOnly = DocumentApprovalPresentation.filterRequests(list, search = "", statusFilter = "All", overdueOnly = true)
        assertEquals(1, overdueOnly.size)
        assertEquals("r2", overdueOnly[0].id)

        // Filter by status
        val released = DocumentApprovalPresentation.filterRequests(list, search = "", statusFilter = "Released")
        assertEquals(1, released.size)
        assertEquals("r3", released[0].id)

        // Search query
        val searched = DocumentApprovalPresentation.filterRequests(list, search = "bonifacio")
        assertEquals(1, searched.size)
        assertEquals("r3", searched[0].id)
    }

    @Test
    fun queueMetricsComputation() {
        val req1 = DocumentApprovalPresentation.presentRequest(
            createRequestJson(id = "r1", patient = "P1", status = "Awaiting Doctor Approval", overdue = true)
        )
        val req2 = DocumentApprovalPresentation.presentRequest(
            createRequestJson(id = "r2", patient = "P2", status = "Processing", overdue = false)
        )
        val req3 = DocumentApprovalPresentation.presentRequest(
            createRequestJson(id = "r3", patient = "P3", status = "Released", turnaroundHours = 2.5)
        )
        val req4 = DocumentApprovalPresentation.presentRequest(
            createRequestJson(id = "r4", patient = "P4", status = "Released", turnaroundHours = 0.5)
        )
        val req5 = DocumentApprovalPresentation.presentRequest(
            createRequestJson(id = "r5", patient = "P5", status = "Declined")
        )

        val metrics = DocumentApprovalPresentation.queueMetrics(listOf(req1, req2, req3, req4, req5))

        // Open requests: req1 and req2 (Released and Declined are not open)
        assertEquals(2, metrics.openCount)
        // Overdue count among open
        assertEquals(1, metrics.overdueCount)
        // Released count
        assertEquals(2, metrics.releasedCount)
        // Average turnaround: (2.5 + 0.5) / 2 = 1.5 h
        assertEquals("1.5 h", metrics.averageTurnaroundText)
    }

    @Test
    fun historyEntryFormattingAndParity() {
        val reqWithHistory = DocumentApprovalPresentation.presentRequest(
            createRequestJson(
                id = "req-hist",
                patient = "Clara Gomez",
                status = "Awaiting Doctor Approval",
                date = "2026-10-21T02:00:00Z",
                dueDate = "2026-10-24"
            )
        )
        assertEquals(1, reqWithHistory.history.size)
        val firstHistory = reqWithHistory.history.first()
        assertEquals("Pending Review", firstHistory.event)
        assertEquals("Patient", firstHistory.actorName)
    }

    @Test
    fun nullOptionalFieldsFromTheServerDoNotCrashTheQueue() {
        // Real rows can store null (or another type) for optional fields; the screen must still open.
        val row = com.google.gson.JsonParser.parseString(
            """{"id":"req-null","patient":"Synthetic Patient","type":"Referral Letter","status":"Awaiting Doctor Approval",
               "date":null,"dueDate":null,"revision":null,"approval":null,"tracking":{"overdue":null,"turnaroundHours":null},
               "draftSource":"not-an-object","history":null,"assignedDoctorName":null}"""
        ).asJsonObject
        val presented = DocumentApprovalPresentation.presentRequest(row)
        assertEquals("req-null", presented.id)
        assertEquals("Date not recorded", presented.date)
        assertTrue(presented.history.isEmpty())
        assertFalse(presented.isOverdue)
        DocumentApprovalPresentation.queueMetrics(listOf(presented))
    }
}

