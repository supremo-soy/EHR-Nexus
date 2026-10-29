package com.example.ehrnexus.ui.state

import androidx.compose.runtime.mutableStateOf
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.ehrnexus.data.api.*
import com.example.ehrnexus.data.model.Appointment
import kotlinx.coroutines.launch
import kotlinx.coroutines.Job

// In-memory only. No clinical form data is written to saved-instance state or
// ordinary preferences. Only submitted order commands have separately encrypted,
// owner/server/session-bound recovery; unsent form text stays in memory.
class NativeOrderFormViewModel(private val store: com.example.ehrnexus.data.local.SessionManager): ViewModel() {
    private val owner = store.getUserId()
    private val server = store.getBaseUrl()
    private val generation = store.snapshot().generation
    fun currentAccountMatches(): Boolean = owner != null && store.getUserId() == owner && store.getUserRole() == "Doctor" &&
        store.getBaseUrl() == server && store.snapshot().generation == generation
    private fun checkScope() { check(currentAccountMatches()) }
    val recoveryError = mutableStateOf<String?>(null)
    private val recovered = runCatching { checkScope();store.readPendingOrder() }.onFailure {
        recoveryError.value = "The retained request could not be recovered safely. Review saved orders and sign in again before creating a replacement."
    }.getOrNull()
    val patientId = mutableStateOf(recovered?.patientId.orEmpty())
    val orderType = mutableStateOf(NativeOrderKind.values().firstOrNull { it.apiValue == recovered?.type }?.label ?: "Laboratory Request")
    val priority = mutableStateOf(recovered?.priority ?: "Routine")
    val details = mutableStateOf(recovered?.details.orEmpty())
    val submission = OrderSubmission(initialPending = recovered, persist = { command -> checkScope();store.savePendingOrder(command) })
    fun confirmed() {
        submission.resetConfirmed();patientId.value = "";orderType.value = "Laboratory Request"
        priority.value = "Routine";details.value = ""
    }
    override fun onCleared() {
        // Navigation may follow a timeout: retain its encrypted recovery command.
        patientId.value = "";details.value = ""
    }
}

class PatientAppointmentsViewModel(private val scope: NativeReadScope, api: EhrApiService): ViewModel() {
    val pager = ScopedPager<Appointment>(scope, { it.id }) { _, cursor ->
        api.getAppointmentsPage(cursor = cursor, pageSize = 50).requiredBody().checkedPage()
    }
    private var load: Job? = null
    init { more() }
    fun more() { if (load?.isActive != true) load = viewModelScope.launch { pager.loadNext() } }
    fun pause() { load?.cancel();pager.cancelRead() }
    fun refresh() { pause();pager.reset(scope);load = null;more() }
    override fun onCleared() { pause();pager.clear() }
}
