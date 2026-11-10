package com.example.ehrnexus

import com.example.ehrnexus.data.api.NativeOrderKind
import com.example.ehrnexus.data.api.OrderSubmission
import com.example.ehrnexus.data.api.OrderSubmissionResult
import com.example.ehrnexus.data.model.*
import kotlinx.coroutines.runBlocking
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.Assert.*
import org.junit.Test
import retrofit2.Response

class ClinicalOrdersParityTest {

    @Test
    fun orderKindMappingFromRawType() {
        assertEquals(ClinicalOrderKind.PRESCRIPTION, ClinicalOrderKind.fromType("Prescription"))
        assertEquals(ClinicalOrderKind.PRESCRIPTION, ClinicalOrderKind.fromType("prescription"))
        assertEquals(ClinicalOrderKind.PRESCRIPTION, ClinicalOrderKind.fromType("Medication"))
        assertEquals(ClinicalOrderKind.PRESCRIPTION, ClinicalOrderKind.fromType("medication"))

        assertEquals(ClinicalOrderKind.LABORATORY, ClinicalOrderKind.fromType("Laboratory Request"))
        assertEquals(ClinicalOrderKind.LABORATORY, ClinicalOrderKind.fromType("laboratory request"))
        assertEquals(ClinicalOrderKind.LABORATORY, ClinicalOrderKind.fromType("Laboratory"))
        assertEquals(ClinicalOrderKind.LABORATORY, ClinicalOrderKind.fromType("lab"))
        assertEquals(ClinicalOrderKind.LABORATORY, ClinicalOrderKind.fromType("Lab Test"))

        assertEquals(ClinicalOrderKind.IMAGING, ClinicalOrderKind.fromType("Imaging"))
        assertEquals(ClinicalOrderKind.IMAGING, ClinicalOrderKind.fromType("imaging"))
        assertEquals(ClinicalOrderKind.IMAGING, ClinicalOrderKind.fromType("Radiology"))
        assertEquals(ClinicalOrderKind.IMAGING, ClinicalOrderKind.fromType("radiology"))
        assertEquals(ClinicalOrderKind.IMAGING, ClinicalOrderKind.fromType("Imaging Request"))

        assertEquals(ClinicalOrderKind.REFERRAL, ClinicalOrderKind.fromType("Referral"))
        assertEquals(ClinicalOrderKind.REFERRAL, ClinicalOrderKind.fromType("referral"))
        assertEquals(ClinicalOrderKind.REFERRAL, ClinicalOrderKind.fromType("Specialist Referral"))

        assertEquals(ClinicalOrderKind.OTHER, ClinicalOrderKind.fromType("Physical Therapy"))
        assertEquals(ClinicalOrderKind.OTHER, ClinicalOrderKind.fromType("General Order"))
        assertEquals(ClinicalOrderKind.OTHER, ClinicalOrderKind.fromType(null))
        assertEquals(ClinicalOrderKind.OTHER, ClinicalOrderKind.fromType(""))
    }

    @Test
    fun canonicalApiValuesNeverSendUnsupportedLabels() {
        assertEquals("Laboratory Request", NativeOrderKind.fromLabel("Laboratory Request").apiValue)
        assertEquals("Laboratory Request", NativeOrderKind.fromLabel("laboratory request").apiValue)
        assertEquals("Laboratory Request", NativeOrderKind.fromLabel("lab").apiValue)

        assertEquals("Imaging", NativeOrderKind.fromLabel("Imaging / Radiology").apiValue)
        assertEquals("Imaging", NativeOrderKind.fromLabel("imaging / radiology").apiValue)
        assertEquals("Imaging", NativeOrderKind.fromLabel("Imaging").apiValue)
        assertEquals("Imaging", NativeOrderKind.fromLabel("radiology").apiValue)
        assertEquals("Imaging", NativeOrderKind.fromLabel("imaging request").apiValue)

        assertEquals("Referral", NativeOrderKind.fromLabel("Specialist Referral").apiValue)
        assertEquals("Referral", NativeOrderKind.fromLabel("referral").apiValue)

        assertThrows(IllegalArgumentException::class.java) {
            NativeOrderKind.fromLabel("Prescription")
        }
        assertThrows(IllegalArgumentException::class.java) {
            NativeOrderKind.fromLabel("Unknown Service")
        }
    }

    @Test
    fun bucketClassificationAndStatusNormalization() {
        val pendingLab = presentClinicalOrder(
            ClinicalOrder(id = "1", type = "Laboratory Request", status = "pending", priority = "Routine")
        )
        assertEquals(ClinicalOrderBucket.OPEN, pendingLab.bucket)
        assertEquals("Pending", pendingLab.label)
        assertFalse(pendingLab.closed)
        assertTrue(pendingLab.canManage)
        assertTrue(pendingLab.canUpload)

        val processingLab = presentClinicalOrder(
            ClinicalOrder(id = "2", type = "Laboratory Request", status = "processing", priority = "Urgent")
        )
        assertEquals(ClinicalOrderBucket.OPEN, processingLab.bucket)
        assertEquals("In progress", processingLab.label)
        assertTrue(processingLab.urgent)
        assertTrue(processingLab.canManage)

        val labWithResult = presentClinicalOrder(
            ClinicalOrder(id = "3", type = "Laboratory Request", status = "pending", resultId = "res_123")
        )
        assertEquals(ClinicalOrderBucket.SUBMITTED, labWithResult.bucket)
        assertEquals("Submitted for review", labWithResult.label)
        assertFalse(labWithResult.canManage)
        assertFalse(labWithResult.canUpload)

        val submittedExplicit = presentClinicalOrder(
            ClinicalOrder(id = "4", type = "Imaging", status = "submitted")
        )
        assertEquals(ClinicalOrderBucket.SUBMITTED, submittedExplicit.bucket)
        assertEquals("Submitted for review", submittedExplicit.label)

        val completedOrder = presentClinicalOrder(
            ClinicalOrder(id = "5", type = "Referral", status = "completed")
        )
        assertEquals(ClinicalOrderBucket.COMPLETED, completedOrder.bucket)
        assertEquals("Completed", completedOrder.label)
        assertTrue(completedOrder.closed)
        assertFalse(completedOrder.canManage)

        val cancelledOrder = presentClinicalOrder(
            ClinicalOrder(id = "6", type = "Imaging", status = "cancelled")
        )
        assertEquals(ClinicalOrderBucket.CANCELLED, cancelledOrder.bucket)
        assertEquals("Cancelled", cancelledOrder.label)
        assertTrue(cancelledOrder.closed)
        assertFalse(cancelledOrder.canManage)

        val historicalUnknown = presentClinicalOrder(
            ClinicalOrder(id = "7", type = "Other", status = "draft")
        )
        assertEquals(ClinicalOrderBucket.OTHER, historicalUnknown.bucket)
        assertEquals("Draft", historicalUnknown.label)
        assertFalse(historicalUnknown.closed)
    }

    @Test
    fun prescriptionPdfEligibilityAndRequiresReviewGuidance() {
        val doctorId = "doc_123"
        val readyRx = presentClinicalOrder(
            ClinicalOrder(
                id = "rx1",
                type = "Prescription",
                status = "completed",
                documentStatus = "ready",
                prescriptionSnapshot = mapOf("doctorId" to doctorId),
                pdfUrl = "https://example.com/rx1.pdf"
            )
        )
        assertTrue(readyRx.canGenerate(doctorId))
        assertFalse(readyRx.canManage)

        val failedRx = presentClinicalOrder(
            ClinicalOrder(
                id = "rx2",
                type = "Prescription",
                status = "completed",
                documentStatus = "failed",
                prescriptionSnapshot = mapOf("doctorId" to doctorId)
            )
        )
        assertTrue(failedRx.canGenerate(doctorId))

        val requiresReviewRx = presentClinicalOrder(
            ClinicalOrder(
                id = "rx3",
                type = "Prescription",
                status = "completed",
                documentStatus = "requires-review",
                prescriptionSnapshot = mapOf("doctorId" to doctorId)
            )
        )
        assertFalse(requiresReviewRx.canGenerate(doctorId))

        val cancelledRx = presentClinicalOrder(
            ClinicalOrder(
                id = "rx4",
                type = "Prescription",
                status = "cancelled",
                documentStatus = "pending",
                prescriptionSnapshot = mapOf("doctorId" to doctorId)
            )
        )
        assertFalse(cancelledRx.canGenerate(doctorId))

        val otherDoctorRx = presentClinicalOrder(
            ClinicalOrder(
                id = "rx5",
                type = "Prescription",
                status = "completed",
                documentStatus = "pending",
                prescriptionSnapshot = mapOf("doctorId" to "different_doctor")
            )
        )
        assertFalse(otherDoctorRx.canGenerate(doctorId))
    }

    @Test
    fun searchMatchingAcrossAllFields() {
        val order = presentClinicalOrder(
            ClinicalOrder(
                id = "ord_100",
                patient = "Alice Cooper",
                type = "Laboratory Request",
                details = "Fasting blood sugar and HbA1c",
                status = "pending",
                medications = listOf(
                    OrderMedication(name = "Metformin", genericName = "Glucophage", sig = "500mg twice daily with meals")
                )
            )
        )

        val list = listOf(order)

        assertEquals(1, filterAndSortClinicalOrders(list, "all", "Alice", "all", "all", "newest").size)
        assertEquals(1, filterAndSortClinicalOrders(list, "all", "blood sugar", "all", "all", "newest").size)
        assertEquals(1, filterAndSortClinicalOrders(list, "all", "Metformin", "all", "all", "newest").size)
        assertEquals(1, filterAndSortClinicalOrders(list, "all", "Glucophage", "all", "all", "newest").size)
        assertEquals(1, filterAndSortClinicalOrders(list, "all", "twice daily", "all", "all", "newest").size)
        assertEquals(1, filterAndSortClinicalOrders(list, "all", "laboratory", "all", "all", "newest").size)
        assertEquals(1, filterAndSortClinicalOrders(list, "all", "Pending", "all", "all", "newest").size)

        assertEquals(0, filterAndSortClinicalOrders(list, "all", "Antibiotic", "all", "all", "newest").size)
    }

    @Test
    fun filterByViewTypeAndPriority() {
        val o1 = presentClinicalOrder(ClinicalOrder(id = "1", type = "Laboratory Request", status = "pending", priority = "Routine"))
        val o2 = presentClinicalOrder(ClinicalOrder(id = "2", type = "Imaging", status = "pending", priority = "STAT"))
        val o3 = presentClinicalOrder(ClinicalOrder(id = "3", type = "Referral", status = "completed", priority = "Urgent"))
        val o4 = presentClinicalOrder(ClinicalOrder(id = "4", type = "Prescription", status = "cancelled", priority = "Routine"))
        val o5 = presentClinicalOrder(ClinicalOrder(id = "5", type = "Laboratory Request", status = "pending", resultId = "r1", priority = "Routine"))
        val all = listOf(o1, o2, o3, o4, o5)

        assertEquals(2, filterAndSortClinicalOrders(all, "open", "", "all", "all", "newest").size) // o1, o2
        assertEquals(1, filterAndSortClinicalOrders(all, "submitted", "", "all", "all", "newest").size) // o5
        assertEquals(1, filterAndSortClinicalOrders(all, "completed", "", "all", "all", "newest").size) // o3
        assertEquals(1, filterAndSortClinicalOrders(all, "cancelled", "", "all", "all", "newest").size) // o4
        assertEquals(1, filterAndSortClinicalOrders(all, "urgent", "", "all", "all", "newest").size) // o2 (urgent and not closed)
        assertEquals(5, filterAndSortClinicalOrders(all, "all", "", "all", "all", "newest").size)

        assertEquals(2, filterAndSortClinicalOrders(all, "all", "", "laboratory", "all", "newest").size)
        assertEquals(1, filterAndSortClinicalOrders(all, "all", "", "imaging", "all", "newest").size)
        assertEquals(1, filterAndSortClinicalOrders(all, "all", "", "referral", "all", "newest").size)
        assertEquals(1, filterAndSortClinicalOrders(all, "all", "", "prescription", "all", "newest").size)

        assertEquals(1, filterAndSortClinicalOrders(all, "all", "", "all", "STAT", "newest").size)
        assertEquals(1, filterAndSortClinicalOrders(all, "all", "", "all", "Urgent", "newest").size)
        assertEquals(3, filterAndSortClinicalOrders(all, "all", "", "all", "Routine", "newest").size)
    }

    @Test
    fun sortingSemantics() {
        val oA = presentClinicalOrder(ClinicalOrder(id = "1", patient = "Charlie", priority = "Routine", date = "2026-10-01"))
        val oB = presentClinicalOrder(ClinicalOrder(id = "2", patient = "Alice", priority = "STAT", date = "2026-10-15"))
        val oC = presentClinicalOrder(ClinicalOrder(id = "3", patient = "Bob", priority = "Urgent", date = "2026-10-20"))
        val list = listOf(oA, oB, oC)

        val byNewest = filterAndSortClinicalOrders(list, "all", "", "all", "all", "newest")
        assertEquals(listOf("3", "2", "1"), byNewest.map { it.id })

        val byOldest = filterAndSortClinicalOrders(list, "all", "", "all", "all", "oldest")
        assertEquals(listOf("1", "2", "3"), byOldest.map { it.id })

        val byPatient = filterAndSortClinicalOrders(list, "all", "", "all", "all", "patient")
        assertEquals(listOf("2", "3", "1"), byPatient.map { it.id })

        val byPriority = filterAndSortClinicalOrders(list, "all", "", "all", "all", "priority")
        assertEquals(listOf("2", "3", "1"), byPriority.map { it.id }) // STAT (2), Urgent (3), Routine (1)
    }

    @Test
    fun instructionsAcceptsUpTo20000Characters() {
        val longInstructions = "A".repeat(20000)
        assertEquals(20000, longInstructions.length)

        val req = CreateOrderRequest(
            patientId = "pt_1",
            patient = "Jane Doe",
            type = "Laboratory Request",
            details = longInstructions,
            priority = "Routine"
        )
        assertEquals(20000, req.details?.length)
    }

    @Test
    fun idempotentRetryAndReconciliationPreventsInventedOrder() = runBlocking {
        var persisted: CreateOrderRequest? = null
        val submission = OrderSubmission(
            initialPending = null,
            persist = { persisted = it },
            newKey = { "test-idempotency-key-12345" }
        )

        val input = CreateOrderRequest(
            patientId = "pt_99",
            patient = "Test Patient",
            type = "Laboratory Request",
            details = "Electrolytes panel",
            priority = "Routine"
        )

        // 1. First attempt encounters a 500 server timeout / error
        val result1 = submission.submit(input) {
            Response.error(500, "{\"status\":\"error\"}".toResponseBody("application/json".toMediaType()))
        }
        assertTrue(result1 is OrderSubmissionResult.Unconfirmed)
        assertTrue(submission.uncertain)
        assertNotNull(persisted)
        assertEquals("test-idempotency-key-12345", persisted?.idempotencyKey)

        // 2. Submitting again while uncertain is blocked with Unconfirmed message (no duplicate submit)
        val blockedResult = submission.submit(input) {
            fail("Should not execute network call while uncertain")
            Response.success(CreateOrderResponse(status = "success", order = null))
        }
        assertTrue(blockedResult is OrderSubmissionResult.Unconfirmed)

        // 3. Reconcile against saved orders
        val confirmedOrder = ClinicalOrder(
            id = "ord_real_from_server",
            patientId = "pt_99",
            patient = "Test Patient",
            type = "Laboratory Request",
            details = "Electrolytes panel",
            priority = "Routine",
            status = "pending",
            revision = 1
        )

        // If server returns null / not found, stays unconfirmed
        val reconcileNotFound = submission.reconcileExact("doc_1") { null }
        assertTrue(reconcileNotFound is OrderSubmissionResult.Unconfirmed)
        assertTrue(submission.uncertain)

        // If server confirms authoritative order with matching id hash
        val shaKey = java.security.MessageDigest.getInstance("SHA-256")
            .digest(("doc_1:test-idempotency-key-12345").toByteArray())
            .joinToString("") { "%02x".format(it) }

        val serverAuthoritativeOrder = confirmedOrder.copy(id = shaKey)
        val reconcileFound = submission.reconcileExact("doc_1") { serverAuthoritativeOrder }
        assertTrue(reconcileFound is OrderSubmissionResult.Confirmed)
        assertEquals(shaKey, (reconcileFound as OrderSubmissionResult.Confirmed).order.id)
        assertFalse(submission.uncertain)

        // 4. Confirming clears recovery
        submission.resetConfirmed()
        assertNull(submission.pending)
        assertNull(persisted)
    }

    @Test
    fun orderDateFormattingMonthDayYear() {
        val o1 = presentClinicalOrder(ClinicalOrder(id = "1", date = "2026-11-06"))
        assertEquals("Nov 6, 2026", o1.day)

        val o2 = presentClinicalOrder(ClinicalOrder(id = "2", date = "2026-06-15"))
        assertEquals("Jun 15, 2026", o2.day)

        // Timestamp in createdAt when date is N/A
        val o3 = presentClinicalOrder(ClinicalOrder(id = "3", date = "N/A", createdAt = mapOf("_seconds" to 1793980000L)))
        assertEquals("Nov 6, 2026", o3.day)

        // Missing date entirely
        val o4 = presentClinicalOrder(ClinicalOrder(id = "4", date = null, createdAt = null))
        assertEquals("Date not recorded", o4.day)
    }

    @Test
    fun newestSortingPlacesNewestAtTopAndUndatedAtBottom() {
        val oNew = presentClinicalOrder(ClinicalOrder(id = "new", date = "2026-11-06"))
        val oOld = presentClinicalOrder(ClinicalOrder(id = "old", date = "2026-06-15"))
        val oUndated = presentClinicalOrder(ClinicalOrder(id = "undated", date = "N/A"))

        val sorted = filterAndSortClinicalOrders(listOf(oUndated, oOld, oNew), "all", "", "all", "all", "newest")
        assertEquals(listOf("new", "old", "undated"), sorted.map { it.id })
    }
}

