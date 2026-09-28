package com.example.ehrnexus.ui.screens.patient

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
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.*
import com.example.ehrnexus.ui.components.PatientNavigationDrawer
import com.example.ehrnexus.ui.theme.*
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.launch

private data class PatientSummaryState(val appointments: List<Appointment> = emptyList(), val orders: List<ClinicalOrder> = emptyList(), val consultations: List<ConsultationHistoryItem> = emptyList())

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun PatientDashboardScreen(onNavigate: (String) -> Unit, onLogout: () -> Unit) {
    val context = LocalContext.current
    val session = remember { SessionManager(context) }
    val scope = rememberCoroutineScope()
    val drawerState = rememberDrawerState(DrawerValue.Closed)
    val snackbar = remember { SnackbarHostState() }
    val name = remember { session.getUserName() }
    var state by remember { mutableStateOf(PatientSummaryState()) }
    var loading by remember { mutableStateOf(true) }

    fun load() {
        scope.launch {
            try {
                val api = RetrofitClient.getInstance(context).getApiService()
                val appointments = api.getAppointments()
                val orders = api.getOrders()
                val consultations = session.getUserId()?.let { api.getConsultations(it) }
                state = PatientSummaryState(appointments.body().orEmpty(), orders.body().orEmpty(), consultations?.body().orEmpty())
            } catch (_: Exception) {
                snackbar.showSnackbar("Could not load your health summary.")
            } finally { loading = false }
        }
    }

    LaunchedEffect(Unit) { load() }
    PatientScaffold("patient_dashboard", "Patient Overview", "Your health summary", name, drawerState, scope, onNavigate, onLogout, snackbar, ::load) {
        if (loading) Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) { CircularProgressIndicator(color = PrimaryBlue) }
        else LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
            item { Column { Text("Good morning, $name", fontSize = 25.sp, fontWeight = FontWeight.Bold, color = TextDark); Text("Here is your current care summary.", fontSize = 13.sp, color = TextMuted) } }
            item { Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) { PatientStatCard("Appointments", state.appointments.count { !it.isCompleted && !it.isDeclined }.toString(), Icons.Default.CalendarToday, Modifier.weight(1f)); PatientStatCard("Diagnoses", state.consultations.size.toString(), Icons.Default.Favorite, Modifier.weight(1f)) } }
            item { Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) { PatientStatCard("Active Orders", state.orders.count { it.status?.lowercase() != "completed" }.toString(), Icons.Default.Assignment, Modifier.weight(1f)); PatientStatCard("Visits", state.consultations.size.toString(), Icons.Default.History, Modifier.weight(1f)) } }
            item { PatientSectionTitle("Next Appointment", Icons.Default.CalendarToday) }
            item {
                val upcoming = state.appointments.firstOrNull { !it.isCompleted && !it.isDeclined }
                PatientInfoCard(if (upcoming == null) "No appointments scheduled" else (upcoming.doctorName ?: upcoming.doctorId ?: "Your care team"), if (upcoming == null) "Request a visit from the Appointments section." else "${upcoming.displayDate} at ${upcoming.time ?: "Time pending"}\n${upcoming.status?.replaceFirstChar { it.uppercase() } ?: "Pending"}")
            }
            item { PatientSectionTitle("Active Doctor's Orders", Icons.Default.Assignment) }
            if (state.orders.isEmpty()) item { PatientInfoCard("No active orders", "Your prescriptions and laboratory requests will appear here.") }
            items(state.orders.take(3)) { order -> PatientInfoCard(order.type ?: "Clinical order", "${order.details ?: "Order details unavailable"}\n${order.displayDate}") }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun PatientAppointmentsScreen(onBack: () -> Unit) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var appointments by remember { mutableStateOf<List<Appointment>>(emptyList()) }
    var loading by remember { mutableStateOf(true) }
    var message by remember { mutableStateOf<String?>(null) }
    fun load() { scope.launch { try { appointments = RetrofitClient.getInstance(context).getApiService().getAppointments().body().orEmpty() } catch (_: Exception) { message = "Unable to load appointments." } finally { loading = false } } }
    LaunchedEffect(Unit) { load() }
    Scaffold(topBar = { PatientSimpleTopBar("My Appointments", "Manage your upcoming visits", onBack, ::load) }, containerColor = BackgroundSlate, floatingActionButton = { FloatingActionButton(onClick = { message = "Appointment requests will be connected here next." }, containerColor = PrimaryBlue) { Icon(Icons.Default.Add, "Request appointment", tint = SurfaceWhite) } }) { padding ->
        if (loading) Box(Modifier.fillMaxSize().padding(padding), contentAlignment = Alignment.Center) { CircularProgressIndicator(color = PrimaryBlue) }
        else LazyColumn(Modifier.fillMaxSize().padding(padding), contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            if (appointments.isEmpty()) item { PatientInfoCard("No upcoming appointments", "Your confirmed visits will appear here.") }
            items(appointments) { appointment -> PatientInfoCard(appointment.doctorName ?: appointment.doctorId ?: "Care team", "${appointment.displayDate} at ${appointment.time ?: "Time pending"}\n${appointment.type ?: "General consultation"} • ${appointment.status ?: "pending"}") }
            message?.let { item { Text(it, color = TextMuted, fontSize = 12.sp, textAlign = TextAlign.Center, modifier = Modifier.fillMaxWidth()) } }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun PatientMedicationsScreen(onBack: () -> Unit) {
    val context = LocalContext.current
    val session = remember { SessionManager(context) }
    var medications by remember { mutableStateOf<List<Medication>>(emptyList()) }
    var loading by remember { mutableStateOf(true) }
    LaunchedEffect(Unit) { try { session.getUserId()?.let { medications = RetrofitClient.getInstance(context).getApiService().getMedications(it).body().orEmpty() } } catch (_: Exception) { } finally { loading = false } }
    Scaffold(topBar = { PatientSimpleTopBar("Medications", "Review prescriptions and refill timelines", onBack) }, containerColor = BackgroundSlate) { padding ->
        if (loading) Box(Modifier.fillMaxSize().padding(padding), contentAlignment = Alignment.Center) { CircularProgressIndicator(color = PrimaryBlue) }
        else LazyColumn(Modifier.fillMaxSize().padding(padding), contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            if (medications.isEmpty()) item { PatientInfoCard("No prescribed medications", "Your active and previous prescriptions will appear here.") }
            items(medications) { med -> PatientInfoCard(med.name ?: "Medication", "${med.dosage ?: "Dosage not specified"} • ${med.frequency ?: "Frequency not specified"}\nStatus: ${med.status ?: "Unknown"}\nPrescribed by: ${med.prescribedBy ?: "Care team"}") }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun PatientHistoryScreen(onBack: () -> Unit) {
    val context = LocalContext.current
    val session = remember { SessionManager(context) }
    var visits by remember { mutableStateOf<List<ConsultationHistoryItem>>(emptyList()) }
    var loading by remember { mutableStateOf(true) }
    LaunchedEffect(Unit) { try { session.getUserId()?.let { visits = RetrofitClient.getInstance(context).getApiService().getConsultations(it).body().orEmpty() } } catch (_: Exception) { } finally { loading = false } }
    Scaffold(topBar = { PatientSimpleTopBar("Visit History", "Your consultations and care instructions", onBack) }, containerColor = BackgroundSlate) { padding ->
        if (loading) Box(Modifier.fillMaxSize().padding(padding), contentAlignment = Alignment.Center) { CircularProgressIndicator(color = PrimaryBlue) }
        else LazyColumn(Modifier.fillMaxSize().padding(padding), contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            if (visits.isEmpty()) item { PatientInfoCard("No visits found", "Recorded consultations will appear here after your appointment.") }
            items(visits) { visit -> PatientInfoCard(visit.displayDate, "${visit.finalDiagnosis ?: "General consultation"}\n${visit.soap?.cleanPlan().orEmpty().ifBlank { "No instructions recorded." }}") }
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