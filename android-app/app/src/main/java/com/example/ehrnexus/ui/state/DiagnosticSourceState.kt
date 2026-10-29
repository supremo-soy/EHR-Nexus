package com.example.ehrnexus.ui.state

import androidx.compose.runtime.*
import androidx.lifecycle.viewModelScope
import com.example.ehrnexus.data.api.*
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.*
import com.google.gson.*
import kotlinx.coroutines.*
import java.io.IOException

class DiagnosticDirectoryState(store:SessionManager,api:EhrApiService):DoctorOwnedState(store,api) {
    var patientFilter by mutableStateOf("");var status by mutableStateOf("all")
    val pager=ScopedPager<JsonObject>(identity.copy(filter="[\"\",\"all\"]"),{it.recordId()}) {scope,cursor->
        val filter=JsonParser.parseString(scope.filter).asJsonArray
        api.getDiagnosticPage(filter[0].asString.takeIf {it.isNotBlank()},filter[1].asString,cursor).requiredBody().checkedPage()
    }
    private var job:Job?=null;private var initialized=false
    fun start(){if(!initialized){initialized=true;more()}}
    fun more(){if(job?.isActive!=true)job=viewModelScope.launch {pager.loadNext()}}
    fun pause(){job?.cancel();pager.cancelRead()}
    fun apply(){pause();pager.reset(identity.copy(filter=JsonArray().apply {add(patientFilter.trim());add(status)}.toString()));job=null;more()}
    override fun onCleared(){pause();pager.clear();patientFilter=""}
}

class DiagnosticSourceState(store:SessionManager,api:EhrApiService,private val id:String):DoctorOwnedState(store,api) {
    var row by mutableStateOf<JsonObject?>(null);private set
    var rows by mutableStateOf(JsonArray());private set
    var notes by mutableStateOf("");private set
    var dirty by mutableStateOf(false);private set
    var sourceCompared by mutableStateOf(false)
    var originalOpened by mutableStateOf(false);private set
    var scan by mutableStateOf<JsonObject?>(null);private set
    var patientId by mutableStateOf("");var assigned by mutableStateOf<JsonObject?>(null);private set
    var reason by mutableStateOf("")
    var changed by mutableStateOf(false);private set
    var editing by mutableStateOf<Int?>(null)
    private var version:JsonObject?=null;private var initialized=false
    val legacy get()=row?.text("sourceCollection")=="laboratories" || id.startsWith("legacy:")
    val laboratory get()=row?.text("documentCategory").let {it==null || it=="laboratory"}
    val editable get()=current() && !busy && !reviewRequired && !changed && !legacy && row!=null && row?.text("state")!="verified" && row?.text("replacedBy").isNullOrBlank() && row?.text("documentReviewState")!="replacement-requested"
    val clean get()=row?.text("fileUrl").isNullOrBlank() || scan?.text("scanState")=="clean"
    val reading get()=row?.text("processingState") in listOf("queued","reading")
    val multiplePatients get()=row?.get("sourceIdentityReview")?.takeIf {it.isJsonObject}?.asJsonObject?.get("multiplePatients")?.let {runCatching {it.asBoolean}.getOrDefault(true)}==true
    fun start(){if(!initialized){initialized=true;reload()}}
    private suspend fun read():JsonObject {
        val response=api.getDocumentDetail(id).requiredBody();guard()
        return DiagnosticWorkflow.source(response.getAsJsonObject("lab")?:throw IOException(),id)
    }
    fun reload()=act {
        val latest=read();val nextVersion=DiagnosticWorkflow.sourceVersion(latest)
        changed=dirty && !WorkspaceDraft.same(version,nextVersion)
        row=latest;sourceCompared=false;originalOpened=false;scan=null;assigned=null
        if(!dirty){rows=latest.getAsJsonArray("biomarkers").deepCopy();notes=latest.text("notes").orEmpty();version=nextVersion;patientId=latest.text("patientId").orEmpty();changed=false;reviewRequired=false}
        latest.text("fileUrl")?.let {url->val name=ProtectedDocument.filename(store.getBaseUrl(),url);scan=api.getSourceScan(name).requiredBody();guard()}
        message=if(changed)"Server source/revision changed. Your edits are retained for comparison; explicitly replace them with the latest saved observations before another review." else "Latest source loaded. Compare the original and confirm its patient, date, units and values again."
    }
    fun useLatest(){if(!current() || busy)return;val latest=row?:return;rows=latest.getAsJsonArray("biomarkers").deepCopy();notes=latest.text("notes").orEmpty();patientId=latest.text("patientId").orEmpty();version=DiagnosticWorkflow.sourceVersion(latest);dirty=false;changed=false;reviewRequired=false;sourceCompared=false;originalOpened=false;assigned=null}
    fun markOpened(){if(current()){originalOpened=true;sourceCompared=false}}
    fun updateNotes(value:String){if(editable && laboratory){notes=value;dirty=true;sourceCompared=false}}
    fun assignInput(value:String){if(editable && row?.text("patientId").isNullOrBlank()){patientId=value;assigned=null;sourceCompared=false;dirty=true}}
    fun checkPatient()=act {require(row?.text("patientId").isNullOrBlank());assigned=api.getChartPatient(patientId.trim()).requiredBody();guard();patientId=requireNotNull(assigned?.recordId());sourceCompared=false}
    fun edit(index:Int,key:String,value:JsonElement?){if(!editable || !laboratory || index !in 0 until rows.size() || !rows[index].isJsonObject)return
        rows=rows.deepCopy().apply {get(index).asJsonObject.apply {if(value==null)remove(key) else add(key,value)}};dirty=true;sourceCompared=false
    }
    fun add(){if(editable && laboratory && rows.size()<300){rows=rows.deepCopy().apply {add(JsonObject().apply {addProperty("name","");addProperty("value","");addProperty("status","uninterpreted")})};dirty=true;editing=rows.size()-1;sourceCompared=false}}
    fun remove(index:Int){if(editable && laboratory){rows=rows.deepCopy().apply {remove(index)};dirty=true;sourceCompared=false;editing=null}}
    private suspend fun checkedSource(requireClean:Boolean=true):JsonObject {
        val latest=read()
        if(!WorkspaceDraft.same(version,DiagnosticWorkflow.sourceVersion(latest))){changed=true;row=latest;sourceCompared=false;throw SafeApiException(409)}
        if(requireClean)latest.text("fileUrl")?.let {url->scan=api.getSourceScan(ProtectedDocument.filename(store.getBaseUrl(),url)).requiredBody();guard();require(scan?.text("scanState")=="clean")}
        return latest
    }
    fun review(verify:Boolean)=act(true) {
        val latest=checkedSource();require(!legacy && laboratory && latest.text("state")!="verified" && DiagnosticWorkflow.issues(rows).isEmpty())
        if(verify){require(!reading && !multiplePatients && sourceCompared && (latest.text("fileUrl").isNullOrBlank() || originalOpened));require(!patientId.isBlank() && (!latest.text("patientId").isNullOrBlank() || assigned?.recordId()==patientId))}
        val expected=latest["revision"].asInt
        val payload=JsonObject().apply {
            addProperty("expectedRevision",expected);addProperty("state",if(verify)"verified" else "extracted");add("biomarkers",rows.deepCopy());addProperty("notes",notes)
            if(patientId.isNotBlank())addProperty("patientId",patientId)
            addProperty("sourceCompared",sourceCompared)
            if(!verify)add("ocrProvenance",JsonObject().apply {addProperty("source","native-manual-review");addProperty("sourceDocumentId",id);add("sourceVersion",requireNotNull(version).deepCopy());latest["ocrProvenance"]?.let {add("originalProvenance",it.deepCopy())}})
        }
        val saved=api.reviewDiagnosticSource(id,WorkspaceDraft.body(payload)).requiredBody();guard()
        val result=DiagnosticWorkflow.source(saved.getAsJsonObject("lab")?:throw IOException(),id)
        require(saved.text("status")=="success" && result["revision"].asInt==expected+1 && result.text("state")== (if(verify)"verified" else "extracted"))
        row=result;rows=result.getAsJsonArray("biomarkers").deepCopy();notes=result.text("notes").orEmpty();version=DiagnosticWorkflow.sourceVersion(result);dirty=false;sourceCompared=false;originalOpened=false;reviewRequired=false;editing=null
        message=if(verify)"Clinical observations verified by the server. They are now read-only." else "Manual corrections saved as unverified extraction. They are excluded from clinical calculations until verification."
    }
    fun document(action:String)=act(true) {
        val latest=checkedSource(requireClean=action=="reviewed");require(action in listOf("reviewed","replacement-requested") && !legacy && !dirty)
        if(action=="reviewed")require(originalOpened && sourceCompared)
        val result=api.reviewOriginalDocument(id,WorkspaceDraft.body(JsonObject().apply {addProperty("action",action);addProperty("reason",reason);addProperty("expectedRevision",latest["revision"].asInt)})).requiredBody();guard()
        val saved=DiagnosticWorkflow.source(result.getAsJsonObject("lab")?:throw IOException(),id);require(result.text("status")=="success" && saved["revision"].asInt==latest["revision"].asInt+1 && saved.text("documentReviewState")==action)
        row=saved;version=DiagnosticWorkflow.sourceVersion(saved);sourceCompared=false;originalOpened=false;message="Document review state confirmed. This action does not verify extracted observations."
    }
    fun retryReading()=act(true) {
        val latest=checkedSource();require(!dirty && !legacy && latest.text("processingState") in listOf("failed","not-started","partially-extracted"))
        val saved=api.retryDiagnosticReading(id,mapOf("expectedRevision" to latest["revision"].asInt)).requiredBody();guard()
        val result=DiagnosticWorkflow.source(saved.getAsJsonObject("lab")?:throw IOException(),id);require(saved.text("status")=="success" && result["revision"].asInt==latest["revision"].asInt+1 && result.text("processingState")=="queued")
        row=result;version=DiagnosticWorkflow.sourceVersion(result);sourceCompared=false;originalOpened=false;message="Reading queued. Reload this same report; extracted output remains unverified."
    }
    override fun onCleared(){row=null;rows=JsonArray();notes="";patientId="";assigned=null;reason="";version=null;scan=null}
}
