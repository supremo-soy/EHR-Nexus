package com.example.ehrnexus.ui.screens.patient

import com.example.ehrnexus.ui.components.*
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalLifecycleOwner
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import androidx.lifecycle.*
import androidx.lifecycle.viewmodel.compose.viewModel
import com.example.ehrnexus.data.api.*
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.*
import com.example.ehrnexus.ui.state.*
import com.example.ehrnexus.ui.components.HostedCheckout
import com.example.ehrnexus.ui.screens.doctor.WorkflowField
import com.example.ehrnexus.ui.screens.doctor.WorkflowStatus
import com.example.ehrnexus.ui.screens.doctor.RecordFields
import com.example.ehrnexus.ui.screens.doctor.DoctorChoices
import com.google.gson.*

@Composable internal fun patientStore():SessionManager? {
    val context=LocalContext.current;val store=remember {SessionManager(context)}
    return store.takeIf {it.isLoggedIn() && it.getUserId()!=null && it.getUserRole()=="Patient"}
}
@Composable internal inline fun <reified T:ViewModel> patientModel(store:SessionManager,tag:String,noinline build:()->T):T=viewModel(
    key="${store.getUserId()}:${store.getBaseUrl()}:${store.snapshot().generation}:$tag",factory=object:ViewModelProvider.Factory {
        @Suppress("UNCHECKED_CAST") override fun <V:ViewModel> create(modelClass:Class<V>):V=build() as V
    })
@Composable internal fun PatientResume(key:Any,resume:()->Unit,pause:()->Unit={}) {
    val owner=LocalLifecycleOwner.current;val onResume by rememberUpdatedState(resume);val onPause by rememberUpdatedState(pause)
    DisposableEffect(owner,key){val observer=LifecycleEventObserver {_,event->if(event==Lifecycle.Event.ON_RESUME)onResume() else if(event==Lifecycle.Event.ON_STOP)onPause()};owner.lifecycle.addObserver(observer);onDispose {owner.lifecycle.removeObserver(observer);onPause()}}
}
@Composable internal fun PatientPanel(title:String,busy:Boolean,close:()->Unit,body:@Composable ColumnScope.()->Unit) {
    Dialog(onDismissRequest={if(!busy)close()},properties=DialogProperties(usePlatformDefaultWidth=false)) {
        Surface(Modifier.fillMaxSize(),color=MaterialTheme.colorScheme.surface){Column(Modifier.imePadding().navigationBarsPadding().padding(16.dp)) {
            Text(title,style=MaterialTheme.typography.titleLarge)
            Column(Modifier.weight(1f).verticalScroll(rememberScrollState()),verticalArrangement=Arrangement.spacedBy(12.dp),content=body)
            TextButton(onClick=close,enabled=!busy){Text("Close; retain submitted requests")}
        }}
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable fun PatientAppointmentsScreen(onBack:()->Unit) {
    val store=patientStore()?:return;val context=LocalContext.current
    val model=patientModel(store,"patient-visits"){PatientVisitListState(store,RetrofitClient.getInstance(context).getApiService())}
    if(!model.current())return
    val page by model.pager.pages.collectAsState();var request by remember {mutableStateOf(false)};var selected by remember {mutableStateOf<String?>(null)}
    LaunchedEffect(model){model.start()};PatientResume(model,{model.refresh()},{model.pause()})
    Scaffold(topBar={NativeAppBar("Appointments",onBack=onBack)}){padding->
        LazyColumn(Modifier.fillMaxSize().padding(padding),contentPadding=PaddingValues(20.dp),verticalArrangement=Arrangement.spacedBy(16.dp)) {
            item {CarePageIntro("Your next chapter", "Care starts with a visit", "Plan ahead. Stay close to your care team.", Icons.Default.CalendarToday)}
            item {Button(onClick={request=true},modifier=Modifier.fillMaxWidth().heightIn(min=52.dp)){Icon(Icons.Default.Add,null);Spacer(Modifier.width(8.dp));Text("Request a visit / recover request")}}
            item {CareNote("Request a consultation, review clinic approval, and pay through hosted sandbox checkout. No real charges are enabled.")}
            item {
                Row(Modifier.fillMaxWidth(),verticalAlignment=androidx.compose.ui.Alignment.CenterVertically) {
                    Text("Your appointments",style=MaterialTheme.typography.titleMedium,modifier=Modifier.weight(1f))
                    TextButton(onClick={model.refresh()},enabled=!page.busy){Text("Refresh")}
                }
                WorkflowStatus(page.busy,page.error)
                Text("${page.loadedCount} appointments loaded${if(page.hasMore)"; more available" else ""}",style=MaterialTheme.typography.bodySmall,color=MaterialTheme.colorScheme.onSurfaceVariant)
            }
            if(page.started && page.error==null && page.items.isEmpty() && !page.hasMore)item {CareEmptyState("Let's plan your first visit", "No appointments returned for your account.",Icons.Default.EventAvailable)}
            items(page.items,key={requireNotNull(it.id)}) {row->
                CareAppointmentCard(row.doctorName?:"Clinic doctor",row.displayDate,row.time.orEmpty(),row.status?:"Unavailable",row.paymentStatus?:"Not required / legacy",row.paymentDueAt){selected=row.id}
            }
            if(page.hasMore || page.error!=null)item {OutlinedButton(onClick={model.more()},enabled=!page.busy){Text(if(page.error!=null)"Retry page" else "Load more")}}
        }
    }
    if(request)PatientRequestDialog(onDismiss={request=false;model.refresh()},onOpen={request=false;selected=it;model.refresh()})
    selected?.let {id->PatientVisitDialog(id){selected=null;model.refresh()}}
}

@Composable private fun PatientRequestDialog(onDismiss:()->Unit,onOpen:(String)->Unit) {
    val store=patientStore()?:return;val context=LocalContext.current
    val model=patientModel(store,"patient-booking-request"){PatientRequestState(store,RetrofitClient.getInstance(context).getApiService())}
    if(!model.current())return
    var confirm by remember {mutableStateOf<String?>(null)};LaunchedEffect(model){model.start()}
    PatientPanel("Request a consultation",model.busy,onDismiss) {
        WorkflowStatus(model.busy,model.message)
        if(!model.ready)OutlinedButton(onClick={model.load()},enabled=!model.busy){Text("Retry loading account and recovery")}
        model.patient?.let {RecordFields(it,listOf("name","mrn"))}
        if(model.recoveryBlocked)Text("Private request recovery is unreadable. A replacement is blocked; clinic review is required.")
        if(model.pending!=null){
            Text("The exact fee, slot, accepted policy and request key are retained and locked.");RecordFields(model.pending!!,listOf("doctorId","clinicName","date","time","durationMinutes","reason","quoteId","acceptedPolicyVersion"))
            OutlinedButton(onClick={model.check()},enabled=!model.busy && model.ready){Text("Check saved request")};Button(onClick={confirm="submit"},enabled=!model.busy && model.ready){Text("Retry unchanged request")}
            if(model.rejected)TextButton(onClick={confirm="release"},enabled=!model.busy){Text("Review known rejection before correcting")}
        } else if(model.saved==null){
            Text("Doctor selection");model.doctors.forEach {doctor->FilterChip(selected=model.doctor==doctor.id,onClick={model.field("doctor",requireNotNull(doctor.id))},enabled=model.editable,label={Text(doctor.name?:"Doctor ${doctor.id}")})}
            model.doctors.firstOrNull {it.id==model.doctor}?.let {DoctorChoices("Clinic",model.clinic,it.clinics(),model.editable){model.field("clinic",it)}}
            Text("Service: General consultation (currently supported service).")
            WorkflowField("Date (YYYY-MM-DD, clinic time)",model.date,10,model.editable,valid=model.date.isBlank() || DoctorBookingPolicy.date(model.date)){model.field("date",it)}
            WorkflowField("Duration in minutes (5-240)",model.duration,3,model.editable,valid=model.duration.toIntOrNull()?.let {it in 5..240}==true,numeric=true){model.field("duration",it)}
            WorkflowField("Visit reason",model.reason,2000,model.editable){model.field("reason",it)}
            OutlinedButton(onClick={model.loadFeeAndSlots()},enabled=model.editable && model.doctor.isNotBlank() && model.clinic.isNotBlank()){Text("Load fee, policy and available times")}
            model.preview?.let {fee->Text("Clinic date: ${fee.text("clinicDate")} · Asia/Manila");Text("Estimated fee: ${PatientBooking.money(PatientBooking.integer(fee.getAsJsonObject("service"),"amountMinor"))}");if(!PatientBooking.flag(fee,"checkoutAvailable"))Text("Sandbox collection is disabled or awaiting configuration. Payment remains unavailable until configured.")}
            DoctorChoices("Available time",model.time,model.slots,model.editable){model.field("time",it)}
            OutlinedButton(onClick={model.prepareQuote()},enabled=model.editable && model.time in model.slots && model.preview!=null){Text("Prepare fee and policy review")}
            model.quote?.let {quote->
                Text("Quoted fee: ${PatientBooking.money(PatientBooking.integer(quote,"amountMinor"))}",style=MaterialTheme.typography.titleMedium);Text("Quote expires: ${quote.text("expiresAt")}")
                RecordFields(quote,listOf("policyVersion","paymentDue","paymentDeadlineHours","cancellationNoticeDays","refundPercent","noShowRefundPercent","methods"))
                Text("Payment follows clinic approval. An attached checkout or paid booking requires clinic handling for restricted changes/refunds.")
                Row {Checkbox(model.accepted,{model.accepted=it},enabled=model.editable);Text("I accept this exact fee and policy for the selected doctor, clinic, service and slot.")}
                Button(onClick={confirm="submit"},enabled=model.editable && model.accepted && PatientBooking.future(quote.text("expiresAt"))){Text("Review and send request")}
            }
        }
        model.saved?.let {saved->Text("Saved request confirmed",style=MaterialTheme.typography.titleMedium);RecordFields(saved,listOf("id","doctorName","date","time","status","bookingStatus","paymentStatus","paymentDueAt","reservationExpiresAt"));Button(onClick={onOpen(requireNotNull(saved.recordId()))}){Text("Open appointment and payment")};TextButton(onClick={model.another()},enabled=!model.busy){Text("Start a separate new visit request")}}
    }
    confirm?.let {action->AlertDialog(onDismissRequest={confirm=null},title={Text(if(action=="release")"Release the known rejected request?" else "Send this exact appointment request?")},text={Text(if(action=="release")"The saved receipt is checked first. Only a known rejected request can be released for a fresh quote." else "Clinic approval is required before payment. The exact accepted quote and slot are retained before sending. Uncertainty will not create a second booking.")},confirmButton={TextButton(onClick={confirm=null;if(action=="release")model.releaseRejected() else model.submit()},enabled=!model.busy){Text("Confirm")}},dismissButton={TextButton(onClick={confirm=null}){Text("Cancel")}})}
}

@Composable private fun PatientVisitDialog(id:String,onDismiss:()->Unit) {
    val store=patientStore()?:return;val context=LocalContext.current
    val model=patientModel(store,"patient-visit:$id"){PatientVisitDetailState(store,RetrofitClient.getInstance(context).getApiService(),id)}
    if(!model.current())return
    var confirm by remember {mutableStateOf<String?>(null)};var launchError by remember {mutableStateOf<String?>(null)}
    LaunchedEffect(model){model.start()};PatientResume(model,{model.load()})
    PatientPanel("Appointment and payment",model.busy,onDismiss) {
        WorkflowStatus(model.busy,model.message);OutlinedButton(onClick={model.load()},enabled=!model.busy){Text("Refresh authoritative status")}
        Text("Sandbox only: no real charges. Returning from checkout never confirms payment. Wait for a verified backend update.")
        if(model.recoveryBlocked)Text("Private checkout recovery is unreadable. New checkout submission is blocked; contact the clinic.")
        if(model.checkoutQuoteChanged)Text("The server quote changed while an earlier checkout request was retained. Contact the clinic to review that request before another payment; no replacement key is created automatically.")
        model.appointment?.let {row->
            RecordFields(row,listOf("id","doctorName","clinicName","date","time","durationMinutes","reason","revision","status","bookingStatus","paymentStatus","reservationExpiresAt"))
            if(PatientBooking.mutable(row)){
                WorkflowField("New date (YYYY-MM-DD)",model.date,10,!model.busy){model.date=it};WorkflowField("Updated visit reason",model.reason,2000,!model.busy){model.reason=it}
                TextButton(onClick={model.availableSlots()},enabled=!model.busy && DoctorBookingPolicy.date(model.date)){Text("Load reschedule availability")};DoctorChoices("Available reschedule time",model.time,model.slots,!model.busy){model.time=it}
                OutlinedButton(onClick={confirm="reschedule"},enabled=!model.busy && !model.reviewRequired && model.time in model.slots){Text("Request reschedule; approval required")};TextButton(onClick={confirm="cancel"},enabled=!model.busy && !model.reviewRequired){Text("Cancel eligible unpaid booking")}
            } else Text("Closed, paid, expired or checkout/credit-attached bookings require clinic handling for restricted changes, refunds or reconciliation.")
        }
        model.payment?.let {payment->
            Text("Payment: ${payment.text("paymentStatus")}",style=MaterialTheme.typography.titleMedium);RecordFields(payment,listOf("status","mode","attemptStatus","paymentDueAt","checkoutAvailable","checkoutRecoverable","changeRequiresAcceptance"))
            payment["feeQuote"]?.takeIf {it.isJsonObject}?.asJsonObject?.let {fee->if(fee.text("currency")=="PHP")Text("Accepted fee: ${PatientBooking.money(PatientBooking.integer(fee,"amountMinor"))}");RecordFields(fee,listOf("policyVersion","clinicName","paymentDeadlineHours","cancellationNoticeDays","refundPercent","noShowRefundPercent"))}
            listOf("amountDueMinor" to "Amount due now","totalPaidMinor" to "Verified total paid","refundedMinor" to "Verified refunds","pendingRefundMinor" to "Refunds pending","remainingCreditMinor" to "Verified credit","creditReturnMinor" to "Deferred credit return").forEach {(key,label)->Text("$label: ${PatientBooking.money(PatientBooking.integer(payment,key))}")}
            Text(when {payment.text("paymentStatus")=="paid"->if(payment.text("status")=="confirmed")"Payment verified and booking confirmed." else "Payment verified; the current booking state may still need clinic review.";payment.text("status")=="pending"->"The clinic must approve this request before you can pay.";!PatientBooking.flag(payment,"checkoutAvailable")->"Sandbox collection is disabled or awaiting configuration.";payment.text("attemptStatus")=="unconfirmed" && !PatientBooking.flag(payment,"checkoutRecoverable")->"The earlier checkout requires clinic reconciliation. Do not start another payment.";!PatientBooking.canCheckout(payment)->"This reservation is not currently payable. Check its deadline, booking and existing checkout state.";else->"Payment details are entered only on PayMongo. Use simulated wallets or provider test cards."})
            if(PatientBooking.flag(payment,"changeRequiresAcceptance"))Row {Checkbox(model.acceptedChange,{model.acceptedChange=it},enabled=!model.busy);Text("I accept the updated quoted fee and policy shown above.")}
            Button(onClick={confirm="checkout"},enabled=!model.busy && !model.recoveryBlocked && !model.checkoutQuoteChanged && PatientBooking.canCheckout(payment) && (!PatientBooking.flag(payment,"changeRequiresAcceptance") || model.acceptedChange)){Text(if(model.pendingCheckout!=null || payment.text("attemptStatus")=="ready")"Recover / resume same sandbox checkout" else "Prepare hosted sandbox checkout")}
            Text("GCash, Maya and cards are selected on hosted checkout. No wallet/card secrets are entered in this app.");Text("Verified payment and refund history",style=MaterialTheme.typography.titleMedium);RecordFields(payment,listOf("paymentReferences","refunds"))
        }
        model.checkoutUrl?.let {url->Button(onClick={launchError=null;model.consumedUrl();try {HostedCheckout.open(context,url)}catch(_:Exception){launchError="A browser could not open the saved checkout. Refresh and resume the same checkout; no second provider session is required."}},enabled=!model.busy){Text("Open PayMongo in browser")}}
        launchError?.let {Text(it,color=MaterialTheme.colorScheme.error)}
        if(model.reviewRequired)Text("A change is unconfirmed or conflicted. Refresh the saved booking before another change.")
        Text("Provider returns currently lead to the configured clinic web page. Switch back here to refresh. An unverified custom link is never payment proof.")
    }
    confirm?.let {action->AlertDialog(onDismissRequest={confirm=null},title={Text(when(action){"cancel"->"Cancel this eligible booking?";"reschedule"->"Request this new date and time?";else->"Prepare or resume this sandbox checkout?"})},text={Text(if(action=="checkout")"The same saved checkout request is retained before contacting the server. Only verified backend updates confirm payment." else "The server checks the saved revision, availability and payment restrictions. Rescheduling returns to clinic approval.")},confirmButton={TextButton(onClick={confirm=null;when(action){"cancel"->model.change(true);"reschedule"->model.change(false);else->model.checkout()}},enabled=!model.busy){Text("Confirm")}},dismissButton={TextButton(onClick={confirm=null}){Text("Cancel")}})}
}
