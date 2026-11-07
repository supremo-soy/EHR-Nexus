package com.example.ehrnexus.ui.screens.doctor

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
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
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import com.example.ehrnexus.data.api.RetrofitClient
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.*
import com.example.ehrnexus.ui.components.*
import com.example.ehrnexus.ui.state.DoctorDirectoryState
import com.example.ehrnexus.ui.state.DoctorSchedulingState
import com.example.ehrnexus.ui.theme.*
import java.net.URLEncoder
import java.nio.charset.StandardCharsets

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun SchedulingScreen(
    onBack: () -> Unit = {},
    onNavigate: (String) -> Unit = {},
    onLogout: () -> Unit = {}
) {
    val store = doctorStore() ?: return
    val context = LocalContext.current
    val currentDoctorId = store.getUserId()
    val model = doctorModel(store, "scheduling") {
        DoctorSchedulingState(store, RetrofitClient.getInstance(context).getApiService())
    }
    val directory = doctorModel(store, "booking-patients") {
        DoctorDirectoryState(store, RetrofitClient.getInstance(context).getApiService())
    }
    if (!model.current() || !directory.current()) return

    val page by model.pager.pages.collectAsState()
    val patients by directory.pager.pages.collectAsState()

    var activeDetailAppointment by remember { mutableStateOf<PresentedAppointment?>(null) }
    var showRescheduleDialog by remember { mutableStateOf(false) }
    var showNewBookingDialog by remember { mutableStateOf(false) }
    var showDatePickerDialog by remember { mutableStateOf(false) }
    var showPendingRequestsSheet by remember { mutableStateOf(false) }

    LaunchedEffect(model) { model.start() }
    DoctorReadLifecycle(model, { model.pause(); directory.pause() }, { model.refresh() })

    // Normalize all loaded appointments
    val presentedList = remember(page.items) {
        page.items.map { SchedulingPresentation.presentAppointment(it) }
    }

    val today = SchedulingPresentation.clinicToday()
    val periodDaysList = remember(model.day, model.view) {
        SchedulingPresentation.periodDays(model.day, model.view)
    }
    val metrics = remember(presentedList, periodDaysList) {
        SchedulingPresentation.periodMetrics(presentedList, periodDaysList)
    }

    // Filtered list according to current period and filters
    val filteredList = remember(presentedList, model.view, model.day, model.undatedOnly, model.search, model.statusFilter) {
        SchedulingPresentation.filterAndSortAppointments(
            rows = presentedList,
            view = model.view,
            day = model.day,
            undatedOnly = model.undatedOnly,
            query = model.search,
            statusFilter = model.statusFilter
        )
    }

    // Pending requests across all loaded dates
    val allPending = remember(presentedList) {
        presentedList.filter { it.statusKey == "pending" }
    }
    val filteredPending = remember(allPending, model.requestSearch) {
        val q = model.requestSearch.trim().lowercase()
        if (q.isEmpty()) allPending else allPending.filter { it.searchContent.contains(q) }
    }

    val undatedCount = remember(presentedList) {
        presentedList.count { it.dateKey.isBlank() }
    }

    val calendarDayList = remember(model.day, model.view) {
        SchedulingPresentation.calendarDays(model.day, model.view)
    }

    // Pagination for agenda (6 items per page)
    val maxAgendaPage = maxOf(0, (filteredList.size + 5) / 6 - 1)
    val currentAgendaPage = minOf(model.agendaPage, maxAgendaPage)
    val pagedAgenda = remember(filteredList, currentAgendaPage) {
        filteredList.drop(currentAgendaPage * 6).take(6)
    }

    // Pagination for pending requests inbox (6 items per page)
    val maxInboxPage = maxOf(0, (filteredPending.size + 5) / 6 - 1)
    val currentInboxPage = minOf(model.inboxPage, maxInboxPage)
    val pagedPending = remember(filteredPending, currentInboxPage) {
        filteredPending.drop(currentInboxPage * 6).take(6)
    }

    Scaffold(
        topBar = {
            NativeAppBar(
                title = "Appointments",
                onBack = onBack,
                onRefresh = { model.refresh() },
                actions = {
                    FilledTonalButton(
                        onClick = {
                            model.openNewBooking()
                            showNewBookingDialog = true
                        },
                        modifier = Modifier.padding(end = 8.dp),
                        contentPadding = PaddingValues(horizontal = 12.dp, vertical = 6.dp)
                    ) {
                        Icon(Icons.Default.Add, contentDescription = null, modifier = Modifier.size(16.dp))
                        Spacer(Modifier.width(4.dp))
                        Text("Book", fontSize = 13.sp, fontWeight = FontWeight.SemiBold)
                    }
                }
            )
        }
    ) { padding ->
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding),
            contentPadding = PaddingValues(16.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp)
        ) {
            // Header / Intro
            item {
                CarePageIntro(
                    eyebrow = "Your clinic schedule",
                    title = "Appointments",
                    description = "Plan your day, review requests, and manage upcoming patient visits.",
                    icon = Icons.Default.CalendarToday
                )
            }

            // Retained Command Recovery Banner
            if (model.pending != null) {
                item {
                    DoctorCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Text(
                                "Retained Booking Command",
                                style = MaterialTheme.typography.titleMedium,
                                fontWeight = FontWeight.Bold,
                                color = MaterialTheme.colorScheme.primary
                            )
                            Text(
                                "A submitted booking command is retained securely. Check the server state before creating a replacement.",
                                style = MaterialTheme.typography.bodySmall
                            )
                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                Button(onClick = { model.checkPending() }, enabled = !model.busy) {
                                    Text("Check saved booking")
                                }
                                OutlinedButton(onClick = { model.create() }, enabled = !model.busy && !model.recoveryError) {
                                    Text("Retry booking")
                                }
                                if (model.knownRejected) {
                                    TextButton(onClick = { model.releaseRejected() }, enabled = !model.busy) {
                                        Text("Release rejected")
                                    }
                                }
                            }
                        }
                    }
                }
            }

            // Summary Metric Cards
            item {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    AppointmentMetricCard(
                        title = "Total",
                        count = metrics.total,
                        icon = Icons.Default.CalendarToday,
                        color = MaterialTheme.colorScheme.primary,
                        modifier = Modifier.weight(1f)
                    )
                    AppointmentMetricCard(
                        title = "Confirmed",
                        count = metrics.confirmed,
                        icon = Icons.Default.CheckCircle,
                        color = Color(0xFF10B981),
                        modifier = Modifier.weight(1f)
                    )
                    AppointmentMetricCard(
                        title = "Pending",
                        count = metrics.pending,
                        icon = Icons.Default.Schedule,
                        color = Color(0xFFF59E0B),
                        modifier = Modifier.weight(1f)
                    )
                    AppointmentMetricCard(
                        title = "Done",
                        count = metrics.completed,
                        icon = Icons.Default.FactCheck,
                        color = Color(0xFF8B5CF6),
                        modifier = Modifier.weight(1f)
                    )
                }
            }

            // Calendar Navigation Panel
            item {
                DoctorCard(Modifier.fillMaxWidth()) {
                    Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                        // View Switcher: Daily, Weekly, Monthly
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .clip(RoundedCornerShape(10.dp))
                                .background(MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f))
                                .padding(3.dp),
                            horizontalArrangement = Arrangement.SpaceBetween
                        ) {
                            listOf("daily" to "Daily", "weekly" to "Weekly", "monthly" to "Monthly").forEach { (viewKey, label) ->
                                val active = model.view == viewKey && !model.undatedOnly
                                Box(
                                    modifier = Modifier
                                        .weight(1f)
                                        .clip(RoundedCornerShape(8.dp))
                                        .background(if (active) MaterialTheme.colorScheme.primary else Color.Transparent)
                                        .clickable { model.setCalendarView(viewKey) }
                                        .padding(vertical = 8.dp),
                                    contentAlignment = Alignment.Center
                                ) {
                                    Text(
                                        text = label,
                                        fontSize = 12.sp,
                                        fontWeight = if (active) FontWeight.Bold else FontWeight.Medium,
                                        color = if (active) MaterialTheme.colorScheme.onPrimary else MaterialTheme.colorScheme.onSurfaceVariant
                                    )
                                }
                            }
                        }

                        // Period Navigation & Today
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Row(horizontalArrangement = Arrangement.spacedBy(4.dp), verticalAlignment = Alignment.CenterVertically) {
                                IconButton(
                                    onClick = { model.movePeriodBy(-1) },
                                    modifier = Modifier.size(36.dp)
                                ) {
                                    Icon(Icons.Default.ChevronLeft, contentDescription = "Previous period")
                                }
                                OutlinedButton(
                                    onClick = { model.goToToday() },
                                    contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp),
                                    modifier = Modifier.height(34.dp)
                                ) {
                                    Text("Today", fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
                                }
                                IconButton(
                                    onClick = { model.movePeriodBy(1) },
                                    modifier = Modifier.size(36.dp)
                                ) {
                                    Icon(Icons.Default.ChevronRight, contentDescription = "Next period")
                                }
                            }

                            // Direct Date Picker trigger
                            OutlinedButton(
                                onClick = { showDatePickerDialog = true },
                                contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp),
                                modifier = Modifier.height(34.dp)
                            ) {
                                Icon(Icons.Default.DateRange, contentDescription = null, modifier = Modifier.size(15.dp))
                                Spacer(Modifier.width(4.dp))
                                Text("Go to date", fontSize = 12.sp)
                            }
                        }

                        // Period Title Header
                        Column {
                            Text(
                                text = if (model.undatedOnly) "Date needs scheduling review" else SchedulingPresentation.periodLabel(model.day, model.view),
                                style = MaterialTheme.typography.titleMedium,
                                fontWeight = FontWeight.Bold
                            )
                            Text(
                                text = "Asia/Manila · ${filteredList.size} ${if (filteredList.size == 1) "appointment" else "appointments"}${if (model.search.isNotBlank() || model.statusFilter != "all") " matching filters" else ""}",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }

                        // Search and Filter Row
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.spacedBy(8.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            OutlinedTextField(
                                value = model.search,
                                onValueChange = {
                                    model.search = it
                                    model.agendaPage = 0
                                },
                                placeholder = { Text("Search patient, reason...", fontSize = 13.sp) },
                                leadingIcon = { Icon(Icons.Default.Search, contentDescription = null, modifier = Modifier.size(18.dp)) },
                                singleLine = true,
                                modifier = Modifier.weight(1f),
                                shape = RoundedCornerShape(10.dp)
                            )

                            // Status Dropdown
                            var statusMenuOpen by remember { mutableStateOf(false) }
                            Box {
                                OutlinedButton(
                                    onClick = { statusMenuOpen = true },
                                    shape = RoundedCornerShape(10.dp),
                                    modifier = Modifier.height(52.dp)
                                ) {
                                    Text(
                                        text = if (model.statusFilter == "all") "All" else (SchedulingPresentation.scheduleStatuses[model.statusFilter] ?: model.statusFilter),
                                        fontSize = 12.sp,
                                        fontWeight = FontWeight.SemiBold
                                    )
                                    Icon(Icons.Default.ArrowDropDown, contentDescription = null)
                                }
                                DropdownMenu(
                                    expanded = statusMenuOpen,
                                    onDismissRequest = { statusMenuOpen = false }
                                ) {
                                    DropdownMenuItem(
                                        text = { Text("All statuses") },
                                        onClick = {
                                            model.statusFilter = "all"
                                            model.agendaPage = 0
                                            statusMenuOpen = false
                                        }
                                    )
                                    SchedulingPresentation.scheduleStatuses.forEach { (key, label) ->
                                        DropdownMenuItem(
                                            text = { Text(label) },
                                            onClick = {
                                                model.statusFilter = key
                                                model.agendaPage = 0
                                                statusMenuOpen = false
                                            }
                                        )
                                    }
                                }
                            }
                        }

                        // Filter clear and Undated count actions
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            if (undatedCount > 0) {
                                TextButton(
                                    onClick = { model.toggleUndated() },
                                    contentPadding = PaddingValues(0.dp)
                                ) {
                                    Text(
                                        text = "Date not recorded ($undatedCount)",
                                        fontSize = 12.sp,
                                        color = if (model.undatedOnly) MaterialTheme.colorScheme.primary else Color(0xFFD97706),
                                        fontWeight = FontWeight.SemiBold
                                    )
                                }
                            } else {
                                Spacer(Modifier.width(1.dp))
                            }

                            if (model.search.isNotBlank() || model.statusFilter != "all" || model.undatedOnly) {
                                TextButton(
                                    onClick = {
                                        model.clearFilters()
                                        model.undatedOnly = false
                                    },
                                    contentPadding = PaddingValues(0.dp)
                                ) {
                                    Icon(Icons.Default.Close, contentDescription = null, modifier = Modifier.size(14.dp))
                                    Spacer(Modifier.width(2.dp))
                                    Text("Clear filters", fontSize = 12.sp)
                                }
                            }
                        }
                    }
                }
            }

            // Pending Requests Drawer / Strip
            item {
                DoctorCard(Modifier.fillMaxWidth()) {
                    Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Row(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalAlignment = Alignment.CenterVertically) {
                                Icon(Icons.Default.Schedule, contentDescription = null, tint = Color(0xFFF59E0B), modifier = Modifier.size(18.dp))
                                Text("Pending requests", style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                            }
                            Badge(containerColor = Color(0xFFFEF3C7), contentColor = Color(0xFF92400E)) {
                                Text("${allPending.size} pending", fontSize = 11.sp, fontWeight = FontWeight.Bold, modifier = Modifier.padding(horizontal = 4.dp))
                            }
                        }
                        Text("Across all loaded dates.", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

                        if (allPending.isNotEmpty()) {
                            OutlinedButton(
                                onClick = { showPendingRequestsSheet = true },
                                modifier = Modifier.fillMaxWidth(),
                                shape = RoundedCornerShape(8.dp)
                            ) {
                                Text("Open pending request triage (${allPending.size})", fontSize = 12.sp)
                            }
                        } else {
                            Text("No pending requests awaiting approval.", fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                }
            }

            // Main Calendar View / Agenda
            if (model.view == "daily" || model.undatedOnly) {
                // Daily Agenda List
                if (pagedAgenda.isEmpty()) {
                    item {
                        DoctorCard(Modifier.fillMaxWidth()) {
                            Column(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .padding(28.dp),
                                horizontalAlignment = Alignment.CenterHorizontally,
                                verticalArrangement = Arrangement.spacedBy(8.dp)
                            ) {
                                Icon(Icons.Default.EventBusy, contentDescription = null, modifier = Modifier.size(36.dp), tint = MaterialTheme.colorScheme.primary)
                                Text(
                                    if (model.search.isNotBlank() || model.statusFilter != "all") "No appointments match these filters" else "No appointments scheduled",
                                    fontWeight = FontWeight.Bold
                                )
                                Text(
                                    if (model.search.isNotBlank() || model.statusFilter != "all") "Try another name or clear your filters." else "Choose another date or book a new appointment.",
                                    fontSize = 12.sp,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                                Button(
                                    onClick = {
                                        if (model.search.isNotBlank() || model.statusFilter != "all") {
                                            model.clearFilters()
                                        } else {
                                            model.openNewBooking()
                                            showNewBookingDialog = true
                                        }
                                    },
                                    modifier = Modifier.padding(top = 8.dp)
                                ) {
                                    Text(if (model.search.isNotBlank() || model.statusFilter != "all") "Clear filters" else "Book appointment")
                                }
                            }
                        }
                    }
                } else {
                    items(pagedAgenda, key = { it.id }) { row ->
                        AppointmentAgendaCard(
                            row = row,
                            canEdit = SchedulingPresentation.canEdit(row, currentDoctorId),
                            canStart = SchedulingPresentation.canStart(row, currentDoctorId, today),
                            onDetails = { activeDetailAppointment = row },
                            onStartConsultation = {
                                val patientNameEncoded = URLEncoder.encode(row.patientLabel, StandardCharsets.UTF_8.toString())
                                onNavigate("consultation/${row.patientId}/$patientNameEncoded?appointmentId=${row.id}")
                            }
                        )
                    }

                    // 6-item Pagination Controls
                    if (filteredList.size > 6) {
                        item {
                            Row(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .padding(vertical = 4.dp),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Text(
                                    text = "${currentAgendaPage * 6 + 1}–${minOf(filteredList.size, currentAgendaPage * 6 + 6)} of ${filteredList.size}",
                                    fontSize = 12.sp,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    OutlinedButton(
                                        onClick = { model.agendaPage = maxOf(0, currentAgendaPage - 1) },
                                        enabled = currentAgendaPage > 0,
                                        contentPadding = PaddingValues(horizontal = 12.dp, vertical = 4.dp),
                                        modifier = Modifier.height(34.dp)
                                    ) {
                                        Icon(Icons.Default.ChevronLeft, contentDescription = null, modifier = Modifier.size(16.dp))
                                        Text("Prev", fontSize = 12.sp)
                                    }
                                    OutlinedButton(
                                        onClick = { model.agendaPage = minOf(maxAgendaPage, currentAgendaPage + 1) },
                                        enabled = currentAgendaPage < maxAgendaPage,
                                        contentPadding = PaddingValues(horizontal = 12.dp, vertical = 4.dp),
                                        modifier = Modifier.height(34.dp)
                                    ) {
                                        Text("Next", fontSize = 12.sp)
                                        Icon(Icons.Default.ChevronRight, contentDescription = null, modifier = Modifier.size(16.dp))
                                    }
                                }
                            }
                        }
                    }
                }
            } else {
                // Weekly / Monthly Calendar View
                item {
                    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        calendarDayList.chunked(7).forEach { weekDays ->
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.spacedBy(4.dp)
                            ) {
                                weekDays.forEach { dateKey ->
                                    val dayAppointments = presentedList.filter { it.dateKey == dateKey }
                                    val isCurrentDay = dateKey == today
                                    val isSelectedDay = dateKey == model.day
                                    val isOutsideMonth = model.view == "monthly" && dateKey.take(7) != model.day.take(7)

                                    Box(
                                        modifier = Modifier
                                            .weight(1f)
                                            .heightIn(min = 60.dp)
                                            .clip(RoundedCornerShape(8.dp))
                                            .background(
                                                when {
                                                    isSelectedDay -> MaterialTheme.colorScheme.primaryContainer.copy(alpha = 0.4f)
                                                    isOutsideMonth -> MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.2f)
                                                    else -> MaterialTheme.colorScheme.surface
                                                }
                                            )
                                            .border(
                                                width = 1.dp,
                                                color = if (isSelectedDay) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.5f),
                                                shape = RoundedCornerShape(8.dp)
                                            )
                                            .clickable {
                                                model.selectDate(dateKey)
                                            }
                                            .padding(4.dp)
                                    ) {
                                        Column(
                                            modifier = Modifier.fillMaxSize(),
                                            horizontalAlignment = Alignment.CenterHorizontally,
                                            verticalArrangement = Arrangement.SpaceBetween
                                        ) {
                                            Box(
                                                modifier = Modifier
                                                    .size(24.dp)
                                                    .clip(CircleShape)
                                                    .background(if (isCurrentDay) MaterialTheme.colorScheme.primary else Color.Transparent),
                                                contentAlignment = Alignment.Center
                                            ) {
                                                Text(
                                                    text = dateKey.takeLast(2).toIntOrNull()?.toString() ?: "",
                                                    fontSize = 11.sp,
                                                    fontWeight = if (isCurrentDay) FontWeight.Bold else FontWeight.Medium,
                                                    color = if (isCurrentDay) MaterialTheme.colorScheme.onPrimary else if (isOutsideMonth) MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.5f) else MaterialTheme.colorScheme.onSurface
                                                )
                                            }

                                            if (dayAppointments.isNotEmpty()) {
                                                Badge(
                                                    containerColor = MaterialTheme.colorScheme.primary.copy(alpha = 0.2f),
                                                    contentColor = MaterialTheme.colorScheme.primary
                                                ) {
                                                    Text("${dayAppointments.size}", fontSize = 10.sp, fontWeight = FontWeight.Bold)
                                                }
                                            } else {
                                                Spacer(Modifier.height(14.dp))
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }

            // Server-side Continuation / Load More
            item {
                DoctorCard(Modifier.fillMaxWidth()) {
                    Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        Text(
                            text = "Loaded ${page.loadedCount} bookings for this scope. ${if (page.hasMore) "More records remain on server." else "All records loaded."}",
                            fontSize = 12.sp,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                        if (page.hasMore || page.error != null) {
                            Button(
                                onClick = { model.more() },
                                enabled = !page.busy,
                                modifier = Modifier.fillMaxWidth()
                            ) {
                                if (page.busy) {
                                    CircularProgressIndicator(modifier = Modifier.size(16.dp), color = MaterialTheme.colorScheme.onPrimary, strokeWidth = 2.dp)
                                    Spacer(Modifier.width(6.dp))
                                    Text("Loading more...")
                                } else {
                                    Text(if (page.error != null) "Retry loading more" else "Load more records from server")
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    // Appointment Details Modal
    activeDetailAppointment?.let { appointment ->
        DoctorAppointmentDetailsDialog(
            appointment = appointment,
            canEdit = SchedulingPresentation.canEdit(appointment, currentDoctorId),
            canStart = SchedulingPresentation.canStart(appointment, currentDoctorId, today),
            onDismiss = { activeDetailAppointment = null },
            onStartConsultation = {
                activeDetailAppointment = null
                val encodedName = URLEncoder.encode(appointment.patientLabel, StandardCharsets.UTF_8.toString())
                onNavigate("consultation/${appointment.patientId}/$encodedName?appointmentId=${appointment.id}")
            },
            onOpenPatientChart = {
                activeDetailAppointment = null
                appointment.patientId?.let { pid -> onNavigate("patient_chart/${android.net.Uri.encode(pid)}") }
            },
            onReschedule = {
                model.openRescheduleOrApprove(appointment.raw, "edit")
                showRescheduleDialog = true
            },
            onApprove = {
                model.openRescheduleOrApprove(appointment.raw, "approve")
                showRescheduleDialog = true
            },
            onDeclineOrCancel = { action ->
                model.confirmationAction = Pair(appointment.raw, action)
            }
        )
    }

    // Reschedule & Approve Modal
    if (showRescheduleDialog && model.selected != null) {
        DoctorScheduleAppointmentModal(
            model = model,
            onDismiss = {
                showRescheduleDialog = false
                model.closeModals()
            },
            onSaved = {
                showRescheduleDialog = false
                model.closeModals()
            }
        )
    }

    // Decline / Cancel Confirmation Dialog
    model.confirmationAction?.let { (rawAppt, action) ->
        val pres = SchedulingPresentation.presentAppointment(rawAppt)
        AlertDialog(
            onDismissRequest = { if (!model.busy) model.confirmationAction = null },
            title = { Text(if (action == "declined") "Decline this request?" else "Cancel this appointment?") },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text(pres.patientLabel, fontWeight = FontWeight.Bold)
                    Text("${SchedulingPresentation.displayAppointmentDate(pres.dateKey)} · ${pres.timeLabel}", fontSize = 13.sp)
                    Text(
                        "This booking will be closed and its reserved time released. The appointment remains in the records.",
                        fontSize = 12.sp,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    if (model.actionError != null) {
                        Text(
                            model.actionError.orEmpty(),
                            color = MaterialTheme.colorScheme.error,
                            fontSize = 12.sp
                        )
                    }
                }
            },
            confirmButton = {
                Button(
                    onClick = { model.submitDeclineOrCancel() },
                    colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.error),
                    enabled = !model.busy && !model.uncertain
                ) {
                    Text(if (model.busy) "Saving..." else if (action == "declined") "Confirm decline" else "Confirm cancellation")
                }
            },
            dismissButton = {
                OutlinedButton(
                    onClick = { model.confirmationAction = null },
                    enabled = !model.busy
                ) {
                    Text("Keep appointment")
                }
            }
        )
    }

    // New Booking Flow
    if (showNewBookingDialog) {
        DoctorNewAppointmentDialog(
            model = model,
            directory = directory,
            onDismiss = {
                showNewBookingDialog = false
                model.closeModals()
            },
            onCreated = {
                model.confirmed?.date?.let { bookedDate ->
                    val cleanDate = SchedulingPresentation.appointmentDate(bookedDate)
                    if (cleanDate.isNotBlank()) {
                        model.selectDate(cleanDate)
                    }
                }
                showNewBookingDialog = false
                model.closeModals()
            }
        )
    }

    // Quick Date Picker Dialog
    if (showDatePickerDialog) {
        var inputDate by remember { mutableStateOf(model.day) }
        AlertDialog(
            onDismissRequest = { showDatePickerDialog = false },
            title = { Text("Go to clinic date") },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedTextField(
                        value = inputDate,
                        onValueChange = { inputDate = it },
                        label = { Text("Date (YYYY-MM-DD)") },
                        placeholder = { Text("e.g. 2026-10-31") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth()
                    )
                    Text("Asia/Manila clinic date.", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            },
            confirmButton = {
                Button(
                    onClick = {
                        model.selectDate(inputDate)
                        showDatePickerDialog = false
                    },
                    enabled = SchedulingPresentation.appointmentDate(inputDate).isNotBlank()
                ) {
                    Text("Go")
                }
            },
            dismissButton = {
                TextButton(onClick = { showDatePickerDialog = false }) {
                    Text("Cancel")
                }
            }
        )
    }

    // Pending Requests Triage Sheet / Dialog
    if (showPendingRequestsSheet) {
        Dialog(
            onDismissRequest = { showPendingRequestsSheet = false },
            properties = DialogProperties(usePlatformDefaultWidth = false)
        ) {
            Surface(
                modifier = Modifier.fillMaxSize(),
                color = MaterialTheme.colorScheme.surface
            ) {
                Scaffold(
                    topBar = {
                        NativeAppBar(
                            title = "Pending requests triage",
                            onBack = { showPendingRequestsSheet = false }
                        )
                    }
                ) { pad ->
                    Column(
                        modifier = Modifier
                            .fillMaxSize()
                            .padding(pad)
                            .padding(16.dp),
                        verticalArrangement = Arrangement.spacedBy(12.dp)
                    ) {
                        OutlinedTextField(
                            value = model.requestSearch,
                            onValueChange = {
                                model.requestSearch = it
                                model.inboxPage = 0
                            },
                            placeholder = { Text("Find a pending request...") },
                            leadingIcon = { Icon(Icons.Default.Search, contentDescription = null) },
                            singleLine = true,
                            modifier = Modifier.fillMaxWidth()
                        )

                        if (pagedPending.isEmpty()) {
                            Box(Modifier.weight(1f).fillMaxWidth(), contentAlignment = Alignment.Center) {
                                Text("No pending requests match.", color = MaterialTheme.colorScheme.onSurfaceVariant)
                            }
                        } else {
                            LazyColumn(
                                modifier = Modifier.weight(1f),
                                verticalArrangement = Arrangement.spacedBy(10.dp)
                            ) {
                                items(pagedPending, key = { it.id }) { row ->
                                    DoctorCard(Modifier.fillMaxWidth()) {
                                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                                Text(row.patientLabel, fontWeight = FontWeight.Bold, style = MaterialTheme.typography.titleMedium)
                                                AppointmentStatusChip(row.statusKey, row.statusLabel)
                                            }
                                            Text("${SchedulingPresentation.displayAppointmentDate(row.dateKey)} · ${row.timeLabel}", fontSize = 12.sp)
                                            Text("Visit type: ${row.typeLabel}", fontSize = 12.sp)
                                            if (row.unassigned) {
                                                Text("Doctor assignment needed", fontSize = 11.sp, color = Color(0xFFD97706), fontWeight = FontWeight.SemiBold)
                                            }
                                            if (row.dateKey.isNotBlank() && row.dateKey < today) {
                                                Text("Requested date has passed", fontSize = 11.sp, color = Color(0xFFD97706), fontWeight = FontWeight.SemiBold)
                                            }
                                            Row(
                                                modifier = Modifier.fillMaxWidth().padding(top = 4.dp),
                                                horizontalArrangement = Arrangement.spacedBy(8.dp)
                                            ) {
                                                OutlinedButton(
                                                    onClick = {
                                                        showPendingRequestsSheet = false
                                                        activeDetailAppointment = row
                                                    },
                                                    modifier = Modifier.weight(1f)
                                                ) {
                                                    Text("Details", fontSize = 12.sp)
                                                }
                                                if (SchedulingPresentation.canEdit(row, currentDoctorId)) {
                                                    Button(
                                                        onClick = {
                                                            showPendingRequestsSheet = false
                                                            model.openRescheduleOrApprove(row.raw, "approve")
                                                            showRescheduleDialog = true
                                                        },
                                                        modifier = Modifier.weight(1.3f)
                                                    ) {
                                                        Text(if (row.unassigned) "Assign & approve" else "Review & approve", fontSize = 12.sp)
                                                    }
                                                }
                                            }
                                        }
                                    }
                                }
                            }

                            // Pagination for pending requests
                            if (filteredPending.size > 6) {
                                Row(
                                    modifier = Modifier.fillMaxWidth(),
                                    horizontalArrangement = Arrangement.SpaceBetween,
                                    verticalAlignment = Alignment.CenterVertically
                                ) {
                                    Text(
                                        "${currentInboxPage * 6 + 1}–${minOf(filteredPending.size, currentInboxPage * 6 + 6)} of ${filteredPending.size}",
                                        fontSize = 12.sp,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant
                                    )
                                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                        OutlinedButton(
                                            onClick = { model.inboxPage = maxOf(0, currentInboxPage - 1) },
                                            enabled = currentInboxPage > 0
                                        ) {
                                            Text("Prev")
                                        }
                                        OutlinedButton(
                                            onClick = { model.inboxPage = minOf(maxInboxPage, currentInboxPage + 1) },
                                            enabled = currentInboxPage < maxInboxPage
                                        ) {
                                            Text("Next")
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
}

@Composable
private fun AppointmentMetricCard(
    title: String,
    count: Int,
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    color: Color,
    modifier: Modifier = Modifier
) {
    DoctorCard(modifier = modifier) {
        Column(
            modifier = Modifier.padding(10.dp),
            verticalArrangement = Arrangement.spacedBy(4.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(title, fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Icon(icon, contentDescription = null, tint = color, modifier = Modifier.size(15.dp))
            }
            Text(
                text = count.toString(),
                fontSize = 18.sp,
                fontWeight = FontWeight.Bold,
                color = MaterialTheme.colorScheme.onSurface
            )
        }
    }
}

@Composable
private fun AppointmentAgendaCard(
    row: PresentedAppointment,
    canEdit: Boolean,
    canStart: Boolean,
    onDetails: () -> Unit,
    onStartConsultation: () -> Unit
) {
    DoctorCard(Modifier.fillMaxWidth()) {
        Column(
            modifier = Modifier.padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.Top
            ) {
                Column(Modifier.weight(1f)) {
                    Text(
                        text = row.patientLabel,
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.Bold,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                    Text(
                        text = "${row.timeLabel} ${if (row.durationMinutes != null) "(${row.durationMinutes} min)" else ""}",
                        style = MaterialTheme.typography.bodySmall,
                        fontWeight = FontWeight.SemiBold,
                        color = MaterialTheme.colorScheme.primary
                    )
                }
                AppointmentStatusChip(row.statusKey, row.statusLabel)
            }

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                Text(
                    text = "Type: ${row.typeLabel}",
                    fontSize = 12.sp,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Text(
                    text = "Doctor: ${if (row.unassigned) "Unassigned" else row.doctorLabel}",
                    fontSize = 12.sp,
                    color = if (row.unassigned) Color(0xFFD97706) else MaterialTheme.colorScheme.onSurfaceVariant
                )
            }

            if (!row.reason.isNullOrBlank()) {
                Text(
                    text = row.reason,
                    fontSize = 12.sp,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }

            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(top = 4.dp),
                horizontalArrangement = Arrangement.End,
                verticalAlignment = Alignment.CenterVertically
            ) {
                OutlinedButton(
                    onClick = onDetails,
                    contentPadding = PaddingValues(horizontal = 12.dp, vertical = 6.dp),
                    modifier = Modifier.height(36.dp)
                ) {
                    Text("Details", fontSize = 12.sp)
                }

                if (canStart) {
                    Spacer(Modifier.width(8.dp))
                    Button(
                        onClick = onStartConsultation,
                        contentPadding = PaddingValues(horizontal = 12.dp, vertical = 6.dp),
                        modifier = Modifier.height(36.dp)
                    ) {
                        Icon(Icons.Default.MedicalServices, contentDescription = null, modifier = Modifier.size(15.dp))
                        Spacer(Modifier.width(4.dp))
                        Text("Start consultation", fontSize = 12.sp)
                    }
                }
            }
        }
    }
}

@Composable
fun AppointmentStatusChip(statusKey: String, statusLabel: String) {
    val (bg, fg) = when (statusKey) {
        "pending" -> Color(0xFFFEF3C7) to Color(0xFF92400E)
        "awaiting_payment" -> Color(0xFFEDE9FE) to Color(0xFF5B21B6)
        "confirmed" -> Color(0xFFDBEAFE) to Color(0xFF1E40AF)
        "completed" -> Color(0xFFD1FAE5) to Color(0xFF065F46)
        "cancelled" -> Color(0xFFF1F5F9) to Color(0xFF475569)
        "declined" -> Color(0xFFFFE4E6) to Color(0xFF9F1239)
        else -> Color(0xFFF1F5F9) to Color(0xFF475569)
    }

    Surface(
        color = bg,
        shape = RoundedCornerShape(12.dp)
    ) {
        Text(
            text = statusLabel,
            color = fg,
            fontSize = 11.sp,
            fontWeight = FontWeight.Bold,
            modifier = Modifier.padding(horizontal = 8.dp, vertical = 3.dp)
        )
    }
}

@Composable
private fun DoctorAppointmentDetailsDialog(
    appointment: PresentedAppointment,
    canEdit: Boolean,
    canStart: Boolean,
    onDismiss: () -> Unit,
    onStartConsultation: () -> Unit,
    onOpenPatientChart: () -> Unit,
    onReschedule: () -> Unit,
    onApprove: () -> Unit,
    onDeclineOrCancel: (String) -> Unit
) {
    Dialog(onDismissRequest = onDismiss) {
        DoctorCard(
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp)
        ) {
            Column(
                modifier = Modifier
                    .padding(18.dp)
                    .verticalScroll(rememberScrollState()),
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.Top
                ) {
                    Column(Modifier.weight(1f)) {
                        Text(appointment.patientLabel, style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                        Text(appointment.typeLabel, fontSize = 13.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    AppointmentStatusChip(appointment.statusKey, appointment.statusLabel)
                }

                HorizontalDivider()

                // Details Grid
                DetailItemRow("Date", SchedulingPresentation.displayAppointmentDate(appointment.dateKey, includeWeekday = true))
                DetailItemRow("Time", "${appointment.timeLabel} · Asia/Manila")
                DetailItemRow("Clinician", if (appointment.unassigned) "Not assigned" else appointment.doctorLabel)
                DetailItemRow("Duration", if (appointment.durationMinutes != null) "${appointment.durationMinutes} minutes" else "Not recorded")
                if (!appointment.clinicName.isNullOrBlank()) {
                    DetailItemRow("Clinic", appointment.clinicName)
                }

                if (!appointment.reason.isNullOrBlank()) {
                    ExpandableNoteSection("Reason for visit", appointment.reason)
                }
                if (!appointment.notes.isNullOrBlank()) {
                    ExpandableNoteSection("Request notes", appointment.notes)
                }
                if (!appointment.symptoms.isNullOrBlank()) {
                    ExpandableNoteSection("Reported symptoms", appointment.symptoms)
                }

                HorizontalDivider()

                // Actions
                if (canEdit) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        if (appointment.statusKey == "pending") {
                            Button(
                                onClick = onApprove,
                                modifier = Modifier.weight(1f),
                                colors = ButtonDefaults.buttonColors(containerColor = Color(0xFF047857))
                            ) {
                                Text("Approve", fontSize = 12.sp)
                            }
                        }
                        OutlinedButton(
                            onClick = onReschedule,
                            modifier = Modifier.weight(1f)
                        ) {
                            Text("Reschedule", fontSize = 12.sp)
                        }
                    }

                    OutlinedButton(
                        onClick = { onDeclineOrCancel(if (appointment.statusKey == "pending") "declined" else "cancelled") },
                        modifier = Modifier.fillMaxWidth(),
                        colors = ButtonDefaults.outlinedButtonColors(contentColor = MaterialTheme.colorScheme.error)
                    ) {
                        Text(if (appointment.statusKey == "pending") "Decline request" else "Cancel appointment", fontSize = 12.sp)
                    }
                }

                if (appointment.patientId != null) {
                    OutlinedButton(
                        onClick = onOpenPatientChart,
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Icon(Icons.Default.Person, contentDescription = null, modifier = Modifier.size(16.dp))
                        Spacer(Modifier.width(6.dp))
                        Text("Open patient record", fontSize = 12.sp)
                    }
                }

                if (canStart) {
                    Button(
                        onClick = onStartConsultation,
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Icon(Icons.Default.MedicalServices, contentDescription = null, modifier = Modifier.size(16.dp))
                        Spacer(Modifier.width(6.dp))
                        Text("Start consultation", fontSize = 12.sp)
                    }
                }

                TextButton(
                    onClick = onDismiss,
                    modifier = Modifier.align(Alignment.End)
                ) {
                    Text("Close")
                }
            }
        }
    }
}

@Composable
private fun DetailItemRow(label: String, value: String) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.Top
    ) {
        Text(label, fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.weight(1f))
        Text(value, fontSize = 12.sp, fontWeight = FontWeight.SemiBold, modifier = Modifier.weight(1.5f), textAlign = androidx.compose.ui.text.style.TextAlign.End)
    }
}

@Composable
private fun ExpandableNoteSection(title: String, content: String) {
    var expanded by remember { mutableStateOf(false) }
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(8.dp))
            .background(MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.3f))
            .clickable { expanded = !expanded }
            .padding(10.dp),
        verticalArrangement = Arrangement.spacedBy(4.dp)
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text(title, fontSize = 12.sp, fontWeight = FontWeight.Bold)
            Icon(if (expanded) Icons.Default.ExpandLess else Icons.Default.ExpandMore, contentDescription = null, modifier = Modifier.size(16.dp))
        }
        if (expanded) {
            Text(content, fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}

@Composable
private fun DoctorScheduleAppointmentModal(
    model: DoctorSchedulingState,
    onDismiss: () -> Unit,
    onSaved: () -> Unit
) {
    val appointment = model.selected ?: return
    val pres = SchedulingPresentation.presentAppointment(appointment)
    val durations = listOf(15, 30, 45, 60, 90, 120)

    LaunchedEffect(model.confirmed) {
        if (model.confirmed != null) {
            onSaved()
        }
    }

    Dialog(onDismissRequest = onDismiss) {
        DoctorCard(
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp)
        ) {
            Column(
                modifier = Modifier
                    .padding(18.dp)
                    .verticalScroll(rememberScrollState()),
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                Text(
                    text = if (model.intent == "approve") {
                        if (appointment.paymentVersion == 1) "Review & approve request" else "Review & confirm request"
                    } else "Reschedule appointment",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.Bold
                )

                Surface(
                    color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.4f),
                    shape = RoundedCornerShape(8.dp),
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Column(Modifier.padding(10.dp)) {
                        Text(pres.patientLabel, fontWeight = FontWeight.Bold, fontSize = 13.sp)
                        Text("Current: ${SchedulingPresentation.displayAppointmentDate(pres.dateKey)} · ${pres.timeLabel}", fontSize = 12.sp)
                        if (pres.unassigned) {
                            Text("Assigning to you upon approval.", fontSize = 11.sp, color = MaterialTheme.colorScheme.primary)
                        }
                    }
                }

                if (model.actionError != null) {
                    Text(model.actionError.orEmpty(), color = MaterialTheme.colorScheme.error, fontSize = 12.sp)
                }

                // Date Input
                OutlinedTextField(
                    value = model.date,
                    onValueChange = {
                        model.date = it
                        model.formChanged()
                    },
                    label = { Text("New appointment date (YYYY-MM-DD)") },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth()
                )

                // Duration Selector
                Column {
                    Text("Duration", fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(4.dp)
                    ) {
                        durations.forEach { dur ->
                            val selected = model.duration == dur.toString()
                            Box(
                                modifier = Modifier
                                    .weight(1f)
                                    .clip(RoundedCornerShape(6.dp))
                                    .background(if (selected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.surfaceVariant)
                                    .clickable {
                                        model.duration = dur.toString()
                                        model.formChanged()
                                    }
                                    .padding(vertical = 6.dp),
                                contentAlignment = Alignment.Center
                            ) {
                                Text(
                                    "${dur}m",
                                    fontSize = 11.sp,
                                    fontWeight = if (selected) FontWeight.Bold else FontWeight.Normal,
                                    color = if (selected) MaterialTheme.colorScheme.onPrimary else MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            }
                        }
                    }
                }

                // Availability Query & Slot Selection
                Button(
                    onClick = { model.loadAvailability() },
                    enabled = !model.availabilityLoading && DoctorBookingPolicy.date(model.date),
                    modifier = Modifier.fillMaxWidth()
                ) {
                    if (model.availabilityLoading) {
                        CircularProgressIndicator(modifier = Modifier.size(16.dp), color = MaterialTheme.colorScheme.onPrimary, strokeWidth = 2.dp)
                        Spacer(Modifier.width(6.dp))
                        Text("Checking availability...")
                    } else {
                        Text("Check available times")
                    }
                }

                if (model.availabilityError != null) {
                    Text(model.availabilityError.orEmpty(), color = MaterialTheme.colorScheme.error, fontSize = 12.sp)
                }

                if (model.slotsFor == model.slotKey()) {
                    if (model.slots.isEmpty()) {
                        Text("No available times found. Try another date or duration.", fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    } else {
                        Text("Available start times (Asia/Manila):", fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
                        Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                            model.slots.chunked(3).forEach { rowSlots ->
                                Row(
                                    modifier = Modifier.fillMaxWidth(),
                                    horizontalArrangement = Arrangement.spacedBy(4.dp)
                                ) {
                                    rowSlots.forEach { slot ->
                                        val isSelected = model.time == slot
                                        val (label, _) = SchedulingPresentation.appointmentTime(slot)
                                        Box(
                                            modifier = Modifier
                                                .weight(1f)
                                                .clip(RoundedCornerShape(6.dp))
                                                .background(if (isSelected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f))
                                                .border(1.dp, if (isSelected) MaterialTheme.colorScheme.primary else Color.Transparent, RoundedCornerShape(6.dp))
                                                .clickable { model.time = slot }
                                                .padding(vertical = 8.dp),
                                            contentAlignment = Alignment.Center
                                        ) {
                                            Text(
                                                text = label,
                                                fontSize = 11.sp,
                                                fontWeight = if (isSelected) FontWeight.Bold else FontWeight.Normal,
                                                color = if (isSelected) MaterialTheme.colorScheme.onPrimary else MaterialTheme.colorScheme.onSurface
                                            )
                                        }
                                    }
                                    // Filler if odd
                                    if (rowSlots.size < 3) {
                                        repeat(3 - rowSlots.size) {
                                            Spacer(Modifier.weight(1f))
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                if (model.intent == "approve" && appointment.paymentVersion == 1) {
                    Text(
                        "Approval opens sandbox payment for the patient. The visit is confirmed only after verified payment.",
                        fontSize = 11.sp,
                        color = Color(0xFF6D28D9)
                    )
                }

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.End,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    OutlinedButton(onClick = onDismiss, enabled = !model.busy) {
                        Text("Close")
                    }
                    Spacer(Modifier.width(8.dp))
                    Button(
                        onClick = { model.submitRescheduleOrApprove() },
                        enabled = !model.busy && model.time.isNotBlank() && model.slotsFor == model.slotKey() && !model.uncertain
                    ) {
                        Text(if (model.busy) "Saving..." else if (model.intent == "approve") if (appointment.paymentVersion == 1) "Approve for payment" else "Confirm appointment" else "Save changes")
                    }
                }
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun DoctorNewAppointmentDialog(
    model: DoctorSchedulingState,
    directory: DoctorDirectoryState,
    onDismiss: () -> Unit,
    onCreated: () -> Unit
) {
    val durations = listOf(15, 30, 45, 60, 90, 120)
    val patients by directory.pager.pages.collectAsState()
    val today = SchedulingPresentation.clinicToday()
    val tomorrow = remember(today) { SchedulingPresentation.shiftDay(today, 1) }

    LaunchedEffect(Unit) {
        directory.status = "Active"
        directory.start()
        if (DoctorBookingPolicy.date(model.date) && model.date >= today) {
            model.loadAvailability()
        }
    }

    LaunchedEffect(model.date, model.clinic, model.duration) {
        if (DoctorBookingPolicy.date(model.date) && model.date >= today) {
            if (model.slotsFor != model.slotKey() && !model.availabilityLoading) {
                model.loadAvailability()
            }
        }
    }

    LaunchedEffect(model.confirmed) {
        if (model.confirmed != null) {
            onCreated()
        }
    }

    val isDateValid = remember(model.date, today) {
        DoctorBookingPolicy.date(model.date) && model.date >= today
    }

    Dialog(
        onDismissRequest = {
            if (!model.busy) onDismiss()
        },
        properties = DialogProperties(
            usePlatformDefaultWidth = false,
            decorFitsSystemWindows = true
        )
    ) {
        Surface(
            modifier = Modifier.fillMaxSize(),
            color = MaterialTheme.colorScheme.background
        ) {
            Scaffold(
                topBar = {
                    Surface(
                        color = MaterialTheme.colorScheme.surface,
                        tonalElevation = 2.dp,
                        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.5f))
                    ) {
                        Column(
                            modifier = Modifier
                                .fillMaxWidth()
                                .statusBarsPadding()
                                .padding(horizontal = 16.dp, vertical = 12.dp)
                        ) {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Row(
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                                    modifier = Modifier.weight(1f)
                                ) {
                                    IconButton(
                                        onClick = { if (!model.busy) onDismiss() },
                                        modifier = Modifier.size(36.dp)
                                    ) {
                                        Icon(Icons.Default.Close, contentDescription = "Close", tint = MaterialTheme.colorScheme.onSurface)
                                    }
                                    Column {
                                        Text(
                                            "Book an appointment",
                                            style = MaterialTheme.typography.titleMedium,
                                            fontWeight = FontWeight.Bold,
                                            color = MaterialTheme.colorScheme.onSurface
                                        )
                                        Text(
                                            "Create a confirmed appointment for a registered patient.",
                                            style = MaterialTheme.typography.bodySmall,
                                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                                            maxLines = 1,
                                            overflow = TextOverflow.Ellipsis
                                        )
                                    }
                                }
                                Surface(
                                    color = MaterialTheme.colorScheme.primaryContainer.copy(alpha = 0.6f),
                                    shape = RoundedCornerShape(12.dp)
                                ) {
                                    Row(
                                        modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp),
                                        verticalAlignment = Alignment.CenterVertically,
                                        horizontalArrangement = Arrangement.spacedBy(4.dp)
                                    ) {
                                        Icon(
                                            Icons.Default.Schedule,
                                            contentDescription = null,
                                            tint = MaterialTheme.colorScheme.primary,
                                            modifier = Modifier.size(13.dp)
                                        )
                                        Text(
                                            "Asia/Manila",
                                            fontSize = 11.sp,
                                            fontWeight = FontWeight.SemiBold,
                                            color = MaterialTheme.colorScheme.onPrimaryContainer
                                        )
                                    }
                                }
                            }
                        }
                    }
                },
                bottomBar = {
                    Surface(
                        color = MaterialTheme.colorScheme.surface,
                        tonalElevation = 4.dp,
                        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.5f))
                    ) {
                        Column(
                            modifier = Modifier
                                .fillMaxWidth()
                                .navigationBarsPadding()
                                .padding(16.dp),
                            verticalArrangement = Arrangement.spacedBy(10.dp)
                        ) {
                            Text(
                                text = if (model.readyToBook) "Ready to confirm this appointment" else "Complete the required selections to continue",
                                style = MaterialTheme.typography.labelMedium,
                                color = if (model.readyToBook) Color(0xFF10B981) else MaterialTheme.colorScheme.onSurfaceVariant
                            )
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.spacedBy(12.dp)
                            ) {
                                OutlinedButton(
                                    onClick = onDismiss,
                                    enabled = !model.busy,
                                    modifier = Modifier
                                        .weight(1f)
                                        .height(48.dp),
                                    shape = RoundedCornerShape(12.dp)
                                ) {
                                    Text(if (model.uncertain) "Close form" else "Cancel", fontWeight = FontWeight.SemiBold)
                                }
                                Button(
                                    onClick = { model.create() },
                                    enabled = model.readyToBook,
                                    modifier = Modifier
                                        .weight(1.3f)
                                        .height(48.dp),
                                    shape = RoundedCornerShape(12.dp),
                                    colors = ButtonDefaults.buttonColors(
                                        containerColor = Color(0xFF0D9488),
                                        contentColor = Color.White,
                                        disabledContainerColor = MaterialTheme.colorScheme.surfaceVariant,
                                        disabledContentColor = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.4f)
                                    )
                                ) {
                                    if (model.busy) {
                                        CircularProgressIndicator(
                                            modifier = Modifier.size(18.dp),
                                            color = Color.White,
                                            strokeWidth = 2.dp
                                        )
                                        Spacer(Modifier.width(8.dp))
                                        Text("Booking...", fontWeight = FontWeight.SemiBold)
                                    } else {
                                        Icon(Icons.Default.CalendarToday, contentDescription = null, modifier = Modifier.size(16.dp))
                                        Spacer(Modifier.width(8.dp))
                                        Text("Confirm booking", fontWeight = FontWeight.SemiBold)
                                    }
                                }
                            }
                        }
                    }
                }
            ) { innerPadding ->
                LazyColumn(
                    modifier = Modifier
                        .fillMaxSize()
                        .padding(innerPadding),
                    contentPadding = PaddingValues(16.dp),
                    verticalArrangement = Arrangement.spacedBy(16.dp)
                ) {
                    // Alert error banner
                    val errorBanner = model.actionError ?: model.message
                    if (!errorBanner.isNullOrBlank()) {
                        item {
                            Surface(
                                color = MaterialTheme.colorScheme.errorContainer.copy(alpha = 0.8f),
                                shape = RoundedCornerShape(14.dp),
                                border = BorderStroke(1.dp, MaterialTheme.colorScheme.error.copy(alpha = 0.3f)),
                                modifier = Modifier.fillMaxWidth()
                            ) {
                                Row(
                                    modifier = Modifier.padding(14.dp),
                                    verticalAlignment = Alignment.Top,
                                    horizontalArrangement = Arrangement.spacedBy(10.dp)
                                ) {
                                    Icon(
                                        Icons.Default.ErrorOutline,
                                        contentDescription = null,
                                        tint = MaterialTheme.colorScheme.error,
                                        modifier = Modifier.size(20.dp)
                                    )
                                    Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                        Text(
                                            errorBanner,
                                            color = MaterialTheme.colorScheme.onErrorContainer,
                                            fontSize = 13.sp,
                                            lineHeight = 18.sp
                                        )
                                        if (model.actionError?.contains("time slot is no longer available", ignoreCase = true) == true) {
                                            TextButton(
                                                onClick = { model.loadAvailability() },
                                                contentPadding = PaddingValues(0.dp)
                                            ) {
                                                Text("Refresh available times", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.primary)
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }

                    // Card 1: Patient & Clinician
                    item {
                        DoctorCard {
                            Column(
                                modifier = Modifier.padding(16.dp),
                                verticalArrangement = Arrangement.spacedBy(14.dp)
                            ) {
                                Row(
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                                ) {
                                    Surface(
                                        color = Color(0xFFCCFBF1),
                                        shape = CircleShape,
                                        modifier = Modifier.size(24.dp)
                                    ) {
                                        Box(contentAlignment = Alignment.Center) {
                                            Text("1", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = Color(0xFF0F766E))
                                        }
                                    }
                                    Text(
                                        "Patient & clinician",
                                        style = MaterialTheme.typography.titleMedium,
                                        fontWeight = FontWeight.Bold
                                    )
                                }

                                // Clinician Info
                                Surface(
                                    color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.4f),
                                    shape = RoundedCornerShape(12.dp),
                                    modifier = Modifier.fillMaxWidth()
                                ) {
                                    Row(
                                        modifier = Modifier.padding(12.dp),
                                        verticalAlignment = Alignment.CenterVertically,
                                        horizontalArrangement = Arrangement.spacedBy(12.dp)
                                    ) {
                                        Surface(
                                            color = MaterialTheme.colorScheme.primaryContainer,
                                            shape = CircleShape,
                                            modifier = Modifier.size(38.dp)
                                        ) {
                                            Box(contentAlignment = Alignment.Center) {
                                                Icon(
                                                    Icons.Default.MedicalServices,
                                                    contentDescription = null,
                                                    tint = MaterialTheme.colorScheme.primary,
                                                    modifier = Modifier.size(20.dp)
                                                )
                                            }
                                        }
                                        Column(modifier = Modifier.weight(1f)) {
                                            Text("Clinician *", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                            Text(
                                                model.doctor?.name ?: "Attending Clinician",
                                                fontWeight = FontWeight.Bold,
                                                fontSize = 14.sp
                                            )
                                            Text(
                                                model.doctor?.specialty ?: "General Practice",
                                                fontSize = 12.sp,
                                                color = MaterialTheme.colorScheme.onSurfaceVariant
                                            )
                                        }
                                        Surface(
                                            color = MaterialTheme.colorScheme.primary.copy(alpha = 0.1f),
                                            shape = RoundedCornerShape(6.dp)
                                        ) {
                                            Text(
                                                "Active",
                                                fontSize = 11.sp,
                                                fontWeight = FontWeight.SemiBold,
                                                color = MaterialTheme.colorScheme.primary,
                                                modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp)
                                            )
                                        }
                                    }
                                }

                                // Patient Selector
                                if (model.selectedPatient != null) {
                                    val sel = model.selectedPatient!!
                                    Surface(
                                        color = Color(0xFFF0FDF4),
                                        border = BorderStroke(1.dp, Color(0xFFBBF7D0)),
                                        shape = RoundedCornerShape(12.dp),
                                        modifier = Modifier.fillMaxWidth()
                                    ) {
                                        Row(
                                            modifier = Modifier.padding(12.dp),
                                            verticalAlignment = Alignment.CenterVertically,
                                            horizontalArrangement = Arrangement.spacedBy(10.dp)
                                        ) {
                                            Surface(
                                                color = Color(0xFFDCFCE7),
                                                shape = CircleShape,
                                                modifier = Modifier.size(36.dp)
                                            ) {
                                                Box(contentAlignment = Alignment.Center) {
                                                    Icon(
                                                        Icons.Default.Check,
                                                        contentDescription = null,
                                                        tint = Color(0xFF15803D),
                                                        modifier = Modifier.size(18.dp)
                                                    )
                                                }
                                            }
                                            Column(modifier = Modifier.weight(1f)) {
                                                Text("Selected Patient *", fontSize = 11.sp, fontWeight = FontWeight.SemiBold, color = Color(0xFF15803D))
                                                Text(
                                                    sel.displayName,
                                                    fontWeight = FontWeight.Bold,
                                                    fontSize = 14.sp,
                                                    color = Color(0xFF166534)
                                                )
                                                Text(
                                                    "ID: ${sel.id.take(12)}... · Age: ${sel.ageDisplay}",
                                                    fontSize = 11.sp,
                                                    color = Color(0xFF15803D).copy(alpha = 0.8f)
                                                )
                                            }
                                            OutlinedButton(
                                                onClick = {
                                                    model.selectedPatient = null
                                                    directory.search = ""
                                                    directory.apply()
                                                },
                                                contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp),
                                                modifier = Modifier.height(34.dp),
                                                shape = RoundedCornerShape(8.dp)
                                            ) {
                                                Text("Change", fontSize = 12.sp)
                                            }
                                        }
                                    }
                                } else {
                                    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                        Text("Find patient by name *", fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
                                        OutlinedTextField(
                                            value = directory.search,
                                            onValueChange = {
                                                directory.search = it
                                                directory.status = "Active"
                                                directory.apply()
                                            },
                                            placeholder = { Text("Type a patient's name...", fontSize = 13.sp) },
                                            leadingIcon = {
                                                Icon(Icons.Default.Search, contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant)
                                            },
                                            trailingIcon = {
                                                if (directory.search.isNotBlank()) {
                                                    IconButton(onClick = {
                                                        directory.search = ""
                                                        directory.apply()
                                                    }) {
                                                        Icon(Icons.Default.Clear, contentDescription = "Clear search", modifier = Modifier.size(16.dp))
                                                    }
                                                }
                                            },
                                            singleLine = true,
                                            modifier = Modifier.fillMaxWidth(),
                                            shape = RoundedCornerShape(12.dp)
                                        )

                                        if (patients.busy) {
                                            Row(
                                                modifier = Modifier
                                                    .fillMaxWidth()
                                                    .padding(vertical = 12.dp),
                                                horizontalArrangement = Arrangement.Center,
                                                verticalAlignment = Alignment.CenterVertically
                                            ) {
                                                CircularProgressIndicator(modifier = Modifier.size(16.dp), strokeWidth = 2.dp)
                                                Spacer(Modifier.width(8.dp))
                                                Text("Loading active patients...", fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                            }
                                        } else if (patients.items.isEmpty()) {
                                            Surface(
                                                color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.3f),
                                                shape = RoundedCornerShape(10.dp),
                                                modifier = Modifier.fillMaxWidth()
                                            ) {
                                                Text(
                                                    if (directory.search.isNotBlank()) "No patients match this name. Try another search." else "No registered patients are available for booking.",
                                                    fontSize = 12.sp,
                                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                                    modifier = Modifier.padding(14.dp)
                                                )
                                            }
                                        } else {
                                            Surface(
                                                border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.6f)),
                                                shape = RoundedCornerShape(12.dp),
                                                modifier = Modifier.fillMaxWidth()
                                            ) {
                                                Column(
                                                    modifier = Modifier
                                                        .fillMaxWidth()
                                                        .heightIn(max = 220.dp)
                                                        .verticalScroll(rememberScrollState())
                                                ) {
                                                    patients.items.forEachIndexed { index, patient ->
                                                        Row(
                                                            modifier = Modifier
                                                                .fillMaxWidth()
                                                                .clickable { model.selectedPatient = patient }
                                                                .padding(horizontal = 12.dp, vertical = 10.dp),
                                                            verticalAlignment = Alignment.CenterVertically,
                                                            horizontalArrangement = Arrangement.spacedBy(10.dp)
                                                        ) {
                                                            Surface(
                                                                color = MaterialTheme.colorScheme.primaryContainer,
                                                                shape = CircleShape,
                                                                modifier = Modifier.size(32.dp)
                                                            ) {
                                                                Box(contentAlignment = Alignment.Center) {
                                                                    Text(
                                                                        patient.displayName.take(1).uppercase(),
                                                                        fontSize = 12.sp,
                                                                        fontWeight = FontWeight.Bold,
                                                                        color = MaterialTheme.colorScheme.onPrimaryContainer
                                                                    )
                                                                }
                                                            }
                                                            Column(modifier = Modifier.weight(1f)) {
                                                                Text(
                                                                    patient.displayName,
                                                                    fontWeight = FontWeight.SemiBold,
                                                                    fontSize = 13.sp,
                                                                    color = MaterialTheme.colorScheme.onSurface
                                                                )
                                                                Text(
                                                                    "ID: ${patient.id.take(8)}... · Age: ${patient.ageDisplay}",
                                                                    fontSize = 11.sp,
                                                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                                                )
                                                            }
                                                            Icon(
                                                                Icons.Default.Person,
                                                                contentDescription = null,
                                                                tint = MaterialTheme.colorScheme.primary.copy(alpha = 0.7f),
                                                                modifier = Modifier.size(16.dp)
                                                            )
                                                        }
                                                        if (index < patients.items.size - 1) {
                                                            HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.3f))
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

                    // Card 2: Date & Visit Type
                    item {
                        DoctorCard {
                            Column(
                                modifier = Modifier.padding(16.dp),
                                verticalArrangement = Arrangement.spacedBy(14.dp)
                            ) {
                                Row(
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                                ) {
                                    Surface(
                                        color = Color(0xFFCCFBF1),
                                        shape = CircleShape,
                                        modifier = Modifier.size(24.dp)
                                    ) {
                                        Box(contentAlignment = Alignment.Center) {
                                            Text("2", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = Color(0xFF0F766E))
                                        }
                                    }
                                    Text(
                                        "Date & time",
                                        style = MaterialTheme.typography.titleMedium,
                                        fontWeight = FontWeight.Bold
                                    )
                                }

                                // Date input
                                Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                                    Text("Appointment date *", fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
                                    OutlinedTextField(
                                        value = model.date,
                                        onValueChange = {
                                            model.date = it
                                            model.formChanged()
                                        },
                                        placeholder = { Text("YYYY-MM-DD (e.g. $today)") },
                                        leadingIcon = {
                                            Icon(Icons.Default.CalendarToday, contentDescription = null, modifier = Modifier.size(18.dp))
                                        },
                                        isError = !isDateValid && model.date.isNotBlank(),
                                        singleLine = true,
                                        modifier = Modifier.fillMaxWidth(),
                                        shape = RoundedCornerShape(12.dp)
                                    )

                                    // Quick date chips
                                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                        FilterChip(
                                            selected = model.date == today,
                                            onClick = {
                                                model.date = today
                                                model.formChanged()
                                                model.loadAvailability()
                                            },
                                            label = { Text("Today ($today)", fontSize = 11.sp) }
                                        )
                                        FilterChip(
                                            selected = model.date == tomorrow,
                                            onClick = {
                                                model.date = tomorrow
                                                model.formChanged()
                                                model.loadAvailability()
                                            },
                                            label = { Text("Tomorrow ($tomorrow)", fontSize = 11.sp) }
                                        )
                                    }

                                    if (!isDateValid && model.date.isNotBlank()) {
                                        Text(
                                            "Choose today or a future date in YYYY-MM-DD format.",
                                            color = MaterialTheme.colorScheme.error,
                                            fontSize = 11.sp
                                        )
                                    }
                                }

                                // Appointment type: Walk-in vs Online
                                Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                                    Text("Appointment type *", fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
                                    Row(
                                        modifier = Modifier.fillMaxWidth(),
                                        horizontalArrangement = Arrangement.spacedBy(10.dp)
                                    ) {
                                        listOf("Walk-in", "Online").forEach { t ->
                                            val isSelected = model.type == t
                                            Surface(
                                                color = if (isSelected) Color(0xFFCCFBF1) else MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f),
                                                border = BorderStroke(
                                                    1.5.dp,
                                                    if (isSelected) Color(0xFF0F766E) else Color.Transparent
                                                ),
                                                shape = RoundedCornerShape(12.dp),
                                                modifier = Modifier
                                                    .weight(1f)
                                                    .height(48.dp)
                                                    .clickable { model.type = t }
                                            ) {
                                                Row(
                                                    modifier = Modifier.fillMaxSize(),
                                                    verticalAlignment = Alignment.CenterVertically,
                                                    horizontalArrangement = Arrangement.Center
                                                ) {
                                                    if (isSelected) {
                                                        Icon(
                                                            Icons.Default.Check,
                                                            contentDescription = null,
                                                            tint = Color(0xFF0F766E),
                                                            modifier = Modifier.size(16.dp)
                                                        )
                                                        Spacer(Modifier.width(6.dp))
                                                    }
                                                    Text(
                                                        t,
                                                        fontSize = 13.sp,
                                                        fontWeight = if (isSelected) FontWeight.Bold else FontWeight.SemiBold,
                                                        color = if (isSelected) Color(0xFF0F766E) else MaterialTheme.colorScheme.onSurface
                                                    )
                                                }
                                            }
                                        }
                                    }
                                }

                                // Clinic Location
                                val clinicList = model.doctor?.clinics().orEmpty()
                                if (clinicList.size > 1) {
                                    var clinicMenuOpen by remember { mutableStateOf(false) }
                                    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                                        Text("Clinic location", fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
                                        Box {
                                            OutlinedButton(
                                                onClick = { clinicMenuOpen = true },
                                                modifier = Modifier
                                                    .fillMaxWidth()
                                                    .height(48.dp),
                                                shape = RoundedCornerShape(12.dp)
                                            ) {
                                                Text(
                                                    model.clinic.ifBlank { "Select clinic" },
                                                    modifier = Modifier.weight(1f),
                                                    style = MaterialTheme.typography.bodyMedium
                                                )
                                                Icon(Icons.Default.ArrowDropDown, contentDescription = null)
                                            }
                                            DropdownMenu(
                                                expanded = clinicMenuOpen,
                                                onDismissRequest = { clinicMenuOpen = false }
                                            ) {
                                                clinicList.forEach { c ->
                                                    DropdownMenuItem(
                                                        text = { Text(c) },
                                                        trailingIcon = {
                                                            if (model.clinic == c) {
                                                                Icon(Icons.Default.Check, contentDescription = null, tint = MaterialTheme.colorScheme.primary)
                                                            }
                                                        },
                                                        onClick = {
                                                            model.clinic = c
                                                            model.formChanged()
                                                            clinicMenuOpen = false
                                                            model.loadAvailability()
                                                        }
                                                    )
                                                }
                                            }
                                        }
                                    }
                                } else if (clinicList.isNotEmpty()) {
                                    Surface(
                                        color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.35f),
                                        shape = RoundedCornerShape(10.dp),
                                        modifier = Modifier.fillMaxWidth()
                                    ) {
                                        Row(
                                            modifier = Modifier.padding(horizontal = 12.dp, vertical = 10.dp),
                                            verticalAlignment = Alignment.CenterVertically,
                                            horizontalArrangement = Arrangement.spacedBy(8.dp)
                                        ) {
                                            Text("Clinic:", fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                            Text(clinicList.first(), fontSize = 12.sp, fontWeight = FontWeight.Bold)
                                        }
                                    }
                                }

                                // Duration
                                Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                                    Text("Duration", fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
                                    Row(
                                        modifier = Modifier.fillMaxWidth(),
                                        horizontalArrangement = Arrangement.spacedBy(6.dp)
                                    ) {
                                        durations.forEach { dur ->
                                            val isSel = model.duration == dur.toString()
                                            Surface(
                                                color = if (isSel) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f),
                                                shape = RoundedCornerShape(8.dp),
                                                modifier = Modifier
                                                    .weight(1f)
                                                    .height(38.dp)
                                                    .clickable {
                                                        model.duration = dur.toString()
                                                        model.formChanged()
                                                        model.loadAvailability()
                                                    }
                                            ) {
                                                Box(contentAlignment = Alignment.Center) {
                                                    Text(
                                                        "${dur}m",
                                                        fontSize = 11.sp,
                                                        fontWeight = if (isSel) FontWeight.Bold else FontWeight.Normal,
                                                        color = if (isSel) MaterialTheme.colorScheme.onPrimary else MaterialTheme.colorScheme.onSurface
                                                    )
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }

                    // Card 3: Available Start Times
                    item {
                        DoctorCard {
                            Column(
                                modifier = Modifier.padding(16.dp),
                                verticalArrangement = Arrangement.spacedBy(14.dp)
                            ) {
                                Row(
                                    modifier = Modifier.fillMaxWidth(),
                                    horizontalArrangement = Arrangement.SpaceBetween,
                                    verticalAlignment = Alignment.CenterVertically
                                ) {
                                    Row(
                                        verticalAlignment = Alignment.CenterVertically,
                                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                                    ) {
                                        Icon(
                                            Icons.Default.Schedule,
                                            contentDescription = null,
                                            tint = Color(0xFF0F766E),
                                            modifier = Modifier.size(18.dp)
                                        )
                                        Text(
                                            "Available times *",
                                            style = MaterialTheme.typography.titleMedium,
                                            fontWeight = FontWeight.Bold
                                        )
                                    }
                                    if (model.slotsFor == model.slotKey() && model.slots.isNotEmpty()) {
                                        Surface(
                                            color = Color(0xFFCCFBF1),
                                            shape = RoundedCornerShape(8.dp)
                                        ) {
                                            Text(
                                                "${model.slots.size} available",
                                                fontSize = 11.sp,
                                                fontWeight = FontWeight.Bold,
                                                color = Color(0xFF0F766E),
                                                modifier = Modifier.padding(horizontal = 8.dp, vertical = 2.dp)
                                            )
                                        }
                                    }
                                }

                                if (!isDateValid) {
                                    Surface(
                                        color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.35f),
                                        shape = RoundedCornerShape(10.dp),
                                        modifier = Modifier.fillMaxWidth()
                                    ) {
                                        Row(
                                            modifier = Modifier.padding(14.dp),
                                            verticalAlignment = Alignment.CenterVertically,
                                            horizontalArrangement = Arrangement.spacedBy(8.dp)
                                        ) {
                                            Icon(Icons.Default.Schedule, contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.size(16.dp))
                                            Text(
                                                "Choose today or a future date to see available times.",
                                                fontSize = 12.sp,
                                                color = MaterialTheme.colorScheme.onSurfaceVariant
                                            )
                                        }
                                    }
                                } else if (model.availabilityLoading) {
                                    Surface(
                                        color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.35f),
                                        shape = RoundedCornerShape(10.dp),
                                        modifier = Modifier.fillMaxWidth()
                                    ) {
                                        Row(
                                            modifier = Modifier.padding(14.dp),
                                            verticalAlignment = Alignment.CenterVertically,
                                            horizontalArrangement = Arrangement.spacedBy(10.dp)
                                        ) {
                                            CircularProgressIndicator(modifier = Modifier.size(16.dp), strokeWidth = 2.dp)
                                            Text("Checking available times...", fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                        }
                                    }
                                } else if (model.availabilityError != null) {
                                    Surface(
                                        color = MaterialTheme.colorScheme.errorContainer.copy(alpha = 0.4f),
                                        shape = RoundedCornerShape(10.dp),
                                        modifier = Modifier.fillMaxWidth()
                                    ) {
                                        Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                                            Text(model.availabilityError.orEmpty(), fontSize = 12.sp, color = MaterialTheme.colorScheme.error)
                                            TextButton(
                                                onClick = { model.loadAvailability() },
                                                contentPadding = PaddingValues(0.dp)
                                            ) {
                                                Text("Check available times again", fontSize = 12.sp, fontWeight = FontWeight.Bold)
                                            }
                                        }
                                    }
                                } else if (model.slotsFor == model.slotKey() && model.slots.isEmpty()) {
                                    Surface(
                                        color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.35f),
                                        shape = RoundedCornerShape(10.dp),
                                        modifier = Modifier.fillMaxWidth()
                                    ) {
                                        Row(
                                            modifier = Modifier.padding(14.dp),
                                            verticalAlignment = Alignment.CenterVertically,
                                            horizontalArrangement = Arrangement.spacedBy(8.dp)
                                        ) {
                                            Icon(Icons.Default.Schedule, contentDescription = null, tint = MaterialTheme.colorScheme.error, modifier = Modifier.size(16.dp))
                                            Text(
                                                "No times available for this date. Try another date or clinician.",
                                                fontSize = 12.sp,
                                                color = MaterialTheme.colorScheme.onSurfaceVariant
                                            )
                                        }
                                    }
                                } else if (model.slotsFor == model.slotKey() && model.slots.isNotEmpty()) {
                                    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                        model.slots.chunked(3).forEach { rowSlots ->
                                            Row(
                                                modifier = Modifier.fillMaxWidth(),
                                                horizontalArrangement = Arrangement.spacedBy(8.dp)
                                            ) {
                                                rowSlots.forEach { slot ->
                                                    val isSelected = model.time == slot
                                                    val (label, _) = SchedulingPresentation.appointmentTime(slot)
                                                    Surface(
                                                        color = if (isSelected) Color(0xFFCCFBF1) else MaterialTheme.colorScheme.surface,
                                                        border = BorderStroke(
                                                            1.5.dp,
                                                            if (isSelected) Color(0xFF0F766E) else MaterialTheme.colorScheme.outlineVariant
                                                        ),
                                                        shape = RoundedCornerShape(10.dp),
                                                        modifier = Modifier
                                                            .weight(1f)
                                                            .height(44.dp)
                                                            .clickable { model.time = slot }
                                                    ) {
                                                        Row(
                                                            modifier = Modifier.fillMaxSize(),
                                                            verticalAlignment = Alignment.CenterVertically,
                                                            horizontalArrangement = Arrangement.Center
                                                        ) {
                                                            if (isSelected) {
                                                                Icon(
                                                                    Icons.Default.Check,
                                                                    contentDescription = null,
                                                                    tint = Color(0xFF0F766E),
                                                                    modifier = Modifier.size(14.dp)
                                                                )
                                                                Spacer(Modifier.width(4.dp))
                                                            }
                                                            Text(
                                                                label,
                                                                fontSize = 12.sp,
                                                                fontWeight = if (isSelected) FontWeight.Bold else FontWeight.Medium,
                                                                color = if (isSelected) Color(0xFF0F766E) else MaterialTheme.colorScheme.onSurface
                                                            )
                                                        }
                                                    }
                                                }
                                                if (rowSlots.size < 3) {
                                                    repeat(3 - rowSlots.size) { Spacer(Modifier.weight(1f)) }
                                                }
                                            }
                                        }
                                    }
                                } else {
                                    OutlinedButton(
                                        onClick = { model.loadAvailability() },
                                        modifier = Modifier.fillMaxWidth(),
                                        shape = RoundedCornerShape(10.dp)
                                    ) {
                                        Icon(Icons.Default.Refresh, contentDescription = null, modifier = Modifier.size(16.dp))
                                        Spacer(Modifier.width(6.dp))
                                        Text("Check available times")
                                    }
                                }

                                Text(
                                    "All appointment times use the clinic timezone, Asia/Manila.",
                                    fontSize = 11.sp,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            }
                        }
                    }

                    // Card 4: Reason for Visit
                    item {
                        DoctorCard {
                            Column(
                                modifier = Modifier.padding(16.dp),
                                verticalArrangement = Arrangement.spacedBy(8.dp)
                            ) {
                                Text(
                                    "Reason for visit (optional)",
                                    style = MaterialTheme.typography.titleSmall,
                                    fontWeight = FontWeight.Bold
                                )
                                OutlinedTextField(
                                    value = model.reason,
                                    onValueChange = { if (it.length <= 2000) model.reason = it },
                                    placeholder = { Text("Enter patient notes or primary reason for visit...", fontSize = 13.sp) },
                                    maxLines = 4,
                                    modifier = Modifier.fillMaxWidth(),
                                    shape = RoundedCornerShape(12.dp),
                                    supportingText = {
                                        if (model.reason.isNotEmpty()) {
                                            Text("${model.reason.length} / 2000", fontSize = 11.sp)
                                        }
                                    }
                                )
                            }
                        }
                    }

                    // Card 5: Booking Summary
                    item {
                        DoctorCard {
                            Column(
                                modifier = Modifier.padding(16.dp),
                                verticalArrangement = Arrangement.spacedBy(12.dp)
                            ) {
                                Row(
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                                ) {
                                    Icon(
                                        Icons.Default.CalendarToday,
                                        contentDescription = null,
                                        tint = Color(0xFF0F766E),
                                        modifier = Modifier.size(18.dp)
                                    )
                                    Text(
                                        "Booking summary",
                                        style = MaterialTheme.typography.titleMedium,
                                        fontWeight = FontWeight.Bold
                                    )
                                }
                                Text(
                                    "Review your selections before confirming.",
                                    fontSize = 12.sp,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )

                                Surface(
                                    color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.35f),
                                    shape = RoundedCornerShape(12.dp),
                                    modifier = Modifier.fillMaxWidth()
                                ) {
                                    Column(
                                        modifier = Modifier.padding(12.dp),
                                        verticalArrangement = Arrangement.spacedBy(10.dp)
                                    ) {
                                        BookingSummaryRow(
                                            label = "Patient",
                                            value = model.selectedPatient?.displayName ?: "Choose patient",
                                            isPlaceholder = model.selectedPatient == null
                                        )
                                        BookingSummaryRow(
                                            label = "Clinician",
                                            value = model.doctor?.name ?: "Choose clinician",
                                            isPlaceholder = model.doctor == null
                                        )
                                        BookingSummaryRow(
                                            label = "Clinic",
                                            value = model.clinic.ifBlank { "General Clinic" },
                                            isPlaceholder = false
                                        )
                                        BookingSummaryRow(
                                            label = "Date",
                                            value = if (isDateValid) SchedulingPresentation.displayAppointmentDate(model.date, includeWeekday = true) else "Choose date",
                                            isPlaceholder = !isDateValid
                                        )
                                        BookingSummaryRow(
                                            label = "Time",
                                            value = if (model.time.isNotBlank()) "${SchedulingPresentation.appointmentTime(model.time).first} · Asia/Manila" else "Choose an available time",
                                            isPlaceholder = model.time.isBlank()
                                        )
                                        BookingSummaryRow(
                                            label = "Appointment type",
                                            value = model.type,
                                            isPlaceholder = false
                                        )
                                    }
                                }

                                Row(
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                                ) {
                                    Icon(
                                        Icons.Default.CheckCircle,
                                        contentDescription = null,
                                        tint = Color(0xFF0F766E),
                                        modifier = Modifier.size(14.dp)
                                    )
                                    Text(
                                        "Availability is checked again when you confirm the booking.",
                                        fontSize = 11.sp,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant
                                    )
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
private fun BookingSummaryRow(
    label: String,
    value: String,
    isPlaceholder: Boolean
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically
    ) {
        Text(label, fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
        Text(
            value,
            fontSize = 12.sp,
            fontWeight = if (isPlaceholder) FontWeight.Normal else FontWeight.Bold,
            color = if (isPlaceholder) MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.6f) else MaterialTheme.colorScheme.onSurface,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis
        )
    }
}

