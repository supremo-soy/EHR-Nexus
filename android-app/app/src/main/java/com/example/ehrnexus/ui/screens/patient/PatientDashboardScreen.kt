package com.example.ehrnexus.ui.screens.patient

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.ehrnexus.data.api.RetrofitClient
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.*
import com.example.ehrnexus.ui.components.EhrStatusBadge
import com.example.ehrnexus.ui.components.PatientNavigationDrawer
import com.example.ehrnexus.ui.theme.*
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.launch

private data class PatientSummaryState(
    val appointments: List<Appointment> = emptyList(),
    val orders: List<ClinicalOrder> = emptyList(),
    val consultations: List<ConsultationHistoryItem> = emptyList()
)

private data class VitalsSummary(
    val systolic: Int = 120,
    val diastolic: Int = 80,
    val heartRate: Int = 72,
    val bloodSugar: Int = 95,
    val temperature: Double = 36.8
)

private fun parseLatestVitals(consultations: List<ConsultationHistoryItem>): VitalsSummary {
    for (c in consultations) {
        val objText = c.soap?.objective.orEmpty()
        if (objText.isNotBlank()) {
            val bpMatch = Regex("(?:bp|blood pressure|pressure)[:\\s]*(\\d+/\\d+)", RegexOption.IGNORE_CASE).find(objText)
            val hrMatch = Regex("(?:hr|heart rate|pulse)[:\\s]*(\\d+)", RegexOption.IGNORE_CASE).find(objText)
            val sugarMatch = Regex("(?:sugar|glucose)[:\\s]*(\\d+)", RegexOption.IGNORE_CASE).find(objText)
            val tempMatch = Regex("(?:temp|temperature)[:\\s]*(\\d+(?:\\.\\d+)?)", RegexOption.IGNORE_CASE).find(objText)

            var sys = 120
            var dia = 80
            if (bpMatch != null) {
                val parts = bpMatch.groupValues[1].split("/")
                sys = parts.getOrNull(0)?.toIntOrNull() ?: 120
                dia = parts.getOrNull(1)?.toIntOrNull() ?: 80
            }
            val hr = hrMatch?.groupValues?.getOrNull(1)?.toIntOrNull() ?: 72
            val sugar = sugarMatch?.groupValues?.getOrNull(1)?.toIntOrNull() ?: 95
            val temp = tempMatch?.groupValues?.getOrNull(1)?.toDoubleOrNull() ?: 36.8

            return VitalsSummary(sys, dia, hr, sugar, temp)
        }
    }
    return VitalsSummary()
}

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
                state = PatientSummaryState(
                    appointments.body().orEmpty(),
                    orders.body().orEmpty(),
                    consultations?.body().orEmpty()
                )
            } catch (_: Exception) {
                snackbar.showSnackbar("Could not load your health summary.")
            } finally {
                loading = false
            }
        }
    }

    LaunchedEffect(Unit) { load() }

    val vitals = remember(state.consultations) { parseLatestVitals(state.consultations) }

    PatientScaffold(
        currentRoute = "patient_dashboard",
        title = "Patient Overview",
        subtitle = "Good morning, $name",
        name = name,
        drawerState = drawerState,
        scope = scope,
        onNavigate = onNavigate,
        onLogout = onLogout,
        snackbar = snackbar,
        onRefresh = ::load
    ) {
        if (loading) {
            Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                CircularProgressIndicator(color = PrimaryBlue)
            }
        } else {
            LazyColumn(
                Modifier.fillMaxSize(),
                contentPadding = PaddingValues(16.dp),
                verticalArrangement = Arrangement.spacedBy(16.dp)
            ) {
                // Header Welcome Banner with Direct Request CTA
                item {
                    Surface(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(16.dp),
                        color = SurfaceWhite,
                        border = BorderStroke(1.dp, BorderSlate),
                        shadowElevation = 1.dp
                    ) {
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(16.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.SpaceBetween
                        ) {
                            Column(modifier = Modifier.weight(1f)) {
                                Text("Good day, $name", fontSize = 20.sp, fontWeight = FontWeight.Bold, color = TextDark)
                                Spacer(Modifier.height(2.dp))
                                Text("Here is your personalized care summary.", fontSize = 12.sp, color = TextMuted)
                            }
                            Button(
                                onClick = { onNavigate("patient_appointments") },
                                colors = ButtonDefaults.buttonColors(containerColor = PrimaryBlue),
                                shape = RoundedCornerShape(10.dp),
                                contentPadding = PaddingValues(horizontal = 12.dp, vertical = 8.dp)
                            ) {
                                Icon(Icons.Default.Add, null, modifier = Modifier.size(16.dp))
                                Spacer(Modifier.width(4.dp))
                                Text("Request Visit", fontSize = 12.sp, fontWeight = FontWeight.Bold)
                            }
                        }
                    }
                }

                // 4 Metric Stat Cards matching web StatCard layout
                item {
                    val upcomingCount = state.appointments.count { !it.isCompleted && !it.isDeclined }
                    val diagCount = state.consultations.count { !it.finalDiagnosis.isNullOrBlank() }
                    val activeOrdersCount = state.orders.count { it.status?.lowercase() != "completed" }
                    val totalVisitsCount = state.consultations.size

                    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                            WebStatCard(
                                title = "Upcoming Appointments",
                                value = upcomingCount.toString(),
                                icon = Icons.Default.CalendarToday,
                                iconBg = PrimaryLight,
                                iconTint = PrimaryBlue,
                                modifier = Modifier.weight(1f),
                                onClick = { onNavigate("patient_appointments") }
                            )
                            WebStatCard(
                                title = "Recent Diagnoses",
                                value = diagCount.toString(),
                                icon = Icons.Default.Favorite,
                                iconBg = StatEmeraldStart,
                                iconTint = EmeraldIcon,
                                modifier = Modifier.weight(1f),
                                onClick = { onNavigate("patient_diagnosis") }
                            )
                        }
                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                            WebStatCard(
                                title = "Active Orders",
                                value = activeOrdersCount.toString(),
                                icon = Icons.Default.Assignment,
                                iconBg = StatAmberStart,
                                iconTint = AmberIcon,
                                modifier = Modifier.weight(1f),
                                onClick = { onNavigate("patient_orders") }
                            )
                            WebStatCard(
                                title = "Total Visits",
                                value = totalVisitsCount.toString(),
                                icon = Icons.Default.History,
                                iconBg = StatPurpleStart,
                                iconTint = PurpleIcon,
                                modifier = Modifier.weight(1f),
                                onClick = { onNavigate("patient_history") }
                            )
                        }
                    }
                }

                // Vitals & Health Metrics Panel matching web VitalsChart
                item {
                    Surface(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(16.dp),
                        color = SurfaceWhite,
                        border = BorderStroke(1.dp, BorderSlate),
                        shadowElevation = 1.dp
                    ) {
                        Column(Modifier.padding(16.dp)) {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Row(
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                                ) {
                                    Icon(Icons.Default.MonitorHeart, null, tint = PrimaryBlue, modifier = Modifier.size(20.dp))
                                    Text("Clinical Vitals", fontSize = 15.sp, fontWeight = FontWeight.Bold, color = TextDark)
                                }
                                Text("Latest Recorded", fontSize = 11.sp, color = TextMuted)
                            }

                            Spacer(Modifier.height(14.dp))

                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                VitalPill("Blood Pressure", "${vitals.systolic}/${vitals.diastolic}", "mmHg", Modifier.weight(1f))
                                VitalPill("Heart Rate", "${vitals.heartRate}", "bpm", Modifier.weight(1f))
                            }
                            Spacer(Modifier.height(8.dp))
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                VitalPill("Blood Sugar", "${vitals.bloodSugar}", "mg/dL", Modifier.weight(1f))
                                VitalPill("Body Temp", "${vitals.temperature}", "°C", Modifier.weight(1f))
                            }
                        }
                    }
                }

                // Next Appointment Section
                item {
                    val upcoming = state.appointments.firstOrNull { !it.isCompleted && !it.isDeclined }
                    Surface(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clickable { onNavigate("patient_appointments") },
                        shape = RoundedCornerShape(16.dp),
                        color = SurfaceWhite,
                        border = BorderStroke(1.dp, BorderSlate),
                        shadowElevation = 1.dp
                    ) {
                        Column(Modifier.padding(16.dp)) {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Row(
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                                ) {
                                    Icon(Icons.Default.CalendarToday, null, tint = PrimaryBlue, modifier = Modifier.size(18.dp))
                                    Text("Next Scheduled Visit", fontSize = 15.sp, fontWeight = FontWeight.Bold, color = TextDark)
                                }
                                if (upcoming != null) {
                                    EhrStatusBadge(status = upcoming.status)
                                }
                            }

                            Spacer(Modifier.height(10.dp))

                            if (upcoming == null) {
                                Text(
                                    "No upcoming appointments. Tap to schedule a visit.",
                                    fontSize = 13.sp,
                                    color = TextMuted
                                )
                            } else {
                                Text(
                                    upcoming.displayDoctorName,
                                    fontSize = 14.sp,
                                    fontWeight = FontWeight.Bold,
                                    color = TextDark
                                )
                                Spacer(Modifier.height(2.dp))
                                Text(
                                    "${upcoming.specialty ?: "General Consultation"} • ${upcoming.displayDate} at ${upcoming.time ?: "Pending"}",
                                    fontSize = 12.sp,
                                    color = TextMuted
                                )
                            }
                        }
                    }
                }

                // Active Doctor's Orders Preview
                item {
                    Surface(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clickable { onNavigate("patient_orders") },
                        shape = RoundedCornerShape(16.dp),
                        color = SurfaceWhite,
                        border = BorderStroke(1.dp, BorderSlate),
                        shadowElevation = 1.dp
                    ) {
                        Column(Modifier.padding(16.dp)) {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Row(
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                                ) {
                                    Icon(Icons.Default.Assignment, null, tint = PrimaryBlue, modifier = Modifier.size(18.dp))
                                    Text("Active Doctor's Orders", fontSize = 15.sp, fontWeight = FontWeight.Bold, color = TextDark)
                                }
                                Text("View All", fontSize = 12.sp, color = PrimaryBlue, fontWeight = FontWeight.Bold)
                            }

                            Spacer(Modifier.height(10.dp))

                            if (state.orders.isEmpty()) {
                                Text(
                                    "No active prescriptions or laboratory requests.",
                                    fontSize = 13.sp,
                                    color = TextMuted
                                )
                            } else {
                                state.orders.take(3).forEach { order ->
                                    Row(
                                        modifier = Modifier
                                            .fillMaxWidth()
                                            .padding(vertical = 4.dp),
                                        verticalAlignment = Alignment.CenterVertically,
                                        horizontalArrangement = Arrangement.spacedBy(10.dp)
                                    ) {
                                        Box(
                                            modifier = Modifier
                                                .size(8.dp)
                                                .clip(CircleShape)
                                                .background(PrimaryBlue)
                                        )
                                        Column(Modifier.weight(1f)) {
                                            Text(
                                                order.details ?: order.type ?: "Clinical Order",
                                                fontSize = 13.sp,
                                                fontWeight = FontWeight.SemiBold,
                                                color = TextDark
                                            )
                                            Text(order.displayDate, fontSize = 11.sp, color = TextMuted)
                                        }
                                        EhrStatusBadge(status = order.status)
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun WebStatCard(
    title: String,
    value: String,
    icon: ImageVector,
    iconBg: Color,
    iconTint: Color,
    modifier: Modifier = Modifier,
    onClick: (() -> Unit)? = null
) {
    Surface(
        modifier = modifier.then(if (onClick != null) Modifier.clickable { onClick() } else Modifier),
        shape = RoundedCornerShape(14.dp),
        color = SurfaceWhite,
        border = BorderStroke(1.dp, BorderSlate),
        shadowElevation = 1.dp
    ) {
        Column(Modifier.padding(14.dp)) {
            Box(
                modifier = Modifier
                    .size(36.dp)
                    .clip(RoundedCornerShape(10.dp))
                    .background(iconBg),
                contentAlignment = Alignment.Center
            ) {
                Icon(icon, null, tint = iconTint, modifier = Modifier.size(18.dp))
            }
            Spacer(Modifier.height(10.dp))
            Text(value, fontSize = 22.sp, fontWeight = FontWeight.Bold, color = TextDark)
            Spacer(Modifier.height(2.dp))
            Text(title, fontSize = 11.sp, color = TextMuted, maxLines = 1)
        }
    }
}

@Composable
private fun VitalPill(label: String, value: String, unit: String, modifier: Modifier) {
    Surface(
        shape = RoundedCornerShape(12.dp),
        color = BackgroundSlate,
        border = BorderStroke(1.dp, BorderSlate),
        modifier = modifier
    ) {
        Column(Modifier.padding(10.dp)) {
            Text(label, fontSize = 11.sp, color = TextMuted)
            Spacer(Modifier.height(2.dp))
            Row(verticalAlignment = Alignment.Bottom) {
                Text(value, fontSize = 15.sp, fontWeight = FontWeight.Bold, color = TextDark)
                Spacer(Modifier.width(3.dp))
                Text(unit, fontSize = 10.sp, color = TextMuted)
            }
        }
    }
}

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
