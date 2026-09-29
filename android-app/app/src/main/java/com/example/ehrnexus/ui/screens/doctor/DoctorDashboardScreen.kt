package com.example.ehrnexus.ui.screens.doctor

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.ehrnexus.data.api.RetrofitClient
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.DashboardStats
import com.example.ehrnexus.data.model.RecentPatientSummary
import com.example.ehrnexus.data.model.UpNextQueueItem
import com.example.ehrnexus.ui.components.DoctorDrawerContent
import com.example.ehrnexus.ui.theme.*
import kotlinx.coroutines.launch

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DoctorDashboardScreen(
    onNavigateToPatients: () -> Unit,
    onNavigateToConsultations: () -> Unit,
    onNavigateToOrders: () -> Unit,
    onNavigateToDiagnostics: () -> Unit,
    onNavigateToScheduling: () -> Unit,
    onNavigateToStaff: () -> Unit,
    onStartConsultation: (patientId: String, patientName: String) -> Unit,
    onLogout: () -> Unit
) {
    val context = LocalContext.current
    val sessionManager = remember { SessionManager(context) }
    val scope = rememberCoroutineScope()
    val drawerState = rememberDrawerState(initialValue = DrawerValue.Closed)

    var stats by remember { mutableStateOf(DashboardStats()) }
    var isLoading by remember { mutableStateOf(true) }
    var errorMessage by remember { mutableStateOf<String?>(null) }

    val doctorName = remember { sessionManager.getUserName() }
    val doctorInitials = remember(doctorName) {
        doctorName.replace("Dr. ", "")
            .split(" ")
            .filter { it.isNotBlank() }
            .take(2)
            .map { it.first() }
            .joinToString("")
            .uppercase()
            .ifBlank { "DR" }
    }

    fun loadDashboard() {
        isLoading = true
        errorMessage = null
        scope.launch {
            try {
                val api = RetrofitClient.getInstance(context).getApiService()
                val response = api.getDashboardStats()
                if (response.isSuccessful && response.body() != null) {
                    stats = response.body()!!
                } else {
                    errorMessage = "Could not load live dashboard data."
                }
            } catch (e: Exception) {
                errorMessage = "Offline / Connection Error: Showing cached data."
            } finally {
                isLoading = false
            }
        }
    }

    LaunchedEffect(Unit) {
        loadDashboard()
    }

    // ModalNavigationDrawer provides the slide-out sidebar
    ModalNavigationDrawer(
        drawerState = drawerState,
        drawerContent = {
            DoctorDrawerContent(
                currentRoute = "doctor_dashboard",
                doctorName = doctorName,
                doctorSpecialty = "Attending Physician",
                onNavigate = { route ->
                    scope.launch { drawerState.close() }
                    when (route) {
                        "doctor_dashboard" -> { /* Already here */ }
                        "patient_list" -> onNavigateToPatients()
                        "consultations" -> onNavigateToConsultations()
                        "orders" -> onNavigateToOrders()
                        "diagnostics" -> onNavigateToDiagnostics()
                        "scheduling" -> onNavigateToScheduling()
                        "staff" -> onNavigateToStaff()
                        else -> onNavigateToPatients()
                    }
                },
                onLogout = {
                    sessionManager.clearSession()
                    onLogout()
                },
                onCloseDrawer = {
                    scope.launch { drawerState.close() }
                }
            )
        }
    ) {
        Scaffold(
            topBar = {
                TopAppBar(
                    navigationIcon = {
                        IconButton(onClick = { scope.launch { drawerState.open() } }) {
                            Icon(
                                imageVector = Icons.Default.Menu,
                                contentDescription = "Open Sidebar",
                                tint = TextDark
                            )
                        }
                    },
                    title = {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Box(
                                modifier = Modifier
                                    .size(28.dp)
                                    .clip(RoundedCornerShape(8.dp))
                                    .background(PrimaryBlue),
                                contentAlignment = Alignment.Center
                            ) {
                                Icon(
                                    imageVector = Icons.Default.Favorite,
                                    contentDescription = null,
                                    tint = SurfaceWhite,
                                    modifier = Modifier.size(16.dp)
                                )
                            }
                            Spacer(modifier = Modifier.width(8.dp))
                            Text(
                                text = "EHR Nexus",
                                fontSize = 17.sp,
                                fontWeight = FontWeight.Bold,
                                color = TextDark
                            )
                        }
                    },
                    actions = {
                        IconButton(onClick = { loadDashboard() }) {
                            Icon(Icons.Default.Refresh, contentDescription = "Refresh", tint = SecondarySlate)
                        }
                        // Doctor Initials Avatar (clicking opens drawer)
                        Box(
                            modifier = Modifier
                                .padding(end = 12.dp)
                                .size(34.dp)
                                .clip(CircleShape)
                                .background(PrimaryLight)
                                .clickable { scope.launch { drawerState.open() } },
                            contentAlignment = Alignment.Center
                        ) {
                            Text(
                                text = doctorInitials,
                                color = PrimaryBlue,
                                fontWeight = FontWeight.Bold,
                                fontSize = 12.sp
                            )
                        }
                    },
                    colors = TopAppBarDefaults.topAppBarColors(containerColor = SurfaceWhite)
                )
            },
            containerColor = BackgroundSlate
        ) { paddingValues ->
            if (isLoading) {
                Box(
                    modifier = Modifier
                        .fillMaxSize()
                        .padding(paddingValues),
                    contentAlignment = Alignment.Center
                ) {
                    CircularProgressIndicator(color = PrimaryBlue)
                }
            } else {
                LazyColumn(
                    modifier = Modifier
                        .fillMaxSize()
                        .padding(paddingValues)
                        .padding(horizontal = 16.dp),
                    verticalArrangement = Arrangement.spacedBy(16.dp)
                ) {
                    item { Spacer(modifier = Modifier.height(2.dp)) }

                    // Overview Title Section matching web
                    item {
                        Column {
                            Text(
                                text = "Overview",
                                fontSize = 26.sp,
                                fontWeight = FontWeight.Bold,
                                color = TextDark,
                                letterSpacing = (-0.5).sp
                            )
                            Spacer(modifier = Modifier.height(2.dp))
                            Text(
                                text = "Welcome back, ${if (doctorName.startsWith("Dr.")) doctorName else "Dr. $doctorName"}. Here's what's happening today.",
                                fontSize = 13.sp,
                                color = TextMuted
                            )
                        }
                    }

                    // Action Buttons Row ("Find Patient" + "Start Consultation")
                    item {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.spacedBy(10.dp)
                        ) {
                            OutlinedButton(
                                onClick = onNavigateToPatients,
                                modifier = Modifier
                                    .weight(1f)
                                    .height(44.dp),
                                shape = RoundedCornerShape(12.dp),
                                colors = ButtonDefaults.outlinedButtonColors(containerColor = SurfaceWhite),
                                border = ButtonDefaults.outlinedButtonBorder.copy(brush = Brush.linearGradient(listOf(BorderSlate, BorderSlate)))
                            ) {
                                Icon(Icons.Default.Search, contentDescription = null, modifier = Modifier.size(16.dp), tint = TextDark)
                                Spacer(modifier = Modifier.width(6.dp))
                                Text("Find Patient", color = TextDark, fontSize = 13.sp, fontWeight = FontWeight.SemiBold)
                            }

                            Button(
                                onClick = onNavigateToPatients,
                                modifier = Modifier
                                    .weight(1f)
                                    .height(44.dp),
                                shape = RoundedCornerShape(12.dp),
                                colors = ButtonDefaults.buttonColors(containerColor = PrimaryBlue)
                            ) {
                                Icon(Icons.Default.PlayCircle, contentDescription = null, modifier = Modifier.size(16.dp), tint = SurfaceWhite)
                                Spacer(modifier = Modifier.width(6.dp))
                                Text("Start Consult", color = SurfaceWhite, fontSize = 13.sp, fontWeight = FontWeight.SemiBold)
                            }
                        }
                    }

                    // Recent Patients Horizontal Pills
                    if (stats.recentPatients.isNotEmpty()) {
                        item {
                            Column {
                                Text(
                                    text = "Recent Patients",
                                    fontSize = 12.sp,
                                    fontWeight = FontWeight.SemiBold,
                                    color = TextMuted
                                )
                                Spacer(modifier = Modifier.height(6.dp))
                                LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    items(stats.recentPatients) { patient ->
                                        RecentPatientPill(
                                            patient = patient,
                                            onClick = { onStartConsultation(patient.id, patient.name) }
                                        )
                                    }
                                }
                            }
                        }
                    }

                    // Stat Cards Grid matching Web themeClasses
                    item {
                        val appointmentsVal = stats.stats?.appointments?.value ?: "0"
                        val appointmentsTrend = stats.stats?.appointments?.trendValue ?: "+10%"
                        val consultationsVal = stats.stats?.consultations?.value ?: "0"
                        val consultationsTrend = stats.stats?.consultations?.trendValue ?: "-2"
                        val labResultsVal = stats.stats?.labResults?.value ?: "0"
                        val labResultsTrend = stats.stats?.labResults?.trendValue ?: "+3"
                        val activePatientsVal = stats.stats?.activePatients?.value ?: "0"
                        val activePatientsTrend = stats.stats?.activePatients?.trendValue ?: "+5%"

                        Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.spacedBy(10.dp)
                            ) {
                                WebStatCard(
                                    title = "Today's Appointments",
                                    value = appointmentsVal,
                                    icon = Icons.Default.CalendarToday,
                                    startColor = StatBlueStart,
                                    endColor = StatBlueEnd,
                                    borderColor = StatBlueBorder,
                                    iconTint = PrimaryBlue,
                                    trendValue = appointmentsTrend,
                                    modifier = Modifier.weight(1f),
                                    onClick = onNavigateToScheduling
                                )
                                WebStatCard(
                                    title = "Pending Consultations",
                                    value = consultationsVal,
                                    icon = Icons.Default.AccessTime,
                                    startColor = StatPurpleStart,
                                    endColor = StatPurpleEnd,
                                    borderColor = StatPurpleBorder,
                                    iconTint = PurpleIcon,
                                    trendValue = consultationsTrend,
                                    modifier = Modifier.weight(1f),
                                    onClick = onNavigateToConsultations
                                )
                            }

                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.spacedBy(10.dp)
                            ) {
                                WebStatCard(
                                    title = "New Lab Results",
                                    value = labResultsVal,
                                    icon = Icons.Default.Science,
                                    startColor = StatEmeraldStart,
                                    endColor = StatEmeraldEnd,
                                    borderColor = StatEmeraldBorder,
                                    iconTint = EmeraldIcon,
                                    trendValue = labResultsTrend,
                                    modifier = Modifier.weight(1f),
                                    onClick = onNavigateToDiagnostics
                                )
                                WebStatCard(
                                    title = "Active Patients",
                                    value = activePatientsVal,
                                    icon = Icons.Default.People,
                                    startColor = StatAmberStart,
                                    endColor = StatAmberEnd,
                                    borderColor = StatAmberBorder,
                                    iconTint = AmberIcon,
                                    trendValue = activePatientsTrend,
                                    modifier = Modifier.weight(1f),
                                    onClick = onNavigateToPatients
                                )
                            }
                        }
                    }

                    // Alerts & AI Insights Section
                    if (stats.alerts.isNotEmpty()) {
                        item {
                            Text(
                                text = "Clinical Alerts & AI Insights",
                                fontSize = 16.sp,
                                fontWeight = FontWeight.Bold,
                                color = TextDark
                            )
                        }

                        items(stats.alerts.take(4)) { alert ->
                            val isCritical = alert.type == "critical"
                            Surface(
                                modifier = Modifier.fillMaxWidth(),
                                shape = RoundedCornerShape(12.dp),
                                color = if (isCritical) DangerBg else WarningBg,
                                border = androidx.compose.foundation.BorderStroke(
                                    1.dp,
                                    if (isCritical) DangerRed.copy(alpha = 0.3f) else WarningAmber.copy(alpha = 0.3f)
                                )
                            ) {
                                Row(
                                    modifier = Modifier.padding(12.dp),
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(10.dp)
                                ) {
                                    Icon(
                                        imageVector = if (isCritical) Icons.Default.Warning else Icons.Default.Info,
                                        contentDescription = null,
                                        tint = if (isCritical) DangerRed else WarningAmber,
                                        modifier = Modifier.size(20.dp)
                                    )
                                    Column(modifier = Modifier.weight(1f)) {
                                        Text(
                                            text = alert.title ?: "Alert",
                                            fontSize = 13.sp,
                                            fontWeight = FontWeight.Bold,
                                            color = if (isCritical) DangerRed else TextDark
                                        )
                                        Text(
                                            text = "${alert.patient ?: "Patient"}: ${alert.message ?: ""}",
                                            fontSize = 12.sp,
                                            color = TextDark.copy(alpha = 0.8f)
                                        )
                                    }
                                    Text(
                                        text = alert.time ?: "Recent",
                                        fontSize = 10.sp,
                                        color = TextMuted
                                    )
                                }
                            }
                        }
                    }

                    // Waiting Room / Up Next Queue
                    item {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Text(
                                text = "Waiting Room Queue",
                                fontSize = 16.sp,
                                fontWeight = FontWeight.Bold,
                                color = TextDark
                            )
                            Text(
                                text = "${stats.upNext.size} in queue",
                                fontSize = 12.sp,
                                color = TextMuted
                            )
                        }
                    }

                    if (stats.upNext.isEmpty()) {
                        item {
                            Surface(
                                modifier = Modifier.fillMaxWidth(),
                                shape = RoundedCornerShape(14.dp),
                                color = SurfaceWhite,
                                border = androidx.compose.foundation.BorderStroke(1.dp, BorderSlate)
                            ) {
                                Box(
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .padding(24.dp),
                                    contentAlignment = Alignment.Center
                                ) {
                                    Text("No patients currently waiting in queue.", color = TextMuted, fontSize = 13.sp)
                                }
                            }
                        }
                    } else {
                        items(stats.upNext) { item ->
                            WebQueueCard(
                                item = item,
                                onStartConsultation = {
                                    onStartConsultation(item.id, item.name ?: "Patient")
                                }
                            )
                        }
                    }

                    item { Spacer(modifier = Modifier.height(16.dp)) }
                }
            }
        }
    }
}

// Web-Styled Gradient StatCard matching StatCard.jsx
@Composable
fun WebStatCard(
    title: String,
    value: String,
    icon: ImageVector,
    startColor: Color,
    endColor: Color,
    borderColor: Color,
    iconTint: Color,
    trendValue: String,
    modifier: Modifier = Modifier,
    onClick: () -> Unit
) {
    Surface(
        modifier = modifier
            .clip(RoundedCornerShape(16.dp))
            .clickable { onClick() },
        shape = RoundedCornerShape(16.dp),
        border = androidx.compose.foundation.BorderStroke(1.dp, borderColor)
    ) {
        Box(
            modifier = Modifier
                .background(Brush.linearGradient(listOf(startColor, endColor)))
                .padding(14.dp)
        ) {
            Column {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.Top
                ) {
                    Column(modifier = Modifier.weight(1f)) {
                        Text(
                            text = title,
                            fontSize = 11.sp,
                            fontWeight = FontWeight.Medium,
                            color = TextMuted
                        )
                        Spacer(modifier = Modifier.height(4.dp))
                        Text(
                            text = value,
                            fontSize = 24.sp,
                            fontWeight = FontWeight.Bold,
                            color = TextDark,
                            letterSpacing = (-0.5).sp
                        )
                    }

                    Box(
                        modifier = Modifier
                            .size(32.dp)
                            .clip(RoundedCornerShape(8.dp))
                            .background(iconTint.copy(alpha = 0.12f)),
                        contentAlignment = Alignment.Center
                    ) {
                        Icon(icon, contentDescription = null, tint = iconTint, modifier = Modifier.size(17.dp))
                    }
                }

                Spacer(modifier = Modifier.height(8.dp))

                Row(verticalAlignment = Alignment.CenterVertically) {
                    Surface(
                        shape = RoundedCornerShape(4.dp),
                        color = SuccessBg
                    ) {
                        Text(
                            text = "↑ $trendValue",
                            fontSize = 10.sp,
                            fontWeight = FontWeight.Bold,
                            color = SuccessGreen,
                            modifier = Modifier.padding(horizontal = 4.dp, vertical = 2.dp)
                        )
                    }
                    Spacer(modifier = Modifier.width(4.dp))
                    Text(
                        text = "vs last month",
                        fontSize = 10.sp,
                        color = TextMuted
                    )
                }
            }
        }
    }
}

// Recent Patient Pill matching web button
@Composable
fun RecentPatientPill(
    patient: RecentPatientSummary,
    onClick: () -> Unit
) {
    Surface(
        modifier = Modifier
            .clip(RoundedCornerShape(50))
            .clickable { onClick() },
        shape = RoundedCornerShape(50),
        color = SurfaceWhite,
        border = androidx.compose.foundation.BorderStroke(1.dp, BorderSlate)
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 10.dp, vertical = 5.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(6.dp)
        ) {
            Box(
                modifier = Modifier
                    .size(20.dp)
                    .clip(CircleShape)
                    .background(PrimaryLight),
                contentAlignment = Alignment.Center
            ) {
                Text(
                    text = patient.initials ?: "PT",
                    fontSize = 9.sp,
                    fontWeight = FontWeight.Bold,
                    color = PrimaryBlue
                )
            }
            Text(
                text = patient.name,
                fontSize = 12.sp,
                fontWeight = FontWeight.Medium,
                color = TextDark
            )
        }
    }
}

// Queue Card matching WaitingRoomQueue.jsx
@Composable
fun WebQueueCard(
    item: com.example.ehrnexus.data.model.UpNextQueueItem,
    onStartConsultation: () -> Unit
) {
    Surface(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(14.dp),
        color = SurfaceWhite,
        border = androidx.compose.foundation.BorderStroke(1.dp, BorderSlate)
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(14.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween
        ) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(12.dp),
                modifier = Modifier.weight(1f)
            ) {
                val initials = (item.name ?: "PT")
                    .split(" ")
                    .filter { it.isNotBlank() }
                    .take(2)
                    .map { it.first() }
                    .joinToString("")
                    .uppercase()

                Box(
                    modifier = Modifier
                        .size(38.dp)
                        .clip(CircleShape)
                        .background(PrimaryLight),
                    contentAlignment = Alignment.Center
                ) {
                    Text(
                        text = initials,
                        fontSize = 13.sp,
                        fontWeight = FontWeight.Bold,
                        color = PrimaryBlue
                    )
                }

                Column {
                    Text(
                        text = item.name ?: "Unknown Patient",
                        fontSize = 14.sp,
                        fontWeight = FontWeight.SemiBold,
                        color = TextDark
                    )
                    Spacer(modifier = Modifier.height(2.dp))
                    Text(
                        text = "${item.time ?: "Waiting"} • ${item.reason ?: "General Consultation"}",
                        fontSize = 12.sp,
                        color = TextMuted
                    )
                }
            }

            Button(
                onClick = onStartConsultation,
                shape = RoundedCornerShape(10.dp),
                colors = ButtonDefaults.buttonColors(containerColor = PrimaryBlue),
                contentPadding = PaddingValues(horizontal = 14.dp, vertical = 6.dp)
            ) {
                Text("Consult", fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
            }
        }
    }
}
