package com.example.ehrnexus.ui.state

import androidx.compose.runtime.*
import androidx.lifecycle.viewModelScope
import com.example.ehrnexus.data.api.*
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.*
import kotlinx.coroutines.*
import java.io.IOException

class DoctorSchedulingState(store:SessionManager,api:EhrApiService):DoctorOwnedState(store,api) {
    var day by mutableStateOf("");var date by mutableStateOf("");var clinic by mutableStateOf("")
    var limitDate by mutableStateOf(true);var statusFilter by mutableStateOf("all")
    var duration by mutableStateOf("30");var time by mutableStateOf("");var reason by mutableStateOf("")
    var selectedPatient by mutableStateOf<Patient?>(null)
    var doctor by mutableStateOf<BookingDoctor?>(null);private set
    var selected by mutableStateOf<Appointment?>(null);private set
    var slots by mutableStateOf<List<String>>(emptyList());private set
    var slotsFor by mutableStateOf<String?>(null);private set
    var confirmed by mutableStateOf<Appointment?>(null);private set
    var pending by mutableStateOf<DoctorBookingCommand?>(null);private set
    var recoveryError by mutableStateOf(false);private set
    var knownRejected by mutableStateOf(false);private set
    private var loaded=false;private var reading:Job?=null
    private var formEpoch=0L
    val pager=ScopedPager<Appointment>(identity.copy(filter="[\"\",\"all\"]"),{it.id}) {scope,cursor ->
        val filters=com.google.gson.Gson().fromJson(scope.filter,Array<String>::class.java)
        api.getDoctorSchedulePage(date=filters[0].takeIf {it.isNotBlank()},status=filters[1],cursor=cursor).requiredBody().checkedPage()
    }
    init {
        runCatching {store.readPendingBooking()}.onSuccess {pending=it;if(it!=null){date=it.date;clinic=it.clinicName;duration=it.durationMinutes.toString();time=it.time;reason=it.reason}}
            .onFailure {recoveryError=true;message="The retained booking command could not be recovered. Review the schedule and sign in again before creating a replacement."}
    }
    fun start(){if(!loaded){loaded=true;loadContext()}}
    fun loadContext()=act {
        val response=api.getBookingDoctors().requiredBody()
        if(response.status!="success" || response.data==null)throw IOException()
        val mine=response.data.singleOrNull {it.id==identity.ownerId} ?: throw IOException()
        val today=api.getNativeConsultationQueue().requiredBody().validate().clinicDate!!;guard()
        val first=doctor==null;doctor=mine
        if(day.isBlank())day=today
        if(first && pending==null){if(date.isBlank())date=today;if(clinic.isBlank())clinic=mine.clinics().first()}
        refresh()
    }
    fun more(){if(reading?.isActive!=true)reading=viewModelScope.launch {pager.loadNext()}}
    fun pause(){reading?.cancel();pager.cancelRead()}
    fun refresh(){if(limitDate && !DoctorBookingPolicy.date(day))return;pause();pager.reset(identity.copy(filter=com.google.gson.Gson().toJson(listOf(if(limitDate)day else "",statusFilter))));reading=null;more()}
    fun formChanged(){formEpoch++;slots=emptyList();slotsFor=null;time=""}
    fun slotKey()="$date|$clinic|$duration|${selected?.id.orEmpty()}"
    fun availability()=act {
        val number=duration.toIntOrNull();require(number!=null && number in 5..240 && DoctorBookingPolicy.date(date) && clinic in requireNotNull(doctor).clinics())
        val epoch=formEpoch;val key=slotKey()
        val available=api.getBookingSlots(identity.ownerId,date,number,clinic,selected?.id).requiredBody().checked();guard()
        if(epoch==formEpoch && key==slotKey()){slots=available;slotsFor=key;time=""}
    }
    fun choose(row:Appointment)=act {
        if(pending!=null)throw IOException()
        val fresh=api.getAppointment(requireNotNull(row.id)).requiredBody().checked();guard()
        selected=fresh;date=appointmentClinicDate(fresh.date).orEmpty();duration=fresh.durationMinutes?.toString()?:"30";clinic=fresh.feeQuote?.get("clinicName") as? String ?: fresh.clinicName ?: doctor?.clinics()?.firstOrNull().orEmpty()
        reason=fresh.reason.orEmpty();formChanged();reviewRequired=false;confirmed=null
    }
    fun resetForm(){
        if(busy || pending!=null || recoveryError)return
        selected=null;selectedPatient=null;confirmed=null;reason="";date=day;duration="30";clinic=doctor?.clinics()?.firstOrNull().orEmpty();formChanged();reviewRequired=false
    }
    fun create() {
        if(busy || recoveryError || !current())return
        val command=pending ?: run {
            val patient=selectedPatient ?: return;val number=duration.toIntOrNull() ?: return
            if(slotsFor!=slotKey() || time !in slots || number !in 5..240 || !DoctorBookingPolicy.date(date) || reason.length>2000)return
            DoctorBookingCommand(requireNotNull(patient.id),identity.ownerId,date,time,clinic,number,reason.trim(),java.util.UUID.randomUUID().toString())
        }
        // A retained command is immutable. Only explicit same-key retry can POST it again.
        act {
            store.savePendingBooking(command);pending=command
            knownRejected=false
            try {val saved=api.createDoctorBooking(command).requiredBody().checked();guard();acceptCreated(saved,command)}
            catch(e:SafeApiException){knownRejected=e.status in setOf(400,401,403,409,422,428,429);throw e}
        }
    }
    private suspend fun acceptCreated(saved:Appointment,command:DoctorBookingCommand){
        guard()
        val canonical=if(saved.patientId==command.patientId)command.patientId else api.getChartPatient(command.patientId).requiredBody().recordId()
        guard()
        if(saved.id!=bookingCommandId(identity.ownerId,command.idempotencyKey) || saved.patientId!=canonical || saved.doctorId!=identity.ownerId)throw IOException()
        store.savePendingBooking(null);pending=null;confirmed=saved;selected=saved;message="Booking saved: ${saved.status}.";refresh()
    }
    fun checkPending()=act {
        val command=pending ?: return@act
        val saved=api.getAppointment(bookingCommandId(identity.ownerId,command.idempotencyKey)).requiredBody().checked()
        guard();acceptCreated(saved,command)
    }
    fun releaseRejected()=act {
        val command=pending ?: return@act
        require(knownRejected)
        val response=api.getAppointment(bookingCommandId(identity.ownerId,command.idempotencyKey));guard()
        if(response.code()==404){store.savePendingBooking(null);pending=null;knownRejected=false;formChanged();message="The rejected command has no saved booking. Review the inputs before creating a new command."}
        else acceptCreated(response.requiredBody().checked(),command)
    }
    fun change(action:String)=act(true){
        val old=requireNotNull(selected);require(!DoctorBookingPolicy.closed(old))
        require(action=="confirm" || DoctorBookingPolicy.changeAllowed(old))
        val fresh=api.getAppointment(requireNotNull(old.id)).requiredBody().checked();guard()
        if(fresh.id!=old.id || fresh.revision!=old.revision || fresh.paymentStatus!=old.paymentStatus || fresh.checkoutAttemptId!=old.checkoutAttemptId || fresh.paidCreditMinor!=old.paidCreditMinor)throw SafeApiException(409)
        val patch=mutableMapOf<String,Any?>("expectedRevision" to requireNotNull(old.revision))
        when(action){
            "confirm"->{patch["status"]="confirmed";if(old.doctorId in listOf(null,"","unknown","None"))patch["doctorId"]=identity.ownerId}
            "cancel"->patch["status"]="cancelled"
            "decline"->patch["status"]="declined"
            "reschedule"->{require(slotsFor==slotKey() && time in slots);patch["date"]=date;patch["time"]=time
                if(old.paymentVersion!=1){patch["durationMinutes"]=requireNotNull(duration.toIntOrNull());patch["clinicName"]=clinic}}
            else->throw IllegalArgumentException()
        }
        val saved=api.changeDoctorBooking(requireNotNull(old.id),patch).requiredBody().checked();guard()
        if(saved.id!=old.id)throw IOException()
        selected=saved;confirmed=saved;formChanged();message="Server booking status: ${saved.status}. Payment: ${saved.paymentStatus?:"not recorded"}.";refresh()
    }
    override fun onCleared(){pause();pager.clear();selectedPatient=null;reason="";pending=null;confirmed=null;selected=null}
}
