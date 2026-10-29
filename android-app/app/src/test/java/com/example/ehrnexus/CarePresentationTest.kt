package com.example.ehrnexus

import com.example.ehrnexus.data.model.*
import org.junit.Assert.*
import org.junit.Test

class CarePresentationTest {
    @Test fun diagnosisCountUsesFinalizedNamedDiagnosesInsteadOfVisits() {
        val rows = listOf(
            ConsultationHistoryItem(status = "Finalized", finalDiagnosis = "Recorded diagnosis"),
            ConsultationHistoryItem(status = "Draft", finalDiagnosis = "Not signed"),
            ConsultationHistoryItem(status = "Finalized", finalDiagnosis = "<p>&nbsp;</p>"),
            ConsultationHistoryItem(status = "Finalized", finalDiagnosis = null))
        assertEquals(1, recordedDiagnosisCount(rows))
        assertEquals(4, rows.size)
    }
    @Test fun activeCountAndPreviewExcludeTerminalOrdersAndUseNewestFirst() {
        val rows = listOf(ClinicalOrder(id = "old", status = "pending", date = "2026-10-01"),
            ClinicalOrder(id = "new", status = "processing", date = "2026-10-28")) +
            listOf("completed", " Cancelled ", "canceled", "Declined").map { ClinicalOrder(id = it, status = it) }
        assertEquals(listOf("new", "old"), activeCareOrders(rows).map { it.id })
    }
    @Test fun signedDocumentRecoveryDoesNotRetryReviewOrAnActiveRenderer() {
        for (status in listOf("ready", "requires-review", "processing", "generating", null)) {
            assertFalse(ClinicalOrder(type = "Prescription", documentStatus = status).needsDocumentGeneration)
        }
        for (status in listOf("pending", "queued", "failed")) {
            assertTrue(ClinicalOrder(type = "Prescription", documentStatus = status).needsDocumentGeneration)
        }
        assertTrue(ClinicalOrder(type = "Prescription", documentStatus = "requires-review").documentGuidance().contains("correction/reissue"))
        assertFalse(ClinicalOrder(type = "Imaging", documentStatus = "failed").needsDocumentGeneration)
    }
}
