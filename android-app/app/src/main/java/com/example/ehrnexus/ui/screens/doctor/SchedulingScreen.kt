package com.example.ehrnexus.ui.screens.doctor

import com.example.ehrnexus.ui.theme.Tone

import com.example.ehrnexus.data.api.loadAppointments

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.ArrowForward
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import com.example.ehrnexus.data.api.RetrofitClient
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.Appointment
import com.example.ehrnexus.ui.components.DoctorDrawerContent
import com.example.ehrnexus.ui.theme.*
import kotlinx.coroutines.launch
import kotlinx.coroutines.CancellationException
import java.text.SimpleDateFormat
import java.util.*

enum class SchedulingViewMode {
    DAILY, WEEKLY, MONTHLY, PENDING
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun LegacySchedulingScreen(
    @Suppress("UNUSED_PARAMETER") onBack: () -> Unit = {},
    onNavigate: (String) -> Unit,
    onLogout: () -> Unit
) {
    val context = LocalContext.current
    val sessionManager = remember { SessionManager(context) }
    val scope = rememberCoroutineScope()
    val drawerState = rememberDrawerState(initialValue = DrawerValue.Closed)
    val snackbarHostState = remember { SnackbarHostState() }

    val doctorName = remember { sessionManager.getUserName() }

    var appointments by remember { mutableStateOf<List<Appointment>>(emptyList()) }
    var isLoading by remember { mutableStateOf(true) }
    var isRefreshing by remember { mutableStateOf(false) }
    var loadError by remember { mutableStateOf<String?>(null) }
    var loadGeneration by remember { mutableIntStateOf(0) }

    var currentCalendar by remember { mutableStateOf(Calendar.getInstance()) }
    var viewMode by remember { mutableStateOf(SchedulingViewMode.DAILY) }

    var selectedAppointmentForDetails by remember { mutableStateOf<Appointment?>(null) }
    var appointmentToConfirmAction by remember { mutableStateOf<Pair<Appointment, String>?>(null) } // Pair(appointment, action: "approve" or "decline")
    var isUpdatingStatus by remember { mutableStateOf(false) }

    val dateFormat = remember { SimpleDateFormat("yyyy-MM-dd", Locale.getDefault()) }
    val displayDateFormat = remember { SimpleDateFormat("MMM dd, yyyy", Locale.getDefault()) }

    fun loadAppointments() {
        val generation = ++loadGeneration
        isRefreshing = true
        scope.launch {
            try {
                val api = RetrofitClient.getInstance(context).getApiService()
                val res = api.loadAppointments()
                if (generation != loadGeneration) return@launch
                val rows = res.body()
                if (!res.isSuccessful || rows == null) {
                    loadError = when (res.code()) {
                        401 -> "Your session needs confirmation. Sign in again to load appointments."
                        403 -> "Appointments are unavailable for this account."
                        else -> "Appointments could not be refreshed. Retry to load the current schedule."
                    }
                    selectedAppointmentForDetails = null
                    appointmentToConfirmAction = null
                } else {
                    appointments = rows
                    loadError = null
                }
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                if (generation == loadGeneration) {
                    loadError = "Unable to connect. Retry to load the current schedule."
                    selectedAppointmentForDetails = null
                    appointmentToConfirmAction = null
                }
            } finally {
                if (generation == loadGeneration) {
                    isLoading = false
                    isRefreshing = false
                }
            }
        }
    }

    LaunchedEffect(Unit) {
        loadAppointments()
    }

    fun handleUpdateStatus(appointmentId: String, newStatus: String) {
        if (loadError != null || isRefreshing || isUpdatingStatus) return
        scope.launch {
            isUpdatingStatus = true
            try {
                val api = RetrofitClient.getInstance(context).getApiService()
                val original = appointments.find { it.id == appointmentId } ?: return@launch
                val body = mapOf("status" to newStatus, "expectedRevision" to (original.revision ?: 0))
                val res = api.updateAppointment(appointmentId, body)
                if (res.isSuccessful) {
                    loadAppointments()
                    snackbarHostState.showSnackbar("Appointment updated. The schedule is being refreshed.")
                } else {
                    if (res.code() == 409) loadAppointments()
                    snackbarHostState.showSnackbar("Failed to update appointment (${res.code()})")
                }
            } catch (e: Exception) {
                snackbarHostState.showSnackbar(com.example.ehrnexus.data.api.safeFailureMessage(e, "Appointment update was not confirmed. Refresh the schedule before retrying."))
            } finally {
                isUpdatingStatus = false
                appointmentToConfirmAction = null
                selectedAppointmentForDetails = null
            }
        }
    }

    val selectedDateStr = remember(currentCalendar.timeInMillis) {
        dateFormat.format(currentCalendar.time)
    }

    val isActuallyToday = remember(currentCalendar.timeInMillis) {
        val today = Calendar.getInstance()
        today.get(Calendar.YEAR) == currentCalendar.get(Calendar.YEAR) &&
                today.get(Calendar.DAY_OF_YEAR) == currentCalendar.get(Calendar.DAY_OF_YEAR)
    }

    val pendingCount = remember(appointments) {
        appointments.count { it.isPending }
    }

    ModalNavigationDrawer(
        drawerState = drawerState,
        drawerContent = {
            DoctorDrawerContent(
                currentRoute = "scheduling",
                doctorName = doctorName,
                doctorSpecialty = "Attending Physician",
                onNavigate = { route ->
                    scope.launch { drawerState.close() }
                    onNavigate(route)
                },
                onLogout = {
                    onLogout()
                },
                onCloseDrawer = {
                    scope.launch { drawerState.close() }
                }
            )
        }
    ) {
        Scaffold(
            snackbarHost = { SnackbarHost(snackbarHostState) },
            topBar = {
                TopAppBar(
                    navigationIcon = {
                        IconButton(onClick = { scope.launch { drawerState.open() } }) {
                            Icon(Icons.Default.Menu, contentDescription = "Sidebar Menu", tint = TextDark)
                        }
                    },
                    title = {
                        Column {
                            Text(
                                text = "Appointments & Scheduling",
                                fontSize = 18.sp,
                                fontWeight = FontWeight.Bold,
                                color = TextDark
                            )
                            Text(
                                text = "Daily agenda, weekly roster & triage",
                                fontSize = 11.sp,
                                color = TextMuted
                            )
                        }
                    },
                    actions = {
                        IconButton(enabled = !isRefreshing, onClick = {
                            isRefreshing = true
                            loadAppointments()
                        }) {
                            if (isRefreshing) {
                                CircularProgressIndicator(modifier = Modifier.size(20.dp), strokeWidth = 2.dp, color = PrimaryBlue)
                            } else {
                                Icon(Icons.Default.Refresh, contentDescription = "Refresh", tint = PrimaryBlue)
                            }
                        }
                    },
                    colors = TopAppBarDefaults.topAppBarColors(containerColor = SurfaceWhite)
                )
            },
            containerColor = BackgroundLight
        ) { innerPadding ->
            Column(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(innerPadding)
            ) {
                // View Selector Bar
                Surface(
                    modifier = Modifier.fillMaxWidth(),
                    color = SurfaceWhite,
                    border = BorderStroke(1.dp, BorderSlate)
                ) {
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(horizontal = 16.dp, vertical = 8.dp),
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        SchedulingModeChip(
                            label = "Daily",
                            selected = viewMode == SchedulingViewMode.DAILY,
                            onClick = { viewMode = SchedulingViewMode.DAILY },
                            modifier = Modifier.weight(1f)
                        )
                        SchedulingModeChip(
                            label = "Weekly",
                            selected = viewMode == SchedulingViewMode.WEEKLY,
                            onClick = { viewMode = SchedulingViewMode.WEEKLY },
                            modifier = Modifier.weight(1f)
                        )
                        SchedulingModeChip(
                            label = "Monthly",
                            selected = viewMode == SchedulingViewMode.MONTHLY,
                            onClick = { viewMode = SchedulingViewMode.MONTHLY },
                            modifier = Modifier.weight(1f)
                        )
                        SchedulingModeChip(
                            label = if (pendingCount > 0) "Pending ($pendingCount)" else "Pending",
                            selected = viewMode == SchedulingViewMode.PENDING,
                            badgeColor = if (pendingCount > 0) Tone.muted else null,
                            onClick = { viewMode = SchedulingViewMode.PENDING },
                            modifier = Modifier.weight(1.2f)
                        )
                    }
                }

                // Date Navigation Header (except when in dedicated Pending triage view)
                if (viewMode != SchedulingViewMode.PENDING) {
                    Surface(
                        modifier = Modifier.fillMaxWidth(),
                        color = SurfaceWhite,
                        border = BorderStroke(1.dp, BorderSlate.copy(alpha = 0.6f))
                    ) {
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(horizontal = 16.dp, vertical = 10.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.SpaceBetween
                        ) {
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                Icon(
                                    Icons.Default.CalendarToday,
                                    contentDescription = null,
                                    tint = PrimaryBlue,
                                    modifier = Modifier.size(18.dp)
                                )
                                Spacer(modifier = Modifier.width(8.dp))
                                Text(
                                    text = if (isActuallyToday) "Today, ${displayDateFormat.format(currentCalendar.time)}"
                                    else displayDateFormat.format(currentCalendar.time),
                                    fontSize = 15.sp,
                                    fontWeight = FontWeight.Bold,
                                    color = TextDark
                                )
                            }

                            Row(
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(6.dp)
                            ) {
                                Surface(
                                    onClick = {
                                        val newCal = currentCalendar.clone() as Calendar
                                        when (viewMode) {
                                            SchedulingViewMode.DAILY -> newCal.add(Calendar.DAY_OF_YEAR, -1)
                                            SchedulingViewMode.WEEKLY -> newCal.add(Calendar.WEEK_OF_YEAR, -1)
                                            SchedulingViewMode.MONTHLY -> newCal.add(Calendar.MONTH, -1)
                                            else -> {}
                                        }
                                        currentCalendar = newCal
                                    },
                                    shape = RoundedCornerShape(8.dp),
                                    color = BackgroundLight,
                                    border = BorderStroke(1.dp, BorderSlate)
                                ) {
                                    Icon(
                                        Icons.AutoMirrored.Filled.ArrowBack,
                                        contentDescription = "Previous",
                                        tint = TextDark,
                                        modifier = Modifier
                                            .padding(6.dp)
                                            .size(16.dp)
                                    )
                                }

                                Surface(
                                    onClick = { currentCalendar = Calendar.getInstance() },
                                    shape = RoundedCornerShape(8.dp),
                                    color = if (isActuallyToday) PrimaryBlue else BackgroundLight,
                                    border = BorderStroke(1.dp, if (isActuallyToday) PrimaryBlue else BorderSlate)
                                ) {
                                    Text(
                                        text = "Today",
                                        fontSize = 12.sp,
                                        fontWeight = FontWeight.SemiBold,
                                        color = if (isActuallyToday) SurfaceWhite else TextDark,
                                        modifier = Modifier.padding(horizontal = 10.dp, vertical = 6.dp)
                                    )
                                }

                                Surface(
                                    onClick = {
                                        val newCal = currentCalendar.clone() as Calendar
                                        when (viewMode) {
                                            SchedulingViewMode.DAILY -> newCal.add(Calendar.DAY_OF_YEAR, 1)
                                            SchedulingViewMode.WEEKLY -> newCal.add(Calendar.WEEK_OF_YEAR, 1)
                                            SchedulingViewMode.MONTHLY -> newCal.add(Calendar.MONTH, 1)
                                            else -> {}
                                        }
                                        currentCalendar = newCal
                                    },
                                    shape = RoundedCornerShape(8.dp),
                                    color = BackgroundLight,
                                    border = BorderStroke(1.dp, BorderSlate)
                                ) {
                                    Icon(
                                        Icons.AutoMirrored.Filled.ArrowForward,
                                        contentDescription = "Next",
                                        tint = TextDark,
                                        modifier = Modifier
                                            .padding(6.dp)
                                            .size(16.dp)
                                    )
                                }
                            }
                        }
                    }
                }

                if (loadError != null) {
                    Surface(modifier = Modifier.fillMaxWidth().padding(16.dp), color = SurfaceWhite) {
                        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                            Text(loadError!!, color = TextDark)
                            Button(onClick = { loadAppointments() }, enabled = !isRefreshing) {
                                Text(if (isRefreshing) "Loading appointments..." else "Retry appointments")
                            }
                        }
                    }
                } else if (isLoading) {
                    Box(
                        modifier = Modifier
                            .fillMaxSize()
                            .padding(32.dp),
                        contentAlignment = Alignment.Center
                    ) {
                        CircularProgressIndicator(color = PrimaryBlue)
                    }
                } else {
                    when (viewMode) {
                        SchedulingViewMode.DAILY -> {
                            DailyAgendaView(
                                selectedDateStr = selectedDateStr,
                                appointments = appointments,
                                onAppointmentClick = { selectedAppointmentForDetails = it },
                                onApprove = { appointmentToConfirmAction = Pair(it, "confirmed") },
                                onDecline = { appointmentToConfirmAction = Pair(it, "declined") }
                            )
                        }
                        SchedulingViewMode.WEEKLY -> {
                            WeeklyAgendaView(
                                currentCalendar = currentCalendar,
                                appointments = appointments,
                                onSelectDate = { dateCal ->
                                    currentCalendar = dateCal
                                    viewMode = SchedulingViewMode.DAILY
                                },
                                onAppointmentClick = { selectedAppointmentForDetails = it }
                            )
                        }
                        SchedulingViewMode.MONTHLY -> {
                            MonthlyCalendarView(
                                currentCalendar = currentCalendar,
                                appointments = appointments,
                                onSelectDay = { dateCal ->
                                    currentCalendar = dateCal
                                    viewMode = SchedulingViewMode.DAILY
                                }
                            )
                        }
                        SchedulingViewMode.PENDING -> {
                            PendingRequestsTriageView(
                                appointments = appointments,
                                onAppointmentClick = { selectedAppointmentForDetails = it },
                                onApprove = { appointmentToConfirmAction = Pair(it, "confirmed") },
                                onDecline = { appointmentToConfirmAction = Pair(it, "declined") }
                            )
                        }
                    }
                }
            }
        }
    }

    // Appointment Details Dialog
    selectedAppointmentForDetails?.let { appt ->
        AppointmentDetailsDialog(
            appointment = appt,
            onDismiss = { selectedAppointmentForDetails = null },
            onApprove = {
                selectedAppointmentForDetails = null
                appointmentToConfirmAction = Pair(appt, "confirmed")
            },
            onDecline = {
                selectedAppointmentForDetails = null
                appointmentToConfirmAction = Pair(appt, "declined")
            }
        )
    }

    // Confirmation Dialog for Approve / Decline
    appointmentToConfirmAction?.let { (appt, action) ->
        val isApprove = action == "confirmed"
        AlertDialog(
            onDismissRequest = { if (!isUpdatingStatus) appointmentToConfirmAction = null },
            title = {
                Text(
                    text = if (isApprove) "Approve Appointment?" else "Decline Appointment?",
                    fontWeight = FontWeight.Bold,
                    color = TextDark
                )
            },
            text = {
                Text(
                    text = if (isApprove)
                        "Are you sure you want to approve the appointment for ${appt.displayPatientName} on ${appt.displayDate} at ${appt.time}?"
                    else
                        "Are you sure you want to decline this appointment request for ${appt.displayPatientName}?",
                    fontSize = 14.sp,
                    color = TextMuted
                )
            },
            confirmButton = {
                Button(
                    onClick = { handleUpdateStatus(appt.id ?: "", action) },
                    enabled = !isUpdatingStatus,
                    colors = ButtonDefaults.buttonColors(
                        containerColor = if (isApprove) SuccessGreen else DangerRed
                    ),
                    shape = RoundedCornerShape(8.dp)
                ) {
                    if (isUpdatingStatus) {
                        CircularProgressIndicator(modifier = Modifier.size(16.dp), color = SurfaceWhite, strokeWidth = 2.dp)
                    } else {
                        Text(if (isApprove) "Approve" else "Decline", fontWeight = FontWeight.Bold)
                    }
                }
            },
            dismissButton = {
                OutlinedButton(
                    onClick = { appointmentToConfirmAction = null },
                    enabled = !isUpdatingStatus,
                    shape = RoundedCornerShape(8.dp)
                ) {
                    Text("Cancel")
                }
            },
            containerColor = SurfaceWhite
        )
    }
}

@Composable
private fun SchedulingModeChip(
    label: String,
    selected: Boolean,
    badgeColor: Color? = null,
    onClick: () -> Unit,
    modifier: Modifier = Modifier
) {
    Surface(
        onClick = onClick,
        shape = RoundedCornerShape(10.dp),
        color = if (selected) PrimaryBlue else BackgroundLight,
        border = BorderStroke(1.dp, if (selected) PrimaryBlue else BorderSlate),
        modifier = modifier
    ) {
        Box(
            modifier = Modifier.padding(vertical = 8.dp, horizontal = 4.dp),
            contentAlignment = Alignment.Center
        ) {
            Text(
                text = label,
                fontSize = 11.sp,
                fontWeight = if (selected) FontWeight.Bold else FontWeight.Medium,
                color = if (selected) SurfaceWhite else (badgeColor ?: TextDark),
                maxLines = 1,
                overflow = TextOverflow.Ellipsis
            )
        }
    }
}

// --- Daily Agenda View ---

@Composable
private fun DailyAgendaView(
    selectedDateStr: String,
    appointments: List<Appointment>,
    onAppointmentClick: (Appointment) -> Unit,
    onApprove: (Appointment) -> Unit,
    onDecline: (Appointment) -> Unit
) {
    val dayAppointments = remember(appointments, selectedDateStr) {
        appointments.filter { appt ->
            appt.displayDate == selectedDateStr
        }
    }

    val timeSlots = listOf(
        "08:00 AM", "09:00 AM", "10:00 AM", "11:00 AM",
        "12:00 PM", "01:00 PM", "02:00 PM", "03:00 PM",
        "04:00 PM", "05:00 PM"
    )

    fun parseTimeToSlot(timeStr: String?): String? {
        if (timeStr.isNullOrBlank()) return null
        val parts = timeStr.trim().split(":")
        val h = parts.getOrNull(0)?.toIntOrNull() ?: return null
        val isPm = timeStr.uppercase().contains("PM") || (!timeStr.uppercase().contains("AM") && h in 12..23)
        val hour12 = when {
            h == 0 -> 12
            h > 12 -> h - 12
            else -> h
        }
        val ampm = if (isPm) "PM" else "AM"
        return String.format("%02d:00 %s", hour12, ampm)
    }

    if (dayAppointments.isEmpty()) {
        Box(
            modifier = Modifier
                .fillMaxSize()
                .padding(24.dp),
            contentAlignment = Alignment.Center
        ) {
            Column(
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                Box(
                    modifier = Modifier
                        .size(56.dp)
                        .clip(CircleShape)
                        .background(PrimaryBlue.copy(alpha = 0.1f)),
                    contentAlignment = Alignment.Center
                ) {
                    Icon(Icons.Default.EventAvailable, contentDescription = null, tint = PrimaryBlue, modifier = Modifier.size(28.dp))
                }
                Text("No Appointments for this Date", fontWeight = FontWeight.Bold, fontSize = 16.sp, color = TextDark)
                Text("You have a free schedule on $selectedDateStr.", fontSize = 13.sp, color = TextMuted)
            }
        }
    } else {
        LazyColumn(
            modifier = Modifier.fillMaxSize(),
            contentPadding = PaddingValues(16.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp)
        ) {
            items(timeSlots) { slot ->
                val matchingAppointments = dayAppointments.filter { appt ->
                    val apptSlot = parseTimeToSlot(appt.time)
                    apptSlot == slot || (appt.time?.trim()?.uppercase()?.startsWith(slot.take(2)) == true)
                }

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.Top
                ) {
                    Text(
                        text = slot,
                        fontSize = 12.sp,
                        fontWeight = FontWeight.Bold,
                        color = TextMuted,
                        modifier = Modifier
                            .width(72.dp)
                            .padding(top = 4.dp)
                    )

                    Column(
                        modifier = Modifier
                            .weight(1f)
                            .padding(start = 8.dp),
                        verticalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        if (matchingAppointments.isEmpty()) {
                            Box(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .height(36.dp)
                                    .border(
                                        BorderStroke(1.dp, BorderSlate.copy(alpha = 0.4f)),
                                        shape = RoundedCornerShape(8.dp)
                                    )
                                    .background(SurfaceWhite.copy(alpha = 0.5f)),
                                contentAlignment = Alignment.CenterStart
                            ) {
                                Text(
                                    text = "Available",
                                    fontSize = 11.sp,
                                    color = TextMuted.copy(alpha = 0.6f),
                                    modifier = Modifier.padding(horizontal = 12.dp)
                                )
                            }
                        } else {
                            matchingAppointments.forEach { appt ->
                                AppointmentItemCard(
                                    appointment = appt,
                                    onClick = { onAppointmentClick(appt) },
                                    onApprove = { onApprove(appt) },
                                    onDecline = { onDecline(appt) }
                                )
                            }
                        }
                    }
                }
            }
        }
    }
}

// --- Weekly Agenda View ---

@Composable
private fun WeeklyAgendaView(
    currentCalendar: Calendar,
    appointments: List<Appointment>,
    onSelectDate: (Calendar) -> Unit,
    onAppointmentClick: (Appointment) -> Unit
) {
    val startOfWeek = remember(currentCalendar.timeInMillis) {
        val cal = currentCalendar.clone() as Calendar
        cal.set(Calendar.DAY_OF_WEEK, Calendar.SUNDAY)
        cal
    }

    val weekDays = remember(startOfWeek.timeInMillis) {
        (0 until 7).map { dayOffset ->
            val dayCal = startOfWeek.clone() as Calendar
            dayCal.add(Calendar.DAY_OF_YEAR, dayOffset)
            dayCal
        }
    }

    val dayNames = listOf("Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat")
    val dateFormat = SimpleDateFormat("yyyy-MM-dd", Locale.getDefault())

    Column(modifier = Modifier.fillMaxSize()) {
        // Week Days Strip
        Surface(
            modifier = Modifier.fillMaxWidth(),
            color = SurfaceWhite,
            border = BorderStroke(1.dp, BorderSlate)
        ) {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(vertical = 10.dp, horizontal = 8.dp),
                horizontalArrangement = Arrangement.SpaceAround
            ) {
                weekDays.forEachIndexed { index, dayCal ->
                    val isSelectedDay = dayCal.get(Calendar.DAY_OF_YEAR) == currentCalendar.get(Calendar.DAY_OF_YEAR) &&
                            dayCal.get(Calendar.YEAR) == currentCalendar.get(Calendar.YEAR)
                    val dateStr = dateFormat.format(dayCal.time)
                    val count = appointments.count { it.displayDate == dateStr }

                    Surface(
                        onClick = { onSelectDate(dayCal) },
                        shape = RoundedCornerShape(12.dp),
                        color = if (isSelectedDay) PrimaryBlue else Color.Transparent,
                        border = if (isSelectedDay) BorderStroke(1.dp, PrimaryBlue) else null,
                        modifier = Modifier.weight(1f)
                    ) {
                        Column(
                            modifier = Modifier.padding(vertical = 8.dp),
                            horizontalAlignment = Alignment.CenterHorizontally
                        ) {
                            Text(
                                text = dayNames[index],
                                fontSize = 11.sp,
                                fontWeight = FontWeight.Bold,
                                color = if (isSelectedDay) SurfaceWhite.copy(alpha = 0.8f) else TextMuted
                            )
                            Spacer(modifier = Modifier.height(2.dp))
                            Text(
                                text = dayCal.get(Calendar.DAY_OF_MONTH).toString(),
                                fontSize = 15.sp,
                                fontWeight = FontWeight.Bold,
                                color = if (isSelectedDay) SurfaceWhite else TextDark
                            )
                            if (count > 0) {
                                Spacer(modifier = Modifier.height(2.dp))
                                Box(
                                    modifier = Modifier
                                        .size(6.dp)
                                        .clip(CircleShape)
                                        .background(if (isSelectedDay) SurfaceWhite else PrimaryBlue)
                                )
                            }
                        }
                    }
                }
            }
        }

        // List of appointments for selected week day
        val selectedDateStr = dateFormat.format(currentCalendar.time)
        val selectedDayAppts = appointments.filter { it.displayDate == selectedDateStr }

        if (selectedDayAppts.isEmpty()) {
            Box(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(32.dp),
                contentAlignment = Alignment.Center
            ) {
                Text(
                    text = "No appointments scheduled for ${SimpleDateFormat("EEEE, MMM dd", Locale.getDefault()).format(currentCalendar.time)}",
                    fontSize = 14.sp,
                    color = TextMuted,
                    textAlign = TextAlign.Center
                )
            }
        } else {
            LazyColumn(
                modifier = Modifier.fillMaxSize(),
                contentPadding = PaddingValues(16.dp),
                verticalArrangement = Arrangement.spacedBy(10.dp)
            ) {
                items(selectedDayAppts) { appt ->
                    AppointmentItemCard(
                        appointment = appt,
                        onClick = { onAppointmentClick(appt) }
                    )
                }
            }
        }
    }
}

// --- Monthly Calendar View ---

@Composable
private fun MonthlyCalendarView(
    currentCalendar: Calendar,
    appointments: List<Appointment>,
    onSelectDay: (Calendar) -> Unit
) {
    val year = currentCalendar.get(Calendar.YEAR)
    val month = currentCalendar.get(Calendar.MONTH)

    val firstDayOfMonthCal = remember(year, month) {
        val cal = Calendar.getInstance()
        cal.set(year, month, 1)
        cal
    }
    val daysInMonth = firstDayOfMonthCal.getActualMaximum(Calendar.DAY_OF_MONTH)
    val startDayOfWeek = firstDayOfMonthCal.get(Calendar.DAY_OF_WEEK) - 1 // 0 for Sunday

    val dateFormat = SimpleDateFormat("yyyy-MM-dd", Locale.getDefault())
    val today = Calendar.getInstance()

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(16.dp)
    ) {
        // Days of week header
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(bottom = 8.dp),
            horizontalArrangement = Arrangement.SpaceAround
        ) {
            listOf("Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat").forEach { day ->
                Text(
                    text = day,
                    fontSize = 12.sp,
                    fontWeight = FontWeight.Bold,
                    color = TextMuted,
                    modifier = Modifier.weight(1f),
                    textAlign = TextAlign.Center
                )
            }
        }

        // Calendar Grid
        val totalSlots = ((startDayOfWeek + daysInMonth + 6) / 7) * 7
        val weeks = totalSlots / 7

        Column(
            modifier = Modifier.fillMaxWidth(),
            verticalArrangement = Arrangement.spacedBy(6.dp)
        ) {
            for (w in 0 until weeks) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    for (d in 0 until 7) {
                        val slotIndex = w * 7 + d
                        val dayNumber = slotIndex - startDayOfWeek + 1

                        if (dayNumber in 1..daysInMonth) {
                            val dayCal = Calendar.getInstance().apply {
                                set(year, month, dayNumber)
                            }
                            val dateStr = dateFormat.format(dayCal.time)
                            val count = appointments.count { it.displayDate == dateStr }
                            val isToday = dayCal.get(Calendar.YEAR) == today.get(Calendar.YEAR) &&
                                    dayCal.get(Calendar.DAY_OF_YEAR) == today.get(Calendar.DAY_OF_YEAR)

                            Surface(
                                onClick = { onSelectDay(dayCal) },
                                shape = RoundedCornerShape(10.dp),
                                color = if (isToday) PrimaryBlue.copy(alpha = 0.12f) else SurfaceWhite,
                                border = BorderStroke(1.dp, if (isToday) PrimaryBlue else BorderSlate),
                                modifier = Modifier
                                    .weight(1f)
                                    .height(52.dp)
                            ) {
                                Column(
                                    modifier = Modifier
                                        .fillMaxSize()
                                        .padding(4.dp),
                                    horizontalAlignment = Alignment.CenterHorizontally,
                                    verticalArrangement = Arrangement.SpaceBetween
                                ) {
                                    Text(
                                        text = dayNumber.toString(),
                                        fontSize = 12.sp,
                                        fontWeight = if (isToday) FontWeight.Bold else FontWeight.Medium,
                                        color = if (isToday) PrimaryBlue else TextDark
                                    )
                                    if (count > 0) {
                                        Box(
                                            modifier = Modifier
                                                .clip(RoundedCornerShape(4.dp))
                                                .background(PrimaryBlue)
                                                .padding(horizontal = 4.dp, vertical = 1.dp)
                                        ) {
                                            Text(
                                                text = "$count",
                                                fontSize = 9.sp,
                                                fontWeight = FontWeight.Bold,
                                                color = SurfaceWhite
                                            )
                                        }
                                    } else {
                                        Spacer(modifier = Modifier.height(10.dp))
                                    }
                                }
                            }
                        } else {
                            // Empty cell
                            Box(
                                modifier = Modifier
                                    .weight(1f)
                                    .height(52.dp)
                            )
                        }
                    }
                }
            }
        }
    }
}

// --- Pending Requests Triage View ---

@Composable
private fun PendingRequestsTriageView(
    appointments: List<Appointment>,
    onAppointmentClick: (Appointment) -> Unit,
    onApprove: (Appointment) -> Unit,
    onDecline: (Appointment) -> Unit
) {
    val pendingAppointments = remember(appointments) {
        appointments.filter { it.isPending }
    }

    if (pendingAppointments.isEmpty()) {
        Box(
            modifier = Modifier
                .fillMaxSize()
                .padding(32.dp),
            contentAlignment = Alignment.Center
        ) {
            Column(
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(10.dp)
            ) {
                Box(
                    modifier = Modifier
                        .size(64.dp)
                        .clip(CircleShape)
                        .background(SuccessGreen.copy(alpha = 0.12f)),
                    contentAlignment = Alignment.Center
                ) {
                    Icon(Icons.Default.CheckCircle, contentDescription = null, tint = SuccessGreen, modifier = Modifier.size(32.dp))
                }
                Text("All Caught Up!", fontWeight = FontWeight.Bold, fontSize = 18.sp, color = TextDark)
                Text(
                    "There are no pending appointment requests needing your approval.",
                    fontSize = 13.sp,
                    color = TextMuted,
                    textAlign = TextAlign.Center
                )
            }
        }
    } else {
        LazyColumn(
            modifier = Modifier.fillMaxSize(),
            contentPadding = PaddingValues(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            item {
                Surface(
                    shape = RoundedCornerShape(12.dp),
                    color = Tone.sunken,
                    border = BorderStroke(1.dp, Tone.muted.copy(alpha = 0.4f)),
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Row(
                        modifier = Modifier.padding(12.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(10.dp)
                    ) {
                        Icon(Icons.Default.PendingActions, contentDescription = null, tint = Tone.muted)
                        Text(
                            text = "${pendingAppointments.size} patient booking request(s) awaiting your triage.",
                            fontSize = 13.sp,
                            fontWeight = FontWeight.Medium,
                            color = Tone.ink
                        )
                    }
                }
            }

            items(pendingAppointments) { appt ->
                AppointmentItemCard(
                    appointment = appt,
                    onClick = { onAppointmentClick(appt) },
                    onApprove = { onApprove(appt) },
                    onDecline = { onDecline(appt) }
                )
            }
        }
    }
}

// --- Appointment Item Card ---

@Composable
private fun AppointmentItemCard(
    appointment: Appointment,
    onClick: () -> Unit,
    onApprove: (() -> Unit)? = null,
    onDecline: (() -> Unit)? = null
) {
    val statusColor = when {
        appointment.isConfirmed -> SuccessGreen
        appointment.isPending -> Tone.muted
        appointment.isCompleted -> PrimaryBlue
        appointment.isDeclined -> DangerRed
        else -> TextMuted
    }

    val statusBg = statusColor.copy(alpha = 0.1f)
    val patientInitial = appointment.displayPatientName.firstOrNull()?.uppercase() ?: "P"

    Surface(
        onClick = onClick,
        shape = RoundedCornerShape(14.dp),
        color = SurfaceWhite,
        border = BorderStroke(1.dp, BorderSlate),
        shadowElevation = 1.dp,
        modifier = Modifier.fillMaxWidth()
    ) {
        Column(modifier = Modifier.padding(14.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    Box(
                        modifier = Modifier
                            .size(36.dp)
                            .clip(CircleShape)
                            .background(PrimaryBlue.copy(alpha = 0.12f)),
                        contentAlignment = Alignment.Center
                    ) {
                        Text(
                            text = patientInitial,
                            fontWeight = FontWeight.Bold,
                            fontSize = 14.sp,
                            color = PrimaryBlue
                        )
                    }

                    Column {
                        Text(
                            text = appointment.displayPatientName,
                            fontSize = 14.sp,
                            fontWeight = FontWeight.Bold,
                            color = TextDark
                        )
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(4.dp)
                        ) {
                            Icon(Icons.Default.Schedule, contentDescription = null, tint = TextMuted, modifier = Modifier.size(12.dp))
                            Text(
                                text = "${appointment.displayDate} • ${appointment.time ?: "Scheduled"}",
                                fontSize = 11.sp,
                                color = TextMuted
                            )
                        }
                    }
                }

                // Status Badge
                Surface(
                    shape = RoundedCornerShape(6.dp),
                    color = statusBg
                ) {
                    Text(
                        text = appointment.status?.replaceFirstChar { it.uppercase() } ?: "Pending",
                        fontSize = 11.sp,
                        fontWeight = FontWeight.Bold,
                        color = statusColor,
                        modifier = Modifier.padding(horizontal = 8.dp, vertical = 3.dp)
                    )
                }
            }

            Spacer(modifier = Modifier.height(10.dp))

            // Modality & Type Row
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                if (appointment.isTelehealth) {
                    Surface(
                        shape = RoundedCornerShape(6.dp),
                        color = Tone.violetContainer
                    ) {
                        Row(
                            modifier = Modifier.padding(horizontal = 7.dp, vertical = 3.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(4.dp)
                        ) {
                            Icon(Icons.Default.Videocam, contentDescription = null, tint = PurpleIcon, modifier = Modifier.size(12.dp))
                            Text("Telehealth", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = PurpleIcon)
                        }
                    }
                }

                Surface(
                    shape = RoundedCornerShape(6.dp),
                    color = BackgroundLight,
                    border = BorderStroke(1.dp, BorderSlate)
                ) {
                    Text(
                        text = appointment.type ?: "Consultation",
                        fontSize = 11.sp,
                        fontWeight = FontWeight.Medium,
                        color = TextDark,
                        modifier = Modifier.padding(horizontal = 8.dp, vertical = 3.dp)
                    )
                }

                if (!appointment.reason.isNullOrBlank()) {
                    Text(
                        text = appointment.reason,
                        fontSize = 11.sp,
                        color = TextMuted,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                        modifier = Modifier.weight(1f)
                    )
                }
            }

            // Action Buttons for Pending Appointments
            if (appointment.isPending && (onApprove != null || onDecline != null)) {
                Spacer(modifier = Modifier.height(12.dp))
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    if (onDecline != null) {
                        OutlinedButton(
                            onClick = onDecline,
                            modifier = Modifier.weight(1f),
                            shape = RoundedCornerShape(8.dp),
                            colors = ButtonDefaults.outlinedButtonColors(contentColor = DangerRed),
                            border = BorderStroke(1.dp, DangerRed.copy(alpha = 0.5f)),
                            contentPadding = PaddingValues(vertical = 8.dp)
                        ) {
                            Icon(Icons.Default.Close, contentDescription = null, modifier = Modifier.size(14.dp))
                            Spacer(modifier = Modifier.width(4.dp))
                            Text("Decline", fontSize = 12.sp, fontWeight = FontWeight.Bold)
                        }
                    }

                    if (onApprove != null) {
                        Button(
                            onClick = onApprove,
                            modifier = Modifier.weight(1f),
                            shape = RoundedCornerShape(8.dp),
                            colors = ButtonDefaults.buttonColors(containerColor = SuccessGreen),
                            contentPadding = PaddingValues(vertical = 8.dp)
                        ) {
                            Icon(Icons.Default.Check, contentDescription = null, modifier = Modifier.size(14.dp))
                            Spacer(modifier = Modifier.width(4.dp))
                            Text("Approve", fontSize = 12.sp, fontWeight = FontWeight.Bold)
                        }
                    }
                }
            }
        }
    }
}

// --- Appointment Details Dialog ---

@Composable
private fun AppointmentDetailsDialog(
    appointment: Appointment,
    onDismiss: () -> Unit,
    onApprove: () -> Unit,
    onDecline: () -> Unit
) {
    Dialog(onDismissRequest = onDismiss) {
        Surface(
            shape = RoundedCornerShape(16.dp),
            color = SurfaceWhite,
            modifier = Modifier
                .fillMaxWidth()
                .padding(vertical = 16.dp)
        ) {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(20.dp),
                verticalArrangement = Arrangement.spacedBy(14.dp)
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.SpaceBetween
                ) {
                    Text("Appointment Details", fontSize = 17.sp, fontWeight = FontWeight.Bold, color = TextDark)
                    IconButton(onClick = onDismiss, modifier = Modifier.size(28.dp)) {
                        Icon(Icons.Default.Close, contentDescription = "Close", tint = TextMuted)
                    }
                }

                HorizontalDivider(color = BorderSlate)

                SchedulingDetailRow(label = "Patient", value = appointment.displayPatientName)
                SchedulingDetailRow(label = "Date", value = appointment.displayDate)
                SchedulingDetailRow(label = "Time", value = appointment.time ?: "Not specified")
                SchedulingDetailRow(label = "Type", value = appointment.type ?: "Consultation")
                SchedulingDetailRow(label = "Status", value = appointment.status?.replaceFirstChar { it.uppercase() } ?: "Pending")

                if (!appointment.reason.isNullOrBlank()) {
                    SchedulingDetailRow(label = "Chief Complaint", value = appointment.reason)
                }

                if (!appointment.notes.isNullOrBlank()) {
                    SchedulingDetailRow(label = "Notes", value = appointment.notes)
                }

                if (appointment.isPending) {
                    Spacer(modifier = Modifier.height(4.dp))
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        OutlinedButton(
                            onClick = onDecline,
                            modifier = Modifier.weight(1f),
                            shape = RoundedCornerShape(8.dp),
                            colors = ButtonDefaults.outlinedButtonColors(contentColor = DangerRed),
                            border = BorderStroke(1.dp, DangerRed.copy(alpha = 0.5f))
                        ) {
                            Text("Decline", fontWeight = FontWeight.Bold)
                        }

                        Button(
                            onClick = onApprove,
                            modifier = Modifier.weight(1f),
                            shape = RoundedCornerShape(8.dp),
                            colors = ButtonDefaults.buttonColors(containerColor = SuccessGreen)
                        ) {
                            Text("Approve", fontWeight = FontWeight.Bold)
                        }
                    }
                } else {
                    Button(
                        onClick = onDismiss,
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(8.dp),
                        colors = ButtonDefaults.buttonColors(containerColor = PrimaryBlue)
                    ) {
                        Text("Close", fontWeight = FontWeight.Bold)
                    }
                }
            }
        }
    }
}

@Composable
private fun SchedulingDetailRow(label: String, value: String) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.Top
    ) {
        Text(text = label, fontSize = 13.sp, color = TextMuted, modifier = Modifier.weight(1f))
        Text(
            text = value,
            fontSize = 13.sp,
            fontWeight = FontWeight.SemiBold,
            color = TextDark,
            textAlign = TextAlign.End,
            modifier = Modifier.weight(1.5f)
        )
    }
}
