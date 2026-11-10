package com.example.ehrnexus.ui.state

import androidx.compose.runtime.*
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.ehrnexus.data.api.*
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.*
import com.google.gson.JsonObject
import kotlinx.coroutines.*
import java.io.IOException

open class AccountOwnedState(protected val store: SessionManager,protected val api:EhrApiService,role:String): ViewModel() {
    protected val identity=NativeReadScope(requireNotNull(store.getUserId()),role,store.getBaseUrl(),store.snapshot().generation)
    fun current()=store.getUserId()==identity.ownerId && store.getUserRole()==identity.role && store.getBaseUrl()==identity.server && store.snapshot().generation==identity.generation
    protected fun guard(){if(!current())throw SessionChangedException()}
    var busy by mutableStateOf(false);protected set
    var message by mutableStateOf<String?>(null);protected set
    var reviewRequired by mutableStateOf(false);protected set
    private var readAction:Job?=null
    protected fun cancelReadAction(){readAction?.cancel()}
    protected fun act(write:Boolean=false, block:suspend ()->Unit) {
        if(!current() || busy || write && reviewRequired)return
        busy=true;message=null
        val action=viewModelScope.launch {
            try {guard();block();guard()}
            catch(e:CancellationException){throw e}
            catch(e:Exception){if(current()){message=safeFailureMessage(e,if(write)"The change is unconfirmed. Refresh and review server records before retrying." else "Records could not be loaded. Refresh to retry.");if(write && accountWriteRequiresReload(e))reviewRequired=true}}
            finally {if(current())busy=false}
        }
        if(!write)readAction=action
    }
}
open class DoctorOwnedState(store:SessionManager,api:EhrApiService):AccountOwnedState(store,api,"Doctor")
open class PatientOwnedState(store:SessionManager,api:EhrApiService):AccountOwnedState(store,api,"Patient")

class DoctorDirectoryState(store:SessionManager,api:EhrApiService): DoctorOwnedState(store,api) {
    var search by mutableStateOf("");var status by mutableStateOf("All");var gender by mutableStateOf("All")
    var savingId by mutableStateOf<String?>(null); private set
    private var selected=Triple("","All","All")
    val pager=ScopedPager<Patient>(identity.copy(filter="[\"\",\"All\",\"All\"]"),{it.id}) {scope,cursor ->
        val filter=com.google.gson.Gson().fromJson(scope.filter,Array<String>::class.java)
        api.getPatientDirectoryPage(search=filter[0].takeIf {it.isNotBlank()},status=filter[1].takeUnless {it=="All"},gender=filter[2].takeUnless {it=="All"},
            cursor=cursor,pageSize=20,includeArchived=if(filter[1]=="Archived")"true" else null).requiredBody().checkedPage()
    }
    private var read:Job?=null
    private var started=false
    fun more(){if(read?.isActive!=true)read=viewModelScope.launch {pager.loadNext()}}
    fun pause(){read?.cancel();pager.cancelRead()}
    fun apply(){pause();selected=Triple(search.trim(),status,gender);pager.reset(identity.copy(filter=com.google.gson.Gson().toJson(listOf(selected.first,selected.second,selected.third))));read=null;more()}
    fun clearFilters(){search="";status="All";gender="All";apply()}
    fun start(){if(!started){started=true;apply()}}
    fun updateStatus(patient: Patient, next: String, onResult: (Boolean, String?) -> Unit) = act {
        if (savingId != null || next !in listOf("Active", "Critical", "Inactive")) return@act
        savingId = patient.id
        try {
            val payload = mutableMapOf<String, Any?>("status" to next)
            patient.version?.let { if (it.isNotBlank()) payload["expectedVersion"] = it }
            val res = api.editChartPatient(patient.id, payload)
            if (res.isSuccessful) {
                apply()
                onResult(true, null)
            } else {
                onResult(false, "Status could not be saved. The recorded status is unchanged.")
            }
        } catch (e: Exception) {
            onResult(false, safeFailureMessage(e, "Status could not be saved. The recorded status is unchanged."))
        } finally {
            savingId = null
        }
    }
    override fun onCleared(){pause();pager.clear();search="";savingId=null}
}

data class QueueEntry(val key:String,val appointment:ConsultationQueueRow?=null,val draft:OwnedDraftSummary?=null,val sourceCursor:String?=null)
class DoctorQueueState(store:SessionManager,api:EhrApiService,private val pageSize:Int=50):DoctorOwnedState(store,api) {
    var clinicDay by mutableStateOf<String?>(null);private set
    var completedToday by mutableStateOf<Int?>(null);private set
    var search by mutableStateOf("")
    var statusFilter by mutableStateOf("all")
    private var epoch=0L;private var read:Job?=null
    private var firstPageLoadedAt:Long?=null
    val pager=ScopedPager<QueueEntry>(identity,{it.key}) {_,cursor ->
        val run=epoch;val value=api.getNativeConsultationQueue(cursor,pageSize).requiredBody().validate();guard()
        if(run!=epoch || clinicDay!=null && clinicDay!=value.clinicDate)throw PageContractException()
        clinicDay=value.clinicDate
        completedToday=value.completedToday
        if(cursor==null)firstPageLoadedAt=android.os.SystemClock.elapsedRealtime()
        PageSlice(value.appointments!!.map {QueueEntry("appointment:${it.id}",appointment=it,sourceCursor=cursor)}+
            value.drafts!!.map {QueueEntry("draft:${it.id}",draft=it,sourceCursor=cursor)},value.hasMore!!,value.nextCursor)
    }
    fun more(){if(read?.isActive!=true)read=viewModelScope.launch {pager.loadNext()}}
    fun pause(){read?.cancel();pager.cancelRead();cancelReadAction()}
    fun refresh(){pause();epoch++;clinicDay=null;completedToday=null;firstPageLoadedAt=null;pager.reset(identity);read=null;more()}
    fun refreshIfStale(){
        if(read?.isActive==true)return
        if(firstPageLoadedAt?.let {android.os.SystemClock.elapsedRealtime()-it<60_000L}!=true)refresh()
    }
    fun open(entry:QueueEntry,navigate:(String,String,String?)->Unit)=act {
        // Re-read the exact source page at action time, including server day and eligibility.
        val page=api.getNativeConsultationQueue(entry.sourceCursor,pageSize).requiredBody().validate();guard();currentCoroutineContext().ensureActive()
        if(entry.appointment!=null){
            val current=page.appointments!!.singleOrNull {it.id==entry.appointment.id && it.patientId==entry.appointment.patientId}
            if(current?.canStart!=true)throw IOException()
            navigate(requireNotNull(current.patientId),current.patientName?:"Patient",requireNotNull(current.id))
        } else {
            val current=page.drafts!!.singleOrNull {it.id==entry.draft?.id && it.patientId==entry.draft?.patientId}
            if(current?.canResume!=true)throw IOException()
            navigate(requireNotNull(current.patientId),current.patientName?:"Patient",current.appointmentId)
        }
    }
    override fun onCleared(){pause();epoch++;pager.clear();clinicDay=null;completedToday=null;search="";statusFilter="all"}
}

class DoctorChartState(store:SessionManager,api:EhrApiService,private val requestedId:String):DoctorOwnedState(store,api) {
    var patient by mutableStateOf<JsonObject?>(null);private set
    var tab by mutableStateOf("Overview");private set
    var field by mutableStateOf("address");var value by mutableStateOf("");var unknown by mutableStateOf(false)
    var fieldReadable by mutableStateOf(true);private set
    var reason by mutableStateOf("")
    private var started=false;private var read:Job?=null
    private var sectionApplied=false
    fun applyInitialSection(name:String){if(!sectionApplied && patient!=null && !busy){sectionApplied=true;if(name in listOf("Visits","Medications","Orders","Documents"))select(name)}}
    private val pagers=mutableMapOf<String,ScopedPager<JsonObject>>()
    val rows=mutableStateOf<ScopedPager<JsonObject>?>(null)
    fun start(){if(!started){started=true;reload()}}
    fun beginField(){
        val stored=patient?.get(field)
        unknown=stored==null || stored.isJsonNull
        fieldReadable=unknown || stored?.isJsonPrimitive==true || stored?.takeIf {it.isJsonArray}?.asJsonArray?.all {it.isJsonPrimitive && it.asJsonPrimitive.isString}==true
        if(!fieldReadable){value="";message="The stored field has an unsupported legacy structure. Review it in the web chart before changing it here.";return}
        value=if(unknown)"" else {val item=requireNotNull(stored);when {item.isJsonArray->item.asJsonArray.joinToString("\n"){it.asString};item.isJsonPrimitive->item.asString;else->""}}
    }
    fun startUnscheduled(navigate:(String,String,String?)->Unit)=act {
        val pid=patient?.recordId()?:throw IOException()
        val fresh=api.getChartPatient(pid).requiredBody();guard()
        if(fresh.recordId()!=pid || fresh.text("status")?.equals("Active",true)!=true || fresh.get("isDeleted")?.takeIf {it.isJsonPrimitive && it.asJsonPrimitive.isBoolean}?.asBoolean==true)throw IOException()
        navigate(pid,fresh.text("name")?:"Patient",null)
    }
    fun reload()=act {
        val saved=api.getChartPatient(requestedId).requiredBody();guard();if(saved.recordId()==null)throw IOException()
        patient=saved;reviewRequired=false;pause();pagers.values.forEach {it.clear()};pagers.clear();rows.value=null;tab="Overview"
    }
    fun select(name:String){
        if(busy || !current())return
        pause();tab=name
        if(name=="Overview"){rows.value=null;return}
        val pid=patient?.recordId() ?: return
        val page=pagers.getOrPut(name){ScopedPager<JsonObject>(identity.copy(filter="$pid:$name"),{it.recordId()}){_,cursor ->
            when(name){"Visits"->api.getChartVisits(pid,cursor);"Medications"->api.getChartMedications(pid,cursor);"Orders"->api.getChartOrders(pid,cursor);else->api.getChartDocuments(pid,cursor)}.requiredBody().checkedPage()
        }}
        rows.value=page;if(!page.pages.value.started)more()
    }
    fun more(){val page=rows.value?:return;if(read?.isActive!=true)read=viewModelScope.launch {page.loadNext()}}
    fun pause(){read?.cancel();rows.value?.cancelRead()}
    fun edit(){
        if(!fieldReadable)return
        val values=runCatching {chartPatch(field,value,unknown)}.getOrElse {message="Review the selected field and accepted values before saving.";return}
        act(true){
        val row=requireNotNull(patient);val version=row.text("version")?:throw IOException()
        val patch=values+mapOf("expectedVersion" to version)
        api.editChartPatient(requireNotNull(row.recordId()),patch).requiredBody().confirmed();guard()
        val fresh=api.getChartPatient(requireNotNull(row.recordId())).requiredBody();guard();patient=fresh
        message="Patient information saved."
        }
    }
    fun reconcile(row:JsonObject,status:String)=act(true){
        require(reason.trim().isNotBlank() && reason.length<=2000 && status in listOf("Completed","Discontinued"))
        val revision=row.get("revision")?.asInt ?: throw IOException()
        api.reconcileChartMedication(requireNotNull(row.recordId()),mapOf("expectedRevision" to revision,"status" to status,"reason" to reason.trim())).requiredBody().confirmed()
        guard();pagers.remove("Medications")?.clear();rows.value=null;tab="Overview";reason="";message="Medication ledger updated. Signed prescriptions are unchanged; reload Medications to review."
    }
    override fun onCleared(){pause();pagers.values.forEach {it.clear()};patient=null;value="";reason="";rows.value=null}
}

fun chartPatch(field:String,value:String,unknown:Boolean):Map<String,Any?> {
    require(field in setOf("address","contactNumber","email","activeProblems","chronicConditions","bloodType","sexAtBirth","isPregnant"))
    require(value.length<=4000)
    val data:Any?=if(unknown)null else when(field){
        "activeProblems","chronicConditions"->value.lines().map {it.trim()}.filter {it.isNotEmpty()}.also {require(it.size<=200)}
        "isPregnant"->when(value.trim().lowercase()){ "true"->true;"false"->false;else->throw IllegalArgumentException() }
        "contactNumber"->value.trim().also {require(AccountInput.phone(it))}
        "email"->value.trim().also {require(it.isBlank() || AccountInput.email(it))}
        "sexAtBirth"->value.trim().also {require(it in listOf("male","female","other","unknown"))}
        else->value.trim()
    }
    return mapOf(field to data)
}
