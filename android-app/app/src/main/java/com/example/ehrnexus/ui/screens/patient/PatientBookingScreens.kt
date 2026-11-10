package com.example.ehrnexus.ui.screens.patient

import com.example.ehrnexus.ui.components.*
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalLifecycleOwner
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import androidx.lifecycle.*
import androidx.lifecycle.viewmodel.compose.viewModel
import com.example.ehrnexus.data.api.*
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.*
import com.example.ehrnexus.ui.state.*
import com.example.ehrnexus.ui.components.HostedCheckout
import com.example.ehrnexus.ui.screens.doctor.RecordFields
import com.example.ehrnexus.ui.screens.doctor.WorkflowStatus
import com.google.gson.*
import java.time.LocalDate
import java.time.Instant
import java.time.ZoneOffset
import java.time.format.DateTimeFormatter
import java.util.Locale

private fun toDisplayDate(iso: String): String {
    if (iso.isBlank()) return ""
    val parts = iso.split("-")
    return if (parts.size == 3 && parts[0].length == 4) {
        "${parts[1]}-${parts[2]}-${parts[0]}"
    } else iso
}

private fun toIsoDate(display: String): String {
    val trimmed = display.trim()
    val parts = trimmed.split(Regex("[-/]"))
    if (parts.size == 3) {
        if (parts[0].length == 4) {
            return "${parts[0]}-${parts[1].padStart(2, '0')}-${parts[2].padStart(2, '0')}"
        } else if (parts[2].length == 4) {
            return "${parts[2]}-${parts[0].padStart(2, '0')}-${parts[1].padStart(2, '0')}"
        }
    }
    return trimmed
}

@Composable internal fun patientStore(): SessionManager? {
    val context = LocalContext.current
    val store = remember { SessionManager(context) }
    return store.takeIf { it.isLoggedIn() && it.getUserId() != null && it.getUserRole() == "Patient" }
}

@Composable internal inline fun <reified T: ViewModel> patientModel(store: SessionManager, tag: String, noinline build: () -> T): T = viewModel(
    key = "${store.getUserId()}:${store.getBaseUrl()}:${store.snapshot().generation}:$tag",
    factory = object: ViewModelProvider.Factory {
        @Suppress("UNCHECKED_CAST") override fun <V: ViewModel> create(modelClass: Class<V>): V = build() as V
    }
)

@Composable internal fun PatientResume(key: Any, resume: () -> Unit, pause: () -> Unit = {}) {
    val owner = LocalLifecycleOwner.current
    val onResume by rememberUpdatedState(resume)
    val onPause by rememberUpdatedState(pause)
    DisposableEffect(owner, key) {
        val observer = LifecycleEventObserver { _, event ->
            if (event == Lifecycle.Event.ON_RESUME) onResume()
            else if (event == Lifecycle.Event.ON_STOP) onPause()
        }
        owner.lifecycle.addObserver(observer)
        onDispose {
            owner.lifecycle.removeObserver(observer)
            onPause()
        }
    }
}

@Composable internal fun PatientPanel(title: String, busy: Boolean, close: () -> Unit, body: @Composable ColumnScope.() -> Unit) {
    Dialog(onDismissRequest = { if (!busy) close() }, properties = DialogProperties(usePlatformDefaultWidth = false)) {
        Surface(Modifier.fillMaxSize(), color = MaterialTheme.colorScheme.background) {
            Column(Modifier.imePadding().navigationBarsPadding().padding(16.dp)) {
                Row(
                    modifier = Modifier.fillMaxWidth().padding(bottom = 12.dp),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text(title, style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                    IconButton(onClick = close, enabled = !busy) {
                        Icon(Icons.Default.Close, contentDescription = "Close")
                    }
                }
                Column(Modifier.weight(1f).verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(16.dp), content = body)
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable fun PatientAppointmentsScreen(onBack: () -> Unit) {
    val store = patientStore() ?: return
    val context = LocalContext.current
    val model = patientModel(store, "patient-visits") { PatientVisitListState(store, RetrofitClient.getInstance(context).getApiService()) }
    if (!model.current()) return
    val page by model.pager.pages.collectAsState()
    var request by remember { mutableStateOf(false) }
    var selectedId by remember { mutableStateOf<String?>(null) }
    var cancelApt by remember { mutableStateOf<Appointment?>(null) }
    val today = clinicToday()

    LaunchedEffect(model) { model.start() }
    PatientResume(model, { model.refresh() }, { model.pause() })

    val allRows = page.items
    val upcomingRows = allRows.filter { isUpcomingAppointment(it, today) }
    val historyRows = allRows.filter { isHistoricalAppointment(it, today) }
    val pendingRows = upcomingRows.filter { appointmentStatusKey(it.status) == "pending" }
    val confirmedRows = upcomingRows.filter { appointmentStatusKey(it.status) == "confirmed" }

    val filteredRows = when (model.view) {
        "upcoming" -> upcomingRows
        "history" -> historyRows
        else -> allRows
    }.filter { apt ->
        val query = model.search.trim().lowercase()
        val statusKey = appointmentStatusKey(apt.status)
        val matchSearch = query.isEmpty() ||
                (apt.doctorName?.lowercase()?.contains(query) == true) ||
                (apt.type?.lowercase()?.contains(query) == true) ||
                (apt.reason?.lowercase()?.contains(query) == true)
        val matchStatus = model.statusFilter.isEmpty() || statusKey == model.statusFilter
        matchSearch && matchStatus
    }

    Scaffold(
        topBar = { NativeAppBar("My Appointments", onBack = onBack) },
        containerColor = MaterialTheme.colorScheme.background
    ) { padding ->
        LazyColumn(
            modifier = Modifier.fillMaxSize().padding(padding),
            contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = 8.dp, bottom = 32.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            // Header
            item {
                Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Text("YOUR CARE SCHEDULE", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.primary, letterSpacing = 1.2.sp)
                    Text("My appointments", style = MaterialTheme.typography.headlineMedium, fontWeight = FontWeight.Bold)
                    Text("Keep track of your next visit, requests, and appointment history.", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }

            // Primary actions
            item {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Button(
                        onClick = { request = true },
                        modifier = Modifier.weight(1f).heightIn(min = 48.dp),
                        shape = RoundedCornerShape(14.dp)
                    ) {
                        Icon(Icons.Default.Add, contentDescription = null, modifier = Modifier.size(18.dp))
                        Spacer(Modifier.width(8.dp))
                        Text("Request New Appointment", fontWeight = FontWeight.SemiBold)
                    }
                    OutlinedButton(
                        onClick = { model.refresh() },
                        enabled = !page.busy,
                        modifier = Modifier.heightIn(min = 48.dp),
                        shape = RoundedCornerShape(14.dp)
                    ) {
                        Icon(Icons.Default.Refresh, contentDescription = null, modifier = Modifier.size(18.dp))
                        Spacer(Modifier.width(6.dp))
                        Text("Refresh")
                    }
                }
            }

            // Summary Stat Cards (3 cards matching web)
            item {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    AppointmentStatTile(
                        label = "Confirmed visits",
                        count = confirmedRows.size,
                        detail = "Today & upcoming",
                        icon = Icons.Default.CalendarToday,
                        tone = Color(0xFF047857),
                        bgColor = Color(0xFFECFDF5),
                        onClick = { model.view = "upcoming"; model.statusFilter = "confirmed" },
                        modifier = Modifier.weight(1f)
                    )
                    AppointmentStatTile(
                        label = "Pending requests",
                        count = pendingRows.size,
                        detail = "Awaiting approval",
                        icon = Icons.Default.Schedule,
                        tone = Color(0xFFB45309),
                        bgColor = Color(0xFFFFFBEB),
                        onClick = { model.view = "upcoming"; model.statusFilter = "pending" },
                        modifier = Modifier.weight(1f)
                    )
                    AppointmentStatTile(
                        label = "Visit history",
                        count = historyRows.size,
                        detail = "Past & closed",
                        icon = Icons.Default.History,
                        tone = Color(0xFF1D4ED8),
                        bgColor = Color(0xFFEFF6FF),
                        onClick = { model.view = "history"; model.statusFilter = "" },
                        modifier = Modifier.weight(1f)
                    )
                }
            }

            // View Tabs (Upcoming / History / All)
            item {
                Surface(
                    shape = RoundedCornerShape(16.dp),
                    color = MaterialTheme.colorScheme.surface,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            FilterChip(
                                selected = model.view == "upcoming",
                                onClick = { model.view = "upcoming"; model.statusFilter = "" },
                                label = { Text("Upcoming (${upcomingRows.size})") },
                                shape = RoundedCornerShape(12.dp)
                            )
                            FilterChip(
                                selected = model.view == "history",
                                onClick = { model.view = "history"; model.statusFilter = "" },
                                label = { Text("History (${historyRows.size})") },
                                shape = RoundedCornerShape(12.dp)
                            )
                            FilterChip(
                                selected = model.view == "all",
                                onClick = { model.view = "all"; model.statusFilter = "" },
                                label = { Text("All (${allRows.size})") },
                                shape = RoundedCornerShape(12.dp)
                            )
                        }

                        // Search and status filter
                        OutlinedTextField(
                            value = model.search,
                            onValueChange = { model.search = it },
                            placeholder = { Text("Search clinician, visit type, or reason...") },
                            leadingIcon = { Icon(Icons.Default.Search, contentDescription = null) },
                            singleLine = true,
                            shape = RoundedCornerShape(12.dp),
                            modifier = Modifier.fillMaxWidth()
                        )

                        // Status filter chips
                        val statusOptions = if (model.view == "upcoming") {
                            listOf("" to "All statuses", "confirmed" to "Confirmed", "pending" to "Under review", "awaiting_payment" to "Awaiting payment", "payment_review" to "Payment review")
                        } else {
                            listOf("" to "All statuses", "confirmed" to "Confirmed", "pending" to "Under review", "awaiting_payment" to "Awaiting payment", "completed" to "Completed", "cancelled" to "Cancelled", "declined" to "Declined", "expired" to "Expired")
                        }

                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.spacedBy(6.dp)
                        ) {
                            statusOptions.take(3).forEach { (key, label) ->
                                FilterChip(
                                    selected = model.statusFilter == key,
                                    onClick = { model.statusFilter = if (model.statusFilter == key) "" else key },
                                    label = { Text(label, fontSize = 11.sp) }
                                )
                            }
                        }

                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Text("Times shown in Asia/Manila", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            if (model.search.isNotBlank() || model.statusFilter.isNotBlank()) {
                                TextButton(onClick = { model.search = ""; model.statusFilter = "" }) {
                                    Text("Clear filters", fontSize = 12.sp)
                                }
                            }
                        }
                    }
                }
            }

            // Error or status message
            if (page.error != null) {
                item {
                    Surface(
                        shape = RoundedCornerShape(14.dp),
                        color = MaterialTheme.colorScheme.errorContainer,
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Text(page.error ?: "Failed to load appointments.", color = MaterialTheme.colorScheme.onErrorContainer, style = MaterialTheme.typography.bodyMedium)
                            OutlinedButton(onClick = { model.refresh() }) {
                                Text("Retry appointments")
                            }
                        }
                    }
                }
            }

            // Loading state
            if (page.busy && !page.started && page.error == null) {
                item {
                    Box(Modifier.fillMaxWidth().padding(32.dp), contentAlignment = Alignment.Center) {
                        CircularProgressIndicator(color = MaterialTheme.colorScheme.primary)
                    }
                }
            } else if (filteredRows.isEmpty() && page.started && page.error == null) {
                // Empty state
                item {
                    CareEmptyState(
                        title = if (model.search.isNotBlank() || model.statusFilter.isNotBlank()) "No matching appointments"
                        else if (model.view == "upcoming") "No upcoming appointments"
                        else if (model.view == "history") "No appointment history yet"
                        else "No appointments found",
                        description = if (model.search.isNotBlank() || model.statusFilter.isNotBlank()) "Try adjusting your search or clearing active filters."
                        else if (model.view == "upcoming") "Request a visit when you are ready. Your past appointments are available in History."
                        else "Your bookings will appear here after you request a visit.",
                        icon = if (model.view == "history") Icons.Default.History else Icons.Default.CalendarToday
                    )
                }
            } else {
                // List of appointment cards
                items(filteredRows, key = { it.id ?: it.hashCode().toString() }) { apt ->
                    PatientAppointmentItemCard(
                        appointment = apt,
                        today = today,
                        onViewPayment = { selectedId = apt.id },
                        onReschedule = { model.startReschedule(apt) },
                        onCancel = { cancelApt = apt },
                        onClick = { selectedId = apt.id }
                    )
                }
            }

            // Load more pagination indicator
            if (page.hasMore || page.error != null) {
                item {
                    OutlinedButton(
                        onClick = { model.more() },
                        enabled = !page.busy,
                        modifier = Modifier.fillMaxWidth().heightIn(min = 44.dp),
                        shape = RoundedCornerShape(12.dp)
                    ) {
                        Text(if (page.busy) "Loading appointments..." else if (page.error != null) "Retry loading more" else "Load more appointments")
                    }
                }
            }

            // Disclaimer / footer note
            item {
                Surface(
                    shape = RoundedCornerShape(14.dp),
                    color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f),
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Row(Modifier.padding(14.dp), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                        Icon(Icons.Default.Info, contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.size(18.dp))
                        Text(
                            "Requests need clinic approval. Online rescheduling and cancellation are available at least 3 days before your visit.",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                }
            }
        }
    }

    // Request Dialog
    if (request) {
        PatientRequestDialog(
            onDismiss = { request = false; model.refresh() },
            onOpen = { createdId -> request = false; selectedId = createdId; model.refresh() }
        )
    }

    // Reschedule Dialog
    model.rescheduleApt?.let { apt ->
        PatientRescheduleDialog(
            appointment = apt,
            date = model.rescheduleDate,
            time = model.rescheduleTime,
            slots = model.rescheduleSlots,
            loadingSlots = model.loadingRescheduleSlots,
            isSubmitting = model.isSubmittingAction,
            error = model.actionError,
            onDateChanged = { model.onRescheduleDateChanged(it) },
            onTimeChanged = { model.rescheduleTime = it },
            onSubmit = { model.submitReschedule { model.refresh() } },
            onDismiss = { model.rescheduleApt = null }
        )
    }

    // Cancel Dialog
    cancelApt?.let { apt ->
        PatientCancelDialog(
            appointment = apt,
            isSubmitting = model.isSubmittingAction,
            error = model.actionError,
            onConfirm = {
                model.submitCancel(apt) {
                    cancelApt = null
                    model.refresh()
                }
            },
            onDismiss = { if (!model.isSubmittingAction) cancelApt = null }
        )
    }

    // Detail & Hosted Sandbox Payment View
    selectedId?.let { id ->
        PatientVisitDialog(id) {
            selectedId = null
            model.refresh()
        }
    }
}

@Composable
private fun AppointmentStatTile(
    label: String,
    count: Int,
    detail: String,
    icon: ImageVector,
    tone: Color,
    bgColor: Color,
    onClick: () -> Unit,
    modifier: Modifier = Modifier
) {
    Surface(
        onClick = onClick,
        modifier = modifier,
        shape = RoundedCornerShape(16.dp),
        color = MaterialTheme.colorScheme.surface,
        border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant)
    ) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Surface(shape = RoundedCornerShape(10.dp), color = bgColor, modifier = Modifier.size(32.dp)) {
                Box(contentAlignment = Alignment.Center) {
                    Icon(icon, contentDescription = null, tint = tone, modifier = Modifier.size(16.dp))
                }
            }
            Text(label, fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 1)
            Text(count.toString(), fontSize = 20.sp, fontWeight = FontWeight.Bold)
            Text(detail, fontSize = 10.sp, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 1)
        }
    }
}

@Composable
fun PatientAppointmentItemCard(
    appointment: Appointment,
    today: String,
    onViewPayment: () -> Unit,
    onReschedule: () -> Unit,
    onCancel: () -> Unit,
    onClick: () -> Unit
) {
    val upcoming = isUpcomingAppointment(appointment, today)
    val daysAway = appointmentDaysAway(appointment.displayDate, today)
    val editable = isAppointmentEditable(appointment, today)
    val isToday = appointment.displayDate == today && upcoming

    val dateKey = appointment.displayDate
    val monthShort = if (dateKey.length >= 7) runCatching {
        LocalDate.parse(dateKey.take(10)).format(DateTimeFormatter.ofPattern("MMM", Locale.ENGLISH)).uppercase(Locale.ENGLISH)
    }.getOrDefault("--") else "--"
    val dayNumber = if (dateKey.length >= 10) dateKey.substring(8, 10) else "--"
    val yearNumber = if (dateKey.length >= 4) dateKey.substring(0, 4) else ""

    ElevatedCard(
        onClick = onClick,
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(20.dp),
        colors = CardDefaults.elevatedCardColors(containerColor = MaterialTheme.colorScheme.surface),
        elevation = CardDefaults.elevatedCardElevation(defaultElevation = 1.dp)
    ) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(12.dp),
                verticalAlignment = Alignment.Top
            ) {
                // Calendar Date Badge
                Surface(
                    shape = RoundedCornerShape(14.dp),
                    color = if (upcoming) Color(0xFFEFF6FF) else MaterialTheme.colorScheme.surfaceVariant,
                    border = androidx.compose.foundation.BorderStroke(1.dp, if (upcoming) Color(0xFFBFDBFE) else MaterialTheme.colorScheme.outlineVariant),
                    modifier = Modifier.width(56.dp).height(64.dp)
                ) {
                    Column(
                        modifier = Modifier.fillMaxSize(),
                        verticalArrangement = Arrangement.Center,
                        horizontalAlignment = Alignment.CenterHorizontally
                    ) {
                        Text(monthShort, fontSize = 10.sp, fontWeight = FontWeight.Bold, color = if (upcoming) Color(0xFF1D4ED8) else MaterialTheme.colorScheme.onSurfaceVariant)
                        Text(dayNumber, fontSize = 18.sp, fontWeight = FontWeight.Bold, color = if (upcoming) Color(0xFF1D4ED8) else MaterialTheme.colorScheme.onSurface)
                        Text(yearNumber, fontSize = 9.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }

                // Doctor and details
                Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(3.dp)) {
                    Text(formatDoctorName(appointment.doctorName), style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                    Text(appointment.type ?: "Consultation", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    Row(
                        modifier = Modifier.padding(top = 4.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(6.dp)
                    ) {
                        Icon(Icons.Default.Schedule, contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.size(13.dp))
                        Text(formatClinicTime(appointment.time), fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        if (isToday) {
                            Surface(shape = RoundedCornerShape(6.dp), color = Color(0xFFDBEAFE)) {
                                Text("Today", modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp), fontSize = 10.sp, fontWeight = FontWeight.Bold, color = Color(0xFF1D4ED8))
                            }
                        }
                    }
                }

                // Status Badge
                PatientStatusBadge(appointment.status)
            }

            // Reason if present
            if (!appointment.reason.isNullOrBlank()) {
                Text(
                    "Reason: ${cleanClinicalText(appointment.reason)}",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    maxLines = 2
                )
            }

            HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.5f))

            // Action row
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                if (appointment.paymentVersion == 1) {
                    FilledTonalButton(
                        onClick = onViewPayment,
                        shape = RoundedCornerShape(10.dp),
                        contentPadding = PaddingValues(horizontal = 14.dp, vertical = 6.dp)
                    ) {
                        Icon(Icons.Default.Payment, contentDescription = null, modifier = Modifier.size(14.dp))
                        Spacer(Modifier.width(6.dp))
                        Text("View payment", fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
                    }
                } else {
                    Spacer(Modifier.width(1.dp))
                }

                if (editable) {
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedButton(
                            onClick = onReschedule,
                            shape = RoundedCornerShape(10.dp),
                            contentPadding = PaddingValues(horizontal = 12.dp, vertical = 6.dp)
                        ) {
                            Text("Reschedule", fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
                        }
                        TextButton(
                            onClick = onCancel,
                            shape = RoundedCornerShape(10.dp),
                            contentPadding = PaddingValues(horizontal = 10.dp, vertical = 6.dp)
                        ) {
                            Text("Cancel", fontSize = 12.sp, fontWeight = FontWeight.SemiBold, color = MaterialTheme.colorScheme.error)
                        }
                    }
                } else if (upcoming && appointmentStatusKey(appointment.status) !in listOf("awaiting_payment", "payment_review")) {
                    Row(
                        modifier = Modifier.padding(start = 8.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(4.dp)
                    ) {
                        Icon(Icons.Default.Lock, contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.size(13.dp))
                        Text(
                            if (appointment.paymentStatus == "paid") "Contact clinic for changes to paid booking."
                            else "Contact clinic for changes within 3 days.",
                            fontSize = 11.sp,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                }
            }
        }
    }
}

@Composable
fun PatientRescheduleDialog(
    appointment: Appointment,
    date: String,
    time: String,
    slots: List<String>,
    loadingSlots: Boolean,
    isSubmitting: Boolean,
    error: String?,
    onDateChanged: (String) -> Unit,
    onTimeChanged: (String) -> Unit,
    onSubmit: () -> Unit,
    onDismiss: () -> Unit
) {
    val today = clinicToday()
    Dialog(onDismissRequest = { if (!isSubmitting) onDismiss() }) {
        Surface(
            shape = RoundedCornerShape(24.dp),
            color = MaterialTheme.colorScheme.surface,
            modifier = Modifier.fillMaxWidth().padding(16.dp)
        ) {
            Column(
                modifier = Modifier.padding(20.dp).verticalScroll(rememberScrollState()),
                verticalArrangement = Arrangement.spacedBy(14.dp)
            ) {
                Text("Reschedule Appointment", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                Text("Rescheduling appointment with ${formatDoctorName(appointment.doctorName)}.", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)

                if (error != null) {
                    Surface(shape = RoundedCornerShape(12.dp), color = MaterialTheme.colorScheme.errorContainer) {
                        Text(error, color = MaterialTheme.colorScheme.onErrorContainer, style = MaterialTheme.typography.bodySmall, modifier = Modifier.padding(12.dp))
                    }
                }

                Text("New Date (YYYY-MM-DD)", style = MaterialTheme.typography.labelMedium, fontWeight = FontWeight.Bold)
                OutlinedTextField(
                    value = date,
                    onValueChange = onDateChanged,
                    placeholder = { Text(today) },
                    singleLine = true,
                    shape = RoundedCornerShape(12.dp),
                    modifier = Modifier.fillMaxWidth(),
                    enabled = !isSubmitting
                )

                Text("Available Time Slots", style = MaterialTheme.typography.labelMedium, fontWeight = FontWeight.Bold)
                if (loadingSlots) {
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        CircularProgressIndicator(modifier = Modifier.size(16.dp), strokeWidth = 2.dp)
                        Text("Checking availability for this date...", fontSize = 12.sp, color = MaterialTheme.colorScheme.primary)
                    }
                } else if (date.isBlank()) {
                    Text("Enter a valid future date to check available times.", fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                } else if (slots.isEmpty()) {
                    Text("No available slots found for this date. Please choose another date.", fontSize = 12.sp, color = MaterialTheme.colorScheme.error)
                } else {
                    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        slots.chunked(3).forEach { rowSlots ->
                            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                rowSlots.forEach { slot ->
                                    FilterChip(
                                        selected = time == slot,
                                        onClick = { onTimeChanged(slot) },
                                        label = { Text(formatClinicTime(slot), fontSize = 11.sp) },
                                        modifier = Modifier.weight(1f),
                                        shape = RoundedCornerShape(10.dp)
                                    )
                                }
                                if (rowSlots.size < 3) {
                                    repeat(3 - rowSlots.size) { Spacer(Modifier.weight(1f)) }
                                }
                            }
                        }
                    }
                }

                Row(
                    modifier = Modifier.fillMaxWidth().padding(top = 8.dp),
                    horizontalArrangement = Arrangement.End,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    TextButton(onClick = onDismiss, enabled = !isSubmitting) {
                        Text("Cancel")
                    }
                    Spacer(Modifier.width(8.dp))
                    Button(
                        onClick = onSubmit,
                        enabled = !isSubmitting && date.isNotBlank() && time.isNotBlank() && !loadingSlots && time in slots,
                        shape = RoundedCornerShape(12.dp)
                    ) {
                        if (isSubmitting) {
                            CircularProgressIndicator(color = MaterialTheme.colorScheme.onPrimary, modifier = Modifier.size(16.dp), strokeWidth = 2.dp)
                            Spacer(Modifier.width(6.dp))
                        }
                        Text("Submit Request")
                    }
                }
            }
        }
    }
}

@Composable
fun PatientCancelDialog(
    appointment: Appointment,
    isSubmitting: Boolean,
    error: String?,
    onConfirm: () -> Unit,
    onDismiss: () -> Unit
) {
    AlertDialog(
        onDismissRequest = { if (!isSubmitting) onDismiss() },
        title = { Text("Cancel appointment?", fontWeight = FontWeight.Bold) },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text(
                    "Cancel your appointment with ${formatDoctorName(appointment.doctorName)} on ${formatClinicDate(appointment.displayDate)} at ${formatClinicTime(appointment.time)}?",
                    style = MaterialTheme.typography.bodyMedium
                )
                Text("You will need to submit a new request to book another visit.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                if (error != null) {
                    Text(error, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
                }
            }
        },
        confirmButton = {
            Button(
                onClick = onConfirm,
                enabled = !isSubmitting,
                colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.error)
            ) {
                if (isSubmitting) {
                    CircularProgressIndicator(color = MaterialTheme.colorScheme.onError, modifier = Modifier.size(14.dp), strokeWidth = 2.dp)
                    Spacer(Modifier.width(6.dp))
                }
                Text("Yes, cancel appointment")
            }
        },
        dismissButton = {
            TextButton(onClick = onDismiss, enabled = !isSubmitting) {
                Text("Keep appointment")
            }
        }
    )
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable private fun PatientRequestDialog(onDismiss: () -> Unit, onOpen: (String) -> Unit) {
    val store = patientStore() ?: return
    val context = LocalContext.current
    val model = patientModel(store, "patient-booking-request") { PatientRequestState(store, RetrofitClient.getInstance(context).getApiService()) }
    if (!model.current()) return
    val today = clinicToday()

    LaunchedEffect(model) { model.start() }

    PatientPanel("Request an appointment", model.busy, onDismiss) {
        // Sandbox indicator banner
        Surface(
            shape = RoundedCornerShape(12.dp),
            color = Color(0xFFEFF6FF),
            border = androidx.compose.foundation.BorderStroke(1.dp, Color(0xFFBFDBFE)),
            modifier = Modifier.fillMaxWidth()
        ) {
            Row(Modifier.padding(horizontal = 12.dp, vertical = 8.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Icon(Icons.Default.Shield, contentDescription = null, tint = Color(0xFF1D4ED8), modifier = Modifier.size(16.dp))
                Text("Sandbox · Test mode: no real charges", fontSize = 12.sp, fontWeight = FontWeight.SemiBold, color = Color(0xFF1D4ED8))
            }
        }

        // 2-Step Indicator
        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            StepTab(number = 1, title = "Visit details", active = model.step == 0, completed = model.step > 0, modifier = Modifier.weight(1f))
            StepTab(number = 2, title = "Review request", active = model.step == 1, completed = false, modifier = Modifier.weight(1f))
        }

        // Messages & Errors
        model.feeError?.let { Text(it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall) }
        model.slotsError?.let { Text(it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall) }
        WorkflowStatus(model.busy, model.message)

        if (!model.ready) {
            OutlinedButton(onClick = { model.load() }, enabled = !model.busy) {
                Text("Retry loading clinic choices")
            }
        }

        // Retained pending request recovery
        if (model.pending != null) {
            Surface(shape = RoundedCornerShape(14.dp), color = MaterialTheme.colorScheme.secondaryContainer.copy(alpha = 0.5f), modifier = Modifier.fillMaxWidth()) {
                Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text("An exact request is locked for safe recovery.", fontWeight = FontWeight.Bold)
                    RecordFields(model.pending!!, listOf("doctorId", "clinicName", "date", "time", "reason", "quoteId"))
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedButton(onClick = { model.check() }, enabled = !model.busy) { Text("Check saved request") }
                        Button(onClick = { model.submit() }, enabled = !model.busy) { Text("Retry request") }
                    }
                }
            }
        } else if (model.saved != null) {
            // Confirmed request
            Surface(shape = RoundedCornerShape(16.dp), color = Color(0xFFECFDF5), border = androidx.compose.foundation.BorderStroke(1.dp, Color(0xFFA7F3D0)), modifier = Modifier.fillMaxWidth()) {
                Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        Icon(Icons.Default.CheckCircle, contentDescription = null, tint = Color(0xFF047857), modifier = Modifier.size(20.dp))
                        Text("Appointment request submitted!", fontWeight = FontWeight.Bold, color = Color(0xFF047857), fontSize = 16.sp)
                    }
                    Text("Your request was sent to the clinic for approval. You will receive an update once confirmed.", style = MaterialTheme.typography.bodyMedium, color = Color(0xFF065F46))
                    Button(onClick = { onOpen(requireNotNull(model.saved?.recordId())) }, modifier = Modifier.fillMaxWidth()) {
                        Text("View appointment details")
                    }
                    TextButton(onClick = { model.another() }) {
                        Text("Request another visit")
                    }
                }
            }
        } else if (model.step == 0) {
            // STEP 0: Visit Details
            Column(verticalArrangement = Arrangement.spacedBy(14.dp)) {
                Text("1. Choose clinic & doctor", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)

                // Clinic Selector
                val availableClinics = remember(model.doctors) {
                    model.doctors.flatMap { it.clinics() }.distinct()
                }
                var clinicExpanded by remember { mutableStateOf(false) }

                Text("Clinic", style = MaterialTheme.typography.labelMedium, fontWeight = FontWeight.SemiBold)
                ExposedDropdownMenuBox(
                    expanded = clinicExpanded,
                    onExpandedChange = { if (model.editable && availableClinics.isNotEmpty()) clinicExpanded = it },
                    modifier = Modifier.fillMaxWidth()
                ) {
                    OutlinedTextField(
                        value = if (model.clinic.isNotBlank()) model.clinic else "Select a clinic",
                        onValueChange = {},
                        readOnly = true,
                        trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = clinicExpanded) },
                        shape = RoundedCornerShape(12.dp),
                        colors = OutlinedTextFieldDefaults.colors(
                            focusedContainerColor = MaterialTheme.colorScheme.surface,
                            unfocusedContainerColor = MaterialTheme.colorScheme.surface
                        ),
                        modifier = Modifier
                            .menuAnchor()
                            .fillMaxWidth(),
                        enabled = model.editable && availableClinics.isNotEmpty()
                    )
                    ExposedDropdownMenu(
                        expanded = clinicExpanded,
                        onDismissRequest = { clinicExpanded = false }
                    ) {
                        availableClinics.forEach { cName ->
                            DropdownMenuItem(
                                text = {
                                    Text(
                                        text = cName,
                                        fontSize = 14.sp,
                                        fontWeight = if (model.clinic == cName) FontWeight.Bold else FontWeight.Normal
                                    )
                                },
                                onClick = {
                                    model.onClinicSelected(cName)
                                    clinicExpanded = false
                                }
                            )
                        }
                    }
                }

                // Doctor Selector (filtered to clinic)
                val eligibleDoctors = remember(model.doctors, model.clinic) {
                    model.doctors.filter { model.clinic.isBlank() || model.clinic in it.clinics() }
                }
                var doctorExpanded by remember { mutableStateOf(false) }
                val selectedDoctor = remember(model.doctors, model.doctor) {
                    model.doctors.firstOrNull { it.id == model.doctor }
                }
                val selectedDoctorText = if (selectedDoctor != null) {
                    "${formatDoctorName(selectedDoctor.name)} · ${selectedDoctor.clinic ?: "General Practice"}"
                } else {
                    "Select a doctor"
                }

                Text("Doctor", style = MaterialTheme.typography.labelMedium, fontWeight = FontWeight.SemiBold)
                ExposedDropdownMenuBox(
                    expanded = doctorExpanded,
                    onExpandedChange = { if (model.editable && eligibleDoctors.isNotEmpty()) doctorExpanded = it },
                    modifier = Modifier.fillMaxWidth()
                ) {
                    OutlinedTextField(
                        value = selectedDoctorText,
                        onValueChange = {},
                        readOnly = true,
                        trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = doctorExpanded) },
                        shape = RoundedCornerShape(12.dp),
                        colors = OutlinedTextFieldDefaults.colors(
                            focusedContainerColor = MaterialTheme.colorScheme.surface,
                            unfocusedContainerColor = MaterialTheme.colorScheme.surface
                        ),
                        modifier = Modifier
                            .menuAnchor()
                            .fillMaxWidth(),
                        enabled = model.editable && eligibleDoctors.isNotEmpty()
                    )
                    ExposedDropdownMenu(
                        expanded = doctorExpanded,
                        onDismissRequest = { doctorExpanded = false }
                    ) {
                        eligibleDoctors.forEach { doc ->
                            val docLabel = "${formatDoctorName(doc.name)} · ${doc.clinic ?: "General Practice"}"
                            DropdownMenuItem(
                                text = {
                                    Text(
                                        text = docLabel,
                                        fontSize = 14.sp,
                                        fontWeight = if (model.doctor == doc.id) FontWeight.Bold else FontWeight.Normal
                                    )
                                },
                                onClick = {
                                    model.onDoctorSelected(requireNotNull(doc.id))
                                    doctorExpanded = false
                                }
                            )
                        }
                    }
                }

                // Preferred Date Picker
                var displayDate by remember(model.date) {
                    mutableStateOf(if (model.date.isNotBlank()) toDisplayDate(model.date) else "")
                }
                var showDatePicker by remember { mutableStateOf(false) }

                Text("Preferred date", style = MaterialTheme.typography.labelMedium, fontWeight = FontWeight.SemiBold)
                OutlinedTextField(
                    value = displayDate,
                    onValueChange = { input ->
                        displayDate = input
                        val iso = toIsoDate(input)
                        if (DoctorBookingPolicy.date(iso)) {
                            model.onDateSelected(iso)
                        } else if (input.isBlank()) {
                            model.onDateSelected("")
                        }
                    },
                    placeholder = { Text(toDisplayDate(today).ifBlank { "MM-DD-YYYY" }) },
                    singleLine = true,
                    shape = RoundedCornerShape(12.dp),
                    trailingIcon = {
                        IconButton(
                            onClick = { showDatePicker = true },
                            enabled = model.editable
                        ) {
                            Icon(Icons.Default.CalendarToday, contentDescription = "Choose preferred date", modifier = Modifier.size(20.dp))
                        }
                    },
                    modifier = Modifier.fillMaxWidth(),
                    enabled = model.editable
                )

                if (showDatePicker) {
                    val initialMillis = runCatching {
                        LocalDate.parse(if (DoctorBookingPolicy.date(model.date)) model.date else clinicToday())
                            .atStartOfDay(ZoneOffset.UTC)
                            .toInstant()
                            .toEpochMilli()
                    }.getOrNull()

                    val datePickerState = rememberDatePickerState(
                        initialSelectedDateMillis = initialMillis,
                        selectableDates = object : SelectableDates {
                            override fun isSelectableDate(utcTimeMillis: Long): Boolean {
                                val date = Instant.ofEpochMilli(utcTimeMillis).atZone(ZoneOffset.UTC).toLocalDate()
                                val todayDate = runCatching { LocalDate.parse(today) }.getOrDefault(LocalDate.now())
                                return !date.isBefore(todayDate)
                            }
                        }
                    )

                    DatePickerDialog(
                        onDismissRequest = { showDatePicker = false },
                        confirmButton = {
                            TextButton(
                                enabled = datePickerState.selectedDateMillis != null,
                                onClick = {
                                    datePickerState.selectedDateMillis?.let { millis ->
                                        val pickedDate = Instant.ofEpochMilli(millis).atZone(ZoneOffset.UTC).toLocalDate()
                                        val iso = pickedDate.toString()
                                        displayDate = toDisplayDate(iso)
                                        model.onDateSelected(iso)
                                    }
                                    showDatePicker = false
                                }
                            ) {
                                Text("Select", fontWeight = FontWeight.Bold)
                            }
                        },
                        dismissButton = {
                            TextButton(onClick = { showDatePicker = false }) {
                                Text("Cancel")
                            }
                        }
                    ) {
                        DatePicker(state = datePickerState)
                    }
                }

                // Available Times
                Text("Available times", style = MaterialTheme.typography.labelMedium, fontWeight = FontWeight.SemiBold)
                if (model.doctor.isBlank() || model.date.isBlank()) {
                    Text("Select a doctor and date above to see available times.", fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                } else if (model.loadingSlots) {
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        CircularProgressIndicator(modifier = Modifier.size(16.dp), strokeWidth = 2.dp)
                        Text("Checking doctor availability...", fontSize = 12.sp, color = MaterialTheme.colorScheme.primary)
                    }
                } else if (model.slots.isEmpty()) {
                    Text("No available times on this date. Please choose another date.", fontSize = 12.sp, color = MaterialTheme.colorScheme.error)
                } else {
                    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        model.slots.chunked(3).forEach { rowSlots ->
                            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                rowSlots.forEach { slot ->
                                    FilterChip(
                                        selected = model.time == slot,
                                        onClick = { model.onTimeSelected(slot) },
                                        label = { Text(formatClinicTime(slot), fontSize = 11.sp) },
                                        modifier = Modifier.weight(1f),
                                        shape = RoundedCornerShape(10.dp)
                                    )
                                }
                                if (rowSlots.size < 3) repeat(3 - rowSlots.size) { Spacer(Modifier.weight(1f)) }
                            }
                        }
                    }
                }

                // Reason for visit
                Text("Reason for visit (optional)", style = MaterialTheme.typography.labelMedium, fontWeight = FontWeight.SemiBold)
                OutlinedTextField(
                    value = model.reason,
                    onValueChange = { model.onReasonChanged(it) },
                    placeholder = { Text("What would you like to discuss with your doctor?") },
                    modifier = Modifier.fillMaxWidth().heightIn(min = 80.dp),
                    shape = RoundedCornerShape(12.dp),
                    enabled = model.editable
                )

                // Fee preview section
                model.preview?.let { feeObj ->
                    val amountMinor = PatientBooking.integer(feeObj.getAsJsonObject("service"), "amountMinor")
                    Surface(
                        shape = RoundedCornerShape(16.dp),
                        color = MaterialTheme.colorScheme.surface,
                        border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                Text("Demo consultation fee", fontWeight = FontWeight.SemiBold, fontSize = 14.sp)
                                Text(formatMoney(amountMinor), fontWeight = FontWeight.Bold, fontSize = 18.sp, color = MaterialTheme.colorScheme.primary)
                            }
                            Text("Payment is due after clinic approval; there is nothing to pay now.", fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            Text("Planned test payment methods: GCash, Maya, cards", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                }

                // Next Step Button
                Button(
                    onClick = { model.proceedToReview() },
                    enabled = model.editable && model.doctor.isNotBlank() && model.clinic.isNotBlank() && model.date.isNotBlank() && model.time.isNotBlank() && model.preview != null,
                    modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp),
                    shape = RoundedCornerShape(12.dp)
                ) {
                    Text("Review request", fontWeight = FontWeight.SemiBold)
                    Spacer(Modifier.width(6.dp))
                    Icon(Icons.Default.ArrowForward, contentDescription = null, modifier = Modifier.size(16.dp))
                }
            }
        } else if (model.step == 1) {
            // STEP 1: Review Request
            Column(verticalArrangement = Arrangement.spacedBy(14.dp)) {
                Text("2. Check your visit details", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                Text("This fee quote is held for 15 minutes while you review. The payment deadline starts after clinic approval.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)

                // Details Card
                val doc = model.doctors.firstOrNull { it.id == model.doctor }
                Surface(
                    shape = RoundedCornerShape(16.dp),
                    color = MaterialTheme.colorScheme.surface,
                    border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Text(formatDoctorName(doc?.name), fontWeight = FontWeight.Bold, fontSize = 16.sp)
                        Text(model.clinic, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            Icon(Icons.Default.CalendarToday, contentDescription = null, tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(15.dp))
                            Text(formatClinicDate(model.date), fontWeight = FontWeight.Medium, fontSize = 13.sp)
                            Spacer(Modifier.width(8.dp))
                            Icon(Icons.Default.Schedule, contentDescription = null, tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(15.dp))
                            Text("${formatClinicTime(model.time)} · Asia/Manila", fontWeight = FontWeight.Medium, fontSize = 13.sp)
                        }
                        if (model.reason.isNotBlank()) {
                            HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.5f))
                            Text("Reason: ${model.reason}", style = MaterialTheme.typography.bodySmall)
                        }
                    }
                }

                // Demo fee card
                model.quote?.let { quoteObj ->
                    val amountMinor = PatientBooking.integer(quoteObj, "amountMinor")
                    Surface(
                        shape = RoundedCornerShape(16.dp),
                        color = MaterialTheme.colorScheme.surface,
                        border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                Text("Demo consultation fee", fontWeight = FontWeight.SemiBold, fontSize = 14.sp)
                                Text(formatMoney(amountMinor), fontWeight = FontWeight.Bold, fontSize = 18.sp, color = MaterialTheme.colorScheme.primary)
                            }
                            Text("No payment collected with this request", fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                }

                // Notice
                Surface(shape = RoundedCornerShape(12.dp), color = MaterialTheme.colorScheme.secondaryContainer.copy(alpha = 0.4f), modifier = Modifier.fillMaxWidth()) {
                    Row(Modifier.padding(12.dp), horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                        Icon(Icons.Default.Info, contentDescription = null, tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(16.dp))
                        Text("Submitting sends a request for clinic review. Your visit is not confirmed yet.", style = MaterialTheme.typography.bodySmall)
                    }
                }

                // Policy Acceptance Checkbox
                Row(
                    modifier = Modifier.fillMaxWidth().clickable { model.accepted = !model.accepted },
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Checkbox(
                        checked = model.accepted,
                        onCheckedChange = { model.accepted = it },
                        enabled = model.editable
                    )
                    Spacer(Modifier.width(4.dp))
                    Text(
                        "I accept the demo appointment policy and understand that this request does not collect a payment.",
                        style = MaterialTheme.typography.bodySmall
                    )
                }

                // Policy Dialog Button
                TextButton(onClick = { model.policyOpen = true }) {
                    Text("Read demo appointment policy details", fontSize = 12.sp)
                }

                // Submit Buttons
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    OutlinedButton(
                        onClick = { model.backToDetails() },
                        enabled = !model.busy,
                        modifier = Modifier.weight(1f).heightIn(min = 48.dp),
                        shape = RoundedCornerShape(12.dp)
                    ) {
                        Text("Edit details")
                    }
                    Button(
                        onClick = { model.submit() },
                        enabled = model.editable && model.accepted,
                        modifier = Modifier.weight(1f).heightIn(min = 48.dp),
                        shape = RoundedCornerShape(12.dp)
                    ) {
                        if (model.busy) {
                            CircularProgressIndicator(color = MaterialTheme.colorScheme.onPrimary, modifier = Modifier.size(16.dp), strokeWidth = 2.dp)
                            Spacer(Modifier.width(6.dp))
                        }
                        Text("Request Appointment", fontWeight = FontWeight.SemiBold)
                    }
                }
            }
        }
    }

    // Policy Dialog
    if (model.policyOpen) {
        AlertDialog(
            onDismissRequest = { model.policyOpen = false },
            title = { Text("Demo appointment policy", fontWeight = FontWeight.Bold) },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text("Sandbox only · No real charges", fontWeight = FontWeight.SemiBold, color = MaterialTheme.colorScheme.primary)
                    model.quote?.let { quote ->
                        val deadlineHours = quote.text("paymentDeadlineHours") ?: "24"
                        val noticeDays = quote.text("cancellationNoticeDays") ?: "3"
                        val refundPct = quote.text("refundPercent") ?: "100"
                        Text("This draft uses a $deadlineHours-hour payment deadline after clinic approval, $noticeDays days' cancellation notice, and a $refundPct% refund for eligible cancellations.")
                    }
                    Text("Unpaid reservations expire after any open checkout is safely closed. Contact the clinic for payment changes or eligible refunds.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            },
            confirmButton = {
                TextButton(onClick = { model.policyOpen = false }) {
                    Text("Return to review")
                }
            }
        )
    }
}

@Composable
private fun StepTab(number: Int, title: String, active: Boolean, completed: Boolean, modifier: Modifier = Modifier) {
    val borderColor = if (active) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outlineVariant
    val textColor = if (active) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurfaceVariant
    Surface(
        modifier = modifier.border(width = if (active) 2.dp else 1.dp, color = borderColor, shape = RoundedCornerShape(12.dp)),
        shape = RoundedCornerShape(12.dp),
        color = if (active) MaterialTheme.colorScheme.primary.copy(alpha = 0.08f) else Color.Transparent
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 10.dp, vertical = 8.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(6.dp)
        ) {
            Surface(shape = CircleShape, color = if (active || completed) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.surfaceVariant, modifier = Modifier.size(20.dp)) {
                Box(contentAlignment = Alignment.Center) {
                    if (completed) Icon(Icons.Default.Check, contentDescription = null, tint = MaterialTheme.colorScheme.onPrimary, modifier = Modifier.size(12.dp))
                    else Text(number.toString(), fontSize = 11.sp, fontWeight = FontWeight.Bold, color = if (active) MaterialTheme.colorScheme.onPrimary else MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
            Text(title, fontSize = 12.sp, fontWeight = if (active) FontWeight.Bold else FontWeight.Medium, color = textColor)
        }
    }
}

@Composable private fun PatientVisitDialog(id: String, onDismiss: () -> Unit) {
    val store = patientStore() ?: return
    val context = LocalContext.current
    val model = patientModel(store, "patient-visit:$id") { PatientVisitDetailState(store, RetrofitClient.getInstance(context).getApiService(), id) }
    if (!model.current()) return
    var launchError by remember { mutableStateOf<String?>(null) }

    LaunchedEffect(model) { model.start() }
    PatientResume(model, { model.load() })

    PatientPanel("Appointment & Payment Details", model.busy, onDismiss) {
        // Sandbox indicator
        Surface(
            shape = RoundedCornerShape(12.dp),
            color = Color(0xFFEFF6FF),
            border = androidx.compose.foundation.BorderStroke(1.dp, Color(0xFFBFDBFE)),
            modifier = Modifier.fillMaxWidth()
        ) {
            Row(Modifier.padding(horizontal = 12.dp, vertical = 8.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Icon(Icons.Default.Shield, contentDescription = null, tint = Color(0xFF1D4ED8), modifier = Modifier.size(16.dp))
                Text("Test mode: no real charges · PayMongo checkout", fontSize = 12.sp, fontWeight = FontWeight.SemiBold, color = Color(0xFF1D4ED8))
            }
        }

        WorkflowStatus(model.busy, model.message)

        // Appointment summary card
        model.appointment?.let { aptObj ->
            Surface(
                shape = RoundedCornerShape(16.dp),
                color = MaterialTheme.colorScheme.surface,
                border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
                modifier = Modifier.fillMaxWidth()
            ) {
                Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                        Text(formatDoctorName(aptObj.text("doctorName")), fontWeight = FontWeight.Bold, fontSize = 16.sp)
                        PatientStatusBadge(aptObj.text("status"))
                    }
                    Text(aptObj.text("clinicName") ?: "General Clinic", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        Icon(Icons.Default.CalendarToday, contentDescription = null, tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(14.dp))
                        Text(formatClinicDate(aptObj.text("date")), fontSize = 13.sp, fontWeight = FontWeight.Medium)
                        Spacer(Modifier.width(6.dp))
                        Icon(Icons.Default.Schedule, contentDescription = null, tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(14.dp))
                        Text("${formatClinicTime(aptObj.text("time"))} · Asia/Manila", fontSize = 13.sp, fontWeight = FontWeight.Medium)
                    }
                    if (!aptObj.text("reason").isNullOrBlank()) {
                        Text("Reason: ${cleanClinicalText(aptObj.text("reason"))}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
            }
        }

        // Payment status & checkout
        model.payment?.let { paymentObj ->
            val paymentStatus = paymentObj.text("paymentStatus")
            val isPaid = paymentStatus == "paid"
            val feeQuote = paymentObj["feeQuote"]?.takeIf { it.isJsonObject }?.asJsonObject
            val amountDueMinor = paymentObj["amountDueMinor"]?.takeIf { it.isJsonPrimitive && it.asJsonPrimitive.isNumber }?.asLong
                ?: feeQuote?.get("amountMinor")?.takeIf { it.isJsonPrimitive && it.asJsonPrimitive.isNumber }?.asLong
                ?: 0L
            val isAwaitingPayment = paymentObj.text("status") == "awaiting_payment" && !isPaid
            val deadline = paymentObj.text("paymentDueAt")

            Surface(
                shape = RoundedCornerShape(16.dp),
                color = if (isPaid) Color(0xFFECFDF5) else MaterialTheme.colorScheme.surface,
                border = androidx.compose.foundation.BorderStroke(1.dp, if (isPaid) Color(0xFFA7F3D0) else MaterialTheme.colorScheme.outlineVariant),
                modifier = Modifier.fillMaxWidth()
            ) {
                Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text(if (isPaid) "Accepted consultation fee" else "Amount to pay now", fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    Text(formatMoney(amountDueMinor), fontSize = 28.sp, fontWeight = FontWeight.Bold, color = if (isPaid) Color(0xFF047857) else MaterialTheme.colorScheme.onSurface)

                    if (isPaid) {
                        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                            Icon(Icons.Default.CheckCircle, contentDescription = null, tint = Color(0xFF047857), modifier = Modifier.size(16.dp))
                            Text("Payment verified. Your appointment is confirmed.", fontWeight = FontWeight.SemiBold, fontSize = 13.sp, color = Color(0xFF047857))
                        }
                    } else if (isAwaitingPayment && !deadline.isNullOrBlank()) {
                        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                            Icon(Icons.Default.Schedule, contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.size(14.dp))
                            Text("Pay by: ${formatClinicDate(deadline)} ${formatClinicTime(deadline)} · Asia/Manila", fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                }
            }

            if (isAwaitingPayment) {
                // Payment steps
                Surface(
                    shape = RoundedCornerShape(14.dp),
                    color = MaterialTheme.colorScheme.surface,
                    border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Text("Payment steps", fontWeight = FontWeight.Bold, fontSize = 13.sp)
                        Text("1. Review fee  →  2. Pay on PayMongo  →  3. Return & verify", fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        Text("E-wallets first: GCash, Maya, and credit/debit cards are chosen on hosted checkout.", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }

                if (PatientBooking.flag(paymentObj, "changeRequiresAcceptance")) {
                    Row(
                        modifier = Modifier.fillMaxWidth().clickable { model.acceptedChange = !model.acceptedChange },
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Checkbox(checked = model.acceptedChange, onCheckedChange = { model.acceptedChange = it }, enabled = !model.busy)
                        Spacer(Modifier.width(6.dp))
                        Text("I accept the updated fee and policy for this rescheduled visit.", style = MaterialTheme.typography.bodySmall)
                    }
                }

                Button(
                    onClick = { model.checkout() },
                    enabled = !model.busy && !model.recoveryBlocked && PatientBooking.canCheckout(paymentObj) &&
                            (!PatientBooking.flag(paymentObj, "changeRequiresAcceptance") || model.acceptedChange),
                    modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp),
                    shape = RoundedCornerShape(12.dp)
                ) {
                    Icon(Icons.Default.OpenInBrowser, contentDescription = null, modifier = Modifier.size(18.dp))
                    Spacer(Modifier.width(8.dp))
                    Text(
                        if (model.pendingCheckout != null || paymentObj.text("attemptStatus") == "ready") "Resume sandbox checkout"
                        else "Continue to sandbox checkout",
                        fontWeight = FontWeight.SemiBold
                    )
                }

                Text(
                    "Returning from checkout does not confirm payment; wait for verified provider notification.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
        }

        // Browser launch
        model.checkoutUrl?.let { url ->
            Button(
                onClick = {
                    launchError = null
                    model.consumedUrl()
                    try {
                        HostedCheckout.open(context, url)
                    } catch (_: Exception) {
                        launchError = "A browser could not open the saved checkout. Refresh and resume the same checkout; no second provider session is required."
                    }
                },
                modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp),
                shape = RoundedCornerShape(12.dp)
            ) {
                Text("Open PayMongo in Browser")
            }
        }

        launchError?.let { Text(it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall) }

        // Refresh status button
        OutlinedButton(
            onClick = { model.load() },
            enabled = !model.busy,
            modifier = Modifier.fillMaxWidth().heightIn(min = 44.dp),
            shape = RoundedCornerShape(12.dp)
        ) {
            Icon(Icons.Default.Refresh, contentDescription = null, modifier = Modifier.size(16.dp))
            Spacer(Modifier.width(6.dp))
            Text("Refresh authoritative status")
        }
    }
}
