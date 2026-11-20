package com.example.ehrnexus.ui.state

import android.content.Context
import android.net.Uri
import androidx.compose.runtime.*
import androidx.lifecycle.viewModelScope
import com.example.ehrnexus.data.api.*
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.*
import com.google.gson.*
import kotlinx.coroutines.*
import okhttp3.MultipartBody
import okhttp3.RequestBody.Companion.asRequestBody
import okhttp3.MediaType.Companion.toMediaType
import java.io.File
import java.io.IOException
import java.util.UUID

class DoctorApprovalQueueState(store:SessionManager,api:EhrApiService):DoctorOwnedState(store,api) {
    var search by mutableStateOf("");var status by mutableStateOf("all")
    var overdueOnly by mutableStateOf(false)
    val pager=ScopedPager<JsonObject>(identity.copy(filter="all"),{it.recordId()}) {scope,cursor->guard();api.getDoctorApprovalPage(scope.filter,cursor).requiredBody().checkedPage().also {guard()}}
    private var job:Job?=null
    fun more(){if(current() && job?.isActive!=true)job=viewModelScope.launch {pager.loadNext()}}
    fun refresh(){pause();pager.reset(identity.copy(filter=status));more()}
    fun start(){if(!pager.pages.value.started)more()}
    fun pause(){job?.cancel();pager.cancelRead()}
    fun clearFilters(){search="";status="all";overdueOnly=false;refresh()}
    override fun onCleared(){pause();pager.clear();search="";overdueOnly=false}
}

class DoctorApprovalState(store:SessionManager,api:EhrApiService,private val context:Context,private val id:String):DoctorOwnedState(store,api) {
    var review by mutableStateOf<JsonObject?>(null);private set
    var pending by mutableStateOf<JsonObject?>(null);private set
    var upload by mutableStateOf<JsonObject?>(null);private set
    var scan by mutableStateOf<JsonObject?>(null);private set
    var statement by mutableStateOf("");var reason by mutableStateOf("");var acknowledged by mutableStateOf(false)
    // Referral form fields (same as the website): specialty is required, doctor and remarks optional.
    var referredSpecialty by mutableStateOf("");var referredDoctor by mutableStateOf("")
    val isReferral get()=row?.text("type")=="Referral Letter"
    var viewedDigest by mutableStateOf<String?>(null);private set
    var viewedSignedDigest by mutableStateOf<String?>(null);private set
    var ready by mutableStateOf(false);private set
    private val namespace get()="document-approval/$id"
    private val folder get()=File(context.cacheDir,"doctor_uploads")
    val row get()=review?.getAsJsonObject("request")
    val actionable get()=ready && current() && !busy && pending==null && row?.text("status")=="Awaiting Doctor Approval"
    val sourceCurrent get()=row?.get("draftSource")?.isJsonObject!=true || review?.let {ClinicManagement.flag(it,"sourceCurrent")}==true
    fun load()=act {
        ready=false;viewedDigest=null;viewedSignedDigest=null;acknowledged=false;scan=null
        val recovery=store.readDoctorOperation(namespace)
        pending=recovery?.getAsJsonObject("pending");upload=recovery?.getAsJsonObject("upload")
        review=read();ready=true;reviewRequired=false
        if(pending!=null)message="An exact review action is retained. Check the server state; no action is repeated automatically."
    }
    private suspend fun read():JsonObject {
        val body=api.getDoctorRequestReview(id).requiredBody();guard()
        require(body.text("status")=="success" && body.getAsJsonObject("request")?.recordId()==id)
        ClinicManagement.revision(body.getAsJsonObject("request"));return body
    }
    private fun persist(){guard();store.saveDoctorOperation(namespace,if(pending==null && upload==null)null else JsonObject().apply {pending?.let {add("pending",it)};upload?.let {add("upload",it)}})}
    fun viewed(digest:String){if(current() && digest==row?.text("draftDigest"))viewedDigest=digest}
    fun viewedSigned(digest:String){if(current() && digest==upload?.text("sha256"))viewedSignedDigest=digest}
    fun check()=act {viewedDigest=null;acknowledged=false;review=read();ready=true;message="Current assigned request loaded. Review status, history and revision; an unconfirmed action remains retained until its changed state is acknowledged."}
    fun acknowledgeChanged()=act {
        val command=requireNotNull(pending);val latest=read();val current=latest.getAsJsonObject("request")
        val body=command.getAsJsonObject("body")
        val expectedProfile=body.text("expectedProfileFingerprint")?:body.text("profileFingerprint")
        require(ClinicManagement.flag(command,"knownRejected") || ClinicManagement.revision(current)!=body["expectedRevision"].asInt || current.text("status")!="Awaiting Doctor Approval" ||
            body.text("expectedDraftDigest")?.let {it!=current.text("draftDigest")}==true || expectedProfile?.let {it!=latest.text("profileFingerprint")}==true ||
            command.text("kind") in listOf("approve","finalize") && current.get("draftSource")?.isJsonObject==true && !ClinicManagement.flag(latest,"sourceCurrent"))
        review=latest;pending=null;persist();viewedDigest=null;acknowledged=false
        message="Current state or known rejection acknowledged. Review this current version again before a new action; a prior unknown action is not credited with changing it."
    }
    fun actOnRequest(kind:String)=act {
        require(ready && pending==null && row?.text("status")=="Awaiting Doctor Approval")
        val current=requireNotNull(row)
        val body=ClinicManagement.reviewBody(current,kind,reason)
        if(kind in listOf("approve","finalize")) {
            require(sourceCurrent && acknowledged && viewedDigest==current.text("draftDigest"))
            val profile=requireNotNull(review?.text("profileFingerprint"))
            if(kind=="finalize") {
                require(ClinicManagement.flag(requireNotNull(review),"canGenerateFinal") && statement.length<=6000)
                if(current.text("type")=="Referral Letter") {
                    require(referredSpecialty.trim().isNotEmpty() && referredSpecialty.length<=150 && referredDoctor.length<=150)
                    body.addProperty("referredSpecialty",referredSpecialty.trim())
                    if(referredDoctor.isNotBlank())body.addProperty("referredDoctor",referredDoctor.trim())
                } else require(statement.trim().isNotEmpty())
                body.addProperty("statement",statement.trim());body.addProperty("expectedProfileFingerprint",profile)
            }else {
                require(scan?.text("scanState")=="clean" && viewedSignedDigest==upload?.text("sha256"))
                val original=requireNotNull(upload);require(original.text("draftDigest")==current.text("draftDigest") && original["revision"]==current["revision"])
                val reference=original.getAsJsonObject("receipt")?:throw IOException()
                val latest=api.getSourceScan(requireNotNull(reference.text("filename"))).requiredBody();guard();require(latest.text("scanState")=="clean")
                body.addProperty("fileUrl",reference.text("url"));body.addProperty("profileFingerprint",profile)
            }
            body.addProperty("signedAcknowledged",true)
        }
        pending=JsonObject().apply {addProperty("kind",kind);add("body",body)};persist();send()
    }
    private suspend fun send() {
        val command=requireNotNull(pending).deepCopy().apply {addProperty("knownRejected",false)}
        pending=command;persist()
        val body=try {
            val response=if(command.text("kind")=="finalize")api.signClinicRequest(id,WorkspaceDraft.body(command.getAsJsonObject("body"))) else api.reviewClinicRequest(id,WorkspaceDraft.body(command.getAsJsonObject("body")))
            response.requiredBody()
        }catch(e:SafeApiException){
            if(e.status in setOf(400,403,409,422,428,429)){pending=command.deepCopy().apply {addProperty("knownRejected",true)};persist()}
            throw e
        }
        guard();val result=body.getAsJsonObject("request")?:throw IOException()
        require(body.text("status")=="success" && result.recordId()==id && ClinicManagement.revision(result)>command.getAsJsonObject("body")["expectedRevision"].asInt)
        require(result.text("status")==when(command.text("kind")){"return"->"Processing";"decline"->"Declined";else->"Approved"})
        pending=null;val local=upload?.text("cacheName");upload=null;persist();removeLocal(local)
        review=null;ready=false;viewedDigest=null;acknowledged=false;message="${result.text("status")} confirmed by the server. Release remains a front-desk action. Refresh to read current history."
    }
    fun retry()=act {require(pending!=null);val latest=read();val command=requireNotNull(pending)
        require(ClinicManagement.revision(latest.getAsJsonObject("request"))==command.getAsJsonObject("body")["expectedRevision"].asInt && latest.getAsJsonObject("request").text("status")=="Awaiting Doctor Approval")
        send()
    }
    fun choosePdf(uri:Uri)=act {
        require(ready && pending==null && upload==null && row?.text("status")=="Awaiting Doctor Approval")
        var temporary:File?=null
        try {
            val selection=withContext(Dispatchers.IO) {
                guard();folder.mkdirs();folder.listFiles()?.filter {System.currentTimeMillis()-it.lastModified()>86400000L}?.forEach {it.delete()}
                val file=File(folder,UUID.randomUUID().toString()+".bin");temporary=file
                context.contentResolver.openInputStream(uri)?.use {input->file.outputStream().use {output->val buffer=ByteArray(32768);var total=0L
                    while(true){ensureActive();guard();val n=input.read(buffer);if(n<0)break;total+=n;require(total<=PatientRecords.maxUploadBytes);output.write(buffer,0,n)}
                }}?:throw IOException()
                val raw=file.readBytes();PatientRecords.validateUpload(raw.take(16).toByteArray(),"pdf",raw.size.toLong())
                JsonObject().apply {addProperty("requestId",UUID.randomUUID().toString());addProperty("extension","pdf");addProperty("sha256",PatientRecords.digest(raw));addProperty("cacheName",file.name);addProperty("draftDigest",row?.text("draftDigest"));add("revision",row?.get("revision")?.deepCopy()?:throw IOException())}
            }
            guard();upload=selection;persist();temporary=null;scan=null;message="Signed PDF selected privately. Upload and check its security scan before approval."
        }finally {temporary?.delete()}
    }
    private suspend fun receipt():Boolean {
        val original=requireNotNull(upload)
        val request=JsonObject().apply {listOf("requestId","extension","sha256").forEach {add(it,original[it].deepCopy())}}
        val body=api.getPatientUploadReceipt(WorkspaceDraft.body(request)).requiredBody();guard();require(body.text("state") in listOf("confirmed","unconfirmed"))
        if(body.text("state")=="unconfirmed")return false
        val receipt=body.getAsJsonObject("upload")?:throw IOException();require(ProtectedDocument.filename(identity.server,requireNotNull(receipt.text("url")))==receipt.text("filename"))
        upload=original.deepCopy().apply {add("receipt",receipt)};persist();return true
    }
    fun uploadPdf()=act {
        require(pending==null && upload!=null);scan=null
        if(receipt()){message="Existing signed PDF recovered. No duplicate was uploaded. Check its scanner state.";return@act}
        val original=requireNotNull(upload);val name=requireNotNull(original.text("cacheName"));require(name.matches(Regex("[a-f0-9-]{36}\\.bin")))
        val file=File(folder,name)
        withContext(Dispatchers.IO){guard();require(file.exists() && System.currentTimeMillis()-file.lastModified() in 0 until 86400000L && file.length() in 1..PatientRecords.maxUploadBytes.toLong());require(PatientRecords.digest(file.readBytes())==original.text("sha256"))}
        upload=original.deepCopy().apply {addProperty("attempted",true)};persist()
        api.uploadPatientOriginal(requireNotNull(original.text("requestId")),MultipartBody.Part.createFormData("file","signed-clinic-document.pdf",file.asRequestBody("application/pdf".toMediaType()))).requiredBody();guard()
        require(receipt());message="Upload confirmed. Check scanner status before approval."
    }
    fun checkScan()=act {scan=null;require(receipt());scan=api.getSourceScan(requireNotNull(upload?.getAsJsonObject("receipt")?.text("filename"))).requiredBody();guard()}
    fun retryScan()=act {scan=null;api.retryPatientScan(requireNotNull(upload?.getAsJsonObject("receipt")?.text("filename"))).requiredBody();guard();message="Security scan retry requested; clearance is not assumed."}
    fun removeUnsent()=act {require(pending==null && upload?.get("attempted")?.asBoolean!=true);val name=upload?.text("cacheName");upload=null;persist();removeLocal(name);scan=null}
    private fun removeLocal(name:String?){name?.takeIf {it.matches(Regex("[a-f0-9-]{36}\\.bin"))}?.let {File(folder,it).delete()}}
    fun pause(){cancelReadAction();viewedDigest=null;viewedSignedDigest=null;acknowledged=false}
    override fun onCleared(){review=null;pending=null;upload=null;scan=null;statement="";reason=""}
}
