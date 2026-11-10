package com.example.ehrnexus.data.api

import com.example.ehrnexus.data.model.*
import kotlinx.coroutines.CancellationException
import retrofit2.Response
import java.security.MessageDigest
import java.util.UUID

// Human labels never become free-form API order types.
enum class NativeOrderKind(val label: String, val apiValue: String) {
    LABORATORY("Laboratory Request", "Laboratory Request"),
    IMAGING("Imaging / Radiology", "Imaging"),
    REFERRAL("Specialist Referral", "Referral");
    companion object {
        fun fromLabel(label: String): NativeOrderKind {
            val clean = label.trim().lowercase()
            return values().firstOrNull {
                it.label.equals(clean, ignoreCase = true) ||
                    it.apiValue.equals(clean, ignoreCase = true) ||
                    (it == IMAGING && clean in listOf("imaging", "radiology", "imaging / radiology", "imaging/radiology", "imaging request")) ||
                    (it == LABORATORY && clean in listOf("laboratory", "laboratory request", "lab", "lab test")) ||
                    (it == REFERRAL && clean in listOf("referral", "specialist referral"))
            } ?: throw IllegalArgumentException("Choose a supported order type.")
        }
    }
}

sealed class OrderSubmissionResult {
    data class Confirmed(val order: ClinicalOrder): OrderSubmissionResult()
    data class Rejected(val message: String): OrderSubmissionResult()
    data class Unconfirmed(val message: String): OrderSubmissionResult()
}

class OrderSubmission(initialPending: CreateOrderRequest? = null,
    private val persist: (CreateOrderRequest?) -> Unit = {},
    private val newKey: () -> String = { UUID.randomUUID().toString() }) {
    var pending: CreateOrderRequest? = initialPending
        private set
    private val uncertainValue = kotlinx.coroutines.flow.MutableStateFlow(initialPending != null)
    val uncertainty: kotlinx.coroutines.flow.StateFlow<Boolean> = uncertainValue
    private val busyValue = kotlinx.coroutines.flow.MutableStateFlow(false)
    val inFlight: kotlinx.coroutines.flow.StateFlow<Boolean> = busyValue
    var uncertain: Boolean
        get() = uncertainValue.value
        private set(value) { uncertainValue.value = value }

    private fun matches(row: ClinicalOrder, request: CreateOrderRequest): Boolean =
        !row.id.isNullOrBlank() && row.patientId == request.patientId && row.type == request.type &&
            row.details == request.details && row.priority == request.priority &&
            row.consultationId.orEmpty() == request.consultationId.orEmpty()

    suspend fun submit(input: CreateOrderRequest,
                       create: suspend (CreateOrderRequest) -> Response<CreateOrderResponse>): OrderSubmissionResult {
        if (busyValue.value || uncertain) return OrderSubmissionResult.Unconfirmed("Order outcome is unconfirmed. Check saved orders before creating another request.")
        require(input.patientId.isNotBlank() && input.details?.isNotBlank() == true)
        require(input.type in NativeOrderKind.values().map { it.apiValue })
        val same = pending?.copy(idempotencyKey = null) == input.copy(idempotencyKey = null)
        val command = if (same) requireNotNull(pending) else input.copy(idempotencyKey = newKey())
        try { persist(command) }
        catch (_: Exception) { return OrderSubmissionResult.Rejected("This request could not be preserved securely. No submission was made.") }
        pending = command
        busyValue.value = true
        try {
            val response = create(command)
            if (!response.isSuccessful) {
                if (response.code() >= 500 || response.code() == 408) {
                    uncertain = true
                    return OrderSubmissionResult.Unconfirmed("Order outcome is unconfirmed. Check saved orders; the submitted request may already have completed.")
                }
                return OrderSubmissionResult.Rejected(response.safeFailure().message.orEmpty())
            }
            val body = response.body()
            val row = body?.order
            if (body?.status != "success" || row == null || !matches(row, command)) {
                uncertain = true
                return OrderSubmissionResult.Unconfirmed("The saved order could not be confirmed. Check saved orders before repeating this action.")
            }
            return OrderSubmissionResult.Confirmed(row)
        } catch (error: CancellationException) {
            uncertain = true
            throw error
        } catch (_: Exception) {
            uncertain = true
            return OrderSubmissionResult.Unconfirmed("Connection interrupted. Check saved orders before creating another request; nothing was repeated automatically.")
        } finally { busyValue.value = false }
    }

    suspend fun reconcile(ownerId: String,
                          load: suspend () -> List<ClinicalOrder>): OrderSubmissionResult {
        return reconcileExact(ownerId){id->load().firstOrNull {it.id==id}}
    }

    suspend fun reconcileExact(ownerId:String,load:suspend(String)->ClinicalOrder?):OrderSubmissionResult {
        val request = pending ?: return OrderSubmissionResult.Rejected("No retained request is available. Refresh orders before continuing.")
        val id = MessageDigest.getInstance("SHA-256").digest((ownerId + ":" + request.idempotencyKey).toByteArray())
            .joinToString("") { "%02x".format(it) }
        try {
            val row = load(id)
            if (row != null && row.id==id && matches(row, request)) {
                uncertain = false
                return OrderSubmissionResult.Confirmed(row)
            }
        } catch (error: CancellationException) { throw error }
        catch (_: Exception) { }
        return OrderSubmissionResult.Unconfirmed("Order outcome is still unconfirmed. Keep this request and review current orders; do not submit a replacement.")
    }

    fun resetConfirmed() {
        try { persist(null) }
        catch (_: Exception) { uncertain = true;throw java.io.IOException("The confirmed request could not be cleared from recovery. Check saved orders.") }
        pending = null; uncertain = false
    }
}
