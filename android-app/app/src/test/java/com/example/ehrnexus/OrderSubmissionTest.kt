package com.example.ehrnexus

import com.example.ehrnexus.data.api.*
import com.example.ehrnexus.data.model.*
import com.google.gson.Gson
import kotlinx.coroutines.*
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.Assert.*
import org.junit.Test
import retrofit2.Response
import java.io.IOException
import java.security.MessageDigest

class OrderSubmissionTest {
    private val input = CreateOrderRequest("record-a", "Synthetic patient", type = "Imaging", details = "Synthetic imaging request")
    private fun row(request: CreateOrderRequest, id: String = "server-record") = ClinicalOrder(id = id, patientId = request.patientId,
        type = request.type, details = request.details, priority = request.priority, consultationId = request.consultationId)

    @Test fun allDisplayTypesSerializeCanonicalSupportedValues() {
        val expected = listOf("Laboratory Request", "Imaging", "Referral")
        NativeOrderKind.values().zip(expected).forEach { (kind, wire) ->
            assertEquals(wire, NativeOrderKind.fromLabel(kind.label).apiValue)
            val json = Gson().toJson(input.copy(type = kind.apiValue, idempotencyKey = "stable-native-request"))
            assertTrue(json.contains("\"type\":\"$wire\""))
            assertTrue(json.contains("stable-native-request"))
        }
    }
    @Test fun actualGsonRequestsMatchSharedEndpointFixture() {
        val base = generateSequence(java.io.File(".").absoluteFile) { it.parentFile }
            .first { java.io.File(it, "security-tests/fixtures/android-order-contract.json").isFile }
        val fixture = com.google.gson.JsonParser.parseString(java.io.File(base, "security-tests/fixtures/android-order-contract.json").readText()).asJsonObject
        for (entry in fixture.getAsJsonArray("orders")) {
            val item = entry.asJsonObject
            val expected = item.getAsJsonObject("request")
            val parsed = Gson().fromJson(expected, CreateOrderRequest::class.java)
            assertEquals(NativeOrderKind.fromLabel(item.get("label").asString).apiValue, parsed.type)
            assertEquals(expected, Gson().toJsonTree(parsed))
        }
    }
    @Test fun rejectsEveryFailedResponseWithoutInventingAnOrder() = runBlocking {
        for (code in listOf(400, 401, 403, 409, 422, 429, 500, 503)) {
            val submission = OrderSubmission { "retained-key" }
            val result = submission.submit(input) { Response.error(code, "PRIVATE_BACKEND_BODY".toResponseBody()) }
            assertFalse(result is OrderSubmissionResult.Confirmed)
            assertFalse(result.toString().contains("PRIVATE_BACKEND_BODY"))
        }
    }
    @Test fun malformedOrDifferentSuccessIsUnconfirmedAndCannotResubmit() = runBlocking {
        for (body in listOf(CreateOrderResponse(status = "success"), CreateOrderResponse(status = "success", order = row(input).copy(patientId = "another-patient")))) {
            val submission = OrderSubmission { "retained-key" }
            assertTrue(submission.submit(input) { Response.success(body) } is OrderSubmissionResult.Unconfirmed)
            assertTrue(submission.uncertain)
            submission.submit(input.copy(details = "Changed")) { error("Unconfirmed submission must not send another POST") }
        }
    }
    @Test fun successfulResponseUsesTheExactAuthoritativeOrder() = runBlocking {
        val submission = OrderSubmission { "retained-key" }
        val expected = row(input)
        val result = submission.submit(input) { sent ->
            assertEquals("retained-key", sent.idempotencyKey)
            Response.success(CreateOrderResponse(status = "success", order = expected))
        }
        assertSame(expected, (result as OrderSubmissionResult.Confirmed).order)
    }
    @Test fun lostResponseReconcilesByServerIdentityWithoutAnotherPost() = runBlocking {
        val submission = OrderSubmission { "retained-key" }
        var posts = 0
        val result = submission.submit(input) { posts++;throw IOException("PRIVATE_TRANSPORT") }
        assertTrue(result is OrderSubmissionResult.Unconfirmed)
        val id = MessageDigest.getInstance("SHA-256").digest("doctor-a:retained-key".toByteArray()).joinToString("") { "%02x".format(it) }
        val check = submission.reconcile("doctor-a") { listOf(row(input, id)) }
        assertTrue(check is OrderSubmissionResult.Confirmed)
        assertEquals(1, posts)
        assertFalse(submission.uncertain)
    }
    @Test fun aSimilarOrderDoesNotResolveAnUnknownSubmission() = runBlocking {
        val submission = OrderSubmission { "retained-key" }
        submission.submit(input) { throw IOException() }
        assertTrue(submission.reconcile("doctor-a") { listOf(row(input, "different-command-id")) } is OrderSubmissionResult.Unconfirmed)
        assertTrue(submission.uncertain)
    }
    @Test fun aSecondViewObservesTheInFlightCommandAndItsCancellationOutcome() = runBlocking {
        val submission = OrderSubmission { "retained-key" }
        val started = CompletableDeferred<Unit>()
        val first = launch { submission.submit(input) { started.complete(Unit);delay(10000);Response.success(CreateOrderResponse()) } }
        started.await();assertTrue(submission.inFlight.value)
        assertTrue(submission.submit(input) { error("Recreated view cannot send another request") } is OrderSubmissionResult.Unconfirmed)
        first.cancelAndJoin()
        assertFalse(submission.inFlight.value);assertTrue(submission.uncertainty.value)
        assertEquals("retained-key", submission.pending?.idempotencyKey)
    }
    @Test fun recoveryNeverPostsAndSecurePersistencePrecedesAnActualSubmission() = runBlocking {
        var stored: CreateOrderRequest? = null
        val original = OrderSubmission(persist = { stored = it }, newKey = { "retained-key" })
        original.submit(input) { request -> assertEquals(request, stored);throw IOException() }
        val recovered = OrderSubmission(initialPending = stored)
        assertTrue(recovered.uncertain)
        assertTrue(recovered.submit(input) { error("Recovery cannot automatically submit") } is OrderSubmissionResult.Unconfirmed)
        assertEquals("retained-key", recovered.pending?.idempotencyKey)
        val unavailable = OrderSubmission(persist = { throw IOException("PRIVATE_STORAGE_ERROR") })
        val failure = unavailable.submit(input) { error("Storage failure must precede network write") }
        assertTrue(failure is OrderSubmissionResult.Rejected)
        assertFalse(failure.toString().contains("PRIVATE_STORAGE_ERROR"))
    }
    @Test fun validationRetryRetainsKeyButChangedDraftGetsNewKey() = runBlocking {
        var keys = 0
        val submission = OrderSubmission { "request-${++keys}" }
        val sent = mutableListOf<String?>()
        repeat(2) { submission.submit(input) { sent.add(it.idempotencyKey);Response.error(422, "{}".toResponseBody()) } }
        submission.submit(input.copy(details = "Corrected request")) { sent.add(it.idempotencyKey);Response.error(422, "{}".toResponseBody()) }
        assertEquals(listOf("request-1", "request-1", "request-2"), sent)
    }
}
