package com.example.ehrnexus.ui.screens.doctor

import android.content.ClipData
import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.pdf.PdfRenderer
import android.os.CancellationSignal
import android.os.ParcelFileDescriptor
import android.print.*
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.Image
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import androidx.core.content.FileProvider
import com.example.ehrnexus.data.api.*
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.*
import com.google.gson.JsonObject
import kotlinx.coroutines.*
import java.io.File
import java.io.IOException
import java.util.UUID

/** No API URL or bearer credential is passed to the OS or another application. */
@Composable internal fun ProtectedDocumentDialog(kind:String,id:String,draftMedications:com.google.gson.JsonArray?=null,onViewed:()->Unit={},onDismiss:()->Unit) {
    val context=LocalContext.current;val scope=rememberCoroutineScope()
    val store=remember {SessionManager(context)};val snapshot=remember {store.snapshot()};val origin=remember {store.getBaseUrl()};val owner=remember {store.getUserId()}
    val api=remember {RetrofitClient.getInstance(context).getApiService()}
    fun current()=store.getUserRole() in listOf("Doctor","Patient") && store.getUserId()==owner && store.snapshot().let {it.generation==snapshot.generation && it.sessionKey==snapshot.sessionKey} && store.getBaseUrl()==origin && store.isLoggedIn()
    fun guard(){if(!current())throw SessionChangedException()}
    var file by remember {mutableStateOf<File?>(null)};var mime by remember {mutableStateOf("")}
    var reference by remember {mutableStateOf<String?>(null)};var sourceVersion by remember {mutableStateOf<String?>(null)}
    var bitmap by remember {mutableStateOf<Bitmap?>(null)};var page by remember {mutableStateOf(0)};var pages by remember {mutableStateOf(1)}
    var busy by remember {mutableStateOf(false)};var message by remember {mutableStateOf<String?>(null)};var refresh by remember {mutableStateOf(0)}
    var zoom by remember {mutableStateOf(1f)};var action by remember {mutableStateOf<String?>(null)}
    val viewed by rememberUpdatedState(onViewed)
    suspend fun source():JsonObject {
        guard();require(kind in listOf("order","order-preview","lab-request","rx-draft","document","request","approval-draft","approval-final","approval-upload"))
        if (kind == "order-preview") require(store.getUserRole() == "Doctor")
        if (kind == "rx-draft") {
            // Unsigned preview built by the server from the medicines added so far; nothing is stored.
            require(store.getUserRole() == "Doctor")
            if (draftMedications == null || draftMedications.size() == 0) throw IllegalStateException()
            return JsonObject().apply { addProperty("id", id); addProperty("revision", draftMedications.toString().hashCode().toString()) }
        }
        if(kind=="approval-upload") {
            require(store.getUserRole()=="Doctor")
            ProtectedDocument.filename(origin,"/api/v1/upload/$id")
            val scan=api.getSourceScan(id).requiredBody();guard();require(scan.text("scanState")=="clean")
            return scan.deepCopy().apply {addProperty("id",id);addProperty("fileUrl","/api/v1/upload/$id")}
        }
        val response=when(kind){"approval-draft","approval-final"->api.getDoctorRequestReview(id);"order","order-preview","lab-request"->api.getOrderDetail(id);"request"->api.getPatientRequest(id);else->api.getDocumentDetail(id)}
        val body=response.requiredBody();guard()
        val row=body.getAsJsonObject(when(kind){"order","order-preview","lab-request"->"order";"request","approval-draft","approval-final"->"request";else->"lab"})?:throw IOException()
        require(row.recordId()==id)
        if(kind=="order" || kind=="order-preview")require(row.text("documentStatus")=="ready")
        if(kind=="order-preview")require(row.text("doctorId")==owner)
        if(kind=="lab-request")require(row.text("type")=="Laboratory Request" && row.text("status")?.trim()?.lowercase() !in listOf("cancelled","canceled"))
        if(kind=="request")require(row.text("status")=="Released")
        return row
    }
    fun ref(row:JsonObject)=if(kind=="rx-draft")"/api/v1/orders/prescription-draft.pdf" else if(kind=="lab-request")"/api/v1/orders/$id/lab-request.pdf" else row.text(when(kind){"order","order-preview"->"pdfUrl";"approval-draft"->"draftFileUrl";"approval-final"->"finalFileUrl";else->"fileUrl"})?:throw IOException()
    fun version(row:JsonObject)=listOf("status","draftDigest","finalDigest","scanState","releasedAt","documentStatus","sourceChecksum","fileChecksum","verificationStatus","revision","filename").joinToString("|"){row[it]?.toString().orEmpty()}
    suspend fun authorize():File {
        guard();val loaded=file?:throw IOException()
        require(loaded.exists() && ProtectedDocument.fresh(loaded.lastModified()))
        val row=source();require(ref(row)==reference && version(row)==sourceVersion);guard();return loaded
    }
    LaunchedEffect(kind,id,refresh) {
        busy=true;message=null;file?.delete();file=null;bitmap=null
        var temporary:File?=null
        try {
            val row=source();val url=ref(row);val name=if(kind=="lab-request" || kind=="rx-draft")"" else ProtectedDocument.filename(origin,url)
            val loaded=withContext(Dispatchers.IO) {
                val directory=File(context.cacheDir,"native_documents").apply {mkdirs()}
                directory.listFiles()?.filter {!ProtectedDocument.fresh(it.lastModified())}?.forEach {it.delete()}
                val result=File(directory,UUID.randomUUID().toString()+".bin");temporary=result
                val response=when(kind){"rx-draft"->api.readPrescriptionDraft(JsonObject().apply {addProperty("patientId",id);add("medications",draftMedications!!.deepCopy())});"order-preview"->api.readPrescriptionPreview(id);"lab-request"->api.readLabRequest(id);"request"->api.readReleasedPatientDocument(id);"approval-draft"->api.readDoctorRequestDocument(id,"draft");"approval-final"->api.readDoctorRequestDocument(id,"final");else->api.downloadDocument(name)};if(!response.isSuccessful)throw SafeApiException(response.code())
                (response.body()?:throw IOException()).use {body->
                    require(body.contentLength()<=ProtectedDocument.maxBytes)
                    body.byteStream().use {input->result.outputStream().use {output->
                        val buffer=ByteArray(32768);var count=0
                        while(true){ensureActive();val n=input.read(buffer);if(n<0)break;count+=n;require(count<=ProtectedDocument.maxBytes);guard();output.write(buffer,0,n)}
                    }}
                };result
            }
            guard();val latest=source();require(ref(latest)==url && version(latest)==version(row))
            mime=withContext(Dispatchers.IO){loaded.inputStream().use {val header=ByteArray(12);val count=it.read(header);ProtectedDocument.mime(header.copyOf(count.coerceAtLeast(0)))}}
            reference=url;sourceVersion=version(row);file=loaded;temporary=null;page=0
            message=when {
                kind == "order-preview" -> "Prescription preview with the current profile signature."
                kind == "lab-request" -> "Laboratory request. Show or print this at the laboratory."
                kind == "rx-draft" -> "Unsigned preview. The signed prescription PDF is made when you sign the consultation."
                kind == "document" -> "Original document. Viewing does not verify its clinical contents."
                kind == "request" -> "Exact released clinic document."
                kind.startsWith("approval") -> "Clinic approval document. Review this exact version before signing or approving."
                else -> "Saved signed prescription document."
            }
        } catch(e:CancellationException){throw e} catch(e:Exception){message=safeFailureMessage(e,"The authorized document could not be opened. Refresh its server status before retrying.")}
        finally {temporary?.delete();busy=false}
    }
    LaunchedEffect(file,page) {
        bitmap=null;val local=file?:return@LaunchedEffect
        try {
            val rendered=withContext(Dispatchers.IO){guard()
                if(mime=="application/pdf")ParcelFileDescriptor.open(local,ParcelFileDescriptor.MODE_READ_ONLY).use {descriptor->PdfRenderer(descriptor).use {renderer->
                    pages=renderer.pageCount;renderer.openPage(page).use {sheet->
                        val scale=minOf(1400f/sheet.width,2000f/sheet.height,2f)
                        Bitmap.createBitmap((sheet.width*scale).toInt().coerceAtLeast(1),(sheet.height*scale).toInt().coerceAtLeast(1),Bitmap.Config.ARGB_8888).apply {eraseColor(android.graphics.Color.WHITE);sheet.render(this,null,null,PdfRenderer.Page.RENDER_MODE_FOR_DISPLAY)}
                    }
                }} else {
                    val bounds=BitmapFactory.Options().apply {inJustDecodeBounds=true};BitmapFactory.decodeFile(local.path,bounds)
                    require(bounds.outWidth>0 && bounds.outHeight>0 && bounds.outWidth.toLong()*bounds.outHeight<=16000000)
                    val options=BitmapFactory.Options().apply {inSampleSize=1;while(bounds.outWidth/inSampleSize>1600 || bounds.outHeight/inSampleSize>2200)inSampleSize*=2}
                    pages=1;BitmapFactory.decodeFile(local.path,options)?:throw IOException()
                }
            };guard();bitmap=rendered;viewed()
        } catch(e:CancellationException){throw e} catch(_:Exception){message="This file could not be rendered safely. Reload the source or ask the clinic to review it."}
    }
    LaunchedEffect(file) {
        val loaded=file?:return@LaunchedEffect
        while(current() && ProtectedDocument.fresh(loaded.lastModified()))delay(1000)
        loaded.delete();file=null;bitmap=null;message="The private preview expired. Reopen it to check current access."
    }
    DisposableEffect(Unit){onDispose {file?.delete();bitmap=null}}
    val export=rememberLauncherForActivityResult(ActivityResultContracts.CreateDocument(mime.ifBlank {"application/octet-stream"})){uri->
        if(uri!=null)scope.launch {busy=true;try {val local=authorize();withContext(Dispatchers.IO){context.contentResolver.openOutputStream(uri,"wt")?.use {out->local.inputStream().use {input->val buffer=ByteArray(32768);while(true){ensureActive();guard();val n=input.read(buffer);if(n<0)break;out.write(buffer,0,n)}}}?:throw IOException()};message="Exported to your chosen destination."}catch(e:Exception){message=safeFailureMessage(e,"Export could not be confirmed. Check or remove any partial file at the selected destination.")}finally {busy=false}}
    }
    Dialog(onDismissRequest={if(!busy)onDismiss()},properties=DialogProperties(usePlatformDefaultWidth=false)) {
        Surface(Modifier.fillMaxSize(),color=MaterialTheme.colorScheme.surface){Column(Modifier.padding(16.dp),verticalArrangement=Arrangement.spacedBy(8.dp)) {
            Text("Protected clinical document",style=MaterialTheme.typography.titleLarge);WorkflowStatus(busy,message)
            TextButton(onClick={refresh++},enabled=!busy){Text("Reload authorized original")}
            Row {TextButton(onClick={page--},enabled=page>0 && !busy){Text("Previous page")};Text("${page+1} / $pages");TextButton(onClick={page++},enabled=page+1<pages && !busy){Text("Next page")}}
            Slider(zoom,{zoom=it},valueRange=1f..3f,enabled=bitmap!=null)
            Box(Modifier.weight(1f).fillMaxWidth().verticalScroll(rememberScrollState()).horizontalScroll(rememberScrollState())) {bitmap?.let {Image(it.asImageBitmap(),"Clinical document page ${page+1}",Modifier.width((340*zoom).dp))}}
            Row(Modifier.horizontalScroll(rememberScrollState())) {listOf("Export","Share","Print").forEach {name->TextButton(onClick={action=name},enabled=file!=null && !busy && (name!="Print" || mime=="application/pdf")){Text(name)}};TextButton(onClick=onDismiss,enabled=!busy){Text("Close")}}
        }}
    }
    action?.let {selected->AlertDialog(onDismissRequest={action=null},title={Text("$selected this clinical document?")},text={Text("This deliberately gives a copy to the destination you choose. Confirm the patient and recipient before continuing.")},confirmButton={TextButton(onClick={action=null;scope.launch {busy=true;try {val local=authorize()
        when(selected){
            "Export"->export.launch("clinical-document."+if(mime=="application/pdf")"pdf" else if(mime=="image/png")"png" else if(mime=="image/webp")"webp" else if(mime=="image/bmp")"bmp" else "jpg")
            "Share"->{val uri=FileProvider.getUriForFile(context,context.packageName+".documents",local);context.startActivity(Intent.createChooser(Intent(Intent.ACTION_SEND).apply {type=mime;putExtra(Intent.EXTRA_STREAM,uri);clipData=ClipData.newRawUri("Clinical document",uri);addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)},"Share clinical document"))}
            "Print"->(context.getSystemService(Context.PRINT_SERVICE) as PrintManager).print("Clinical document",PrivatePdfPrint(local,::current),null)
        }
    }catch(e:Exception){message=safeFailureMessage(e,"Document access changed or the selected action is unavailable. Reload before retrying.")}finally {busy=false}}}){Text("Continue")}},dismissButton={TextButton(onClick={action=null}){Text("Cancel")}})}
}

private class PrivatePdfPrint(private val file:File,private val current:()->Boolean):PrintDocumentAdapter() {
    private val work=CoroutineScope(SupervisorJob()+Dispatchers.IO)
    override fun onLayout(oldAttributes:PrintAttributes?,newAttributes:PrintAttributes?,cancellationSignal:CancellationSignal,callback:LayoutResultCallback,extras:android.os.Bundle?) {
        if(cancellationSignal.isCanceled)callback.onLayoutCancelled()
        else if(!current() || !file.exists() || !ProtectedDocument.fresh(file.lastModified()))callback.onLayoutFailed("Document access expired")
        else callback.onLayoutFinished(PrintDocumentInfo.Builder("clinical-document.pdf").setContentType(PrintDocumentInfo.CONTENT_TYPE_DOCUMENT).build(),true)
    }
    override fun onWrite(pages:Array<out PageRange>,destination:ParcelFileDescriptor,cancellationSignal:CancellationSignal,callback:WriteResultCallback) {
        work.launch {
            try {
                file.inputStream().use {input->java.io.FileOutputStream(destination.fileDescriptor).use {output->val buffer=ByteArray(32768);while(true){ensureActive();if(cancellationSignal.isCanceled)throw CancellationException();check(current() && ProtectedDocument.fresh(file.lastModified()));val n=input.read(buffer);if(n<0)break;output.write(buffer,0,n)}}}
                withContext(Dispatchers.Main){callback.onWriteFinished(arrayOf(PageRange.ALL_PAGES))}
            }catch(_:CancellationException){withContext(NonCancellable+Dispatchers.Main){callback.onWriteCancelled()}}
            catch(_:Exception){withContext(Dispatchers.Main){callback.onWriteFailed("Document access expired or printing failed")}}
        }
    }
    override fun onFinish(){work.cancel();super.onFinish()}
}
