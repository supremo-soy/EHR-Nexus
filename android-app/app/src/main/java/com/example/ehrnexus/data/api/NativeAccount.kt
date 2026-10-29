package com.example.ehrnexus.data.api

import com.example.ehrnexus.data.model.*
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import java.io.IOException

object NativeAppearance {
    private val value = MutableStateFlow(AccountPreferences())
    val preferences: StateFlow<AccountPreferences> = value
    fun apply(preferences: AccountPreferences) { value.value = preferences.checked() }
    fun reset() { value.value = AccountPreferences() }
}

// Links are only suggestions. No remote URL or embedded identifier becomes authority.
// Native feature phases will add exact-record readers; current links open the relevant
// authorized native list, where data is fetched again under the current account.
fun notificationDestination(item: NotificationItem, role: String): String? = when(role) {
    "Doctor" -> when(item.href) {
        "/dashboard/appointments", "/dashboard/scheduling" -> "scheduling"
        "/dashboard/consultations" -> "consultations"
        "/dashboard/document-approvals", "/dashboard/requests" -> "document_approvals"
        "/dashboard/staff" -> "staff"
        "/dashboard/clinical-orders", "/dashboard/orders" -> "orders"
        "/dashboard/laboratories" -> if(item.kind == "uploaded-document" && item.documentId?.matches(Regex("[A-Za-z0-9:_-]{1,240}")) != true) null else "diagnostics"
        else -> null
    }
    "Patient" -> when(item.href) {
        "/patient/appointments" -> "patient_appointments"
        "/patient/medications" -> "patient_medications"
        "/patient/history" -> "patient_history"
        "/patient/orders" -> "patient_orders"
        "/patient/diagnosis" -> "patient_diagnoses"
        "/patient/records" -> if(item.kind=="uploaded-document")"patient_documents" else "patient_records"
        "/patient/documents" -> "patient_documents"
        else -> null // Only exact allowlisted module paths; identifiers never grant access.
    }
    else -> null
}

fun GenericResponse.confirmed() {
    if(status != "success") throw IOException("The result could not be confirmed. Refresh before retrying.")
}
fun accountWriteRequiresReload(error: Throwable): Boolean =
    error !is SafeApiException || error.status !in setOf(400,401,403,422,428,429)

class RecoveryCooldown(private val clock: () -> Long = { System.nanoTime()/1_000_000 }) {
    private var next = 0L
    fun remainingSeconds() = ((next-clock()).coerceAtLeast(0)+999)/1000
    fun reserve(): Boolean {
        if(remainingSeconds() > 0) return false
        next=clock()+60000;return true
    }
}

fun verifyReauthentication(owner: String?, role: String, auth: FirebaseLoginResponse, profile: UserProfile) {
    if(owner.isNullOrBlank() || role !in listOf("Doctor","Patient") || auth.localId != owner || profile.id != owner ||
        profile.role != role || auth.idToken.isBlank() || auth.refreshToken.isBlank()) throw IOException("Sign-in identity could not be confirmed")
}
