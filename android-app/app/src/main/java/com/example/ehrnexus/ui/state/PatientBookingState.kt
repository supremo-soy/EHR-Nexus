package com.example.ehrnexus.ui.state

import androidx.compose.runtime.*
import androidx.lifecycle.viewModelScope
import com.example.ehrnexus.data.api.*
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.*
import com.example.ehrnexus.ui.screens.patient.clinicToday
import com.google.gson.*
import kotlinx.coroutines.*
import java.io.IOException
import java.util.UUID

class PatientVisitListState(store:SessionManager,api:EhrApiService):PatientOwnedState(store,api) {
    val pager=ScopedPager<Appointment>(identity,{it.id}) {_,cursor->api.getAppointmentsPage(cursor=cursor,pageSize=50).requiredBody().checkedPage()}
    private var job:Job?=null;private var started=false

    var search by mutableStateOf("")
    var view by mutableStateOf("upcoming") // "upcoming", "history", "all"
    var statusFilter by mutableStateOf("")

    var rescheduleApt by mutableStateOf<Appointment?>(null)
    var rescheduleDate by mutableStateOf("")
    var rescheduleTime by mutableStateOf("")
    var rescheduleSlots by mutableStateOf<List<String>>(emptyList())
    var loadingRescheduleSlots by mutableStateOf(false)
    var actionError by mutableStateOf<String?>(null)
    var isSubmittingAction by mutableStateOf(false)

    fun start(){if(!started){started=true;more()}}
    fun more(){if(job?.isActive!=true)job=viewModelScope.launch {pager.loadNext()}}
    fun pause(){job?.cancel();pager.cancelRead()}
    fun refresh(){pause();pager.reset(identity);job=null;more()}

    fun startReschedule(apt: Appointment) {
        rescheduleApt = apt
        rescheduleDate = apt.displayDate
        rescheduleTime = apt.time.orEmpty()
        rescheduleSlots = emptyList()
        actionError = null
        if (apt.doctorId != null && DoctorBookingPolicy.date(rescheduleDate)) {
            loadRescheduleSlots(apt.doctorId, rescheduleDate, apt.clinicName ?: "General Clinic", apt.id)
        }
    }

    fun onRescheduleDateChanged(newDate: String) {
        rescheduleDate = newDate
        rescheduleTime = ""
        rescheduleSlots = emptyList()
        val docId = rescheduleApt?.doctorId ?: return
        if (DoctorBookingPolicy.date(newDate)) {
            loadRescheduleSlots(docId, newDate, rescheduleApt?.clinicName ?: "General Clinic", rescheduleApt?.id)
        }
    }

    fun loadRescheduleSlots(doctorId: String, date: String, clinic: String, appointmentId: String?) {
        viewModelScope.launch {
            loadingRescheduleSlots = true
            actionError = null
            try {
                val duration = rescheduleApt?.durationMinutes ?: 30
                val result = api.getBookingSlots(doctorId, date, duration, clinic, appointmentId).requiredBody().checked()
                rescheduleSlots = result
                if (rescheduleTime !in result) {
                    rescheduleTime = ""
                }
            } catch (_: Exception) {
                rescheduleSlots = emptyList()
                actionError = "Available times could not be loaded. Please retry."
            } finally {
                loadingRescheduleSlots = false
            }
        }
    }

    fun submitReschedule(onSuccess: () -> Unit) {
        val apt = rescheduleApt ?: return
        val id = apt.id ?: return
        if (rescheduleDate.isBlank() || rescheduleTime.isBlank() || isSubmittingAction) return
        viewModelScope.launch {
            isSubmittingAction = true
            actionError = null
            try {
                val body = JsonObject().apply {
                    addProperty("expectedRevision", apt.revision ?: 0)
                    addProperty("date", rescheduleDate)
                    addProperty("time", rescheduleTime)
                    addProperty("reason", apt.reason.orEmpty())
                }
                val response = api.changePatientBooking(id, WorkspaceDraft.body(body)).requiredBody()
                if (response.text("status") != "success") throw IOException("Reschedule failed")
                rescheduleApt = null
                refresh()
                onSuccess()
            } catch (e: Exception) {
                actionError = e.message ?: "The reschedule could not be confirmed. Refresh your appointments before retrying."
            } finally {
                isSubmittingAction = false
            }
        }
    }

    fun submitCancel(apt: Appointment, onSuccess: () -> Unit) {
        val id = apt.id ?: return
        if (isSubmittingAction) return
        viewModelScope.launch {
            isSubmittingAction = true
            actionError = null
            try {
                val body = JsonObject().apply {
                    addProperty("expectedRevision", apt.revision ?: 0)
                    addProperty("status", "cancelled")
                }
                val response = api.changePatientBooking(id, WorkspaceDraft.body(body)).requiredBody()
                if (response.text("status") != "success") throw IOException("Cancellation failed")
                refresh()
                onSuccess()
            } catch (e: Exception) {
                actionError = e.message ?: "Failed to cancel appointment."
            } finally {
                isSubmittingAction = false
            }
        }
    }

    override fun onCleared(){pause();pager.clear()}
}

class PatientRequestState(store:SessionManager,api:EhrApiService):PatientOwnedState(store,api) {
    var patient by mutableStateOf<JsonObject?>(null);private set
    var doctors by mutableStateOf<List<BookingDoctor>>(emptyList());private set
    var doctor by mutableStateOf("");private set
    var clinic by mutableStateOf("");private set
    var date by mutableStateOf("");private set
    var time by mutableStateOf("");private set
    var duration by mutableStateOf("30");private set
    var reason by mutableStateOf("");private set
    var slots by mutableStateOf<List<String>>(emptyList());private set
    var preview by mutableStateOf<JsonObject?>(null);private set
    var quote by mutableStateOf<JsonObject?>(null);private set
    var accepted by mutableStateOf(false)
    var pending by mutableStateOf<JsonObject?>(null);private set
    var saved by mutableStateOf<JsonObject?>(null);private set
    var recoveryBlocked by mutableStateOf(false);private set
    var ready by mutableStateOf(false);private set
    var rejected by mutableStateOf(false);private set
    var step by mutableStateOf(0) // 0: Visit details, 1: Review request
    var policyOpen by mutableStateOf(false)
    var loadingSlots by mutableStateOf(false);private set
    var slotsError by mutableStateOf<String?>(null);private set
    var feeError by mutableStateOf<String?>(null);private set

    private var started=false
    val editable get()=current() && ready && !busy && pending==null && saved==null && !recoveryBlocked

    fun start(){if(!started){started=true;load()}}
    fun load()=act {
        require(!ready)
        try {pending=store.readPatientOperation("booking-request");recoveryBlocked=false}catch(_:Exception){recoveryBlocked=true;throw IOException()}
        patient=api.getChartPatient(identity.ownerId).requiredBody();guard();require(patient?.recordId()!=null)
        val response=api.getBookingDoctors().requiredBody();guard();require(response.status=="success" && response.data!=null && response.data.all {it.id!=null})
        doctors=response.data;ready=true
        if(pending!=null)message="An exact appointment request is retained. Check its saved status before retrying; do not request a second booking."
    }

    fun onDoctorSelected(newDoctor: String) {
        if(!editable) return
        doctor = newDoctor
        val doc = doctors.firstOrNull { it.id == newDoctor }
        val clinics = doc?.clinics().orEmpty()
        clinic = if (clinics.size == 1) clinics.first() else ""
        date = ""
        time = ""
        slots = emptyList()
        preview = null
        quote = null
        accepted = false
        if (clinic.isNotBlank()) {
            loadFeeAndSlots()
        }
    }

    fun onClinicSelected(newClinic: String) {
        if(!editable) return
        clinic = newClinic
        date = ""
        time = ""
        slots = emptyList()
        preview = null
        quote = null
        accepted = false
        if (doctor.isNotBlank()) {
            loadFeeAndSlots()
        }
    }

    fun onDateSelected(newDate: String) {
        if(!editable) return
        date = newDate
        time = ""
        slots = emptyList()
        if (doctor.isNotBlank() && clinic.isNotBlank() && DoctorBookingPolicy.date(newDate)) {
            loadFeeAndSlots()
        }
    }

    fun onTimeSelected(newTime: String) {
        if(!editable) return
        time = newTime
    }

    fun onReasonChanged(newReason: String) {
        if(!editable) return
        if (newReason.length <= 20000) reason = newReason
    }

    fun loadFeeAndSlots()=act {
        require(ready && pending==null && saved==null && !recoveryBlocked)
        require(doctors.any {it.id==doctor && clinic in it.clinics()})
        feeError = null
        try {
            val fee=api.getPatientFee(doctor,clinic).requiredBody();guard()
            require(fee.text("status")=="success");preview=PatientBooking.fee(fee.getAsJsonObject("data")?:throw IOException(),doctor,clinic)
        } catch (_: Exception) {
            feeError = "The consultation fee could not be loaded. Retry before continuing."
        }
        quote=null;accepted=false;slots=emptyList();time=""
        if(DoctorBookingPolicy.date(date) && date>=clinicToday() && duration.toIntOrNull()?.let {it in 5..240}==true){
            loadingSlots = true
            slotsError = null
            try {
                slots=api.getBookingSlots(doctor,date,duration.toInt(),clinic).requiredBody().checked()
                guard()
            } catch (_: Exception) {
                slotsError = "Available times could not be loaded. Please retry."
            } finally {
                loadingSlots = false
            }
        }
    }

    fun proceedToReview()=act {
        require(pending==null && ready && !recoveryBlocked && saved==null && time in slots && preview!=null)
        PatientBooking.fee(requireNotNull(preview),doctor,clinic)
        val response=api.createPatientQuote(mapOf("patientId" to requireNotNull(patient?.recordId()),"doctorId" to doctor,"clinicName" to clinic,"serviceId" to "consultation")).requiredBody();guard()
        require(response.text("status")=="success")
        quote=PatientBooking.fee(response.getAsJsonObject("data")?:throw IOException(),doctor,clinic,true)
        accepted=false
        step=1
        message="Review the immutable quoted fee and policy. Approval is required before payment; this quote alone is not a booking."
    }

    fun backToDetails() {
        step = 0
        accepted = false
    }

    private suspend fun receipt():JsonObject? {
        val command=requireNotNull(pending)
        val response=api.getPatientBookingRequest(WorkspaceDraft.body(JsonObject().apply {add("command",command.deepCopy())})).requiredBody();guard()
        require(response.text("status")=="success" && response.text("state") in listOf("confirmed","unconfirmed"))
        if(response.text("state")=="unconfirmed")return null
        return PatientBooking.appointment(response.getAsJsonObject("appointment")?:throw IOException())
    }

    private fun finish(row:JsonObject){
        guard()
        saved=row.deepCopy()
        store.savePatientOperation("booking-request",null)
        pending=null
        message="Saved request confirmed. Review its current booking and payment states below; this does not imply clinic approval or payment."
    }

    fun check()=act {val row=receipt();if(row!=null)finish(row) else message="No saved request is confirmed yet. The exact request remains retained; absence is not proof of failure."}

    fun submit()=act {
        require(ready && !recoveryBlocked && saved==null)
        if(pending==null){
            val fee=PatientBooking.fee(requireNotNull(quote),doctor,clinic,true)
            require(accepted && time in slots && date>=fee.text("clinicDate").orEmpty() && duration.toIntOrNull()?.let {it in 5..240}==true)
            val command=PatientBooking.command(requireNotNull(patient?.recordId()),doctor,clinic,date,time,duration.toInt(),reason,fee,UUID.randomUUID().toString())
            store.savePatientOperation("booking-request",command);pending=command
        } else {val row=receipt();if(row!=null){finish(row);return@act}}
        rejected=false
        try {
            val result=api.requestPatientBooking(WorkspaceDraft.body(requireNotNull(pending))).requiredBody();guard();require(result.text("status")=="success")
            PatientBooking.appointment(result.getAsJsonObject("appointment")?:throw IOException())
            finish(receipt()?:throw IOException())
        }catch(e:SafeApiException){
            rejected=e.status in setOf(400,403,404,422)
            if (e.status == 409) {
                step = 0
                accepted = false
                time = ""
                loadFeeAndSlots()
            }
            throw e
        }
    }

    fun releaseRejected()=act {require(rejected && pending!=null);val row=receipt();if(row!=null){finish(row);return@act};store.savePatientOperation("booking-request",null);pending=null;rejected=false;quote=null;accepted=false;step=0;message="Known rejected request released. Obtain and accept a fresh quote before requesting another booking."}
    fun another(){if(current() && !busy && saved!=null && pending==null){saved=null;quote=null;accepted=false;slots=emptyList();date="";time="";reason="";step=0}}
    override fun onCleared(){patient=null;doctors=emptyList();reason="";pending=null;saved=null;quote=null;preview=null;step=0}
}

class PatientVisitDetailState(store:SessionManager,api:EhrApiService,private val id:String):PatientOwnedState(store,api) {
    var appointment by mutableStateOf<JsonObject?>(null);private set
    var payment by mutableStateOf<JsonObject?>(null);private set
    var pendingCheckout by mutableStateOf<JsonObject?>(null);private set
    var recoveryBlocked by mutableStateOf(false);private set
    var acceptedChange by mutableStateOf(false)
    var checkoutUrl by mutableStateOf<String?>(null);private set
    var date by mutableStateOf("");var time by mutableStateOf("");var reason by mutableStateOf("")
    var slots by mutableStateOf<List<String>>(emptyList());private set
    private var slotDate:String?=null;private var started=false
    val checkoutQuoteChanged get()=pendingCheckout!=null && payment!=null && pendingCheckout?.text("quoteId")!=payment?.text("quoteId")
    private suspend fun read(){
        val response=api.getPatientBooking(id).requiredBody();guard();require(response.text("status")=="success")
        appointment=PatientBooking.appointment(response.getAsJsonObject("appointment")?:throw IOException(),id)
        val result=api.getPatientPayment(id).requiredBody();guard();require(result.text("status")=="success")
        val next=PatientBooking.payment(result.getAsJsonObject("data")?:throw IOException(),id)
        if(next.text("quoteId")!=payment?.text("quoteId"))acceptedChange=false
        payment=next
        if(next.text("paymentStatus")=="paid"){store.savePatientOperation("checkout/$id",null);pendingCheckout=null;checkoutUrl=null}
    }
    fun start(){if(!started){started=true;load()}}
    fun load()=act {
        checkoutUrl=null
        try {pendingCheckout=store.readPatientOperation("checkout/$id");recoveryBlocked=false}catch(_:Exception){recoveryBlocked=true;pendingCheckout=null}
        read();reviewRequired=false
        message="Booking and payment states refreshed from the server. Returning from checkout never confirms payment."
    }
    fun availableSlots()=act {
        val row=requireNotNull(appointment);require(PatientBooking.mutable(row) && DoctorBookingPolicy.date(date))
        time="";slots=emptyList();slotDate=null
        slots=api.getBookingSlots(requireNotNull(row.text("doctorId")),date,(row["durationMinutes"]?.asInt?:30),row.text("clinicName")?:row.getAsJsonObject("feeQuote")?.text("clinicName")?:"General Clinic",id).requiredBody().checked();guard();slotDate=date
    }
    fun change(cancel:Boolean)=act(true) {
        val row=requireNotNull(appointment);require(PatientBooking.mutable(row))
        val body=JsonObject().apply {addProperty("expectedRevision",row["revision"].asInt)
            if(cancel)addProperty("status","cancelled") else {require(date==slotDate && time in slots);addProperty("date",date);addProperty("time",time);addProperty("reason",reason.trim())}
        }
        val response=api.changePatientBooking(id,WorkspaceDraft.body(body)).requiredBody();guard();require(response.text("status")=="success")
        val changed=PatientBooking.appointment(response.getAsJsonObject("appointment")?:throw IOException(),id)
        require(changed["revision"].asInt==row["revision"].asInt+1 && changed.text("status")== (if(cancel)"cancelled" else "pending"))
        read();slots=emptyList();time="";message=if(cancel)"Cancellation confirmed. Refund/reconciliation, if needed, remains a clinic workflow." else "Reschedule request saved and returned to clinic approval. Payment was not confirmed."
    }
    fun checkout()=act {
        require(!recoveryBlocked)
        checkoutUrl=null;read();val details=requireNotNull(payment);require(PatientBooking.canCheckout(details))
        val quote=requireNotNull(details.text("quoteId"))
        if(pendingCheckout!=null)require(pendingCheckout?.text("quoteId")==quote && pendingCheckout?.text("appointmentId")==id)
        if(PatientBooking.flag(details,"changeRequiresAcceptance"))require(acceptedChange)
        if(pendingCheckout==null){
            val command=JsonObject().apply {addProperty("appointmentId",id);addProperty("quoteId",quote);addProperty("idempotencyKey",UUID.randomUUID().toString());if(PatientBooking.flag(details,"changeRequiresAcceptance"))addProperty("acceptedPolicyVersion",details.getAsJsonObject("feeQuote").text("policyVersion"))}
            store.savePatientOperation("checkout/$id",command);pendingCheckout=command
        }
        val result=api.getPatientCheckout(WorkspaceDraft.body(requireNotNull(pendingCheckout))).requiredBody();guard()
        val data=result.getAsJsonObject("data")?:throw IOException();val url=data.text("checkoutUrl")?:throw IOException()
        require(result.text("status")=="success" && data.text("appointmentId")==id && data.text("mode")=="sandbox" && PatientBooking.checkoutUrl(url))
        read();require(payment?.text("quoteId")==quote && PatientBooking.canCheckout(requireNotNull(payment)))
        checkoutUrl=url;message="Same sandbox checkout is ready to open in your browser. Only verified backend updates can confirm payment."
    }
    fun consumedUrl(){checkoutUrl=null}
    override fun onCleared(){appointment=null;payment=null;pendingCheckout=null;checkoutUrl=null;reason="";slots=emptyList()}
}
