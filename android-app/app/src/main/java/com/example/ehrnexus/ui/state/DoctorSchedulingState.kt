package com.example.ehrnexus.ui.state

import androidx.compose.runtime.*
import androidx.lifecycle.viewModelScope
import com.example.ehrnexus.data.api.*
import com.example.ehrnexus.data.api.requiredBody
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.*
import retrofit2.Response
import kotlinx.coroutines.*
import java.io.IOException

class DoctorSchedulingState(store: SessionManager, api: EhrApiService) : DoctorOwnedState(store, api) {
    // Calendar Navigation & Filter State
    var day by mutableStateOf(SchedulingPresentation.clinicToday())
    var view by mutableStateOf("daily") // "daily", "weekly", "monthly"
    var search by mutableStateOf("")
    var statusFilter by mutableStateOf("all")
    var undatedOnly by mutableStateOf(false)
    var requestSearch by mutableStateOf("")
    var agendaPage by mutableIntStateOf(0)
    var inboxPage by mutableIntStateOf(0)

    // Form & Modal State
    var date by mutableStateOf("")
    var clinic by mutableStateOf("")
    var duration by mutableStateOf("30")
    var time by mutableStateOf("")
    var reason by mutableStateOf("")
    var type by mutableStateOf("Walk-in")
    var selectedPatient by mutableStateOf<Patient?>(null)
    var intent by mutableStateOf("edit") // "edit" or "approve"
    var actionError by mutableStateOf<String?>(null)
    var uncertain by mutableStateOf(false)

    var doctor by mutableStateOf<BookingDoctor?>(null); private set
    var selected by mutableStateOf<Appointment?>(null); private set
    var confirmationAction by mutableStateOf<Pair<Appointment, String>?>(null) // Pair(appointment, "cancelled" | "declined")

    var slots by mutableStateOf<List<String>>(emptyList()); private set
    var slotsFor by mutableStateOf<String?>(null); private set
    var availabilityLoading by mutableStateOf(false); private set
    var availabilityError by mutableStateOf<String?>(null); private set

    var confirmed by mutableStateOf<Appointment?>(null); private set
    var pending by mutableStateOf<DoctorBookingCommand?>(null); private set
    var recoveryError by mutableStateOf(false); private set
    var knownRejected by mutableStateOf(false); private set

    private var loaded = false
    private var reading: Job? = null
    private var formEpoch = 0L

    val pager = ScopedPager<Appointment>(identity.copy(filter = "all"), { it.id }) { scope, cursor ->
        api.getDoctorSchedulePage(date = null, status = "all", cursor = cursor).requiredBody().checkedPage()
    }

    init {
        runCatching { store.readPendingBooking() }.onSuccess {
            pending = it
            if (it != null) {
                date = it.date
                clinic = it.clinicName
                duration = it.durationMinutes.toString()
                time = it.time
                reason = it.reason
            }
        }.onFailure {
            recoveryError = true
            message = "The retained booking command could not be recovered. Review the schedule and sign in again before creating a replacement."
        }
    }

    fun start() {
        if (!loaded) {
            loaded = true
            loadContext()
        }
    }

    fun loadContext() = act {
        val response = api.getBookingDoctors().requiredBody()
        if (response.status != "success" || response.data == null) throw IOException("Doctor directory could not be read.")
        val mine = response.data.singleOrNull { it.id == identity.ownerId } ?: throw IOException("Clinician account not found in active clinic directory.")
        guard()
        doctor = mine
        if (clinic.isBlank()) clinic = mine.clinics().firstOrNull().orEmpty()
        if (date.isBlank()) date = day
        refresh()
    }

    fun more() {
        if (reading?.isActive != true) {
            reading = viewModelScope.launch { pager.loadNext() }
        }
    }

    fun pause() {
        reading?.cancel()
        pager.cancelRead()
    }

    fun refresh() {
        pause()
        pager.reset(identity.copy(filter = "all"))
        reading = null
        more()
    }

    fun movePeriodBy(direction: Int) {
        day = SchedulingPresentation.movePeriod(day, view, direction)
        agendaPage = 0
        undatedOnly = false
    }

    fun setCalendarView(newView: String) {
        view = newView
        undatedOnly = false
        agendaPage = 0
    }

    fun goToToday() {
        day = SchedulingPresentation.clinicToday()
        view = "daily"
        undatedOnly = false
        agendaPage = 0
    }

    fun selectDate(newDay: String) {
        if (SchedulingPresentation.appointmentDate(newDay).isNotBlank()) {
            day = newDay
            view = "daily"
            undatedOnly = false
            agendaPage = 0
        }
    }

    fun toggleUndated() {
        undatedOnly = !undatedOnly
        agendaPage = 0
    }

    fun clearFilters() {
        search = ""
        statusFilter = "all"
        agendaPage = 0
    }

    fun formChanged() {
        formEpoch++
        slots = emptyList()
        slotsFor = null
        time = ""
        actionError = null
    }

    fun slotKey(): String = "$date|$clinic|$duration|${selected?.id.orEmpty()}"

    fun loadAvailability() = act {
        val num = duration.toIntOrNull()
        if (num == null || num !in 5..240 || !DoctorBookingPolicy.date(date)) {
            availabilityError = "Choose a valid date and duration to check availability."
            return@act
        }
        val targetDoctorId = selected?.doctorId?.takeIf { !DoctorBookingPolicy.closed(requireNotNull(selected)) && it !in listOf("unknown", "None", "") }
            ?: identity.ownerId
        val epoch = formEpoch
        val key = slotKey()
        availabilityLoading = true
        availabilityError = null
        try {
            val response = api.getBookingSlots(
                id = targetDoctorId,
                date = date,
                duration = num,
                clinic = clinic.ifBlank { doctor?.clinics()?.firstOrNull().orEmpty() },
                exclude = selected?.id
            ).requiredBody().checked()
            guard()
            if (epoch == formEpoch) {
                val canonicalSlots = response.map { SchedulingPresentation.canonicalTime(it) }.filter { it.isNotBlank() }.distinct().sorted()
                slots = canonicalSlots
                slotsFor = key
                time = ""
            }
        } catch (e: Exception) {
            if (epoch == formEpoch) {
                availabilityError = e.message ?: "Unable to check available times."
            }
        } finally {
            if (epoch == formEpoch) {
                availabilityLoading = false
            }
        }
    }

    fun openRescheduleOrApprove(appointment: Appointment, newIntent: String) {
        if (busy || pending != null || recoveryError) return
        selected = appointment
        intent = newIntent
        val rawDate = appointment.date
        val candidateDate = SchedulingPresentation.appointmentDate(rawDate)
        date = if (candidateDate.isNotBlank() && candidateDate >= SchedulingPresentation.clinicToday()) {
            candidateDate
        } else {
            SchedulingPresentation.clinicToday()
        }
        duration = (appointment.durationMinutes ?: 30).toString()
        clinic = (appointment.feeQuote?.get("clinicName") as? String) ?: appointment.clinicName ?: doctor?.clinics()?.firstOrNull().orEmpty()
        type = appointment.type ?: "Consultation"
        time = SchedulingPresentation.canonicalTime(appointment.time)
        reason = appointment.reason.orEmpty()
        actionError = null
        uncertain = false
        formChanged()
        loadAvailability()
    }

    fun openNewBooking() {
        if (busy || pending != null || recoveryError) return
        selected = null
        selectedPatient = null
        intent = "new"
        date = if (day >= SchedulingPresentation.clinicToday()) day else SchedulingPresentation.clinicToday()
        duration = "30"
        clinic = doctor?.clinics()?.firstOrNull().orEmpty()
        type = "Walk-in"
        time = ""
        reason = ""
        actionError = null
        uncertain = false
        formChanged()
        loadAvailability()
    }

    fun closeModals() {
        if (!busy) {
            selected = null
            selectedPatient = null
            confirmationAction = null
            actionError = null
            uncertain = false
        }
    }

    fun submitRescheduleOrApprove() = act(true) {
        val old = requireNotNull(selected)
        val doctorId = if (old.doctorId.isNullOrBlank() || old.doctorId in listOf("unknown", "None", "none")) {
            identity.ownerId
        } else {
            old.doctorId
        }
        val numDuration = duration.toIntOrNull() ?: 30
        val canonicalSelectedTime = SchedulingPresentation.canonicalTime(time)

        if (canonicalSelectedTime.isBlank() || time !in slots || slotsFor != slotKey()) {
            actionError = "Select an available start time from the list."
            return@act
        }

        actionError = null
        uncertain = false

        val patch = mutableMapOf<String, Any?>(
            "expectedRevision" to (old.revision ?: 0),
            "doctorId" to doctorId,
            "date" to date,
            "time" to canonicalSelectedTime,
            "durationMinutes" to numDuration,
            "clinicName" to clinic
        )
        if (intent == "approve") {
            patch["status"] = "confirmed"
        }

        try {
            val saved = api.changeDoctorBooking(requireNotNull(old.id), patch).requiredBody().checked()
            guard()
            val expectedStatus = if (intent == "approve") {
                if (old.paymentVersion == 1) listOf("confirmed", "awaiting_payment") else listOf("confirmed")
            } else {
                listOf(old.status?.lowercase() ?: "confirmed")
            }
            val statusMatches = saved.status?.lowercase() in expectedStatus
            val timeMatches = SchedulingPresentation.canonicalTime(saved.time) == canonicalSelectedTime

            if (saved.id != old.id || !timeMatches || (saved.revision ?: 0) <= (old.revision ?: 0) || !statusMatches) {
                throw SafeApiException(409)
            }

            confirmed = saved
            selected = null
            message = "Appointment updated successfully: ${saved.status}."
            refresh()
        } catch (cause: SafeApiException) {
            val isUnknown = cause.status in setOf(408, 409, 500, 502, 503, 504)
            uncertain = isUnknown
            actionError = if (isUnknown) {
                "The change could not be confirmed. Refresh appointments before retrying."
            } else {
                cause.message ?: "Unable to save this booking."
            }
            throw cause
        } catch (e: Exception) {
            uncertain = true
            actionError = "The change could not be confirmed. Refresh appointments before retrying."
            throw e
        }
    }

    fun submitDeclineOrCancel() = act(true) {
        val (old, targetStatus) = requireNotNull(confirmationAction)
        actionError = null
        uncertain = false
        val patch = mapOf<String, Any?>(
            "expectedRevision" to (old.revision ?: 0),
            "status" to targetStatus
        )
        try {
            val saved = api.changeDoctorBooking(requireNotNull(old.id), patch).requiredBody().checked()
            guard()
            if (saved.id != old.id || saved.status?.lowercase() != targetStatus || (saved.revision ?: 0) <= (old.revision ?: 0)) {
                throw SafeApiException(409)
            }
            confirmed = saved
            confirmationAction = null
            selected = null
            message = "Appointment $targetStatus."
            refresh()
        } catch (cause: SafeApiException) {
            val isUnknown = cause.status in setOf(408, 409, 500, 502, 503, 504)
            uncertain = isUnknown
            actionError = if (isUnknown) {
                "The change could not be confirmed. Refresh appointments before retrying."
            } else {
                cause.message ?: "Unable to complete this action."
            }
            throw cause
        } catch (e: Exception) {
            uncertain = true
            actionError = "The change could not be confirmed. Refresh appointments before retrying."
            throw e
        }
    }

    val readyToBook: Boolean
        get() {
            val p = selectedPatient ?: return false
            if (p.id.isBlank()) return false
            if (doctor == null) return false
            if (!DoctorBookingPolicy.date(date) || date < SchedulingPresentation.clinicToday()) return false
            val num = duration.toIntOrNull() ?: return false
            if (num !in 5..240) return false
            if (slotsFor != slotKey()) return false
            val canonicalSelectedTime = SchedulingPresentation.canonicalTime(time)
            if (canonicalSelectedTime.isBlank() || time !in slots) return false
            if (reason.length > 2000) return false
            if (busy || uncertain || recoveryError) return false
            return true
        }

    fun create() {
        if (busy || recoveryError || !current()) return
        val command = pending ?: run {
            val patient = selectedPatient ?: return
            val number = duration.toIntOrNull() ?: return
            val canonicalSelectedTime = SchedulingPresentation.canonicalTime(time)
            if (slotsFor != slotKey() || time !in slots || number !in 5..240 || !DoctorBookingPolicy.date(date) || date < SchedulingPresentation.clinicToday() || reason.length > 2000) return
            DoctorBookingCommand(
                patientId = requireNotNull(patient.id),
                doctorId = identity.ownerId,
                date = date,
                time = canonicalSelectedTime,
                clinicName = clinic.ifBlank { doctor?.clinics()?.firstOrNull().orEmpty() },
                durationMinutes = number,
                reason = reason.trim(),
                idempotencyKey = java.util.UUID.randomUUID().toString(),
                type = type,
                status = "confirmed"
            )
        }
        actionError = null
        uncertain = false
        act(true) {
            store.savePendingBooking(command)
            pending = command
            knownRejected = false
            try {
                val saved = api.createDoctorBooking(command).requiredBody().checked()
                guard()
                acceptCreated(saved, command)
            } catch (cause: SafeApiException) {
                knownRejected = cause.status in setOf(400, 401, 403, 409, 422, 428, 429)
                if (cause.status == 409) {
                    time = ""
                    loadAvailability()
                }
                val isUnknown = cause.status in setOf(408, 500, 502, 503, 504)
                uncertain = isUnknown
                actionError = if (isUnknown) {
                    "Booking could not be confirmed. Close this form and refresh appointments before trying again."
                } else if (cause.status == 409) {
                    "The selected time slot is no longer available. Please choose another time."
                } else {
                    cause.message ?: "The appointment could not be booked."
                }
                throw cause
            } catch (e: Exception) {
                uncertain = true
                actionError = "Booking could not be confirmed. Close this form and refresh appointments before trying again."
                throw e
            }
        }
    }

    private suspend fun acceptCreated(saved: Appointment, command: DoctorBookingCommand) {
        guard()
        val canonical = if (saved.patientId == command.patientId) command.patientId else api.getChartPatient(command.patientId).requiredBody().recordId()
        guard()
        if (saved.id != bookingCommandId(identity.ownerId, command.idempotencyKey) || saved.patientId != canonical || saved.doctorId != identity.ownerId) throw IOException()
        store.savePendingBooking(null)
        pending = null
        confirmed = saved
        selected = null
        message = "Appointment booked successfully."
        refresh()
    }

    fun checkPending() = act {
        val command = pending ?: return@act
        val saved = api.getAppointment(bookingCommandId(identity.ownerId, command.idempotencyKey)).requiredBody().checked()
        guard()
        acceptCreated(saved, command)
    }

    fun releaseRejected() = act {
        val command = pending ?: return@act
        require(knownRejected)
        val response = api.getAppointment(bookingCommandId(identity.ownerId, command.idempotencyKey))
        guard()
        if (response.code() == 404) {
            store.savePendingBooking(null)
            pending = null
            knownRejected = false
            formChanged()
            message = "The rejected command has no saved booking. Review the inputs before creating a new command."
        } else {
            acceptCreated(response.requiredBody().checked(), command)
        }
    }

    override fun onCleared() {
        pause()
        pager.clear()
        selectedPatient = null
        reason = ""
        pending = null
        confirmed = null
        selected = null
        confirmationAction = null
    }
}
