package com.example.ehrnexus.ui.state

import androidx.compose.runtime.*
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.ehrnexus.data.api.*
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.*
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.launch
import okhttp3.MultipartBody
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.MediaType.Companion.toMediaType
import java.io.IOException

class AccountViewModel(private val store: SessionManager, private val api: EhrApiService): ViewModel() {
    private val owner=store.getUserId();private val generation=store.snapshot().generation;private val server=store.getBaseUrl()
    val role=store.getUserRole()
    fun current() = owner != null && store.getUserId()==owner && store.getUserRole()==role && store.snapshot().generation==generation && store.getBaseUrl()==server
    var account by mutableStateOf<AccountSettings?>(null);private set
    var doctor by mutableStateOf<DoctorDetails?>(null);private set
    var patient by mutableStateOf<PatientDetails?>(null);private set
    var sessions by mutableStateOf<List<MobileSession>>(emptyList());private set
    var name by mutableStateOf("");var phone by mutableStateOf("");var preferences by mutableStateOf(AccountPreferences())
    var professional by mutableStateOf<Map<String,String>>(emptyMap());var affiliations by mutableStateOf<List<Affiliation>>(emptyList())
    var dob by mutableStateOf("");var sex by mutableStateOf("unknown");var address by mutableStateOf("");var contact by mutableStateOf(EmergencyContact())
    var category by mutableStateOf("Interface");var description by mutableStateOf("")
    var busy by mutableStateOf(false);private set
    var message by mutableStateOf<String?>(null);private set
    var requiresReload by mutableStateOf(false);private set
    private var requested=false
    fun start() { if(!requested) {requested=true;load()} }
    private var sessionsRequested=false
    fun startSessions() { if(!sessionsRequested && !busy) {sessionsRequested=true;loadSessions()} }
    private fun guard() { if(!current()) throw SessionChangedException() }
    private fun action(write: Boolean = false, block: suspend () -> Unit) {
        if(busy || !current() || write && requiresReload)return
        busy=true;message=null
        viewModelScope.launch {
            try { guard();block();guard() }
            catch(e: CancellationException) { throw e }
            catch(e: Exception) { if(current()) {
                message=safeFailureMessage(e,if(write)"The result is unconfirmed. Reload server values before retrying a change." else "Account details could not load. Reload to try again.")
                // A known rejection has not applied the change. Keep its inputs editable
                // for explicit retry after validation/sign-in; only conflict/uncertainty
                // requires authoritative reload before another write.
                if(write && accountWriteRequiresReload(e))requiresReload=true
            } }
            finally { if(current())busy=false }
        }
    }
    private fun accept(value: AccountSettings) {
        guard();account=value.checked();name=value.name!!;phone=value.phone!!;preferences=value.preferences!!.checked()
        NativeAppearance.apply(preferences);store.updateDisplayNameIfCurrent(generation,name)
    }
    fun load() = action {
        val value=api.getAccount().requiredBody().checked();guard();accept(value)
        val details = if(role=="Doctor") api.getDoctorDetails().requiredBody() else null
        val demographics = if(role=="Patient") api.getPatientDetails().requiredBody() else null
        guard()
        details?.let { if(it.version.isNullOrBlank() || it.affiliations==null)throw IOException();doctor=it
            professional=mapOf("specialty" to it.specialty.orEmpty(),"license" to it.license.orEmpty(),"extension" to it.extension.orEmpty(),"prcNumber" to it.prcNumber.orEmpty(),"ptrNumber" to it.ptrNumber.orEmpty())
            affiliations=it.affiliations }
        demographics?.let { if(it.version.isNullOrBlank())throw IOException();patient=it;dob=it.dob.orEmpty();sex=it.sexAtBirth?:"unknown";address=it.address.orEmpty();contact=it.emergencyContact?:EmergencyContact() }
        requiresReload=false
    }
    private fun valid(value: Boolean): Boolean {
        if(!value)message="Review the marked fields before saving."
        return value
    }
    fun save() {
        if(!valid(AccountInput.text(name,150,true) && AccountInput.phone(phone)))return
        action(true) {
        val result=api.saveAccount(SaveAccount(requireNotNull(account?.revision),name.trim(),phone.trim())).requiredBody().account?.checked() ?: throw IOException()
        guard();account=result;name=result.name!!;phone=result.phone!!
        NativeAppearance.apply(result.preferences!!.checked());store.updateDisplayNameIfCurrent(generation,name)
        message="Profile saved."
        }
    }
    fun savePreferences() = action(true) {
        val result=api.saveAccount(SaveAccount(requireNotNull(account?.revision),preferences=preferences.checked())).requiredBody().account?.checked() ?: throw IOException()
        guard();account=result;preferences=result.preferences!!.checked();NativeAppearance.apply(preferences)
        store.updateDisplayNameIfCurrent(generation,result.name!!);message="Preferences saved. Unsaved profile edits are retained."
    }
    fun removePhoto() = action(true) {
        val result=api.saveAccount(SaveAccount(requireNotNull(account?.revision),removePhoto=true)).requiredBody().account ?: throw IOException()
        guard();account=result.checked();message="Photo removed."
    }
    fun photo(bytes: ByteArray, mime: String) {
        if(!valid(bytes.size in 1..2097152 && mime in listOf("image/png","image/jpeg","image/webp")))return
        action(true) {
        val part=MultipartBody.Part.createFormData("file","profile-image",bytes.toRequestBody(mime.toMediaType()))
        val value=api.uploadAccountPhoto(part,requireNotNull(account?.revision).toString().toRequestBody("text/plain".toMediaType())).requiredBody().account ?: throw IOException()
        guard();account=value.checked();message="Photo saved."
        }
    }
    fun saveDetails(signature: String? = null) {
        val inputValid=if(role=="Doctor")signature!=null || professional.all { AccountInput.text(it.value,if(it.key=="specialty")150 else 60) } && AccountInput.affiliations(affiliations)
            else AccountInput.date(dob) && AccountInput.text(address,500) && AccountInput.text(contact.name,150) && AccountInput.phone(contact.phone) && AccountInput.text(contact.relationship,60) && (contact.name.isBlank()==contact.phone.isBlank())
        if(!valid(inputValid))return
        action(true) {
        if(role=="Doctor") {
            val command=mutableMapOf<String,Any?>("expectedVersion" to requireNotNull(doctor?.version))
            if(signature!=null)command["signatureUrl"]=signature else { command.putAll(professional);command["affiliations"]=affiliations }
            val result=api.saveDoctorDetails(command).requiredBody().details ?: throw IOException()
            guard();if(result.version.isNullOrBlank())throw IOException();doctor=result
        } else {
            val command=mapOf("expectedVersion" to requireNotNull(patient?.version),"dob" to dob.takeIf { it.isNotBlank() },"sexAtBirth" to sex,"address" to address,"emergencyContact" to contact)
            val result=api.savePatientDetails(command).requiredBody().details ?: throw IOException()
            guard();if(result.version.isNullOrBlank())throw IOException();patient=result
        }
        message="Details saved."
        }
    }
    fun loadSessions() = action { val result=api.getMobileSessions().requiredBody().checked();guard();sessions=result }
    fun revoke(id: String) = action(true) {
        check(sessions.any { it.id==id && it.current==false });api.revokeMobileSession(id).requiredBody().confirmed()
        guard();sessions=sessions.filterNot { it.id==id };message="Session revoked. Sessions sharing that sign-in may also require a new sign-in."
    }
    fun report() = action(true) {
        check(description.trim().length in 1..2000)
        api.reportAccountIssue(mapOf("category" to category,"description" to description.trim(),"version" to "Android ${com.example.ehrnexus.BuildConfig.VERSION_NAME}")).requiredBody().confirmed()
        guard();description="";message="Problem report submitted."
    }
    fun localError(value: String) { message=value }
    override fun onCleared() { name="";phone="";description="";professional=emptyMap();affiliations=emptyList();contact=EmergencyContact();doctor=null;patient=null;account=null;sessions=emptyList() }
}

class NotificationViewModel(private val scope: NativeReadScope, private val api: EhrApiService): ViewModel() {
    val pager=ScopedPager<NotificationItem>(scope,{it.id}) { _,cursor -> api.getNotificationPage(cursor).requiredBody().checkedPage() }
    var marking by mutableStateOf(false);private set
    var message by mutableStateOf<String?>(null);private set
    private var job: kotlinx.coroutines.Job? = null
    init { more() }
    fun more() { if(job?.isActive!=true)job=viewModelScope.launch { pager.loadNext() } }
    fun pause() { job?.cancel();pager.cancelRead() }
    fun refresh() { if(marking)return;pause();pager.reset(scope);job=null;more() }
    fun mark(id: String? = null, done: () -> Unit = {}) {
        if(marking)return;marking=true;message=null
        viewModelScope.launch {
            try {
                if(id==null)api.markAllNotificationsRead().requiredBody().confirmed() else api.markNotificationRead(id).requiredBody().confirmed()
                marking=false;refresh();done()
            } catch(e: CancellationException) { throw e }
            catch(e: Exception) { message=safeFailureMessage(e,"Read status is unconfirmed. Refresh before retrying.") }
            finally { marking=false }
        }
    }
    override fun onCleared() { pause();pager.clear() }
}
