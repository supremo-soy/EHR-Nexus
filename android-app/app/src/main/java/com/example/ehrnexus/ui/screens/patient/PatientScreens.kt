package com.example.ehrnexus.ui.screens.patient

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.compose.ui.platform.LocalLifecycleOwner
import com.example.ehrnexus.data.api.NativeReadScope
import com.example.ehrnexus.ui.state.PatientAppointmentsViewModel
import com.example.ehrnexus.data.api.loadAppointments
import com.example.ehrnexus.data.api.loadOrders
import com.example.ehrnexus.data.api.loadMedications
import com.example.ehrnexus.data.api.loadConsultations

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.ehrnexus.data.api.RetrofitClient
import com.example.ehrnexus.data.api.requiredBody
import com.example.ehrnexus.data.api.WebFeature
import com.example.ehrnexus.ui.components.WebHandoffCard
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.*
import com.example.ehrnexus.ui.components.PatientNavigationDrawer
import com.example.ehrnexus.ui.theme.*
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.launch

private data class PatientSummaryState(val appointments: List<Appointment> = emptyList(), val orders: List<ClinicalOrder> = emptyList(), val consultations: List<ConsultationHistoryItem> = emptyList())

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun LegacyPatientDashboardScreen(onNavigate: (String) -> Unit, onLogout: () -> Unit) {
    val context = LocalContext.current
    val session = remember { SessionManager(context) }
    val scope = rememberCoroutineScope()
    val drawerState = rememberDrawerState(DrawerValue.Closed)
    val snackbar = remember { SnackbarHostState() }
    val name = remember { session.getUserName() }
    var state by remember { mutableStateOf(PatientSummaryState()) }
    var loading by remember { mutableStateOf(true) }
    var loadError by remember { mutableStateOf<String?>(null) }

    fun load() {
        scope.launch {
            try {
                val api = RetrofitClient.getInstance(context).getApiService()
                val appointments = api.loadAppointments()
                val orders = api.loadOrders()
                val consultations = session.getUserId()?.let { api.loadConsultations(it) }
                state = PatientSummaryState(appointments.requiredBody(), orders.requiredBody(), consultations?.requiredBody() ?: error("Patient account is unavailable"))
                loadError=null
            } catch (_: Exception) {
                loadError="Health summary is unavailable. Refresh to retry."
                snackbar.showSnackbar(requireNotNull(loadError))
            } finally { loading = false }
        }
    }

    LaunchedEffect(Unit) { load() }
    val upcomingBookings = upcomingAppointments(state.appointments)
    val activeOrders = activeCareOrders(state.orders)
    val diagnosisCount = recordedDiagnosisCount(state.consultations)
    PatientScaffold("patient_dashboard", "Patient Overview", "Your health summary", name, drawerState, scope, onNavigate, onLogout, snackbar, ::load) {
        if (loading) Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) { CircularProgressIndicator(color = PrimaryBlue) }
        else if(loadError!=null) Column(Modifier.fillMaxSize().padding(24.dp)) { Text(requireNotNull(loadError),color=MaterialTheme.colorScheme.error) }
        else LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
            item { Column { Text("Good morning, $name", fontSize = 25.sp, fontWeight = FontWeight.Bold, color = TextDark); Text("Here is your current care summary.", fontSize = 13.sp, color = TextMuted) } }
            item { Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) { PatientStatCard("Appointments", upcomingBookings.size.toString(), Icons.Default.CalendarToday, Modifier.weight(1f)); PatientStatCard("Diagnoses", diagnosisCount.toString(), Icons.Default.Favorite, Modifier.weight(1f)) } }
            item { Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) { PatientStatCard("Active Orders", activeOrders.size.toString(), Icons.Default.Assignment, Modifier.weight(1f)); PatientStatCard("Visits", state.consultations.size.toString(), Icons.Default.History, Modifier.weight(1f)) } }
            item { OutlinedButton(onClick={onNavigate("patient_appointments")}){Text("Appointments, requests and sandbox payments")} }
            item { WebHandoffCard(WebFeature.PATIENT_DOCUMENTS,"Upload medical documents","Upload originals through the web portal. A doctor must verify extracted observations before clinical use.") }
            item { PatientSectionTitle("Next Appointment", Icons.Default.CalendarToday) }
            item {
                val upcoming = upcomingBookings.firstOrNull()
                PatientInfoCard(if (upcoming == null) "No appointments scheduled" else (upcoming.doctorName ?: "Your care team"), if (upcoming == null) "Request a visit from the Appointments section." else "${upcoming.displayDate} at ${upcoming.time ?: "Time pending"}\n${upcoming.status?.replaceFirstChar { it.uppercase() } ?: "Pending"}")
            }
            item { PatientSectionTitle("Active Doctor's Orders", Icons.Default.Assignment) }
            if (activeOrders.isEmpty()) item { PatientInfoCard("No active orders", "Your prescriptions and laboratory requests will appear here.") }
            items(activeOrders.take(3)) { order -> PatientInfoCard(order.type ?: "Clinical order", "${order.details ?: "Order details unavailable"}\n${order.displayDate}") }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun LegacyPatientAppointmentsScreen(onBack: () -> Unit) {
    val context = LocalContext.current
    val session = remember { SessionManager(context) }
    val owner = session.getUserId()
    if (owner.isNullOrBlank() || session.getUserRole() != "Patient") {
        Text("Sign in with your Patient account to read appointments.")
        return
    }
    val (server, generation) = session.serverSnapshot()
    val scope = NativeReadScope(owner, "Patient", server, generation)
    val model: PatientAppointmentsViewModel = viewModel(key = "patient-appointments:$scope", factory = object: ViewModelProvider.Factory {
        @Suppress("UNCHECKED_CAST")
        override fun <T: ViewModel> create(modelClass: Class<T>): T =
            PatientAppointmentsViewModel(scope, RetrofitClient.getInstance(context).getApiService()) as T
    })
    val state by model.pager.pages.collectAsState()
    val lifecycle = LocalLifecycleOwner.current
    DisposableEffect(lifecycle, model) {
        val observer = LifecycleEventObserver { _, event -> if (event == Lifecycle.Event.ON_STOP) model.pause() }
        lifecycle.lifecycle.addObserver(observer)
        onDispose { lifecycle.lifecycle.removeObserver(observer);model.pause() }
    }
    Scaffold(topBar = { PatientSimpleTopBar("My Appointments", "Your loaded visits", onBack, model::refresh) }, containerColor = BackgroundSlate) { padding ->
        if (state.busy && !state.started && state.error == null) Box(Modifier.fillMaxSize().padding(padding), contentAlignment = Alignment.Center) { CircularProgressIndicator(color = PrimaryBlue) }
        else LazyColumn(Modifier.fillMaxSize().padding(padding), contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            item { WebHandoffCard(WebFeature.PATIENT_PAYMENTS,"Requests & payments","Use the web portal for appointment requests, payment status and checkout. Native booking and payment completion are planned separately.") }
            state.error?.let { message -> item {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text(message, color = MaterialTheme.colorScheme.error)
                    OutlinedButton(enabled = !state.busy, onClick = model::more) { Text("Retry appointment page") }
                }
            } }
            if (state.started && state.items.isEmpty() && state.error == null) item {
                PatientInfoCard(if (state.hasMore) "No matching appointments on this page" else "No appointments found",
                    if (state.hasMore) "Continue to check the remaining records." else "Your recorded visits will appear here.")
            }
            items(state.items, key = { requireNotNull(it.id) }) { appointment ->
                PatientInfoCard(appointment.doctorName ?: "Care team", "${appointment.displayDate} at ${appointment.time ?: "Time pending"}\n${appointment.type ?: "General consultation"} - ${appointment.status ?: "Status not recorded"}")
            }
            item {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text("${state.loadedCount} appointments loaded${if (state.hasMore) "; more records remain" else ""}.", fontSize = 12.sp, color = TextMuted)
                    if (state.hasMore && state.error == null) OutlinedButton(enabled = !state.busy, onClick = model::more) {
                        Text(if (state.busy) "Loading appointments..." else "Load more appointments")
                    }
                }
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun LegacyPatientMedicationsScreen(onBack: () -> Unit) {
    val context = LocalContext.current
    val session = remember { SessionManager(context) }
    var medications by remember { mutableStateOf<List<Medication>>(emptyList()) }
    var loading by remember { mutableStateOf(true) }
    var loadError by remember { mutableStateOf<String?>(null) }
    LaunchedEffect(Unit) { try { session.getUserId()?.let { medications = RetrofitClient.getInstance(context).getApiService().loadMedications(it).requiredBody() } } catch (_: Exception) { loadError="Records are unavailable. Go back and reopen to retry." } finally { loading = false } }
    Scaffold(topBar = { PatientSimpleTopBar("Medications", "Review prescriptions and refill timelines", onBack) }, containerColor = BackgroundSlate) { padding ->
        if (loading) Box(Modifier.fillMaxSize().padding(padding), contentAlignment = Alignment.Center) { CircularProgressIndicator(color = PrimaryBlue) }
        else if(loadError!=null) Column(Modifier.fillMaxSize().padding(24.dp)) { Text(requireNotNull(loadError),color=MaterialTheme.colorScheme.error) }
        else LazyColumn(Modifier.fillMaxSize().padding(padding), contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            if (medications.isEmpty()) item { PatientInfoCard("No prescribed medications", "Your active and previous prescriptions will appear here.") }
            items(medications) { med -> PatientInfoCard(med.name ?: "Medication", "${med.dosage ?: "Dosage not specified"} • ${med.frequency ?: "Frequency not specified"}\nStatus: ${med.status ?: "Unknown"}\nPrescribed by: ${med.prescribedBy ?: "Care team"}") }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun LegacyPatientHistoryScreen(onBack: () -> Unit) {
    val context = LocalContext.current
    val session = remember { SessionManager(context) }
    var visits by remember { mutableStateOf<List<ConsultationHistoryItem>>(emptyList()) }
    var loading by remember { mutableStateOf(true) }
    var loadError by remember { mutableStateOf<String?>(null) }
    LaunchedEffect(Unit) { try { session.getUserId()?.let { visits = RetrofitClient.getInstance(context).getApiService().loadConsultations(it).requiredBody() } } catch (_: Exception) { loadError="Records are unavailable. Go back and reopen to retry." } finally { loading = false } }
    Scaffold(topBar = { PatientSimpleTopBar("Visit History", "Your consultations and care instructions", onBack) }, containerColor = BackgroundSlate) { padding ->
        if (loading) Box(Modifier.fillMaxSize().padding(padding), contentAlignment = Alignment.Center) { CircularProgressIndicator(color = PrimaryBlue) }
        else if(loadError!=null) Column(Modifier.fillMaxSize().padding(24.dp)) { Text(requireNotNull(loadError),color=MaterialTheme.colorScheme.error) }
        else LazyColumn(Modifier.fillMaxSize().padding(padding), contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            if (visits.isEmpty()) item { PatientInfoCard("No visits found", "Recorded consultations will appear here after your appointment.") }
            items(visits) { visit -> PatientInfoCard(visit.displayDate, "${visit.finalDiagnosis ?: "General consultation"}\n${visit.soap?.cleanPlan().orEmpty().ifBlank { "No instructions recorded." }}" + visit.amendmentSummary.takeIf { it.isNotBlank() }?.let { "\n\n$it" }.orEmpty()) }
        }
    }
}

@Composable private fun PatientStatCard(label: String, value: String, icon: ImageVector, modifier: Modifier) { Surface(modifier = modifier, shape = RoundedCornerShape(14.dp), color = SurfaceWhite, border = androidx.compose.foundation.BorderStroke(1.dp, BorderSlate)) { Column(Modifier.padding(14.dp)) { Icon(icon, null, tint = PrimaryBlue, modifier = Modifier.size(20.dp)); Spacer(Modifier.height(10.dp)); Text(value, fontSize = 24.sp, fontWeight = FontWeight.Bold, color = TextDark); Text(label, fontSize = 12.sp, color = TextMuted) } } }
@Composable private fun PatientSectionTitle(text: String, icon: ImageVector) { Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) { Icon(icon, null, tint = PrimaryBlue, modifier = Modifier.size(20.dp)); Text(text, fontSize = 16.sp, fontWeight = FontWeight.Bold, color = TextDark) } }
@Composable private fun PatientInfoCard(title: String, details: String) { Surface(shape = RoundedCornerShape(14.dp), color = SurfaceWhite, border = androidx.compose.foundation.BorderStroke(1.dp, BorderSlate), modifier = Modifier.fillMaxWidth()) { Column(Modifier.padding(16.dp)) { Text(title, fontSize = 15.sp, fontWeight = FontWeight.Bold, color = TextDark); Spacer(Modifier.height(6.dp)); Text(details, fontSize = 13.sp, color = TextMuted, lineHeight = 19.sp) } } }

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun PatientScaffold(
    currentRoute: String,
    title: String,
    subtitle: String,
    name: String,
    drawerState: DrawerState,
    scope: CoroutineScope,
    onNavigate: (String) -> Unit,
    onLogout: () -> Unit,
    snackbar: SnackbarHostState,
    onRefresh: () -> Unit,
    content: @Composable () -> Unit
) {
    ModalNavigationDrawer(
        drawerState = drawerState,
        drawerContent = {
            PatientNavigationDrawer(
                currentRoute = currentRoute,
                patientName = name,
                onNavigate = onNavigate,
                onLogout = onLogout,
                onCloseDrawer = { scope.launch { drawerState.close() } }
            )
        }
    ) {
        Scaffold(
            snackbarHost = { SnackbarHost(snackbar) },
            topBar = {
                TopAppBar(
                    navigationIcon = {
                        IconButton(onClick = { scope.launch { drawerState.open() } }) {
                            Icon(Icons.Default.Menu, "Menu", tint = TextDark)
                        }
                    },
                    title = {
                        Column {
                            Text(title, fontSize = 18.sp, fontWeight = FontWeight.Bold, color = TextDark)
                            Text(subtitle, fontSize = 11.sp, color = TextMuted)
                        }
                    },
                    actions = {
                        IconButton(onClick = onRefresh) {
                            Icon(Icons.Default.Refresh, "Refresh", tint = PrimaryBlue)
                        }
                    },
                    colors = TopAppBarDefaults.topAppBarColors(containerColor = SurfaceWhite)
                )
            },
            containerColor = BackgroundSlate
        ) { padding ->
            Box(Modifier.fillMaxSize().padding(padding)) {
                content()
            }
        }
    }
}
@OptIn(ExperimentalMaterial3Api::class)
@Composable private fun PatientSimpleTopBar(title: String, subtitle: String, onBack: () -> Unit, onRefresh: (() -> Unit)? = null) { TopAppBar(title = { Column { Text(title, fontSize = 18.sp, fontWeight = FontWeight.Bold, color = TextDark); Text(subtitle, fontSize = 11.sp, color = TextMuted) } }, navigationIcon = { IconButton(onClick = onBack) { Icon(Icons.AutoMirrored.Filled.ArrowBack, "Back", tint = TextDark) } }, actions = { onRefresh?.let { IconButton(onClick = it) { Icon(Icons.Default.Refresh, "Refresh", tint = PrimaryBlue) } } }, colors = TopAppBarDefaults.topAppBarColors(containerColor = SurfaceWhite)) }
