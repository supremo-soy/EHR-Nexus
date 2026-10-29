package com.example.ehrnexus.ui.screens.patient

import com.example.ehrnexus.ui.components.NativeAppBar
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import com.example.ehrnexus.data.api.*
import com.example.ehrnexus.data.model.*
import com.example.ehrnexus.ui.components.*
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.ui.Alignment
import com.example.ehrnexus.ui.screens.doctor.*
import com.example.ehrnexus.ui.state.*
import com.google.gson.*
import kotlinx.coroutines.launch

internal val patientCareRoutes=mapOf("Orders" to "patient_orders","Diagnoses" to "patient_diagnoses","Visits" to "patient_history","Medications" to "patient_medications","Documents" to "patient_documents","Requests" to "patient_records")

@Composable fun PatientDashboardScreen(onNavigate:(String)->Unit,onLogout:()->Unit) {
    val store=patientStore()?:return;val context=LocalContext.current
    Scaffold(topBar={NativeAppBar("My health")},containerColor=MaterialTheme.colorScheme.background) {padding->
        LazyColumn(Modifier.fillMaxSize().padding(padding),contentPadding=PaddingValues(start=20.dp,end=20.dp,bottom=28.dp),verticalArrangement=Arrangement.spacedBy(16.dp)) {
            item {CareWelcome(store.getUserName())}
            item {CareVisitHero {onNavigate("patient_appointments")}}
            item {NativeSectionTitle("Your health, organized")}
            items(PatientRecords.sections.chunked(2),key={it.joinToString()}) {sections->
                Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(12.dp)) {
                    sections.forEach {section->
                        val model=patientModel(store,"patient-overview:$section"){PatientRecordsState(store,RetrofitClient.getInstance(context).getApiService(),section)}
                        val page by model.pager.pages.collectAsState();LaunchedEffect(model){model.start()};PatientResume(model,{model.refresh()},{model.pause()})
                        val count=when(section){"Diagnoses"->page.items.count {PatientRecords.diagnosis(it)!=null};"Visits"->page.items.count {it.text("status")=="Finalized"};"Orders"->page.items.count {PatientRecords.visibleOrder(it)};else->page.loadedCount}
                        val detail=page.error?:if(page.busy && !page.started)"Loading records..." else if(!page.started)"Records not yet confirmed" else "$count ${if(page.hasMore)"loaded; more available" else if(count==1)"record" else "records"}"
                        CareRecordTile(section,detail,careSectionIcon(section),PatientRecords.sections.indexOf(section),{onNavigate(requireNotNull(patientCareRoutes[section]))},Modifier.weight(1f))
                    }
                    if(sections.size==1)Spacer(Modifier.weight(1f))
                }
            }
            item {Text("Counts describe loaded records. Open a section for more pages.",style=MaterialTheme.typography.bodySmall,color=MaterialTheme.colorScheme.onSurfaceVariant)}
        }
    }
}

internal fun careSectionIcon(section:String)=when(section){"Medications"->Icons.Default.Medication;"Visits"->Icons.Default.History;"Documents"->Icons.Default.Description;"Requests"->Icons.Default.FolderOpen;"Diagnoses"->Icons.Default.Favorite;else->Icons.Default.Assignment}

@Composable fun PatientMedicationsScreen(onBack:()->Unit)=PatientCareScreen("Medications",onBack)
@Composable fun PatientHistoryScreen(onBack:()->Unit)=PatientCareScreen("Visits",onBack)

@OptIn(ExperimentalMaterial3Api::class)
@Composable fun PatientCareScreen(section:String,onBack:()->Unit) {
    val store=patientStore()?:return;val context=LocalContext.current
    val model=patientModel(store,"patient-care:$section"){PatientRecordsState(store,RetrofitClient.getInstance(context).getApiService(),section)}
    if(!model.current())return
    val page by model.pager.pages.collectAsState()
    LaunchedEffect(model){model.start()};PatientResume(model,{model.refresh()},{model.pause()})
    var request by remember {mutableStateOf(false)}
    var upload by remember {mutableStateOf(false)}
    var uploadOrder by remember {mutableStateOf<String?>(null)}
    var replacement by remember {mutableStateOf<String?>(null)}
    var document by remember {mutableStateOf<Pair<String,String>?>(null)}
    val visible=page.items.filter {PatientRecords.matches(it,model.search) && (section!="Orders" || PatientRecords.visibleOrder(it)) && (section!="Diagnoses" || PatientRecords.diagnosis(it)!=null) && (section!="Visits" || it.text("status")=="Finalized") && (section!="Medications" || PatientRecords.medicationMatches(it,model.filter))}
    Scaffold(topBar={NativeAppBar(section,onBack=onBack)}) {padding->
        LazyColumn(Modifier.fillMaxSize().padding(padding),contentPadding=PaddingValues(20.dp),verticalArrangement=Arrangement.spacedBy(16.dp)) {
            item {CarePageIntro("Your care library",when(section){"Medications"->"Your medicines";"Documents"->"Your documents";else->section},when(section){"Medications"->"Saved instructions, all in one place.";"Documents"->"Keep your health story together.";else->"Your clinic records, within reach."},careSectionIcon(section))}
            item {
                Surface(shape=androidx.compose.foundation.shape.RoundedCornerShape(22.dp),color=MaterialTheme.colorScheme.surface) {
                    Column(Modifier.padding(16.dp),verticalArrangement=Arrangement.spacedBy(10.dp)) {
                        OutlinedTextField(value=model.search,onValueChange={if(it.length<=200)model.search=it},label={Text("Search loaded records")},leadingIcon={Icon(Icons.Default.Search,null)},singleLine=true,enabled=!page.busy,shape=androidx.compose.foundation.shape.RoundedCornerShape(14.dp),modifier=Modifier.fillMaxWidth())
                        if(section=="Medications")DoctorChoices("Medication status",model.filter,listOf("All","Active","Past","Completed","Discontinued","Unknown"),!page.busy){model.filter=it}
                        Text("Showing ${visible.size} of ${page.loadedCount} loaded records${if(page.hasMore)"; more pages available" else ""}. Search and filters apply to loaded pages.",style=MaterialTheme.typography.bodySmall,color=MaterialTheme.colorScheme.onSurfaceVariant)
                        TextButton(onClick={model.refresh()},enabled=!page.busy){Icon(Icons.Default.Refresh,null,Modifier.size(18.dp));Spacer(Modifier.width(8.dp));Text("Refresh current clinic records")}
                        WorkflowStatus(page.busy || model.busy,model.message?:page.error)
                    }
                }
            }
            if(section=="Requests")item {Button(onClick={request=true},modifier=Modifier.fillMaxWidth().heightIn(min=48.dp)){Icon(Icons.Default.Add,null);Spacer(Modifier.width(8.dp));Text("Request a clinic document")}}
            if(section=="Documents")item {Button(onClick={uploadOrder=null;replacement=null;upload=true},modifier=Modifier.fillMaxWidth().heightIn(min=48.dp)){Icon(Icons.Default.UploadFile,null);Spacer(Modifier.width(8.dp));Text("Upload an original document")}}
            item {
                when(section){
                    "Diagnoses"->CareNote("Diagnoses come from finalized clinician records. AI suggestions and unfinished visits are excluded.")
                    "Visits"->CareNote("Original signed notes are read-only. Later amendments are shown separately.")
                    "Medications"->CareNote("Follow the saved clinician instructions. Contact the clinic about renewals; this screen does not authorize a refill.",Icons.Default.HealthAndSafety)
                }
            }
            if(!page.busy && page.started && page.error==null && visible.isEmpty())item {
                CareEmptyState(if(model.search.isNotBlank() || model.filter!="All")"No matching records" else when(section){"Medications"->"No medicines to show yet";"Documents"->"Your documents belong here";else->"Nothing here yet"},"No matching records on the loaded pages.",careSectionIcon(section))
            }
            val groups=if(section=="Orders")visible.groupBy {PatientRecords.visitGroup(it)} else mapOf("" to visible)
            groups.forEach {(group,rows)->
                if(group.isNotEmpty())item(key="group:$group"){Text(if(rows.firstOrNull()?.text("consultationId").isNullOrBlank())"Standalone order" else "Orders from a linked visit",style=MaterialTheme.typography.titleMedium)}
                items(rows,key={requireNotNull(it.recordId())}) {row->ElevatedCard(Modifier.fillMaxWidth(),shape=androidx.compose.foundation.shape.RoundedCornerShape(24.dp),colors=CardDefaults.elevatedCardColors(containerColor=MaterialTheme.colorScheme.surface),elevation=CardDefaults.elevatedCardElevation(defaultElevation=1.dp)){Column(Modifier.padding(20.dp),verticalArrangement=Arrangement.spacedBy(12.dp)) {
                    Row(verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)) {
                        CareIcon(careSectionIcon(section),tone=if(section=="Documents")1 else 0)
                        Text(row.text("test")?:row.text("name")?:row.text("type")?:row.text("finalDiagnosis")?:section,style=MaterialTheme.typography.titleMedium,fontWeight=androidx.compose.ui.text.font.FontWeight.Bold,modifier=Modifier.weight(1f))
                    }
                    HorizontalDivider(color=MaterialTheme.colorScheme.outlineVariant)

                    if(section=="Medications")RecordFields(row,listOf("dosage","dose","frequency","duration","sig","instructions"))
                    var expanded by remember(row.recordId()){mutableStateOf(false)}
                    if(expanded)RecordFields(row,when(section){
                        "Medications"->listOf("name","genericName","ingredients","medication","dosage","dose","frequency","duration","sig","instructions","quantity","route","status","startDate","endDate","prescribedBy","doctorName","consultationId","orderId","reconciliationReason")
                        "Diagnoses"->listOf("finalDiagnosis","encounterDate","date","doctorName","addenda")
                        "Visits"->listOf("encounterDate","date","doctorName","finalDiagnosis","status")
                        "Orders"->listOf("type","date","doctorName","status","documentStatus","resultId")
                        "Documents"->listOf("test","documentCategory","reportedAt","status","state","documentReviewState","verificationStatus","observationVerificationState","processingState","orderId")
                        else->listOf("type","status","requestedAt","date","reason","releasedAt")})
                    if(!expanded) {
                        row.text("doctorName")?.let {Text(it,style=MaterialTheme.typography.bodyMedium)}
                        row.text("date")?.let {Text(it,style=MaterialTheme.typography.bodySmall,color=MaterialTheme.colorScheme.onSurfaceVariant)}
                        if(section!="Medications")CareStatus("Status: ${row.text("status")?:row.text("state")?:"Unavailable"}")
                        if(section=="Documents") {
                            row.text("documentReviewState")?.let {Text("Clinic review: $it",style=MaterialTheme.typography.bodyMedium)}
                            row.text("observationVerificationState")?.let {Text("Observation verification: $it",style=MaterialTheme.typography.bodySmall,color=MaterialTheme.colorScheme.onSurfaceVariant)}
                        }
                    }
                    TextButton(onClick={expanded=!expanded}){Text(if(expanded)"Hide details" else "Read record details")}
                    if(section=="Medications") {
                        Text("Status: ${PatientRecords.medicationStatus(row)}")
                        row.text("consultationId")?.let {id->TextButton(onClick={model.open("Visits",id)},enabled=!model.busy){Text("Open source signed visit")}}
                        row.text("orderId")?.let {id->TextButton(onClick={model.open("Orders",id)},enabled=!model.busy){Text("Open source prescription")}}
                    }
                    else Button(onClick={model.open(section,requireNotNull(row.recordId()))},enabled=!model.busy){Text("View full ${if(section=="Diagnoses")"signed visit" else "record"}")}
                }}}
            }
            if(page.hasMore || page.error!=null)item {OutlinedButton(onClick={model.more()},enabled=!page.busy){Text(if(page.error!=null)"Retry page" else "Load more records")}}
        }
    }
    model.detail?.let {body->
        val kind=model.detailKind
        val row=body.getAsJsonObject(when(kind){"Orders"->"order";"Documents"->"lab";"Requests"->"request";else->"consultation"})
        PatientPanel("$kind details",model.busy,{model.close()}) {
            // Explicit presentation allowlist: never render arbitrary internal backend metadata.
            RecordFields(row,listOf("type","status","date","encounterDate","doctorName","finalDiagnosis","soap","finalizedAt","revision","clinicalSnapshot","encounterAge","ageProvenance","vitalSnapshotSource","addenda","medications","prescriptions","instructions","details","test","tests","notes","reason","history","approval","dueDate","declineReason","releaseAt","releasedAt","documentCategory","documentReviewState","replacementReason","verificationStatus","observationVerificationState","processingState","biomarkers","reportedAt","orderId","consultationId","documentStatus"))
            if(kind=="Orders") {
                if(row.text("documentStatus")=="ready")Button(onClick={document="order" to requireNotNull(row.recordId())}){Text("Open saved prescription")}
                row.text("resultId")?.let {result->OutlinedButton(onClick={model.open("Documents",result)}){Text("View linked result")}}
                if(row.text("type")?.trim()?.lowercase() in listOf("laboratory request","laboratory","lab","lab test") && row.text("status")?.lowercase() !in listOf("cancelled","completed") && row.text("resultId").isNullOrBlank())Button(onClick={uploadOrder=row.recordId();replacement=null;upload=true}){Text("Upload result for this order")}
            }
            if(kind=="Documents") {
                if(!row.text("fileUrl").isNullOrBlank())Button(onClick={document="document" to requireNotNull(row.recordId())}){Text("Open authorized original")}
                Text("Clinical verification and document review are clinic actions. Uploading or viewing does not verify results.")
                if(row.text("documentReviewState")=="replacement-requested" && row.text("replacedBy").isNullOrBlank() && !requireNotNull(row.recordId()).startsWith("legacy:"))Button(onClick={replacement=row.recordId();uploadOrder=row.text("orderId");upload=true}){Text("Provide requested replacement")}
            }
            if(kind=="Requests") {
                Text("Clinic staff prepare and release the requested record. Contact the clinic for corrections or cancellation.")
                if(row.text("status")=="Released")Button(onClick={document="request" to requireNotNull(row.recordId())}){Text("Open exact released document")}
            }
            body.getAsJsonArray("orders")?.forEach {entry->val order=entry.asJsonObject;RecordFields(order,listOf("type","status","medications","instructions","details"));order.recordId()?.let {id->TextButton(onClick={model.open("Orders",id)}){Text("Open linked order")}}}
        }
    }
    if(request)PatientRecordRequestDialog {request=false;model.refresh()}
    if(upload)PatientOriginalUploadDialog(uploadOrder,replacement){upload=false;model.refresh()}
    document?.let {(kind,id)->ProtectedDocumentDialog(kind,id,onDismiss={document=null})}
}

@Composable private fun PatientRecordRequestDialog(close:()->Unit) {
    val store=patientStore()?:return;val context=LocalContext.current
    val model=patientModel(store,"patient-record-request"){PatientRecordRequestState(store,RetrofitClient.getInstance(context).getApiService())}
    if(!model.current())return
    LaunchedEffect(model){model.load()}
    PatientPanel("Request a clinic document",model.busy,close) {
        WorkflowStatus(model.busy,model.message)
        if(!model.ready)OutlinedButton(onClick={model.load()},enabled=!model.busy){Text("Retry private recovery")}
        if(model.saved!=null){RecordFields(requireNotNull(model.saved),listOf("id","type","status","reason"));TextButton(onClick={model.another()},enabled=!model.busy){Text("Start another document request")}}
        else if(model.pending!=null) {
            Text("An exact request is retained and locked.");RecordFields(requireNotNull(model.pending),listOf("type","reason"))
            OutlinedButton(onClick={model.check()},enabled=!model.busy){Text("Check saved request")}
            Button(onClick={model.submit()},enabled=!model.busy && model.ready){Text("Retry unchanged request")}
        }else {
            DoctorChoices("Document type",model.type,PatientRecords.requestTypes,model.ready && !model.busy){model.type=it}
            WorkflowField("Reason for request",model.reason,3000,model.ready && !model.busy){model.reason=it}
            Button(onClick={model.submit()},enabled=model.ready && !model.busy && model.reason.isNotBlank()){Text("Send document request")}
        }
    }
}

@Composable private fun PatientOriginalUploadDialog(order:String?,replacement:String?,close:()->Unit) {
    val store=patientStore()?:return;val context=LocalContext.current
    val model=patientModel(store,"patient-original-upload:$order:$replacement"){PatientUploadState(store,RetrofitClient.getInstance(context).getApiService(),context.applicationContext)}
    if(!model.current())return
    val picker=rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()){uri->if(uri!=null)model.select(uri)}
    LaunchedEffect(model){model.load(order,replacement)}
    PatientPanel("Submit an original medical document",model.busy,close) {
        WorkflowStatus(model.busy,model.message)
        Text("PDF, PNG, JPEG/JFIF, WebP or BMP; up to 15 MB. Originals stay quarantined until the scanner clears them. Clinic staff review their contents.")
        if(!model.ready || !model.targetReady && model.command==null)OutlinedButton(onClick={model.load(order,replacement)},enabled=!model.busy){Text("Reload account and target")}
        if(model.submitted!=null){RecordFields(requireNotNull(model.submitted),listOf("id","test","status","state","documentReviewState","observationVerificationState"));TextButton(onClick={model.another()},enabled=!model.busy){Text("Start another standalone upload")}}
        else if(model.command==null) {
            model.replacement?.let {Text("Replacement document selected; the original order, category and revision stay linked.")}
            if(model.orderId.isNotBlank())Text("This upload is linked to the selected clinical order.")
            Button(onClick={picker.launch(arrayOf("application/pdf","image/png","image/jpeg","image/webp","image/bmp"))},enabled=model.ready && model.targetReady && !model.busy){Text("Choose original with device file picker")}
        }else {
            Text("One original is retained. A failed response does not authorize creating another upload.")
            if(!model.locked && model.orderId.isBlank() && model.replacement==null)DoctorChoices("Document category",model.category,listOf("laboratory","imaging","other"),!model.busy){model.category=it}
            WorkflowField("Document notes",model.notes,3000,!model.busy && !model.locked){model.notes=it}
            WorkflowField("Report date (YYYY-MM-DD, optional)",model.reportedAt,10,!model.busy && !model.locked,valid=model.reportedAt.isBlank() || DoctorBookingPolicy.date(model.reportedAt)){model.reportedAt=it}
            if(model.locked){Text("The exact submission is locked for recovery.");RecordFields(requireNotNull(model.command).getAsJsonObject("submission"),listOf("documentCategory","notes","reportedAt","orderId","replacesId"))}
            OutlinedButton(onClick={model.upload()},enabled=!model.busy && !model.locked){Text("Upload / recover the same original")}
            if(model.canDiscardSelection)TextButton(onClick={model.discardSelection()},enabled=!model.busy){Text("Remove unsent local selection")}
            OutlinedButton(onClick={model.check()},enabled=!model.busy){Text("Check upload and scanner status")}
            model.scan?.let {scan->RecordFields(scan,listOf("scanState","message","retryable"))
                if(scan.get("retryable")?.let {it.isJsonPrimitive && it.asJsonPrimitive.isBoolean && it.asBoolean}==true)TextButton(onClick={model.retryScan()},enabled=!model.busy){Text("Request scan retry")}
            }
            Button(onClick={model.submit()},enabled=!model.busy && (model.locked || model.scan?.text("scanState")=="clean")){Text(if(model.locked)"Retry exact submission" else "Submit cleared original to clinic")}
        }
    }
}
