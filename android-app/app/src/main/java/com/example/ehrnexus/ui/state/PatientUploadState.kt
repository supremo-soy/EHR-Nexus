package com.example.ehrnexus.ui.state

import android.content.Context
import android.graphics.BitmapFactory
import android.net.Uri
import android.provider.OpenableColumns
import androidx.compose.runtime.*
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

// One encrypted, account-bound command owns an original until submission is confirmed.
// No automatic upload, scan retry, or replay occurs on resume.
class PatientUploadState(store:SessionManager,api:EhrApiService,private val context:Context):PatientOwnedState(store,api) {
    var command by mutableStateOf<JsonObject?>(null);private set
    var ready by mutableStateOf(false);private set
    var scan by mutableStateOf<JsonObject?>(null);private set
    var submitted by mutableStateOf<JsonObject?>(null);private set
    var category by mutableStateOf("laboratory");var notes by mutableStateOf("");var reportedAt by mutableStateOf("")
    var orderId by mutableStateOf("");private set
    var replacement by mutableStateOf<JsonObject?>(null);private set
    var targetReady by mutableStateOf(false);private set
    var selectedFileName by mutableStateOf<String?>(null);private set
    private val folder get()=File(context.cacheDir,"patient_uploads")
    val locked get()=command?.has("submission")==true
    val canDiscardSelection get()=command!=null && command?.get("attempted")?.asBoolean!=true && !locked
    fun load(order:String?=null,replace:String?=null)=act {
        command=store.readPatientOperation("patient-upload");guard();ready=true;scan=null
        if(command!=null)submitted=null
        if(command!=null){val retained=requireNotNull(command);orderId=retained.text("orderId").orEmpty();category=retained.text("category")?:"laboratory";replacement=retained.getAsJsonObject("replacement");selectedFileName=retained.text("originalFilename");targetReady=true;message="A private upload is retained. Check its saved status; do not choose another original.";return@act}
        orderId=order.orEmpty()
        replacement=replace?.let {api.getDocumentDetail(it).requiredBody().getAsJsonObject("lab")?:throw IOException()};guard()
        replacement?.let {row->require(row.recordId()==replace && row.text("documentReviewState")=="replacement-requested");orderId=row.text("orderId").orEmpty();category=row.text("documentCategory")?:"laboratory"}
        targetReady=true
    }
    fun updateCategory(cat:String){category=cat;command?.let {row->if(!locked){val updated=row.deepCopy().apply {addProperty("category",cat)};save(updated)}}}
    fun updateOrderId(id:String){orderId=id;command?.let {row->if(!locked){val updated=row.deepCopy().apply {addProperty("orderId",id)};save(updated)}}}
    private fun save(row:JsonObject){guard();store.savePatientOperation("patient-upload",row);command=row}
    fun select(uri:Uri)=act {
        if(command!=null && !locked && command?.get("attempted")?.asBoolean!=true){
            val old=command
            store.savePatientOperation("patient-upload",null);command=null
            old?.text("cacheName")?.takeIf {it.matches(Regex("[a-f0-9-]{36}\\.bin"))}?.let {File(folder,it).delete()}
        }
        require(ready && command==null && targetReady)
        var temporary:File?=null
        try {
            val row=withContext(Dispatchers.IO){
                guard()
                var name=""
                context.contentResolver.query(uri,arrayOf(OpenableColumns.DISPLAY_NAME),null,null,null)?.use {cursor->if(cursor.moveToFirst())name=cursor.getString(0).orEmpty()}
                val extension=PatientRecords.extension(name)
                folder.mkdirs();folder.listFiles()?.filter {System.currentTimeMillis()-it.lastModified()>24*60*60*1000L}?.forEach {it.delete()}
                val local=File(folder,UUID.randomUUID().toString()+".bin");temporary=local
                context.contentResolver.openInputStream(uri)?.use {input->local.outputStream().use {output->val buffer=ByteArray(32768);var count=0L
                    while(true){ensureActive();guard();val n=input.read(buffer);if(n<0)break;count+=n;require(count<=PatientRecords.maxUploadBytes);output.write(buffer,0,n)}
                }}?:throw IOException()
                val bytes=local.readBytes();PatientRecords.validateUpload(bytes.take(16).toByteArray(),extension,bytes.size.toLong())
                if(extension!="pdf"){val bounds=BitmapFactory.Options().apply {inJustDecodeBounds=true};BitmapFactory.decodeFile(local.path,bounds);require(bounds.outWidth>0 && bounds.outHeight>0 && bounds.outWidth.toLong()*bounds.outHeight<=16000000)}
                JsonObject().apply {addProperty("requestId",UUID.randomUUID().toString());addProperty("extension",extension);addProperty("sha256",PatientRecords.digest(bytes));addProperty("cacheName",local.name)
                    addProperty("orderId",orderId);addProperty("category",category);addProperty("originalFilename",name);replacement?.let {original->add("replacement",JsonObject().apply {addProperty("id",original.recordId());add("revision",original["revision"]?.takeUnless {it.isJsonNull}?.deepCopy()?:JsonPrimitive(0))})}}
            }
            guard();save(row);temporary=null;selectedFileName=row.text("originalFilename");message=null
        }finally {temporary?.delete()}
    }
    private fun receiptBody()=JsonObject().apply {val row=requireNotNull(command);listOf("requestId","extension","sha256").forEach {add(it,row[it]?.deepCopy()?:throw IOException())}}
    private suspend fun receipt():Boolean {
        val body=api.getPatientUploadReceipt(WorkspaceDraft.body(receiptBody())).requiredBody();guard();require(body.text("state") in listOf("confirmed","unconfirmed"))
        if(body.text("state")=="unconfirmed")return false
        val upload=body.getAsJsonObject("upload")?:throw IOException();val row=requireNotNull(command).deepCopy()
        val filename=upload.text("filename")?:throw IOException();require(ProtectedDocument.filename(identity.server,requireNotNull(upload.text("url")))==filename)
        row.add("upload",upload);save(row);return true
    }
    fun check()=act {
        scan=null
        if(!receipt()){message="Upload not confirmed. Retain this reference. Retry the exact original only; a missing receipt is not proof that no bytes arrived.";return@act}
        val filename=command!!.getAsJsonObject("upload").text("filename")?:throw IOException()
        scan=api.getSourceScan(filename).requiredBody();guard();message="Current scanner state loaded. Submission remains blocked unless the server confirms clean bytes."
    }
    fun upload()=act {
        require(ready && command!=null && !locked)
        scan=null
        if(receipt()){message="Existing upload recovered. Check scanner status; no second upload was sent.";return@act}
        val row=requireNotNull(command);val name=row.text("cacheName")?:throw IOException()
        require(name.matches(Regex("[a-f0-9-]{36}\\.bin")))
        val local=File(folder,name)
        withContext(Dispatchers.IO){guard();require(local.exists() && System.currentTimeMillis()-local.lastModified() in 0 until 24*60*60*1000L && local.length() in 1..PatientRecords.maxUploadBytes.toLong());require(PatientRecords.digest(local.readBytes())==row.text("sha256"))}
        save(row.deepCopy().apply {addProperty("attempted",true)})
        val part=MultipartBody.Part.createFormData("file","clinical-document.${row.text("extension")}",local.asRequestBody("application/octet-stream".toMediaType()))
        api.uploadPatientOriginal(requireNotNull(row.text("requestId")),part).requiredBody();guard()
        require(receipt());message="Original upload confirmed. Check scan clearance before submitting."
    }
    fun retryScan()=act {val filename=command?.getAsJsonObject("upload")?.text("filename")?:throw IOException();scan=null;api.retryPatientScan(filename).requiredBody();guard();message="Scan retry requested. Check its status; no clearance is assumed."}
    fun submit()=act {
        val row=requireNotNull(command).deepCopy();val upload=row.getAsJsonObject("upload")?:throw IOException()
        val filename=upload.text("filename")?:throw IOException()
        // Always recheck the source. The submission endpoint independently validates it again.
        scan=api.getSourceScan(filename).requiredBody();guard();require(scan?.text("scanState")=="clean")
        if(!row.has("submission")) {
            require(notes.length<=3000 && (reportedAt.isBlank() || DoctorBookingPolicy.date(reportedAt)))
            val originalReplacement=row.getAsJsonObject("replacement")
            val linkedOrder=row.text("orderId").orEmpty()
            if(linkedOrder.isNotEmpty()) {val order=api.getOrderDetail(linkedOrder).requiredBody().getAsJsonObject("order")?:throw IOException();guard();require(order.recordId()==linkedOrder && order.text("type")?.trim()?.lowercase() in listOf("laboratory request","laboratory","lab","lab test"))}
            val body=JsonObject().apply {addProperty("fileUrl",upload.text("url"));addProperty("filename",filename);addProperty("notes",notes.trim());addProperty("documentCategory",if(originalReplacement!=null)row.text("category") else category)
                if(reportedAt.isNotBlank())addProperty("reportedAt",reportedAt)
                if(linkedOrder.isNotEmpty())addProperty("orderId",linkedOrder)
                originalReplacement?.let {addProperty("replacesId",it.recordId());add("expectedReplacementRevision",it["revision"]?.takeUnless {value->value.isJsonNull}?.deepCopy()?:JsonPrimitive(0))}}
            row.add("submission",body);save(row)
        }
        val body=api.submitPatientOriginal(WorkspaceDraft.body(row.getAsJsonObject("submission"))).requiredBody();guard()
        val lab=body.getAsJsonObject("lab")?:throw IOException();require(lab.recordId()!=null && lab.text("filename")==filename)
        submitted=lab;store.savePatientOperation("patient-upload",null);command=null
        row.text("cacheName")?.takeIf {it.matches(Regex("[a-f0-9-]{36}\\.bin"))}?.let {File(folder,it).delete()}
        message="Submission confirmed. The original awaits clinic review; uploading does not verify results."
    }
    fun uploadAndSubmit()=act(write = true) {
        require(ready && command != null)
        scan = null
        if (!receipt()) {
            val row = requireNotNull(command)
            val name = row.text("cacheName") ?: throw IOException()
            require(name.matches(Regex("[a-f0-9-]{36}\\.bin")))
            val local = File(folder, name)
            withContext(Dispatchers.IO) {
                guard()
                require(local.exists() && System.currentTimeMillis() - local.lastModified() in 0 until 24 * 60 * 60 * 1000L && local.length() in 1..PatientRecords.maxUploadBytes.toLong())
                require(PatientRecords.digest(local.readBytes()) == row.text("sha256"))
            }
            save(row.deepCopy().apply { addProperty("attempted", true) })
            val part = MultipartBody.Part.createFormData("file", "clinical-document.${row.text("extension")}", local.asRequestBody("application/octet-stream".toMediaType()))
            api.uploadPatientOriginal(requireNotNull(row.text("requestId")), part).requiredBody()
            guard()
            require(receipt())
        }

        val filename = command?.getAsJsonObject("upload")?.text("filename") ?: throw IOException()
        var currentScan = api.getSourceScan(filename).requiredBody()
        guard()
        scan = currentScan

        var attempts = 0
        while (currentScan.text("scanState") in listOf("pending", "queued", "scanning") && attempts < 10) {
            delay(1500)
            currentScan = api.getSourceScan(filename).requiredBody()
            guard()
            scan = currentScan
            attempts++
        }

        if (currentScan.text("scanState") != "clean") {
            message = "Security scan is in progress (${currentScan.text("scanState") ?: "scanning"}). Please check back or retry submission."
            return@act
        }

        val row = requireNotNull(command).deepCopy()
        val upload = row.getAsJsonObject("upload") ?: throw IOException()
        if (!row.has("submission")) {
            require(notes.length <= 3000 && (reportedAt.isBlank() || DoctorBookingPolicy.date(reportedAt)))
            val originalReplacement = row.getAsJsonObject("replacement")
            val linkedOrder = row.text("orderId").orEmpty()
            if (linkedOrder.isNotEmpty()) {
                val order = api.getOrderDetail(linkedOrder).requiredBody().getAsJsonObject("order") ?: throw IOException()
                guard()
                require(order.recordId() == linkedOrder && order.text("type")?.trim()?.lowercase() in listOf("laboratory request", "laboratory", "lab", "lab test"))
            }
            val body = JsonObject().apply {
                addProperty("fileUrl", upload.text("url"))
                addProperty("filename", filename)
                addProperty("notes", notes.trim())
                addProperty("documentCategory", if (originalReplacement != null) row.text("category") else category)
                if (reportedAt.isNotBlank()) addProperty("reportedAt", reportedAt)
                if (linkedOrder.isNotEmpty()) addProperty("orderId", linkedOrder)
                originalReplacement?.let {
                    addProperty("replacesId", it.recordId())
                    add("expectedReplacementRevision", it["revision"]?.takeUnless { value -> value.isJsonNull }?.deepCopy() ?: JsonPrimitive(0))
                }
            }
            row.add("submission", body)
            save(row)
        }
        val body = api.submitPatientOriginal(WorkspaceDraft.body(row.getAsJsonObject("submission"))).requiredBody()
        guard()
        val lab = body.getAsJsonObject("lab") ?: throw IOException()
        require(lab.recordId() != null && lab.text("filename") == filename)
        submitted = lab
        store.savePatientOperation("patient-upload", null)
        command = null
        selectedFileName = null
        row.text("cacheName")?.takeIf { it.matches(Regex("[a-f0-9-]{36}\\.bin")) }?.let { File(folder, it).delete() }
        message = "Submission confirmed. The original awaits clinic review; uploading does not verify results."
    }
    fun discardSelection()=act {
        require(canDiscardSelection)
        val row=requireNotNull(command)
        // Only a local selection that has never attempted a POST can be replaced.
        store.savePatientOperation("patient-upload",null);command=null
        selectedFileName=null
        row.text("cacheName")?.takeIf {it.matches(Regex("[a-f0-9-]{36}\\.bin"))}?.let {File(folder,it).delete()}
        message="Unsent local selection removed."
    }
    fun another()=act {require(submitted!=null && store.readPatientOperation("patient-upload")==null);submitted=null;scan=null;notes="";reportedAt="";orderId="";replacement=null;category="laboratory";selectedFileName=null;targetReady=true}
    override fun onCleared(){command=null;replacement=null;notes="";scan=null;submitted=null;selectedFileName=null}
}
