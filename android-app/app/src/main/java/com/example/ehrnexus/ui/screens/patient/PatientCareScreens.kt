package com.example.ehrnexus.ui.screens.patient

import com.example.ehrnexus.ui.theme.Tone



import com.example.ehrnexus.ui.components.NativeAppBar

import androidx.activity.compose.rememberLauncherForActivityResult

import androidx.activity.result.contract.ActivityResultContracts

import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.background

import androidx.compose.foundation.border

import androidx.compose.foundation.clickable

import androidx.compose.foundation.layout.*

import androidx.compose.foundation.lazy.LazyColumn

import androidx.compose.foundation.lazy.LazyRow

import androidx.compose.foundation.lazy.items

import androidx.compose.foundation.shape.CircleShape

import androidx.compose.foundation.shape.RoundedCornerShape

import androidx.compose.material3.*

import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable

import androidx.compose.ui.Modifier

import androidx.compose.ui.platform.LocalContext

import androidx.compose.ui.unit.dp

import androidx.compose.ui.unit.sp

import androidx.compose.ui.graphics.Color

import androidx.compose.ui.text.font.FontWeight

import androidx.compose.ui.text.font.FontStyle

import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.text.style.TextAlign

import com.example.ehrnexus.data.api.*

import com.example.ehrnexus.data.model.*

import com.example.ehrnexus.ui.components.*

import androidx.compose.material.icons.Icons

import androidx.compose.material.icons.filled.*

import androidx.compose.material.icons.automirrored.filled.ArrowForward

import androidx.compose.material.icons.automirrored.filled.Assignment

import androidx.compose.material.icons.automirrored.filled.Logout

import androidx.compose.material.icons.automirrored.filled.Send

import androidx.compose.ui.Alignment

import androidx.compose.ui.graphics.vector.ImageVector

import androidx.lifecycle.viewModelScope

import com.example.ehrnexus.data.local.SessionManager

import com.example.ehrnexus.ui.screens.doctor.*

import com.example.ehrnexus.ui.state.*

import com.google.gson.*

import kotlinx.coroutines.launch

import java.io.IOException

import java.time.LocalDate

import java.time.format.DateTimeFormatter

import java.util.Locale



internal val patientCareRoutes = mapOf(

    "Orders" to "patient_orders",

    "Diagnoses" to "patient_diagnoses",

    "Visits" to "patient_history",

    "Medications" to "patient_medications",

    "Documents" to "patient_documents",

    "Requests" to "patient_records"

)



fun careSectionIcon(section: String): ImageVector = when (section) {

    "Medications" -> Icons.Default.Medication

    "Visits" -> Icons.Default.History

    "Documents" -> Icons.Default.Description

    "Requests" -> Icons.Default.FolderOpen

    "Diagnoses" -> Icons.Default.MedicalServices

    "Orders" -> Icons.AutoMirrored.Filled.Assignment

    else -> Icons.AutoMirrored.Filled.Assignment

}



// State for dashboard overview

class PatientDashboardState(store: SessionManager, api: EhrApiService) : PatientOwnedState(store, api) {

    var appointments by mutableStateOf<List<Appointment>>(emptyList()); private set

    var orders by mutableStateOf<List<ClinicalOrder>>(emptyList()); private set

    var consultations by mutableStateOf<List<ConsultationHistoryItem>>(emptyList()); private set

    var loading by mutableStateOf(true); private set

    var error by mutableStateOf<String?>(null); private set

    private var started = false
    private var lastLoadedAt: Long? = null



    fun start() {

        if (!started) {

            started = true

            load()

        }

    }



    fun load() = act {

        loading = true

        error = null

        try {

            val apptsRes = api.loadAppointments()

            val ordersRes = api.loadOrders()

            val consultsRes = store.getUserId()?.let { api.loadConsultations(it) }

            appointments = apptsRes.requiredBody()

            orders = ordersRes.requiredBody()

            consultations = consultsRes?.requiredBody() ?: emptyList()
            lastLoadedAt = android.os.SystemClock.elapsedRealtime()

        } catch (_: Exception) {

            error = "Your health overview is currently unavailable. Please refresh to retry."

        } finally {

            loading = false

        }

    }



    fun refresh() {

        load()

    }

    fun refreshIfStale() {
        val elapsed = lastLoadedAt?.let { android.os.SystemClock.elapsedRealtime() - it }
        if (elapsed == null || elapsed >= 60_000L) load()
    }

}



@Composable

fun PatientDashboardScreen(onNavigate: (String) -> Unit, @Suppress("UNUSED_PARAMETER") onLogout: () -> Unit) {

    val store = patientStore() ?: return

    val context = LocalContext.current

    val model = patientModel(store, "patient-dashboard") {

        PatientDashboardState(store, RetrofitClient.getInstance(context).getApiService())

    }

    val today = clinicToday()



    LaunchedEffect(model) { model.start() }

    PatientResume(model, { model.refreshIfStale() })

    val owner = store.getUserId()
    val role = store.getUserRole() ?: "Patient"
    val notifScope = remember(owner, role, store.snapshot().generation, store.getBaseUrl()) {
        NativeReadScope(owner ?: "", role, store.getBaseUrl(), store.snapshot().generation)
    }
    val notifModel = androidx.lifecycle.viewmodel.compose.viewModel<NotificationViewModel>(
        key = "${owner}:${store.getBaseUrl()}:${store.snapshot().generation}:patient-dashboard-notifications",
        factory = object : androidx.lifecycle.ViewModelProvider.Factory {
            @Suppress("UNCHECKED_CAST")
            override fun <T : androidx.lifecycle.ViewModel> create(modelClass: Class<T>): T {
                return NotificationViewModel(notifScope, RetrofitClient.getInstance(context).getApiService()) as T
            }
        }
    )
    val notifPage by notifModel.pager.pages.collectAsState()
    var showNotificationMenu by remember { mutableStateOf(false) }
    var notifFilter by remember { mutableStateOf("all") }



    val todayFormatted = runCatching {

        LocalDate.parse(today).format(DateTimeFormatter.ofPattern("EEEE, MMMM d, yyyy", Locale.ENGLISH))

    }.getOrDefault(today)



    val confirmedAppts = model.appointments.filter {

        appointmentStatusKey(it.status) == "confirmed" && it.displayDate >= today

    }

    val pendingAppts = model.appointments.filter {

        appointmentStatusKey(it.status) == "pending" && it.displayDate >= today

    }

    val activeOrders = model.orders.filter {

        val s = it.status?.trim()?.lowercase() ?: ""

        s !in listOf("completed", "cancelled", "canceled", "declined")

    }

    val nextAppt = (confirmedAppts + pendingAppts).minByOrNull { it.displayDate + " " + (it.time ?: "99:99") }



    Scaffold(

        topBar = {

            NativeAppBar(

                title = "My Health",

                actions = {

                    IconButton(
                        onClick = {
                            model.refresh()
                            notifModel.refresh()
                        },
                        modifier = Modifier.size(48.dp)
                    ) {
                        Icon(Icons.Default.Refresh, contentDescription = "Refresh")
                    }

                    Box {
                        val unreadCount = if (notifPage.started) notifPage.items.count { !it.read } else 0
                        IconButton(
                            onClick = {
                                showNotificationMenu = !showNotificationMenu
                                if (showNotificationMenu) notifModel.refresh()
                            },
                            modifier = Modifier.size(48.dp)
                        ) {
                            if (unreadCount > 0) {
                                BadgedBox(
                                    badge = {
                                        Badge(containerColor = MaterialTheme.colorScheme.primary) {
                                            Text(
                                                text = if (unreadCount > 99) "99+" else unreadCount.toString(),
                                                color = MaterialTheme.colorScheme.onPrimary
                                            )
                                        }
                                    }
                                ) {
                                    Icon(Icons.Default.Notifications, contentDescription = "Notifications ($unreadCount unread)")
                                }
                            } else {
                                Icon(Icons.Default.Notifications, contentDescription = "Notifications")
                            }
                        }

                        DropdownMenu(
                            expanded = showNotificationMenu,
                            onDismissRequest = { showNotificationMenu = false },
                            modifier = Modifier
                                .widthIn(min = 320.dp, max = 360.dp)
                                .heightIn(max = 520.dp)
                        ) {
                            NotificationDropdownContent(
                                notifPage = notifPage,
                                marking = notifModel.marking,
                                filter = notifFilter,
                                onFilterChange = { notifFilter = it },
                                onRefresh = { notifModel.refresh() },
                                onMarkRead = { id -> notifModel.mark(id) },
                                onMarkAllRead = { notifModel.mark(null) },
                                onOpenItem = { item ->
                                    val dest = notificationDestination(item, "Patient")
                                    notifModel.mark(item.id) {
                                        showNotificationMenu = false
                                        when (dest) {
                                            "patient_appointments" -> onNavigate("patient_appointments")
                                            "patient_orders" -> onNavigate("patient_orders")
                                            "patient_history" -> onNavigate("patient_history")
                                            "patient_diagnoses" -> onNavigate("patient_diagnoses")
                                            "patient_medications" -> onNavigate("patient_medications")
                                            "patient_records" -> onNavigate("patient_records")
                                            "patient_documents" -> onNavigate("patient_documents")
                                            else -> if (dest != null) onNavigate(dest)
                                        }
                                    }
                                },
                                onClose = { showNotificationMenu = false },
                                role = "Patient"
                            )
                        }
                    }

                }

            )

        },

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

                    Text("YOUR PATIENT PORTAL", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.primary, letterSpacing = 1.2.sp)

                    Text("Your health overview", style = MaterialTheme.typography.headlineMedium, fontWeight = FontWeight.Bold)

                    Text(todayFormatted, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)

                }

            }



            // Summary Metric Cards (2x2 grid matching Web Dashboard)

            item {

                Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {

                    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {

                        DashboardSummaryTile(

                            label = "Upcoming appointments",

                            count = confirmedAppts.size.toString(),

                            note = if (confirmedAppts.isNotEmpty()) "Confirmed visits" else "No confirmed",

                            icon = Icons.Default.CalendarToday,

                            tone = Tone.info,

                            bgColor = Tone.infoContainer,

                            onClick = { onNavigate("patient_appointments") },

                            modifier = Modifier.weight(1f)

                        )

                        DashboardSummaryTile(

                            label = "Pending requests",

                            count = pendingAppts.size.toString(),

                            note = if (pendingAppts.isNotEmpty()) "Awaiting approval" else "None pending",

                            icon = Icons.Default.Schedule,

                            tone = Tone.muted,

                            bgColor = Tone.sunken,

                            onClick = { onNavigate("patient_appointments") },

                            modifier = Modifier.weight(1f)

                        )

                    }

                    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {

                        DashboardSummaryTile(

                            label = "Active orders",

                            count = activeOrders.size.toString(),

                            note = if (activeOrders.isNotEmpty()) "From care team" else "All current",

                            icon = Icons.AutoMirrored.Filled.Assignment,

                            tone = Tone.teal,

                            bgColor = Tone.tealContainer,

                            onClick = { onNavigate("patient_orders") },

                            modifier = Modifier.weight(1f)

                        )

                        DashboardSummaryTile(

                            label = "Visit records",

                            count = model.consultations.size.toString(),

                            note = "Consultation history",

                            icon = Icons.Default.History,

                            tone = Tone.violet,

                            bgColor = Tone.violetContainer,

                            onClick = { onNavigate("patient_history") },

                            modifier = Modifier.weight(1f)

                        )

                    }

                }

            }



            // Next Appointment preview

            item {

                Surface(

                    shape = RoundedCornerShape(20.dp),

                    color = MaterialTheme.colorScheme.surface,

                    border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),

                    modifier = Modifier.fillMaxWidth()

                ) {

                    Column(Modifier.padding(18.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {

                        Row(

                            modifier = Modifier.fillMaxWidth(),

                            horizontalArrangement = Arrangement.SpaceBetween,

                            verticalAlignment = Alignment.CenterVertically

                        ) {

                            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {

                                Icon(Icons.Default.CalendarToday, contentDescription = null, tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(18.dp))

                                Text("Next appointment", fontWeight = FontWeight.Bold, fontSize = 15.sp)

                            }

                            TextButton(onClick = { onNavigate("patient_appointments") }) {

                                Text("All appointments", fontSize = 12.sp)

                                Spacer(Modifier.width(4.dp))

                                Icon(Icons.AutoMirrored.Filled.ArrowForward, contentDescription = null, modifier = Modifier.size(12.dp))

                            }

                        }



                        if (nextAppt != null) {

                            val isConfirmed = appointmentStatusKey(nextAppt.status) == "confirmed"

                            Surface(

                                shape = RoundedCornerShape(16.dp),

                                color = if (isConfirmed) Tone.infoContainer else Tone.sunken,

                                border = androidx.compose.foundation.BorderStroke(1.dp, if (isConfirmed) Tone.infoBorder else Tone.line),

                                modifier = Modifier.fillMaxWidth()

                            ) {

                                Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {

                                    Row(

                                        modifier = Modifier.fillMaxWidth(),

                                        horizontalArrangement = Arrangement.SpaceBetween,

                                        verticalAlignment = Alignment.CenterVertically

                                    ) {

                                        Column {

                                            Text(nextAppt.type ?: "Consultation", fontWeight = FontWeight.Bold, fontSize = 16.sp)

                                            Text(formatDoctorName(nextAppt.doctorName), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)

                                        }

                                        PatientStatusBadge(nextAppt.status)

                                    }

                                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {

                                        Icon(Icons.Default.CalendarToday, contentDescription = null, tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(14.dp))

                                        Text(formatClinicDate(nextAppt.displayDate), fontSize = 13.sp, fontWeight = FontWeight.Medium)

                                        Spacer(Modifier.width(8.dp))

                                        Icon(Icons.Default.Schedule, contentDescription = null, tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(14.dp))

                                        Text("${formatClinicTime(nextAppt.time)} · Asia/Manila", fontSize = 13.sp, fontWeight = FontWeight.Medium)

                                    }

                                    if (!isConfirmed) {

                                        Text("This is your requested time. The clinic still needs to confirm your appointment.", style = MaterialTheme.typography.bodySmall, color = Tone.muted)

                                    }

                                }

                            }

                        } else if (!model.loading) {

                            CareEmptyState(

                                title = "No upcoming appointments",

                                description = "You can request a visit or check past bookings in Appointments.",

                                icon = Icons.Default.EventAvailable

                            )

                        }

                    }

                }

            }



            // Active Care Orders Preview

            item {

                Surface(

                    shape = RoundedCornerShape(20.dp),

                    color = MaterialTheme.colorScheme.surface,

                    border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),

                    modifier = Modifier.fillMaxWidth()

                ) {

                    Column(Modifier.padding(18.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {

                        Row(

                            modifier = Modifier.fillMaxWidth(),

                            horizontalArrangement = Arrangement.SpaceBetween,

                            verticalAlignment = Alignment.CenterVertically

                        ) {

                            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {

                                Icon(Icons.AutoMirrored.Filled.Assignment, contentDescription = null, tint = Tone.teal, modifier = Modifier.size(18.dp))

                                Text("Your care orders", fontWeight = FontWeight.Bold, fontSize = 15.sp)

                            }

                            TextButton(onClick = { onNavigate("patient_orders") }) {

                                Text("View all orders", fontSize = 12.sp)

                                Spacer(Modifier.width(4.dp))

                                Icon(Icons.AutoMirrored.Filled.ArrowForward, contentDescription = null, modifier = Modifier.size(12.dp))

                            }

                        }



                        if (activeOrders.isNotEmpty()) {

                            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {

                                activeOrders.take(3).forEach { order ->

                                    Surface(

                                        shape = RoundedCornerShape(12.dp),

                                        color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.4f),

                                        modifier = Modifier.fillMaxWidth()

                                    ) {

                                        Row(

                                            modifier = Modifier.padding(12.dp),

                                            verticalAlignment = Alignment.CenterVertically,

                                            horizontalArrangement = Arrangement.spacedBy(10.dp)

                                        ) {

                                            Surface(shape = RoundedCornerShape(8.dp), color = Tone.tealContainer, modifier = Modifier.size(36.dp)) {

                                                Box(contentAlignment = Alignment.Center) {

                                                    Icon(Icons.AutoMirrored.Filled.Assignment, contentDescription = null, tint = Tone.teal, modifier = Modifier.size(18.dp))

                                                }

                                            }

                                            Column(Modifier.weight(1f)) {

                                                Text(order.type ?: "Clinical order", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant, fontWeight = FontWeight.SemiBold)

                                                val detailText = order.details?.takeIf { it.isNotBlank() }

                                                    ?: order.allMedications.firstOrNull()?.name

                                                    ?: "Details available on Orders page"

                                                Text(cleanClinicalText(detailText), fontSize = 13.sp, fontWeight = FontWeight.Medium, maxLines = 1)

                                                Text(order.displayDate, fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

                                            }

                                        }

                                    }

                                }

                            }

                        } else if (!model.loading) {

                            Text("No active orders to show. You can review previous orders and instructions on the Orders page.", fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

                        }

                    }

                }

            }



            // Explore your records (Shortcuts)

            item {

                Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {

                    Text("Explore your records", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)

                    RecordShortcutCard(

                        title = "Clinical diagnoses",

                        description = "Review assessments and diagnosis findings from your doctor.",

                        icon = Icons.Default.MedicalServices,

                        tone = Tone.violet,

                        bgColor = Tone.violetContainer,

                        onClick = { onNavigate("patient_diagnoses") },

                        modifier = Modifier.fillMaxWidth()

                    )

                    RecordShortcutCard(

                        title = "Medications",

                        description = "Review your active prescriptions and medication records.",

                        icon = Icons.Default.Medication,

                        tone = Tone.teal,

                        bgColor = Tone.tealContainer,

                        onClick = { onNavigate("patient_medications") },

                        modifier = Modifier.fillMaxWidth()

                    )

                    RecordShortcutCard(

                        title = "Records & certificates",

                        description = "Request and download official clinic documents and test reports.",

                        icon = Icons.Default.Description,

                        tone = Tone.info,

                        bgColor = Tone.infoContainer,

                        onClick = { onNavigate("patient_records") },

                        modifier = Modifier.fillMaxWidth()

                    )

                }

            }



            // Looking for a previous visit banner

            item {

                Surface(

                    shape = RoundedCornerShape(16.dp),

                    color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f),

                    border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),

                    modifier = Modifier.fillMaxWidth().clickable { onNavigate("patient_history") }

                ) {

                    Row(

                        modifier = Modifier.padding(14.dp),

                        verticalAlignment = Alignment.CenterVertically,

                        horizontalArrangement = Arrangement.spacedBy(12.dp)

                    ) {

                        Surface(shape = CircleShape, color = Tone.infoContainer, modifier = Modifier.size(40.dp)) {

                            Box(contentAlignment = Alignment.Center) {

                                Icon(Icons.Default.History, contentDescription = null, tint = Tone.info, modifier = Modifier.size(20.dp))

                            }

                        }

                        Column(Modifier.weight(1f)) {

                            Text("Looking for a previous visit?", fontWeight = FontWeight.Bold, fontSize = 13.sp)

                            Text("Your visit history contains recorded notes and measurements.", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

                        }

                        Icon(Icons.AutoMirrored.Filled.ArrowForward, contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.size(16.dp))

                    }

                }

            }

        }

    }

}



@Composable

private fun DashboardSummaryTile(

    label: String,

    count: String,

    note: String,

    icon: ImageVector,

    tone: Color,

    bgColor: Color,

    onClick: () -> Unit,

    modifier: Modifier = Modifier

) {

    Surface(

        onClick = onClick,

        modifier = modifier,

        shape = RoundedCornerShape(18.dp),

        color = MaterialTheme.colorScheme.surface,

        border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant)

    ) {

        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {

            Row(

                modifier = Modifier.fillMaxWidth(),

                horizontalArrangement = Arrangement.SpaceBetween,

                verticalAlignment = Alignment.Top

            ) {

                Text(
                    text = label,
                    fontSize = 12.sp,
                    fontWeight = FontWeight.Medium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    maxLines = 2,
                    lineHeight = 16.sp,
                    modifier = Modifier.weight(1f).padding(end = 4.dp)
                )

                Surface(shape = RoundedCornerShape(10.dp), color = bgColor, modifier = Modifier.size(32.dp)) {

                    Box(contentAlignment = Alignment.Center) {

                        Icon(icon, contentDescription = null, tint = tone, modifier = Modifier.size(16.dp))

                    }

                }

            }

            Text(count, fontSize = 24.sp, fontWeight = FontWeight.Bold)

            Row(

                modifier = Modifier.fillMaxWidth(),

                horizontalArrangement = Arrangement.SpaceBetween,

                verticalAlignment = Alignment.CenterVertically

            ) {

                Text(
                    text = note,
                    fontSize = 11.sp,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.weight(1f)
                )

                Icon(Icons.AutoMirrored.Filled.ArrowForward, contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.size(12.dp))

            }

        }

    }

}



@Composable

private fun RecordShortcutCard(

    title: String,

    description: String,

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

        Row(

            modifier = Modifier.padding(14.dp),

            verticalAlignment = Alignment.CenterVertically,

            horizontalArrangement = Arrangement.spacedBy(12.dp)

        ) {

            Surface(shape = RoundedCornerShape(12.dp), color = bgColor, modifier = Modifier.size(40.dp)) {

                Box(contentAlignment = Alignment.Center) {

                    Icon(icon, contentDescription = null, tint = tone, modifier = Modifier.size(20.dp))

                }

            }

            Column(Modifier.weight(1f)) {

                Text(title, fontWeight = FontWeight.SemiBold, fontSize = 13.sp)

                Text(
                    text = description,
                    fontSize = 11.sp,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis
                )

            }

            Icon(Icons.AutoMirrored.Filled.ArrowForward, contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.size(14.dp))

        }

    }

}



@Composable

private fun CareMetricTile(

    label: String,

    value: String,

    note: String,

    icon: ImageVector,

    color: Color,

    bgColor: Color,

    modifier: Modifier = Modifier

) {

    Surface(

        modifier = modifier,

        shape = RoundedCornerShape(16.dp),

        color = MaterialTheme.colorScheme.surface,

        border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant)

    ) {

        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {

            Row(

                modifier = Modifier.fillMaxWidth(),

                horizontalArrangement = Arrangement.SpaceBetween,

                verticalAlignment = Alignment.CenterVertically

            ) {

                Text(label, fontSize = 11.sp, fontWeight = FontWeight.Medium, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 1)

                Surface(shape = RoundedCornerShape(8.dp), color = bgColor, modifier = Modifier.size(28.dp)) {

                    Box(contentAlignment = Alignment.Center) {

                        Icon(icon, contentDescription = null, tint = color, modifier = Modifier.size(16.dp))

                    }

                }

            }

            Text(value, fontSize = if (value.length > 7) 13.sp else 20.sp, fontWeight = FontWeight.Bold, maxLines = 2, softWrap = true)

            Text(note, fontSize = 10.sp, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 1)

        }

    }

}



@Composable

private fun QuickRequestCard(

    title: String,

    subtitle: String,

    icon: ImageVector,

    onClick: () -> Unit,

    modifier: Modifier = Modifier

) {

    Surface(

        onClick = onClick,

        modifier = modifier,

        shape = RoundedCornerShape(14.dp),

        color = MaterialTheme.colorScheme.surface,

        border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant)

    ) {

        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {

            Surface(shape = RoundedCornerShape(8.dp), color = Tone.infoContainer, modifier = Modifier.size(32.dp)) {

                Box(contentAlignment = Alignment.Center) {

                    Icon(icon, contentDescription = null, tint = Tone.info, modifier = Modifier.size(18.dp))

                }

            }

            Spacer(Modifier.height(2.dp))

            Text(title, fontWeight = FontWeight.Bold, fontSize = 12.sp, maxLines = 1)

            Text(subtitle, fontSize = 10.sp, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 1)

        }

    }

}



@Composable

@OptIn(ExperimentalLayoutApi::class)
private fun PatientVitalsSummaryRow(vitals: PatientVitals, date: String? = null) {

    Surface(

        shape = RoundedCornerShape(12.dp),

        color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.4f),

        modifier = Modifier.fillMaxWidth()

    ) {

        Column(Modifier.padding(10.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {

            Text("VITALS RECORDED", fontSize = 10.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurfaceVariant, letterSpacing = 0.8.sp)
            date?.let { Text(it, fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant) }

            FlowRow(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {

                vitals.bloodPressure?.let { bp ->

                    Column {

                        Text("BP", fontSize = 10.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

                        Text(bp, fontSize = 12.sp, fontWeight = FontWeight.SemiBold)

                    }

                }

                vitals.heartRate?.let { hr ->

                    Column {

                        Text("HR", fontSize = 10.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

                        Text(hr, fontSize = 12.sp, fontWeight = FontWeight.SemiBold)

                    }

                }

                vitals.temperature?.let { temp ->

                    Column {

                        Text("Temp", fontSize = 10.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

                        Text(temp, fontSize = 12.sp, fontWeight = FontWeight.SemiBold)

                    }

                }

                vitals.oxygenSaturation?.let { o2 ->

                    Column {

                        Text("SpO2", fontSize = 10.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

                        Text(o2, fontSize = 12.sp, fontWeight = FontWeight.SemiBold)

                    }

                }

                vitals.respiratoryRate?.let { rr ->

                    Column {

                        Text("RR", fontSize = 10.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

                        Text(rr, fontSize = 12.sp, fontWeight = FontWeight.SemiBold)

                    }

                }

            }

        }

    }

}



// ---------------------------------------------------------------------------

// Doctor's Orders Presentation and Models (aligned with web patientOrders.js)

// ---------------------------------------------------------------------------



data class LabStatusPresentation(

    val label: String,

    val containerColor: Color,

    val contentColor: Color,

    val canUpload: Boolean

)



fun labPresentation(row: JsonObject, palette: com.example.ehrnexus.ui.theme.StatusPalette = com.example.ehrnexus.ui.theme.LightStatusPalette): LabStatusPresentation {

    val status = row.text("status")?.trim()?.lowercase(Locale.ENGLISH) ?: ""

    val attached = !row.text("resultUrl").isNullOrBlank() || !row.text("resultId").isNullOrBlank()

    val cancelled = status in listOf("cancelled", "canceled")

    val isCompleted = status == "completed"

    val isSubmitted = attached || status == "submitted"

    val canUpload = !cancelled && !isCompleted && !isSubmitted && !attached



    return when {

        cancelled -> LabStatusPresentation(

            label = "Cancelled",

            containerColor = palette.neutralContainer,

            contentColor = palette.neutral,

            canUpload = false

        )

        isCompleted -> LabStatusPresentation(

            label = "Reviewed by clinic",

            containerColor = palette.successContainer,

            contentColor = palette.success,

            canUpload = false

        )

        isSubmitted -> LabStatusPresentation(

            label = "Submitted for review",

            containerColor = palette.infoContainer,

            contentColor = palette.info,

            canUpload = false

        )

        else -> LabStatusPresentation(

            label = "Awaiting upload",

            containerColor = palette.neutralContainer,

            contentColor = palette.neutral,

            canUpload = canUpload

        )

    }

}



fun extractOrderDate(row: JsonObject): String? {
    val dateStr = row.text("date") ?: row.text("encounterDate") ?: row.text("created_at") ?: row.text("reportedAt")
    if (!dateStr.isNullOrBlank()) return dateStr
    val dateElem = row.get("date") ?: row.get("created_at")
    if (dateElem != null && dateElem.isJsonObject) {
        val seconds = dateElem.asJsonObject.text("_seconds")?.toLongOrNull()
        if (seconds != null) {
            return runCatching {
                java.time.Instant.ofEpochSecond(seconds).atZone(ManilaZone).toLocalDate().toString()
            }.getOrNull()
        }
    }
    return null
}

fun orderKind(row: JsonObject): String {
    val type = row.text("type")?.trim()?.lowercase(Locale.ENGLISH) ?: ""
    return when {
        type in listOf("prescription", "medication", "medicine", "prescriptions") -> "prescriptions"
        type in listOf("laboratory request", "lab", "lab test", "laboratory") || type.contains("lab", ignoreCase = true) -> "labs"
        else -> "other"
    }
}

data class ParsedOrderMedication(
    val name: String,
    val genericName: String?,
    val dosage: String?,
    val frequency: String?,
    val duration: String?,
    val sig: String?
)

fun parseOrderMedications(row: JsonObject): List<ParsedOrderMedication> {
    val arr = row.getAsJsonArray("medications")
    if (arr != null && arr.size() > 0) {
        val list = mutableListOf<ParsedOrderMedication>()
        for (el in arr) {
            if (el.isJsonObject) {
                val obj = el.asJsonObject
                val rawName = obj.text("name") ?: obj.text("genericName") ?: "Medication"
                list.add(
                    ParsedOrderMedication(
                        name = cleanClinicalText(rawName),
                        genericName = cleanClinicalText(obj.text("genericName")),
                        dosage = cleanClinicalText(obj.text("dosage") ?: obj.text("dose")),
                        frequency = cleanClinicalText(obj.text("frequency")),
                        duration = cleanClinicalText(obj.text("duration")),
                        sig = cleanClinicalText(obj.text("sig") ?: obj.text("instructions"))
                    )
                )
            }
        }
        return list
    }
    val details = row.text("details")
    val type = row.text("type")?.trim()?.lowercase(Locale.ENGLISH) ?: ""
    if (!details.isNullOrBlank() && type in listOf("prescription", "medication", "medicine", "prescriptions")) {
        return details.split(Regex("[;\n]"))
            .map { it.trim() }
            .filter { it.isNotBlank() }
            .map { ParsedOrderMedication(name = cleanClinicalText(it), genericName = null, dosage = null, frequency = null, duration = null, sig = null) }
    }
    return emptyList()
}

data class PatientOrderGroup(
    val key: String,
    val day: String?,
    val doctor: String,
    val visitId: String?,
    val linked: Boolean,
    val orders: List<JsonObject>
)

private class PatientOrderGroupBuilder(
    val key: String,
    var day: String?,
    var doctor: String,
    val visitId: String?,
    val linked: Boolean,
    val orders: MutableList<JsonObject> = mutableListOf()
) {
    fun build(): PatientOrderGroup = PatientOrderGroup(
        key = key,
        day = day,
        doctor = if (doctor.isBlank()) "Clinician not recorded" else doctor,
        visitId = visitId,
        linked = linked,
        orders = orders.toList()
    )
}

fun buildPatientOrderGroups(orders: List<JsonObject>, consultations: List<JsonObject> = emptyList()): List<PatientOrderGroup> {
    val groups = linkedMapOf<String, PatientOrderGroupBuilder>()

    // 1. Pre-populate groups from consultations (matching web patientOrderGroups in patientOrders.js)
    consultations.forEachIndexed { index, visit ->
        val visitId = visit.recordId() ?: visit.text("id")
        val key = visitId ?: "visit-$index"
        val day = extractOrderDate(visit)
        val doctor = formatDoctorName(visit.text("doctorName") ?: visit.text("doctor"))
        groups[key] = PatientOrderGroupBuilder(
            key = key,
            day = day,
            doctor = doctor,
            visitId = visitId,
            linked = visitId != null
        )
    }

    // 2. Add valid orders (excluding draft/unsigned)
    val validOrders = orders.filter { row ->
        val status = row.text("status")?.trim()?.lowercase(Locale.ENGLISH) ?: ""
        status !in listOf("draft", "unsigned")
    }

    validOrders.forEachIndexed { index, row ->
        val consultId = row.text("consultationId")?.takeIf { it.isNotBlank() }
        val key = consultId ?: "unlinked-order-$index-${row.recordId() ?: index}"
        val builder = groups.getOrPut(key) {
            val day = extractOrderDate(row)
            val doctor = formatDoctorName(row.text("doctorName") ?: row.text("doctor"))
            PatientOrderGroupBuilder(
                key = key,
                day = day,
                doctor = doctor,
                visitId = null,
                linked = consultId != null
            )
        }
        if (builder.doctor == "Clinician not recorded" || builder.doctor.isBlank()) {
            builder.doctor = formatDoctorName(row.text("doctorName") ?: row.text("doctor"))
        }
        if (builder.day.isNullOrBlank()) {
            builder.day = extractOrderDate(row)
        }
        builder.orders.add(row)
    }

    // 3. Return only groups that actually have orders, sorted newest first (matching web)
    return groups.values
        .filter { it.orders.isNotEmpty() }
        .map { it.build() }
        .sortedByDescending { it.day ?: "" }
}

fun groupMatchesSearch(group: PatientOrderGroup, query: String): Boolean {

    if (query.isBlank()) return true

    val q = query.trim().lowercase(Locale.ENGLISH)

    if (group.doctor.lowercase(Locale.ENGLISH).contains(q)) return true

    if (group.day?.lowercase(Locale.ENGLISH)?.contains(q) == true) return true

    if (formatClinicDate(group.day).lowercase(Locale.ENGLISH).contains(q)) return true



    for (order in group.orders) {

        val details = order.text("details")?.lowercase(Locale.ENGLISH) ?: ""

        val name = order.text("name")?.lowercase(Locale.ENGLISH) ?: ""

        val type = order.text("type")?.lowercase(Locale.ENGLISH) ?: ""

        val resultNotes = order.text("resultNotes")?.lowercase(Locale.ENGLISH) ?: ""

        if (details.contains(q) || name.contains(q) || type.contains(q) || resultNotes.contains(q)) return true



        val meds = parseOrderMedications(order)

        for (m in meds) {

            if (m.name.lowercase(Locale.ENGLISH).contains(q)) return true

            if (m.genericName?.lowercase(Locale.ENGLISH)?.contains(q) == true) return true

            if (m.sig?.lowercase(Locale.ENGLISH)?.contains(q) == true) return true

        }

    }

    return false

}



fun groupMatchesFilter(group: PatientOrderGroup, filter: String): Boolean {

    return when (filter) {

        "all", "All" -> true

        "prescriptions", "With prescriptions" -> group.orders.any { orderKind(it) == "prescriptions" }

        "labs", "With lab requests" -> group.orders.any { orderKind(it) == "labs" }

        "awaiting", "Awaiting lab upload" -> group.orders.any { orderKind(it) == "labs" && labPresentation(it).canUpload }

        "other", "With other orders" -> group.orders.any { orderKind(it) == "other" }

        else -> true

    }

}



// ---------------------------------------------------------------------------

// Dialogs

// ---------------------------------------------------------------------------



@Composable

private fun PatientConsultationDetailDialog(

    row: JsonObject,

    onDismiss: () -> Unit

) {

    val date = formatClinicDate(patientEncounterDay(row))

    val time = formatClinicTime(row.text("time"))

    val doctor = patientVisitDoctor(row)

    val type = cleanClinicalText(row.text("type") ?: "Consultation")

    val status = row.text("status")
    val presentation = patientVisitStatus(status, com.example.ehrnexus.ui.theme.LocalStatusPalette.current)

    val isFinalized = patientVisitState(status) == "finalized"

    val diagnosis = cleanClinicalText(row.text("finalDiagnosis"))

    val soapObj = row["soap"]?.takeIf { it.isJsonObject }?.asJsonObject

    val assessment = cleanClinicalText(soapObj?.text("assessment"))

    val plan = cleanClinicalText(soapObj?.text("plan"))

    val vitals = patientEncounterVitals(row)



    AlertDialog(

        onDismissRequest = onDismiss,

        title = {

            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {

                Text(type, fontWeight = FontWeight.Bold, fontSize = 18.sp)

                Text("Encounter date: $date · $time", fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

            }

        },

        text = {

            LazyColumn(

                modifier = Modifier.fillMaxWidth(),

                verticalArrangement = Arrangement.spacedBy(12.dp)

            ) {

                item {

                    Row(

                        modifier = Modifier.fillMaxWidth(),

                        horizontalArrangement = Arrangement.SpaceBetween,

                        verticalAlignment = Alignment.CenterVertically

                    ) {

                        Text("Clinician: $doctor", fontSize = 13.sp, fontWeight = FontWeight.Medium, modifier = Modifier.weight(1f))

                        PatientGenericBadge(

                            label = presentation.label,

                            containerColor = presentation.containerColor,

                            contentColor = presentation.contentColor

                        )

                    }

                }



                if (!isFinalized) {

                    item {

                        Surface(

                            shape = RoundedCornerShape(12.dp),

                            color = Tone.sunken,

                            border = androidx.compose.foundation.BorderStroke(1.dp, Tone.line),

                            modifier = Modifier.fillMaxWidth()

                        ) {

                            Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {

                                Text(presentation.label, fontWeight = FontWeight.Bold, fontSize = 13.sp, color = Tone.ink)

                                Text(

                                    patientVisitNotice(status),

                                    fontSize = 12.sp,

                                    color = Tone.muted

                                )

                            }

                        }

                    }

                } else {

                    if (diagnosis.isNotBlank()) {

                        item {

                            Surface(

                                shape = RoundedCornerShape(12.dp),

                                color = Tone.violetContainer,

                                border = androidx.compose.foundation.BorderStroke(1.dp, Tone.violetBorder),

                                modifier = Modifier.fillMaxWidth()

                            ) {

                                Column(Modifier.padding(12.dp)) {

                                    Text("RECORDED DIAGNOSIS", fontSize = 10.sp, fontWeight = FontWeight.Bold, color = Tone.violet, letterSpacing = 1.sp)

                                    Spacer(Modifier.height(4.dp))

                                    Text(diagnosis, fontSize = 14.sp, fontWeight = FontWeight.Bold, color = Tone.violet)

                                }

                            }

                        }

                    }



                    if (vitals != null) {

                        item {

                            PatientVitalsSummaryRow(vitals, date)

                        }

                    }



                    if (assessment.isNotBlank()) {

                        item {

                            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {

                                Text("Doctor Assessment", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurfaceVariant)

                                Text(assessment, fontSize = 13.sp)

                            }

                        }

                    }



                    if (plan.isNotBlank()) {

                        item {

                            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {

                                Text("Care Plan & Instructions", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurfaceVariant)

                                Text(plan, fontSize = 13.sp)

                            }

                        }

                    }



                    // Doctor Addenda

                    patientVisitAddenda(row).takeIf { it.isNotEmpty() }?.let { addendaArr ->

                        item {

                            Surface(

                                shape = RoundedCornerShape(10.dp),

                                color = Tone.sunken,

                                border = androidx.compose.foundation.BorderStroke(1.dp, Tone.line),

                                modifier = Modifier.fillMaxWidth()

                            ) {

                                Column(Modifier.padding(10.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {

                                    Text("Addenda / Amendments from Clinician", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = Tone.muted)

                                    addendaArr.forEach { update ->
                                        Text(formatClinicDate(update.day), fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                        Text(update.text, fontSize = 12.sp, color = Tone.ink)

                                    }

                                }

                            }

                        }

                    }

                }

            }

        },

        confirmButton = {

            Button(onClick = onDismiss) {

                Text("Close")

            }

        }

    )

}



@Composable

private fun PatientRequestDetailsDialog(

    row: JsonObject,

    onDismiss: () -> Unit,

    onOpenDoc: (String) -> Unit

) {

    val type = cleanClinicalText(row.text("type") ?: "Document Request")

    val id = row.recordId() ?: "submission"

    val date = formatClinicDate(patientRecordDay(row["date"]).ifBlank { patientRecordDay(row["requestedAt"]) })

    val targetDate = patientRecordDay(row["dueDate"]).ifBlank { patientRecordDay(row["targetDate"]) }.takeIf { it.isNotBlank() }?.let { formatClinicDate(it) }

    val reason = cleanClinicalText(row.text("reason"))

    val status = row.text("status") ?: "Submitted"

    val remarks = cleanClinicalText(row.text("remarks") ?: row.text("reviewNotes"))

    val pres = requestStatusPresentation(status, com.example.ehrnexus.ui.theme.LocalStatusPalette.current)



    AlertDialog(

        onDismissRequest = onDismiss,

        title = {

            Text(type, fontWeight = FontWeight.Bold, fontSize = 18.sp)

        },

        text = {

            Column(

                modifier = Modifier.fillMaxWidth().verticalScroll(rememberScrollState()),

                verticalArrangement = Arrangement.spacedBy(12.dp)

            ) {

                Row(

                    modifier = Modifier.fillMaxWidth(),

                    horizontalArrangement = Arrangement.SpaceBetween,

                    verticalAlignment = Alignment.CenterVertically

                ) {

                    Text("Status", fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

                    Surface(

                        shape = RoundedCornerShape(20.dp),

                        color = pres.containerColor

                    ) {

                        Row(

                            modifier = Modifier.padding(horizontal = 10.dp, vertical = 4.dp),

                            verticalAlignment = Alignment.CenterVertically,

                            horizontalArrangement = Arrangement.spacedBy(4.dp)

                        ) {

                            Icon(pres.icon, contentDescription = null, tint = pres.contentColor, modifier = Modifier.size(13.dp))

                            Text(pres.label, fontSize = 11.sp, fontWeight = FontWeight.SemiBold, color = pres.contentColor)

                        }

                    }

                }



                HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.5f))



                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {

                    Text("Date submitted", fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

                    Text(date, fontSize = 12.sp, fontWeight = FontWeight.Medium)

                }



                if (targetDate != null) {

                    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {

                        Text("Target completion", fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

                        Text(targetDate, fontSize = 12.sp, fontWeight = FontWeight.Medium)

                    }

                }



                if (reason.isNotBlank()) {

                    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {

                        Text("Purpose / Reason", fontSize = 12.sp, fontWeight = FontWeight.SemiBold, color = MaterialTheme.colorScheme.onSurfaceVariant)

                        Surface(

                            shape = RoundedCornerShape(10.dp),

                            color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.4f),

                            modifier = Modifier.fillMaxWidth()

                        ) {

                            Text(reason, fontSize = 12.sp, fontStyle = FontStyle.Italic, modifier = Modifier.padding(10.dp))

                        }

                    }

                }



                if (remarks.isNotBlank()) {

                    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {

                        Text("Clinic remarks", fontSize = 12.sp, fontWeight = FontWeight.SemiBold, color = MaterialTheme.colorScheme.onSurfaceVariant)

                        Text(remarks, fontSize = 12.sp)

                    }

                }



                row["tracking"]?.takeIf { it.isJsonObject }?.asJsonObject?.get("overdue")?.takeIf { it.isJsonPrimitive && it.asJsonPrimitive.isBoolean && it.asBoolean }?.let {
                    Text("Target date overdue", color = MaterialTheme.colorScheme.error, fontSize = 12.sp)
                }
                row.text("declineReason")?.takeIf { it.isNotBlank() }?.let {
                    Text("Decline reason: ${cleanClinicalText(it)}", fontSize = 12.sp)
                }
                row["approval"]?.takeIf { it.isJsonObject }?.asJsonObject?.text("doctorName")?.let {
                    Text("Reviewed and signed by ${formatDoctorName(it)}", fontSize = 12.sp)
                }
                val history = row["history"]?.takeIf { it.isJsonArray }?.asJsonArray?.filter { it.isJsonObject }.orEmpty()
                if (history.isNotEmpty()) {
                    Text("Request history", fontWeight = FontWeight.SemiBold, fontSize = 13.sp)
                    history.forEach { entry ->
                        val event = entry.asJsonObject
                        Text(cleanClinicalText(event.text("event") ?: event.text("status") ?: "Status update"), fontSize = 12.sp, fontWeight = FontWeight.Medium)
                        Text("${cleanClinicalText(event.text("actorName") ?: event.text("role"))} · ${formatClinicDate(patientRecordDay(event["at"]))}", fontSize = 11.sp)
                        event.text("reason")?.let { Text(cleanClinicalText(it), fontSize = 12.sp) }
                    }
                } else Text("Earlier status history was not recorded.", fontSize = 12.sp)
                if (status.equals("released", ignoreCase = true)) {
                    Text("Released: ${formatClinicDate(patientRecordDay(row["releasedAt"]))}", fontSize = 12.sp)
                }
                if (status.equals("released", ignoreCase = true)) {

                    Button(

                        onClick = { onOpenDoc(id) },

                        modifier = Modifier.fillMaxWidth().heightIn(min = 44.dp),

                        shape = RoundedCornerShape(10.dp)

                    ) {

                        Icon(Icons.Default.Download, contentDescription = null, modifier = Modifier.size(16.dp))

                        Spacer(Modifier.width(6.dp))

                        Text("Download released document", fontSize = 13.sp, fontWeight = FontWeight.SemiBold)

                    }

                }

            }

        },

        confirmButton = {

            TextButton(onClick = onDismiss) {

                Text("Close")

            }

        }

    )

}



@Composable fun PatientMedicationsScreen(onBack: () -> Unit, onNavigate: (String) -> Unit = {}) = PatientCareScreen("Medications", onBack, onNavigate)

@Composable fun PatientHistoryScreen(onBack: () -> Unit, onNavigate: (String) -> Unit = {}) = PatientCareScreen("Visits", onBack, onNavigate)

@Composable fun PatientOrdersScreen(onBack: () -> Unit, onNavigate: (String) -> Unit = {}) = PatientCareScreen("Orders", onBack, onNavigate)



@Composable
fun PatientRecordsScreen(initialSection: String = "Documents", onBack: () -> Unit, onNavigate: (String) -> Unit = {}) {
    var section by rememberSaveable { mutableStateOf(initialSection) }
    PatientCareScreen(section, onBack, onNavigate = { route ->
        when (route) {
            "patient_documents" -> section = "Documents"
            "patient_records" -> section = "Requests"
            else -> onNavigate(route)
        }
    }, onRecordsTab = { section = it })
}

@OptIn(ExperimentalMaterial3Api::class)

@Composable fun PatientCareScreen(section: String, onBack: () -> Unit, onNavigate: (String) -> Unit = {}, onRecordsTab: ((String) -> Unit)? = null) {

    val store = patientStore() ?: return

    val context = LocalContext.current

    val model = patientModel(store, "patient-care:$section") {

        PatientRecordsState(store, RetrofitClient.getInstance(context).getApiService(), section)

    }

    if (!model.current()) return

    val page by model.pager.pages.collectAsState()

    LaunchedEffect(model) { model.start() }

    PatientResume(model, { model.refresh() }, { model.pause() })



    var request by remember { mutableStateOf(false) }

    var requestType by remember { mutableStateOf("Medical Certificate") }

    var upload by remember { mutableStateOf(false) }

    var uploadOrder by remember { mutableStateOf<String?>(null) }

    var replacement by remember { mutableStateOf<String?>(null) }

    var document by remember { mutableStateOf<Pair<String, String>?>(null) }

    var selectedRequest by remember { mutableStateOf<JsonObject?>(null) }



    val recordItems = remember(page.items, section) {
        when (section) {
            "Visits", "Diagnoses" -> page.items.sortedByDescending { patientEncounterDay(it).ifBlank { it.text("encounterDate") ?: it.text("date") ?: "" } }
            "Medications" -> page.items.sortedByDescending {
                patientRecordDay(it["startDate"]).ifBlank {
                    patientRecordDay(it["date"]).ifBlank {
                        patientRecordDay(it["created_at"]).ifBlank {
                            it.text("startDate") ?: it.text("date") ?: it.text("created_at") ?: ""
                        }
                    }
                }
            }
            else -> page.items
        }
    }
    fun recordYear(row: JsonObject): String? = if (section == "Visits") patientEncounterDay(row).takeIf { it.isNotBlank() }?.take(4)
        else listOf("encounterDate", "date", "created_at", "reportedAt", "requestedAt").firstNotNullOfOrNull { field -> patientRecordDay(row[field]).takeIf { it.isNotBlank() }?.take(4) }
    // Dynamic record years

    val allYears = remember(page.items) {

        page.items.mapNotNull { row ->

            recordYear(row)

        }.distinct().sortedDescending()

    }



    fun matchesYear(row: JsonObject): Boolean {

        if (model.yearFilter == "All") return true

        val y = recordYear(row)

        return y == model.yearFilter

    }



    // Orders specific grouping and calculations (aligned with web patientOrders.js)

    val orderGroups = remember(page.items, model.consultations) {
        if (section == "Orders") buildPatientOrderGroups(page.items, model.consultations) else emptyList()
    }

    val allGroupOrders = remember(orderGroups) {

        orderGroups.flatMap { it.orders }

    }

    val orderPrescriptionsCount = remember(allGroupOrders) {

        allGroupOrders.count { orderKind(it) == "prescriptions" }

    }

    val orderLabsCount = remember(allGroupOrders) {

        allGroupOrders.count { orderKind(it) == "labs" }

    }

    val orderAwaitingCount = remember(allGroupOrders) {

        allGroupOrders.count { orderKind(it) == "labs" && labPresentation(it).canUpload }

    }



    val matchingOrderGroups = remember(orderGroups, model.search, model.filter, model.yearFilter) {

        if (section != "Orders") emptyList()

        else {

            orderGroups.filter { group ->

                (model.yearFilter == "All" || extractRecordYear(group.day) == model.yearFilter) &&

                groupMatchesSearch(group, model.search) &&

                groupMatchesFilter(group, model.filter)

            }

        }

    }



    val visible = recordItems.filter { row ->

        (if (section == "Visits") patientVisitMatches(row, model.search) else PatientRecords.matches(row, model.search)) &&

                matchesYear(row) &&

                (section != "Orders" || PatientRecords.visibleOrder(row)) &&

                (section != "Diagnoses" || PatientRecords.diagnosis(row) != null) &&

                (section != "Visits" || model.filter == "All" || when (model.filter) {
                    "Draft" -> row.text("status")?.trim()?.equals("draft", true) == true
                    "Finalized" -> patientVisitState(row.text("status")) == "finalized"
                    "In progress" -> patientVisitState(row.text("status")) == "progress"
                    "Completed" -> patientVisitState(row.text("status")) == "completed"
                    "Cancelled" -> patientVisitState(row.text("status")) == "cancelled"
                    "Status not recorded" -> patientVisitState(row.text("status")) == "unknown"
                    else -> false
                }) &&
                (section != "Medications" || PatientRecords.medicationMatches(row, model.filter)) &&

                (section != "Documents" || (

                    model.filter == "All" ||

                    (model.filter == "Reviewed" && row.text("documentReviewState") == "reviewed") ||

                    (model.filter == "Awaiting review" && (row.text("documentReviewState").isNullOrBlank() || row.text("documentReviewState") == "awaiting-review")) ||

                    (model.filter == "Replacement requested" && row.text("documentReviewState") == "replacement-requested")

                )) &&

                (section != "Requests" || (

                    model.filter == "All" ||

                    (model.filter == "Ready for download" && row.text("status")?.trim()?.lowercase() in listOf("released", "ready for download")) ||

                    (model.filter == "In progress" && row.text("status")?.trim()?.lowercase() in listOf("processing", "in progress", "in-progress")) ||

                    (model.filter == "Approved" && row.text("status")?.trim()?.lowercase() in listOf("approved", "ready for release")) ||

                    (model.filter == "Submitted" && row.text("status")?.trim()?.lowercase() in listOf("submitted", "pending"))

                ))

    }



    val pageTitle = when (section) {

        "Diagnoses" -> "Clinical Diagnoses"

        "Visits" -> "Visit History"

        "Orders" -> "Doctor's Orders"

        "Medications" -> "Medications"

        "Documents" -> "Records & Documents"

        "Requests" -> "Document Requests"

        else -> section

    }



    // Calculations for metrics

    val finalizedDiagnosesCount = remember(page.items) {

        page.items.count { PatientRecords.diagnosis(it) != null }

    }

    val latestDiagnosisDate = remember(recordItems) {

        recordItems.firstOrNull { PatientRecords.diagnosis(it) != null }?.let {

            formatClinicDate(it.text("encounterDate") ?: it.text("date"))

        } ?: "None recorded"

    }



    val activeMedsCount = remember(page.items) {

        page.items.count { PatientRecords.medicationStatus(it) == "active" }

    }

    val pastMedsCount = remember(page.items) {

        page.items.count { PatientRecords.medicationStatus(it) in listOf("completed", "discontinued", "finished") }

    }



    val totalVisitsCount = remember(page.items) { page.items.size }

    val finalizedVisitsCount = remember(page.items) {

        page.items.count { it.text("status")?.trim()?.lowercase() == "finalized" }

    }

    val latestVisitDate = remember(page.items) {

        recordItems.firstOrNull()?.let { formatClinicDate(patientEncounterDay(it)) } ?: "None recorded"

    }



    Scaffold(topBar = {
        Column {
            NativeAppBar(if (onRecordsTab != null) "Records & Certificates" else pageTitle, onBack = onBack)
            if (onRecordsTab != null) {
                val sections = listOf("Documents", "Requests")
                TabRow(selectedTabIndex = sections.indexOf(section).coerceAtLeast(0)) {
                    sections.forEach { tab ->
                        Tab(selected = section == tab, onClick = { onRecordsTab(tab) },
                            text = { Text(if (tab == "Documents") "My Documents" else "Document Requests") })
                    }
                }
            }
        }
    }) { padding ->

        LazyColumn(

            modifier = Modifier.fillMaxSize().padding(padding),

            contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = 8.dp, bottom = 32.dp),

            verticalArrangement = Arrangement.spacedBy(16.dp)

        ) {

            // Screen Intro

            item {

                Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {

                    if (section == "Orders") {

                        Text(

                            "YOUR PRESCRIPTIONS & TESTS",

                            style = MaterialTheme.typography.labelSmall,

                            color = MaterialTheme.colorScheme.primary,

                            letterSpacing = 1.2.sp

                        )

                        Text(

                            "Doctor's orders",

                            style = MaterialTheme.typography.headlineMedium,

                            fontWeight = FontWeight.Bold

                        )

                    }

                    Text(

                        when (section) {

                            "Diagnoses" -> "Review finalized medical assessments and diagnoses from your consultations."

                            "Medications" -> "Your active and past prescription records and dosages."

                            "Orders" -> "Find prescribed medicines, test requests, and their attached documents."

                            "Visits" -> "Your consultation notes, instructions, and recorded vital measurements."

                            "Documents" -> "Share original reports with your doctor, or download verified copies."

                            "Requests" -> "Request official medical certificates, reports, or certified records copies."

                            else -> "Clinic records from your authenticated account."

                        },

                        style = MaterialTheme.typography.bodyMedium,

                        color = MaterialTheme.colorScheme.onSurfaceVariant

                    )

                }

            }



            // Section Specific Summary Metrics

            if (section == "Orders") {

                item {

                    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {

                        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {

                            CareMetricTile(

                                label = "Prescriptions",

                                value = orderPrescriptionsCount.toString(),

                                note = "From care team",

                                icon = Icons.Default.Medication,

                                color = Tone.teal,

                                bgColor = Tone.tealContainer,

                                modifier = Modifier.weight(1f).clickable {

                                    model.filter = if (model.filter == "prescriptions") "all" else "prescriptions"

                                }

                            )

                            CareMetricTile(

                                label = "Lab requests",

                                value = orderLabsCount.toString(),

                                note = "Ordered by doctor",

                                icon = Icons.Default.Science,

                                color = Tone.violet,

                                bgColor = Tone.violetContainer,

                                modifier = Modifier.weight(1f).clickable {

                                    model.filter = if (model.filter == "labs") "all" else "labs"

                                }

                            )

                            CareMetricTile(

                                label = "Awaiting upload",

                                value = orderAwaitingCount.toString(),

                                note = "Needs test file",

                                icon = Icons.Default.UploadFile,

                                color = Tone.muted,

                                bgColor = Tone.sunken,

                                modifier = Modifier.weight(1f).clickable {

                                    model.filter = if (model.filter == "awaiting") "all" else "awaiting"

                                }

                            )

                        }

                    }

                }

            } else if (section == "Diagnoses") {

                item {

                    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {

                        CareMetricTile(

                            label = "Finalized diagnoses",

                            value = finalizedDiagnosesCount.toString(),

                            note = "From signed visits",

                            icon = Icons.Default.MedicalServices,

                            color = Tone.violet,

                            bgColor = Tone.violetContainer,

                            modifier = Modifier.weight(1f)

                        )

                        CareMetricTile(

                            label = "Latest diagnosis",

                            value = latestDiagnosisDate,

                            note = "Most recent assessment",

                            icon = Icons.Default.CalendarToday,

                            color = Tone.teal,

                            bgColor = Tone.tealContainer,

                            modifier = Modifier.weight(1f)

                        )

                    }

                }

            } else if (section == "Medications") {

                item {

                    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {

                        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {

                            CareMetricTile(

                                label = "Active in your record",

                                value = activeMedsCount.toString(),

                                note = "Follow active doses",

                                icon = Icons.Default.Medication,

                                color = Tone.success,

                                bgColor = Tone.successContainer,

                                modifier = Modifier.weight(1f)

                            )

                            CareMetricTile(

                                label = "Previous prescriptions",

                                value = pastMedsCount.toString(),

                                note = "Completed or stopped",

                                icon = Icons.Default.History,

                                color = Tone.info,

                                bgColor = Tone.infoContainer,

                                modifier = Modifier.weight(1f)

                            )

                        }

                    }

                }

            } else if (section == "Visits") {

                item {

                    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {

                        CareMetricTile(

                            label = "Total visits",

                            value = totalVisitsCount.toString(),

                            note = "All encounters",

                            icon = Icons.Default.History,

                            color = Tone.info,

                            bgColor = Tone.infoContainer,

                            modifier = Modifier.weight(0.9f)

                        )

                        CareMetricTile(

                            label = "Finalized",

                            value = finalizedVisitsCount.toString(),

                            note = "Signed by doctor",

                            icon = Icons.Default.CheckCircle,

                            color = Tone.success,

                            bgColor = Tone.successContainer,

                            modifier = Modifier.weight(0.9f)

                        )

                        CareMetricTile(

                            label = "Latest visit",

                            value = latestVisitDate,

                            note = "Most recent",

                            icon = Icons.Default.CalendarToday,

                            color = Tone.accent,

                            bgColor = Tone.infoContainer,

                            modifier = Modifier.weight(1.2f)

                        )

                    }

                }

            } else if (section == "Requests") {

                item {

                    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                        Surface(
                            shape = RoundedCornerShape(16.dp),
                            color = MaterialTheme.colorScheme.surface,
                            border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
                            modifier = Modifier
                                .fillMaxWidth()
                                .clickable {
                                    requestType = "Medical Certificate"
                                    request = true
                                }
                        ) {
                            Row(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .padding(16.dp),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(14.dp)
                            ) {
                                Box(
                                    modifier = Modifier
                                        .size(46.dp)
                                        .background(Tone.infoContainer, RoundedCornerShape(12.dp)),
                                    contentAlignment = Alignment.Center
                                ) {
                                    Icon(
                                        imageVector = Icons.Default.Description,
                                        contentDescription = null,
                                        tint = Tone.accent,
                                        modifier = Modifier.size(24.dp)
                                    )
                                }

                                Column(modifier = Modifier.weight(1f)) {
                                    Text(
                                        text = "Request clinic documents",
                                        fontSize = 15.sp,
                                        fontWeight = FontWeight.Bold,
                                        color = Tone.ink
                                    )
                                    Spacer(modifier = Modifier.height(2.dp))
                                    Text(
                                        text = "Request a certificate or copy issued by the clinic.",
                                        fontSize = 12.sp,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                                        lineHeight = 16.sp
                                    )
                                }

                                Icon(
                                    imageVector = Icons.Default.KeyboardArrowRight,
                                    contentDescription = "Create request",
                                    tint = Tone.muted,
                                    modifier = Modifier.size(20.dp)
                                )
                            }
                        }



                        if (onRecordsTab == null) Surface(

                            shape = RoundedCornerShape(14.dp),

                            color = Tone.infoContainer,

                            border = androidx.compose.foundation.BorderStroke(1.dp, Tone.infoBorder),

                            modifier = Modifier.fillMaxWidth().clickable { onNavigate("patient_documents") }

                        ) {

                            Row(

                                modifier = Modifier.padding(12.dp),

                                verticalAlignment = Alignment.CenterVertically,

                                horizontalArrangement = Arrangement.spacedBy(8.dp)

                            ) {

                                Icon(Icons.Default.UploadFile, contentDescription = null, tint = Tone.info, modifier = Modifier.size(18.dp))

                                Text("Need to upload lab or imaging files for your doctor? View Uploaded Documents", fontSize = 12.sp, fontWeight = FontWeight.Medium, color = Tone.info, modifier = Modifier.weight(1f))

                                Icon(Icons.AutoMirrored.Filled.ArrowForward, contentDescription = null, tint = Tone.info, modifier = Modifier.size(16.dp))

                            }

                        }

                    }

                }

            } else if (section == "Documents") {

                item {

                    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {

                        Button(

                            onClick = { uploadOrder = null; replacement = null; upload = true },

                            modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp),

                            shape = RoundedCornerShape(14.dp)

                        ) {

                            Icon(Icons.Default.UploadFile, contentDescription = null, modifier = Modifier.size(18.dp))

                            Spacer(Modifier.width(8.dp))

                            Text("Upload an original document", fontWeight = FontWeight.SemiBold)

                        }



                        if (onRecordsTab == null) Surface(

                            shape = RoundedCornerShape(14.dp),

                            color = Tone.violetContainer,

                            border = androidx.compose.foundation.BorderStroke(1.dp, Tone.violetBorder),

                            modifier = Modifier.fillMaxWidth().clickable { onNavigate("patient_records") }

                        ) {

                            Row(

                                modifier = Modifier.padding(12.dp),

                                verticalAlignment = Alignment.CenterVertically,

                                horizontalArrangement = Arrangement.spacedBy(8.dp)

                            ) {

                                Icon(Icons.Default.FolderOpen, contentDescription = null, tint = Tone.violet, modifier = Modifier.size(18.dp))

                                Text("Need an official clinic certificate or test copy? Request Clinic Documents", fontSize = 12.sp, fontWeight = FontWeight.Medium, color = Tone.violet, modifier = Modifier.weight(1f))

                                Icon(Icons.AutoMirrored.Filled.ArrowForward, contentDescription = null, tint = Tone.violet, modifier = Modifier.size(16.dp))

                            }

                        }

                    }

                }

            }



            // Search and filter box

            item {

                Surface(

                    shape = RoundedCornerShape(18.dp),

                    color = MaterialTheme.colorScheme.surface,

                    border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),

                    modifier = Modifier.fillMaxWidth()

                ) {

                    Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {

                        OutlinedTextField(

                            value = model.search,

                            onValueChange = { if (it.length <= 200) model.search = it },

                            placeholder = {

                                Text(if (section == "Orders") "Search doctor, medicine, test, or instructions..." else "Search loaded records...")

                            },

                            leadingIcon = { Icon(Icons.Default.Search, contentDescription = null) },

                            trailingIcon = {

                                if (model.search.isNotBlank()) {

                                    IconButton(onClick = { model.search = "" }) {

                                        Icon(Icons.Default.Clear, contentDescription = "Clear search")

                                    }

                                }

                            },

                            singleLine = true,

                            enabled = !page.busy,

                            shape = RoundedCornerShape(12.dp),

                            modifier = Modifier.fillMaxWidth()

                        )



                        // Filters for orders (matching web PatientOrders)
                        if (section == "Orders") {
                            var orderFilterExpanded by remember { mutableStateOf(false) }
                            val filterOptions = listOf(
                                "all" to "All records",
                                "prescriptions" to "With prescriptions",
                                "labs" to "With lab requests",
                                "awaiting" to "Awaiting lab upload",
                                "other" to "With other orders"
                            )
                            val selectedLabel = filterOptions.firstOrNull { it.first == model.filter || (model.filter == "All" && it.first == "all") }?.second ?: "All records"

                            ExposedDropdownMenuBox(
                                expanded = orderFilterExpanded,
                                onExpandedChange = { orderFilterExpanded = it },
                                modifier = Modifier.fillMaxWidth()
                            ) {
                                OutlinedTextField(
                                    value = selectedLabel,
                                    onValueChange = {},
                                    readOnly = true,
                                    label = { Text("Filter orders", fontSize = 12.sp) },
                                    trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = orderFilterExpanded) },
                                    shape = RoundedCornerShape(12.dp),
                                    colors = OutlinedTextFieldDefaults.colors(
                                        focusedContainerColor = MaterialTheme.colorScheme.surface,
                                        unfocusedContainerColor = MaterialTheme.colorScheme.surface
                                    ),
                                    modifier = Modifier
                                        .menuAnchor()
                                        .fillMaxWidth()
                                )
                                ExposedDropdownMenu(
                                    expanded = orderFilterExpanded,
                                    onDismissRequest = { orderFilterExpanded = false }
                                ) {
                                    filterOptions.forEach { (key, label) ->
                                        DropdownMenuItem(
                                            text = {
                                                Text(
                                                    text = label,
                                                    fontSize = 13.sp,
                                                    fontWeight = if (model.filter == key || (model.filter == "All" && key == "all")) FontWeight.Bold else FontWeight.Normal
                                                )
                                            },
                                            onClick = {
                                                model.filter = key
                                                orderFilterExpanded = false
                                            }
                                        )
                                    }
                                }
                            }
                        }



                        // Filters for medications
                        if (section == "Medications") {
                            var filterExpanded by remember { mutableStateOf(false) }
                            val filterOptions = listOf(
                                "All" to "All medications",
                                "Active" to "Active",
                                "Past" to "Past",
                                "Completed" to "Completed",
                                "Discontinued" to "Discontinued"
                            )
                            val selectedLabel = filterOptions.firstOrNull { it.first == model.filter }?.second ?: model.filter

                            ExposedDropdownMenuBox(
                                expanded = filterExpanded,
                                onExpandedChange = { filterExpanded = it },
                                modifier = Modifier.fillMaxWidth()
                            ) {
                                OutlinedTextField(
                                    value = selectedLabel,
                                    onValueChange = {},
                                    readOnly = true,
                                    label = { Text("Filter medications", fontSize = 12.sp) },
                                    trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = filterExpanded) },
                                    shape = RoundedCornerShape(12.dp),
                                    colors = OutlinedTextFieldDefaults.colors(
                                        focusedContainerColor = MaterialTheme.colorScheme.surface,
                                        unfocusedContainerColor = MaterialTheme.colorScheme.surface
                                    ),
                                    modifier = Modifier
                                        .menuAnchor()
                                        .fillMaxWidth()
                                )
                                ExposedDropdownMenu(
                                    expanded = filterExpanded,
                                    onDismissRequest = { filterExpanded = false }
                                ) {
                                    filterOptions.forEach { (key, label) ->
                                        DropdownMenuItem(
                                            text = {
                                                Text(
                                                    text = label,
                                                    fontSize = 13.sp,
                                                    fontWeight = if (key == model.filter) FontWeight.Bold else FontWeight.Normal
                                                )
                                            },
                                            onClick = {
                                                model.filter = key
                                                filterExpanded = false
                                            }
                                        )
                                    }
                                }
                            }
                        }



                        // Filters for visits
                        if (section == "Visits") {
                            var yearExpanded by remember { mutableStateOf(false) }
                            var statusExpanded by remember { mutableStateOf(false) }

                            val statusOptions = listOf(
                                "All" to "All statuses",
                                "Finalized" to "Finalized",
                                "In progress" to "Draft / in progress",
                                "Completed" to "Completed",
                                "Cancelled" to "Cancelled",
                                "Status not recorded" to "Status not recorded"
                            )
                            val currentStatusLabel = statusOptions.firstOrNull { it.first == model.filter }?.second ?: model.filter

                            val yearOptions = listOf("All" to "All years") + allYears.map { it to it }
                            val currentYearLabel = if (model.yearFilter == "All") "All years" else model.yearFilter

                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.spacedBy(8.dp)
                            ) {
                                // Year dropdown
                                ExposedDropdownMenuBox(
                                    expanded = yearExpanded,
                                    onExpandedChange = { yearExpanded = it },
                                    modifier = Modifier.weight(1f)
                                ) {
                                    OutlinedTextField(
                                        value = currentYearLabel,
                                        onValueChange = {},
                                        readOnly = true,
                                        label = { Text("Year", fontSize = 12.sp) },
                                        trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = yearExpanded) },
                                        shape = RoundedCornerShape(12.dp),
                                        colors = OutlinedTextFieldDefaults.colors(
                                            focusedContainerColor = MaterialTheme.colorScheme.surface,
                                            unfocusedContainerColor = MaterialTheme.colorScheme.surface
                                        ),
                                        modifier = Modifier
                                            .menuAnchor()
                                            .fillMaxWidth()
                                    )
                                    ExposedDropdownMenu(
                                        expanded = yearExpanded,
                                        onDismissRequest = { yearExpanded = false }
                                    ) {
                                        yearOptions.forEach { (key, label) ->
                                            DropdownMenuItem(
                                                text = {
                                                    Text(
                                                        text = label,
                                                        fontSize = 13.sp,
                                                        fontWeight = if (key == model.yearFilter) FontWeight.Bold else FontWeight.Normal
                                                    )
                                                },
                                                onClick = {
                                                    model.yearFilter = key
                                                    yearExpanded = false
                                                }
                                            )
                                        }
                                    }
                                }

                                // Status dropdown
                                ExposedDropdownMenuBox(
                                    expanded = statusExpanded,
                                    onExpandedChange = { statusExpanded = it },
                                    modifier = Modifier.weight(1f)
                                ) {
                                    OutlinedTextField(
                                        value = currentStatusLabel,
                                        onValueChange = {},
                                        readOnly = true,
                                        label = { Text("Status", fontSize = 12.sp) },
                                        trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = statusExpanded) },
                                        shape = RoundedCornerShape(12.dp),
                                        colors = OutlinedTextFieldDefaults.colors(
                                            focusedContainerColor = MaterialTheme.colorScheme.surface,
                                            unfocusedContainerColor = MaterialTheme.colorScheme.surface
                                        ),
                                        modifier = Modifier
                                            .menuAnchor()
                                            .fillMaxWidth()
                                    )
                                    ExposedDropdownMenu(
                                        expanded = statusExpanded,
                                        onDismissRequest = { statusExpanded = false }
                                    ) {
                                        statusOptions.forEach { (key, label) ->
                                            DropdownMenuItem(
                                                text = {
                                                    Text(
                                                        text = label,
                                                        fontSize = 13.sp,
                                                        fontWeight = if (key == model.filter) FontWeight.Bold else FontWeight.Normal
                                                    )
                                                },
                                                onClick = {
                                                    model.filter = key
                                                    statusExpanded = false
                                                }
                                            )
                                        }
                                    }
                                }
                            }
                        }



                        // Filters for documents
                        if (section == "Documents") {
                            var docFilterExpanded by remember { mutableStateOf(false) }
                            val docOptions = listOf(
                                "All" to "All documents",
                                "Awaiting review" to "Awaiting review",
                                "Reviewed" to "Reviewed",
                                "Replacement requested" to "Replacement requested"
                            )
                            val selectedDocLabel = docOptions.firstOrNull { it.first == model.filter || (model.filter.equals("all", ignoreCase = true) && it.first == "All") }?.second ?: model.filter

                            ExposedDropdownMenuBox(
                                expanded = docFilterExpanded,
                                onExpandedChange = { docFilterExpanded = it },
                                modifier = Modifier.fillMaxWidth()
                            ) {
                                OutlinedTextField(
                                    value = selectedDocLabel,
                                    onValueChange = {},
                                    readOnly = true,
                                    label = { Text("Filter documents", fontSize = 12.sp) },
                                    trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = docFilterExpanded) },
                                    shape = RoundedCornerShape(12.dp),
                                    colors = OutlinedTextFieldDefaults.colors(
                                        focusedContainerColor = MaterialTheme.colorScheme.surface,
                                        unfocusedContainerColor = MaterialTheme.colorScheme.surface
                                    ),
                                    modifier = Modifier
                                        .menuAnchor()
                                        .fillMaxWidth()
                                )
                                ExposedDropdownMenu(
                                    expanded = docFilterExpanded,
                                    onDismissRequest = { docFilterExpanded = false }
                                ) {
                                    docOptions.forEach { (key, label) ->
                                        DropdownMenuItem(
                                            text = {
                                                Text(
                                                    text = label,
                                                    fontSize = 13.sp,
                                                    fontWeight = if (key == model.filter || (model.filter.equals("all", ignoreCase = true) && key == "All")) FontWeight.Bold else FontWeight.Normal
                                                )
                                            },
                                            onClick = {
                                                model.filter = key
                                                docFilterExpanded = false
                                            }
                                        )
                                    }
                                }
                            }
                        }

                        // Filters for requests
                        if (section == "Requests") {
                            var reqFilterExpanded by remember { mutableStateOf(false) }
                            val reqOptions = listOf(
                                "All" to "All requests",
                                "Ready for download" to "Ready for download",
                                "In progress" to "In progress",
                                "Approved" to "Approved",
                                "Submitted" to "Submitted"
                            )
                            val selectedReqLabel = reqOptions.firstOrNull { it.first == model.filter || (model.filter.equals("all", ignoreCase = true) && it.first == "All") }?.second ?: model.filter

                            ExposedDropdownMenuBox(
                                expanded = reqFilterExpanded,
                                onExpandedChange = { reqFilterExpanded = it },
                                modifier = Modifier.fillMaxWidth()
                            ) {
                                OutlinedTextField(
                                    value = selectedReqLabel,
                                    onValueChange = {},
                                    readOnly = true,
                                    label = { Text("Filter requests", fontSize = 12.sp) },
                                    trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = reqFilterExpanded) },
                                    shape = RoundedCornerShape(12.dp),
                                    colors = OutlinedTextFieldDefaults.colors(
                                        focusedContainerColor = MaterialTheme.colorScheme.surface,
                                        unfocusedContainerColor = MaterialTheme.colorScheme.surface
                                    ),
                                    modifier = Modifier
                                        .menuAnchor()
                                        .fillMaxWidth()
                                )
                                ExposedDropdownMenu(
                                    expanded = reqFilterExpanded,
                                    onDismissRequest = { reqFilterExpanded = false }
                                ) {
                                    reqOptions.forEach { (key, label) ->
                                        DropdownMenuItem(
                                            text = {
                                                Text(
                                                    text = label,
                                                    fontSize = 13.sp,
                                                    fontWeight = if (key == model.filter || (model.filter.equals("all", ignoreCase = true) && key == "All")) FontWeight.Bold else FontWeight.Normal
                                                )
                                            },
                                            onClick = {
                                                model.filter = key
                                                reqFilterExpanded = false
                                            }
                                        )
                                    }
                                }
                            }
                        }



                        // Year filter chips if multiple years exist

                        if (section != "Visits" && allYears.size > 1) {

                            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {

                                Text("Year:", fontSize = 11.sp, fontWeight = FontWeight.Medium, color = MaterialTheme.colorScheme.onSurfaceVariant)

                                LazyRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {

                                    item {

                                        FilterChip(

                                            selected = model.yearFilter == "All",

                                            onClick = { model.yearFilter = "All" },

                                            label = { Text("All", fontSize = 11.sp) }

                                        )

                                    }

                                    items(allYears) { y ->

                                        FilterChip(

                                            selected = model.yearFilter == y,

                                            onClick = { model.yearFilter = y },

                                            label = { Text(y, fontSize = 11.sp) }

                                        )

                                    }

                                }

                            }

                        }



                        // Status info & refresh

                        Row(

                            modifier = Modifier.fillMaxWidth(),

                            horizontalArrangement = Arrangement.SpaceBetween,

                            verticalAlignment = Alignment.CenterVertically

                        ) {

                            Text(

                                if (section == "Orders") {

                                    "Showing ${matchingOrderGroups.size} of ${orderGroups.size} order visits${if (page.hasMore) "; more available" else ""}"

                                } else {

                                    "Showing ${visible.size} of ${page.loadedCount} loaded records${if (page.hasMore) "; more available" else ""}"

                                },

                                style = MaterialTheme.typography.labelSmall,

                                color = MaterialTheme.colorScheme.onSurfaceVariant

                            )

                            TextButton(onClick = { model.refresh() }, enabled = !page.busy) {

                                Icon(Icons.Default.Refresh, contentDescription = null, modifier = Modifier.size(14.dp))

                                Spacer(Modifier.width(4.dp))

                                Text("Refresh", fontSize = 12.sp)

                            }

                        }

                    }

                }

            }



            // Section Specific Clinical Safeguard Disclaimers
            if (section == "Orders") {
                item {
                    CareNote("Open each attached document from its order. Uploading a lab file submits it for clinic review.", Icons.Default.Description)
                }
            }



            // Empty state

            val isEmpty = if (section == "Orders") {

                !page.busy && page.started && page.error == null && matchingOrderGroups.isEmpty()

            } else {

                !page.busy && page.started && page.error == null && visible.isEmpty()

            }



            if (isEmpty) {

                item {

                    val isFiltered = model.search.isNotBlank() || (model.filter != "All" && model.filter != "all") || model.yearFilter != "All"

                    CareEmptyState(

                        title = if (isFiltered) "No matching records"

                        else when (section) {

                            "Orders" -> "No doctor's orders yet"

                            "Medications" -> "No prescribed medications"

                            "Documents" -> "No uploaded documents yet"

                            "Requests" -> "No document requests yet"

                            "Diagnoses" -> "No finalized diagnoses yet"

                            "Visits" -> "No recorded visits yet"

                            else -> "No records found"

                        },

                        description = if (isFiltered) "Try adjusting your search or clearing your filters."

                        else when (section) {

                            "Orders" -> "Your prescriptions and test requests will appear here when your care team issues an order. Clinical notes are available in Visit History."

                            "Medications" -> "Your active and previous prescriptions will appear here after a consultation."

                            "Documents" -> "Upload lab or imaging reports above for your doctor to review."

                            "Requests" -> "Submit a request above to obtain an official medical certificate or records copy."

                            "Diagnoses" -> "Diagnoses will appear here after your doctor finalizes a consultation."

                            "Visits" -> "Recorded consultations will appear here after your visit."

                            else -> "Authoritative clinic records will appear here."

                        },

                        icon = careSectionIcon(section)

                    )



                    if (isFiltered) {

                        Box(modifier = Modifier.fillMaxWidth(), contentAlignment = Alignment.Center) {

                            OutlinedButton(

                                onClick = { model.search = ""; model.filter = if (section == "Orders") "all" else "All"; model.yearFilter = "All" },

                                shape = RoundedCornerShape(12.dp)

                            ) {

                                Text("Clear filters", fontSize = 12.sp)

                            }

                        }

                    } else if (section == "Orders") {

                        Box(modifier = Modifier.fillMaxWidth(), contentAlignment = Alignment.Center) {

                            Button(

                                onClick = { onNavigate("patient_history") },

                                shape = RoundedCornerShape(12.dp)

                            ) {

                                Text("View visit history", fontSize = 12.sp)

                                Spacer(Modifier.width(6.dp))

                                Icon(Icons.AutoMirrored.Filled.ArrowForward, contentDescription = null, modifier = Modifier.size(14.dp))

                            }

                        }

                    }

                }

            }



            // Record Items rendered cleanly by category

            if (section == "Orders") {

                items(matchingOrderGroups, key = { it.key }) { group ->

                    PatientOrderGroupCard(

                        group = group,

                        onOpenDoc = { id -> document = if (id.startsWith("lab-request:")) "lab-request" to id.removePrefix("lab-request:") else "order" to id },

                        onUpload = { orderId -> uploadOrder = orderId; replacement = null; upload = true },

                        onNavigate = onNavigate

                    )

                }

            } else {

                items(visible, key = { it.recordId() ?: it.hashCode().toString() }) { row ->

                    when (section) {

                        "Medications" -> PatientMedicationCard(row = row)

                        "Diagnoses" -> PatientDiagnosisCard(

                            row = row,

                            onOpen = { id -> model.open("Visits", id) }

                        )

                        "Visits" -> PatientVisitCard(row = row)

                        "Documents" -> PatientDocumentCard(

                            row = row,

                            onOpenDoc = { id -> document = "document" to id },

                            onReplace = { id -> replacement = id; uploadOrder = row.text("orderId"); upload = true }

                        )

                        "Requests" -> PatientRequestCard(

                            row = row,

                            onOpenDoc = { id -> document = "request" to id },

                            onOpenDetails = { selectedRequest = it }

                        )

                        else -> PatientGenericCard(row, section) { id -> model.open(section, id) }

                    }

                }

            }



            // Paging Load More

            if (page.hasMore || page.error != null) {

                item {

                    OutlinedButton(

                        onClick = { model.more() },

                        enabled = !page.busy,

                        modifier = Modifier.fillMaxWidth().heightIn(min = 44.dp),

                        shape = RoundedCornerShape(12.dp)

                    ) {

                        Text(if (page.error != null) "Retry loading records" else if (page.busy) "Loading records..." else "Load more records")

                    }

                }

            }

        }

    }



    // Detail Panel / Consultation Dialog

    model.detail?.let { body ->

        val kind = model.detailKind

        val row = body.getAsJsonObject(when (kind) {

            "Orders" -> "order"

            "Documents" -> "lab"

            "Requests" -> "request"

            else -> "consultation"

        })

        if (kind in listOf("Visits", "Diagnoses")) {

            PatientConsultationDetailDialog(row, onDismiss = { model.close() })

        } else {

            PatientPanel("$kind Details", model.busy, { model.close() }) {

                RecordFields(row, listOf("type", "status", "date", "encounterDate", "doctorName", "finalDiagnosis", "soap", "finalizedAt", "addenda", "medications", "instructions", "details", "test", "reason", "documentCategory", "documentReviewState", "reportedAt"))

                if (kind == "Orders" && row.text("documentStatus") == "ready") {

                    Button(onClick = { document = "order" to requireNotNull(row.recordId()) }, modifier = Modifier.fillMaxWidth()) {

                        Text("Open saved prescription")

                    }

                }

                if (kind == "Documents" && !row.text("fileUrl").isNullOrBlank()) {

                    Button(onClick = { document = "document" to requireNotNull(row.recordId()) }, modifier = Modifier.fillMaxWidth()) {

                        Text("Open authorized original")

                    }

                }

                if (kind == "Requests" && row.text("status") == "Released") {

                    Button(onClick = { document = "request" to requireNotNull(row.recordId()) }, modifier = Modifier.fillMaxWidth()) {

                        Text("Open released document")

                    }

                }

            }

        }

    }



    selectedRequest?.let { reqRow ->

        PatientRequestDetailsDialog(

            row = reqRow,

            onDismiss = { selectedRequest = null },

            onOpenDoc = { id -> document = "request" to id }

        )

    }



    if (request) PatientRecordRequestDialog(initialType = requestType) { request = false; model.refresh() }

    if (upload) PatientOriginalUploadDialog(uploadOrder, replacement) { upload = false; model.refresh() }

    document?.let { (k, id) -> ProtectedDocumentDialog(k, id, onDismiss = { document = null }) }

}



// ---------------------------------------------------------------------------

// Doctor's Order Group & Item Components (Matching web PatientOrders.jsx)

// ---------------------------------------------------------------------------



@Composable

fun PatientOrderGroupCard(

    group: PatientOrderGroup,

    onOpenDoc: (String) -> Unit,

    onUpload: (String) -> Unit,

    onNavigate: (String) -> Unit

) {

    ElevatedCard(

        modifier = Modifier.fillMaxWidth(),

        shape = RoundedCornerShape(20.dp),

        colors = CardDefaults.elevatedCardColors(containerColor = MaterialTheme.colorScheme.surface),

        elevation = CardDefaults.elevatedCardElevation(defaultElevation = 1.dp)

    ) {

        Column(Modifier.padding(18.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {

            // Group Header: Date, Doctor, Subtitle

            Row(

                modifier = Modifier.fillMaxWidth(),

                horizontalArrangement = Arrangement.SpaceBetween,

                verticalAlignment = Alignment.Top

            ) {

                Column(verticalArrangement = Arrangement.spacedBy(4.dp), modifier = Modifier.weight(1f)) {

                    Row(

                        verticalAlignment = Alignment.CenterVertically,

                        horizontalArrangement = Arrangement.spacedBy(6.dp)

                    ) {

                        Icon(Icons.Default.CalendarToday, contentDescription = null, tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(15.dp))

                        Text(formatClinicDate(group.day), fontWeight = FontWeight.Bold, fontSize = 15.sp)

                    }

                    Row(

                        verticalAlignment = Alignment.CenterVertically,

                        horizontalArrangement = Arrangement.spacedBy(6.dp)

                    ) {

                        Icon(Icons.Default.Person, contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.size(14.dp))

                        Text(group.doctor, fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

                    }

                    Text(

                        "${if (group.linked) "Orders from this visit" else "Individual order"} · ${group.orders.size} ${if (group.orders.size == 1) "order" else "orders"}",

                        fontSize = 11.sp,

                        color = MaterialTheme.colorScheme.onSurfaceVariant

                    )

                }

                PatientGenericBadge(

                    label = if (group.linked) "From visit" else "Individual order",

                    containerColor = if (group.linked) Tone.infoContainer else Tone.sunken,

                    contentColor = if (group.linked) Tone.info else Tone.muted

                )

            }



            // Linked Visit banner (if linked to a visit)

            if (group.linked && group.visitId != null) {

                Surface(

                    shape = RoundedCornerShape(12.dp),

                    color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.45f),

                    border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.5f)),

                    modifier = Modifier.fillMaxWidth()

                ) {

                    Row(

                        modifier = Modifier.padding(10.dp),

                        verticalAlignment = Alignment.CenterVertically,

                        horizontalArrangement = Arrangement.SpaceBetween

                    ) {

                        Text(

                            "Assessment & care plan are in Visit History.",

                            fontSize = 11.sp,

                            color = MaterialTheme.colorScheme.onSurfaceVariant,

                            modifier = Modifier.weight(1f)

                        )

                        TextButton(

                            onClick = { onNavigate("patient_history") },

                            contentPadding = PaddingValues(horizontal = 8.dp, vertical = 0.dp)

                        ) {

                            Text("View visit details", fontSize = 11.sp, fontWeight = FontWeight.SemiBold)

                            Spacer(Modifier.width(4.dp))

                            Icon(Icons.AutoMirrored.Filled.ArrowForward, contentDescription = null, modifier = Modifier.size(12.dp))

                        }

                    }

                }

            }



            HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.5f))



            // Sub-sections inside group:

            val prescriptions = group.orders.filter { orderKind(it) == "prescriptions" }

            val labs = group.orders.filter { orderKind(it) == "labs" }

            val other = group.orders.filter { orderKind(it) == "other" }



            if (prescriptions.isNotEmpty()) {

                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {

                    Text(

                        "Prescriptions (${prescriptions.size})",

                        fontSize = 12.sp,

                        fontWeight = FontWeight.Bold,

                        color = Tone.teal,

                        letterSpacing = 0.5.sp

                    )

                    prescriptions.forEach { order ->

                        PatientPrescriptionOrderItem(order, onOpenDoc)

                    }

                }

            }



            if (labs.isNotEmpty()) {

                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {

                    Text(

                        "Laboratory requests (${labs.size})",

                        fontSize = 12.sp,

                        fontWeight = FontWeight.Bold,

                        color = Tone.violet,

                        letterSpacing = 0.5.sp

                    )

                    labs.forEach { order ->

                        PatientLabOrderItem(order, onOpenDoc, onUpload)

                    }

                }

            }



            if (other.isNotEmpty()) {

                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {

                    Text(

                        "Other orders (${other.size})",

                        fontSize = 12.sp,

                        fontWeight = FontWeight.Bold,

                        color = MaterialTheme.colorScheme.onSurfaceVariant,

                        letterSpacing = 0.5.sp

                    )

                    other.forEach { order ->

                        PatientGenericOrderItem(order, onOpenDoc)

                    }

                }

            }

        }

    }

}



@Composable

fun PatientPrescriptionOrderItem(order: JsonObject, onOpenDoc: (String) -> Unit) {

    val day = formatClinicDate(order.text("date") ?: order.text("created_at"))

    val status = order.text("status")?.trim()?.lowercase(Locale.ENGLISH) ?: "active"

    val meds = parseOrderMedications(order)

    val orderId = order.recordId() ?: ""

    val hasPdf = order.text("documentStatus") == "ready" || !order.text("pdfUrl").isNullOrBlank()



    Surface(

        shape = RoundedCornerShape(14.dp),

        color = Tone.tealContainer.copy(alpha = 0.5f),

        border = androidx.compose.foundation.BorderStroke(1.dp, Tone.tealContainer),

        modifier = Modifier.fillMaxWidth()

    ) {

        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {

            Row(

                modifier = Modifier.fillMaxWidth(),

                horizontalArrangement = Arrangement.SpaceBetween,

                verticalAlignment = Alignment.CenterVertically

            ) {

                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {

                    Surface(shape = RoundedCornerShape(8.dp), color = Tone.tealContainer, modifier = Modifier.size(28.dp)) {

                        Box(contentAlignment = Alignment.Center) {

                            Icon(Icons.Default.Medication, contentDescription = null, tint = Tone.teal, modifier = Modifier.size(16.dp))

                        }

                    }

                    Column {

                        Text("Prescription", fontWeight = FontWeight.Bold, fontSize = 14.sp)

                        Text(day, fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

                    }

                }

                PatientGenericBadge(

                    label = status.replaceFirstChar { it.uppercase() },

                    containerColor = Tone.successContainer,

                    contentColor = Tone.success

                )

            }



            if (meds.isNotEmpty()) {

                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {

                    meds.forEachIndexed { idx, med ->

                        if (idx > 0) HorizontalDivider(color = Tone.tealContainer.copy(alpha = 0.6f))

                        Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {

                            Text(med.name, fontWeight = FontWeight.Bold, fontSize = 13.sp)

                            if (!med.genericName.isNullOrBlank()) {

                                Text(med.genericName, fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

                            }

                            if (!med.dosage.isNullOrBlank() || !med.frequency.isNullOrBlank() || !med.duration.isNullOrBlank()) {

                                Surface(

                                    shape = RoundedCornerShape(8.dp),

                                    color = Color.White.copy(alpha = 0.7f),

                                    modifier = Modifier.fillMaxWidth()

                                ) {

                                    Row(

                                        modifier = Modifier.padding(horizontal = 8.dp, vertical = 6.dp),

                                        horizontalArrangement = Arrangement.spacedBy(12.dp)

                                    ) {

                                        med.dosage?.takeIf { it.isNotBlank() }?.let { d ->

                                            Column {

                                                Text("Dosage", fontSize = 9.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

                                                Text(d, fontSize = 11.sp, fontWeight = FontWeight.Medium)

                                            }

                                        }

                                        med.frequency?.takeIf { it.isNotBlank() }?.let { f ->

                                            Column {

                                                Text("How often", fontSize = 9.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

                                                Text(f, fontSize = 11.sp, fontWeight = FontWeight.Medium)

                                            }

                                        }

                                        med.duration?.takeIf { it.isNotBlank() }?.let { dur ->

                                            Column {

                                                Text("Duration", fontSize = 9.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

                                                Text(dur, fontSize = 11.sp, fontWeight = FontWeight.Medium)

                                            }

                                        }

                                    }

                                }

                            }

                            if (!med.sig.isNullOrBlank()) {

                                Text("Instructions: ${med.sig}", fontSize = 11.sp, color = Tone.teal)

                            }

                        }

                    }

                }

            } else if (!order.text("details").isNullOrBlank()) {

                Text(cleanClinicalText(order.text("details")), fontSize = 12.sp)

            }



            if (hasPdf && orderId.isNotBlank()) {

                OutlinedButton(

                    onClick = { onOpenDoc(orderId) },

                    modifier = Modifier.fillMaxWidth().heightIn(min = 38.dp),

                    shape = RoundedCornerShape(10.dp)

                ) {

                    Icon(Icons.Default.Description, contentDescription = null, modifier = Modifier.size(14.dp))

                    Spacer(Modifier.width(6.dp))

                    Text("Open prescription PDF", fontSize = 12.sp)

                }

            }

        }

    }

}



@Composable

fun PatientLabOrderItem(

    order: JsonObject,

    onOpenDoc: (String) -> Unit,

    onUpload: (String) -> Unit

) {

    val day = formatClinicDate(order.text("date") ?: order.text("created_at"))

    val title = cleanClinicalText(order.text("details") ?: order.text("test") ?: order.text("name") ?: "Laboratory request")

    val state = labPresentation(order, com.example.ehrnexus.ui.theme.LocalStatusPalette.current)

    val orderId = order.recordId() ?: ""

    val resultId = order.text("resultId")

    val resultNotes = cleanClinicalText(order.text("resultNotes"))

    val hasPdf = order.text("documentStatus") == "ready" || !order.text("pdfUrl").isNullOrBlank()



    Surface(

        shape = RoundedCornerShape(14.dp),

        color = Tone.violetContainer.copy(alpha = 0.5f),

        border = androidx.compose.foundation.BorderStroke(1.dp, Tone.violetBorder),

        modifier = Modifier.fillMaxWidth()

    ) {

        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {

            Row(

                modifier = Modifier.fillMaxWidth(),

                horizontalArrangement = Arrangement.SpaceBetween,

                verticalAlignment = Alignment.Top

            ) {

                Row(verticalAlignment = Alignment.Top, horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.weight(1f)) {

                    Surface(shape = RoundedCornerShape(8.dp), color = Tone.violetBorder, modifier = Modifier.size(28.dp).padding(top = 2.dp)) {

                        Box(contentAlignment = Alignment.Center) {

                            Icon(Icons.Default.Science, contentDescription = null, tint = Tone.violet, modifier = Modifier.size(16.dp))

                        }

                    }

                    Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {

                        Text(title, fontWeight = FontWeight.Bold, fontSize = 13.sp)

                        Text(day, fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

                    }

                }

                PatientGenericBadge(

                    label = state.label,

                    containerColor = state.containerColor,

                    contentColor = state.contentColor,

                    icon = if (state.label == "Reviewed by clinic") Icons.Default.CheckCircle else null

                )

            }



            if (resultNotes.isNotBlank()) {

                Surface(

                    shape = RoundedCornerShape(8.dp),

                    color = Color.White.copy(alpha = 0.7f),

                    modifier = Modifier.fillMaxWidth()

                ) {

                    Text("Submitted note: $resultNotes", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.padding(8.dp))

                }

            }



            if (state.label == "Submitted for review") {

                Text(

                    "Your file has been submitted. The clinic still needs to review it.",

                    fontSize = 11.sp,

                    color = Tone.info

                )

            }



            // Action buttons

            Row(

                modifier = Modifier.fillMaxWidth(),

                horizontalArrangement = Arrangement.spacedBy(8.dp)

            ) {

                if (orderId.isNotBlank() && order.text("status")?.trim()?.lowercase() !in listOf("cancelled", "canceled")) {
                    OutlinedButton(
                        onClick = { onOpenDoc("lab-request:$orderId") },
                        modifier = Modifier.weight(1f).heightIn(min = 38.dp),
                        shape = RoundedCornerShape(10.dp)
                    ) {
                        Icon(Icons.Default.Description, contentDescription = null, modifier = Modifier.size(15.dp))
                        Spacer(Modifier.width(6.dp))
                        Text("Open lab request", fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
                    }
                }
                if (state.canUpload && orderId.isNotBlank()) {

                    Button(

                        onClick = { onUpload(orderId) },

                        modifier = Modifier.weight(1f).heightIn(min = 38.dp),

                        shape = RoundedCornerShape(10.dp)

                    ) {

                        Icon(Icons.Default.UploadFile, contentDescription = null, modifier = Modifier.size(15.dp))

                        Spacer(Modifier.width(6.dp))

                        Text("Upload lab result", fontSize = 12.sp, fontWeight = FontWeight.SemiBold)

                    }

                }



                if (!resultId.isNullOrBlank()) {

                    OutlinedButton(

                        onClick = { onOpenDoc(resultId) },

                        modifier = Modifier.weight(1f).heightIn(min = 38.dp),

                        shape = RoundedCornerShape(10.dp)

                    ) {

                        Icon(Icons.Default.Description, contentDescription = null, modifier = Modifier.size(14.dp))

                        Spacer(Modifier.width(6.dp))

                        Text("View submitted result", fontSize = 11.sp)

                    }

                }



                if (hasPdf && orderId.isNotBlank() && !state.canUpload) {

                    OutlinedButton(

                        onClick = { onOpenDoc(orderId) },

                        modifier = Modifier.weight(1f).heightIn(min = 38.dp),

                        shape = RoundedCornerShape(10.dp)

                    ) {

                        Icon(Icons.Default.Description, contentDescription = null, modifier = Modifier.size(14.dp))

                        Spacer(Modifier.width(6.dp))

                        Text("Open order document", fontSize = 11.sp)

                    }

                }

            }

        }

    }

}



@Composable

fun PatientGenericOrderItem(order: JsonObject, onOpenDoc: (String) -> Unit) {

    val day = formatClinicDate(order.text("date") ?: order.text("created_at"))

    val type = cleanClinicalText(order.text("type") ?: "Additional order")

    val status = order.text("status") ?: "Active"

    val details = cleanClinicalText(order.text("details"))

    val orderId = order.recordId() ?: ""

    val hasPdf = order.text("documentStatus") == "ready" || !order.text("pdfUrl").isNullOrBlank()



    Surface(

        shape = RoundedCornerShape(14.dp),

        color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.4f),

        modifier = Modifier.fillMaxWidth()

    ) {

        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {

            Row(

                modifier = Modifier.fillMaxWidth(),

                horizontalArrangement = Arrangement.SpaceBetween,

                verticalAlignment = Alignment.CenterVertically

            ) {

                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {

                    Icon(Icons.AutoMirrored.Filled.Assignment, contentDescription = null, tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(16.dp))

                    Text(type, fontWeight = FontWeight.Bold, fontSize = 13.sp)

                }

                PatientGenericBadge(status, Tone.sunken, Tone.muted)

            }



            if (details.isNotBlank()) {

                Text(details, fontSize = 12.sp)

            }

            Text(day, fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)



            if (hasPdf && orderId.isNotBlank()) {

                OutlinedButton(

                    onClick = { onOpenDoc(orderId) },

                    modifier = Modifier.fillMaxWidth().heightIn(min = 38.dp),

                    shape = RoundedCornerShape(10.dp)

                ) {

                    Icon(Icons.Default.Description, contentDescription = null, modifier = Modifier.size(14.dp))

                    Spacer(Modifier.width(6.dp))

                    Text("Open order document", fontSize = 12.sp)

                }

            }

        }

    }

}



@Composable

private fun PatientMedicationCard(row: JsonObject) {

    val name = cleanClinicalText(row.text("name") ?: "Medication")

    val generic = cleanClinicalText(row.text("genericName"))

    val dosage = cleanClinicalText(row.text("dosage") ?: row.text("dose"))

    val frequency = cleanClinicalText(row.text("frequency"))

    val duration = cleanClinicalText(row.text("duration"))

    val sig = cleanClinicalText(row.text("sig") ?: row.text("instructions"))

    val doctor = formatDoctorName(row.text("doctorName") ?: row.text("prescribedBy"))

    val status = PatientRecords.medicationStatus(row)

    val date = formatClinicDate(row.text("startDate") ?: row.text("date"))

    val quantity = row.text("quantity")?.takeIf { it.isNotBlank() }

    val refillDate = row.text("refillDate")?.takeIf { it.isNotBlank() }

    val reconciliationReason = cleanClinicalText(row.text("reconciliationReason") ?: row.text("statusReason"))



    ElevatedCard(

        modifier = Modifier.fillMaxWidth(),

        shape = RoundedCornerShape(20.dp),

        colors = CardDefaults.elevatedCardColors(containerColor = MaterialTheme.colorScheme.surface),

        elevation = CardDefaults.elevatedCardElevation(defaultElevation = 1.dp)

    ) {

        Column(Modifier.padding(18.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {

            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.Top) {

                Column(Modifier.weight(1f)) {

                    Text(name, fontWeight = FontWeight.Bold, fontSize = 16.sp)

                    if (generic.isNotBlank()) {

                        Text(generic, fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

                    }

                }

                PatientGenericBadge(

                    label = when (status) {

                        "active" -> "Active"

                        "completed" -> "Completed"

                        "discontinued" -> "Discontinued"

                        "finished" -> "Course finished"

                        else -> "Inactive"

                    },

                    containerColor = when (status) {

                        "active" -> Tone.successContainer

                        "completed" -> Tone.infoContainer

                        "discontinued" -> Tone.problemContainer

                        "finished" -> Tone.sunken

                        else -> Tone.sunken

                    },

                    contentColor = when (status) {

                        "active" -> Tone.success

                        "completed" -> Tone.info

                        "discontinued" -> Tone.problem

                        else -> Tone.muted

                    }

                )

            }



            HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.5f))



            if (dosage.isNotBlank() || frequency.isNotBlank() || duration.isNotBlank()) {

                Row(horizontalArrangement = Arrangement.spacedBy(16.dp)) {

                    if (dosage.isNotBlank()) {

                        Column {

                            Text("Dosage", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

                            Text(dosage, fontSize = 13.sp, fontWeight = FontWeight.Medium)

                        }

                    }

                    if (frequency.isNotBlank()) {

                        Column {

                            Text("Frequency", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

                            Text(frequency, fontSize = 13.sp, fontWeight = FontWeight.Medium)

                        }

                    }

                    if (duration.isNotBlank()) {

                        Column {

                            Text("Duration", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

                            Text(duration, fontSize = 13.sp, fontWeight = FontWeight.Medium)

                        }

                    }

                }

            }



            if (sig.isNotBlank()) {

                Surface(shape = RoundedCornerShape(10.dp), color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.4f), modifier = Modifier.fillMaxWidth()) {

                    Column(Modifier.padding(10.dp)) {

                        Text("Instructions", fontSize = 11.sp, fontWeight = FontWeight.SemiBold, color = MaterialTheme.colorScheme.onSurfaceVariant)

                        Text(sig, fontSize = 12.sp)

                    }

                }

            }



            if (reconciliationReason.isNotBlank()) {

                Surface(

                    shape = RoundedCornerShape(8.dp),

                    color = Tone.sunken,

                    modifier = Modifier.fillMaxWidth()

                ) {

                    Text("Clinic note: $reconciliationReason", fontSize = 11.sp, color = Tone.ink, modifier = Modifier.padding(8.dp))

                }

            }



            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {

                Text("Prescribed by $doctor · $date", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

                if (quantity != null) {

                    Text("Qty: $quantity", fontSize = 11.sp, fontWeight = FontWeight.Medium, color = MaterialTheme.colorScheme.onSurfaceVariant)

                }

            }



            if (refillDate != null) {

                Text("Eligible refill date: ${formatClinicDate(refillDate)}", fontSize = 11.sp, color = MaterialTheme.colorScheme.primary)

            }

        }

    }

}



@Composable

private fun PatientDiagnosisCard(row: JsonObject, @Suppress("UNUSED_PARAMETER") onOpen: (String) -> Unit = {}) {

    val diagnosis = cleanClinicalText(row.text("finalDiagnosis") ?: "Diagnosis")

    val doctor = formatDoctorName(row.text("doctorName"))

    val date = formatClinicDate(row.text("encounterDate") ?: row.text("date"))

    val soapObj = row["soap"]?.takeIf { it.isJsonObject }?.asJsonObject

    val assessment = cleanClinicalText(soapObj?.text("assessment"))

    val plan = cleanClinicalText(soapObj?.text("plan"))

    var expanded by remember { mutableStateOf(false) }



    ElevatedCard(

        modifier = Modifier.fillMaxWidth(),

        shape = RoundedCornerShape(20.dp),

        colors = CardDefaults.elevatedCardColors(containerColor = MaterialTheme.colorScheme.surface),

        elevation = CardDefaults.elevatedCardElevation(defaultElevation = 1.dp)

    ) {

        Column(Modifier.padding(18.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {

            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {

                Text("$date · Asia/Manila", fontSize = 12.sp, fontWeight = FontWeight.SemiBold, color = MaterialTheme.colorScheme.primary)

                PatientGenericBadge("Finalized visit", Tone.successContainer, Tone.success, Icons.Default.CheckCircle)

            }



            Surface(shape = RoundedCornerShape(12.dp), color = Tone.sunken, border = androidx.compose.foundation.BorderStroke(1.dp, Tone.line), modifier = Modifier.fillMaxWidth()) {

                Column(Modifier.padding(14.dp)) {

                    Text("RECORDED DIAGNOSIS", fontSize = 10.sp, fontWeight = FontWeight.Bold, color = Tone.ink, letterSpacing = 1.sp)

                    Spacer(Modifier.height(4.dp))

                    Text(diagnosis, fontSize = 15.sp, fontWeight = FontWeight.Bold, color = Tone.ink)

                }

            }



            Text("Clinician: $doctor", fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)



            if (assessment.isNotBlank() || plan.isNotBlank()) {

                if (expanded) {

                    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {

                        if (assessment.isNotBlank()) {

                            Text("Doctor assessment", fontSize = 11.sp, fontWeight = FontWeight.SemiBold, color = MaterialTheme.colorScheme.onSurfaceVariant)

                            Text(assessment, fontSize = 13.sp)

                        }

                        if (plan.isNotBlank()) {

                            Text("Care instructions", fontSize = 11.sp, fontWeight = FontWeight.SemiBold, color = MaterialTheme.colorScheme.onSurfaceVariant)

                            Text(plan, fontSize = 13.sp)

                        }

                    }

                }

                TextButton(
                    onClick = { expanded = !expanded },
                    contentPadding = PaddingValues(0.dp),
                    colors = ButtonDefaults.textButtonColors(contentColor = Tone.ink)
                ) {

                    Text(
                        text = if (expanded) "Hide care instructions" else "Read assessment & instructions",
                        fontSize = 12.sp,
                        fontWeight = FontWeight.SemiBold,
                        color = Tone.ink
                    )

                }

            }



            // Doctor Addenda / Updates

            row.getAsJsonArray("addenda")?.takeIf { it.size() > 0 }?.let { addendaArr ->

                Surface(

                    shape = RoundedCornerShape(10.dp),

                    color = Tone.sunken,

                    border = androidx.compose.foundation.BorderStroke(1.dp, Tone.line),

                    modifier = Modifier.fillMaxWidth()

                ) {

                    Column(Modifier.padding(10.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {

                        Text("Updates from doctor", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = Tone.muted)

                        addendaArr.forEach { item ->

                            val text = item.asJsonObject.text("text") ?: ""

                            Text(cleanClinicalText(text), fontSize = 12.sp, color = Tone.ink)

                        }

                    }

                }

            }

        }

    }

}



@Composable
private fun PatientVisitCard(row: JsonObject) {
    val date = formatClinicDate(patientEncounterDay(row))
    val doctor = formatDoctorName(patientVisitDoctor(row))
    val type = cleanClinicalText(row.text("type") ?: "Consultation").ifBlank { "Consultation" }
    val status = row.text("status")
    val presentation = patientVisitStatus(status, com.example.ehrnexus.ui.theme.LocalStatusPalette.current)
    val isFinalized = patientVisitState(status) == "finalized"
    val diagnosis = cleanClinicalText(row.text("finalDiagnosis"))
    val soapObj = row["soap"]?.takeIf { it.isJsonObject }?.asJsonObject
    val assessment = cleanClinicalText(soapObj?.text("assessment"))
    val plan = cleanClinicalText(soapObj?.text("plan"))
    val vitals = patientEncounterVitals(row)
    val addendaArr = patientVisitAddenda(row)

    var expanded by remember { mutableStateOf(false) }

    Surface(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(16.dp),
        color = MaterialTheme.colorScheme.surface,
        border = androidx.compose.foundation.BorderStroke(1.dp, Tone.line)
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp)
        ) {
            // Header Row (Clickable)
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .clickable { expanded = !expanded },
                verticalAlignment = Alignment.Top,
                horizontalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                // Calendar icon in blue square container
                Surface(
                    shape = RoundedCornerShape(12.dp),
                    color = Tone.infoContainer,
                    modifier = Modifier.size(40.dp)
                ) {
                    Box(contentAlignment = Alignment.Center) {
                        Icon(
                            imageVector = Icons.Default.CalendarToday,
                            contentDescription = null,
                            tint = Tone.accent,
                            modifier = Modifier.size(18.dp)
                        )
                    }
                }

                // Middle Column: Date, Type, Doctor, Toggle text
                Column(
                    modifier = Modifier.weight(1f),
                    verticalArrangement = Arrangement.spacedBy(4.dp)
                ) {
                    Text(
                        text = date,
                        fontSize = 15.sp,
                        fontWeight = FontWeight.SemiBold,
                        color = Tone.ink
                    )
                    Text(
                        text = type,
                        fontSize = 13.sp,
                        fontWeight = FontWeight.Medium,
                        color = Tone.ink
                    )
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(4.dp)
                    ) {
                        Icon(
                            imageVector = Icons.Default.Person,
                            contentDescription = null,
                            tint = Tone.muted,
                            modifier = Modifier.size(13.dp)
                        )
                        Text(
                            text = doctor,
                            fontSize = 12.sp,
                            color = Tone.muted
                        )
                    }
                    Text(
                        text = if (expanded) "Hide visit details" else "View visit details",
                        fontSize = 12.sp,
                        fontWeight = FontWeight.Medium,
                        color = Tone.accent,
                        modifier = Modifier.padding(top = 2.dp)
                    )
                }

                // Right Column / Row: Status pill and Chevron
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    PatientGenericBadge(
                        label = presentation.label,
                        containerColor = presentation.containerColor,
                        contentColor = presentation.contentColor,
                        icon = presentation.icon
                    )
                    Icon(
                        imageVector = if (expanded) Icons.Default.KeyboardArrowUp else Icons.Default.KeyboardArrowDown,
                        contentDescription = if (expanded) "Collapse" else "Expand",
                        tint = Tone.faint,
                        modifier = Modifier.size(20.dp)
                    )
                }
            }

            // Expanded content
            if (expanded) {
                HorizontalDivider(color = Tone.sunken)

                if (isFinalized) {
                    // Recorded diagnosis card
                    Surface(
                        shape = RoundedCornerShape(12.dp),
                        color = Tone.sunken,
                        border = androidx.compose.foundation.BorderStroke(1.dp, Tone.infoContainer),
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Column(
                            modifier = Modifier.padding(14.dp),
                            verticalArrangement = Arrangement.spacedBy(6.dp)
                        ) {
                            Text(
                                text = "Recorded diagnosis",
                                fontSize = 11.sp,
                                fontWeight = FontWeight.SemiBold,
                                color = Tone.info
                            )
                            Text(
                                text = diagnosis.ifBlank { "No final diagnosis recorded for this visit." },
                                fontSize = 14.sp,
                                fontWeight = if (diagnosis.isNotBlank()) FontWeight.SemiBold else FontWeight.Normal,
                                color = if (diagnosis.isNotBlank()) Tone.ink else Tone.muted,
                                lineHeight = 20.sp
                            )
                        }
                    }

                    // Assessment & care plan section
                    if (assessment.isNotBlank() || plan.isNotBlank()) {
                        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Text(
                                    text = "Assessment & care plan",
                                    fontSize = 12.sp,
                                    fontWeight = FontWeight.SemiBold,
                                    color = Tone.ink
                                )
                                Text(
                                    text = "Select a note to read more",
                                    fontSize = 11.sp,
                                    color = Tone.muted
                                )
                            }

                            // Doctor assessment note
                            if (assessment.isNotBlank()) {
                                var assessExpanded by remember { mutableStateOf(true) }
                                Surface(
                                    shape = RoundedCornerShape(12.dp),
                                    color = MaterialTheme.colorScheme.surface,
                                    border = androidx.compose.foundation.BorderStroke(1.dp, Tone.line),
                                    modifier = Modifier.fillMaxWidth()
                                ) {
                                    Column(modifier = Modifier.fillMaxWidth()) {
                                        Row(
                                            modifier = Modifier
                                                .fillMaxWidth()
                                                .clickable { assessExpanded = !assessExpanded }
                                                .padding(12.dp),
                                            verticalAlignment = Alignment.CenterVertically,
                                            horizontalArrangement = Arrangement.spacedBy(10.dp)
                                        ) {
                                            Surface(
                                                shape = RoundedCornerShape(10.dp),
                                                color = Tone.infoContainer,
                                                modifier = Modifier.size(36.dp)
                                            ) {
                                                Box(contentAlignment = Alignment.Center) {
                                                    Icon(
                                                        imageVector = Icons.Default.MedicalServices,
                                                        contentDescription = null,
                                                        tint = Tone.accent,
                                                        modifier = Modifier.size(18.dp)
                                                    )
                                                }
                                            }
                                            Column(modifier = Modifier.weight(1f)) {
                                                Text(
                                                    text = "Doctor assessment",
                                                    fontSize = 13.sp,
                                                    fontWeight = FontWeight.SemiBold,
                                                    color = Tone.ink
                                                )
                                                Text(
                                                    text = if (assessExpanded) "Collapse note" else "Read full assessment",
                                                    fontSize = 11.sp,
                                                    color = Tone.muted
                                                )
                                            }
                                            Icon(
                                                imageVector = if (assessExpanded) Icons.Default.KeyboardArrowUp else Icons.Default.KeyboardArrowDown,
                                                contentDescription = null,
                                                tint = Tone.faint,
                                                modifier = Modifier.size(18.dp)
                                            )
                                        }
                                        if (assessExpanded) {
                                            HorizontalDivider(color = Tone.sunken)
                                            Text(
                                                text = assessment,
                                                fontSize = 13.sp,
                                                color = Tone.ink,
                                                lineHeight = 19.sp,
                                                modifier = Modifier.padding(14.dp)
                                            )
                                        }
                                    }
                                }
                            }

                            // Care plan note
                            if (plan.isNotBlank()) {
                                var planExpanded by remember { mutableStateOf(true) }
                                Surface(
                                    shape = RoundedCornerShape(12.dp),
                                    color = MaterialTheme.colorScheme.surface,
                                    border = androidx.compose.foundation.BorderStroke(1.dp, Tone.line),
                                    modifier = Modifier.fillMaxWidth()
                                ) {
                                    Column(modifier = Modifier.fillMaxWidth()) {
                                        Row(
                                            modifier = Modifier
                                                .fillMaxWidth()
                                                .clickable { planExpanded = !planExpanded }
                                                .padding(12.dp),
                                            verticalAlignment = Alignment.CenterVertically,
                                            horizontalArrangement = Arrangement.spacedBy(10.dp)
                                        ) {
                                            Surface(
                                                shape = RoundedCornerShape(10.dp),
                                                color = Tone.successContainer,
                                                modifier = Modifier.size(36.dp)
                                            ) {
                                                Box(contentAlignment = Alignment.Center) {
                                                    Icon(
                                                        imageVector = Icons.AutoMirrored.Filled.Assignment,
                                                        contentDescription = null,
                                                        tint = Tone.teal,
                                                        modifier = Modifier.size(18.dp)
                                                    )
                                                }
                                            }
                                            Column(modifier = Modifier.weight(1f)) {
                                                Text(
                                                    text = "Care plan",
                                                    fontSize = 13.sp,
                                                    fontWeight = FontWeight.SemiBold,
                                                    color = Tone.ink
                                                )
                                                Text(
                                                    text = if (planExpanded) "Collapse note" else "Read full care plan",
                                                    fontSize = 11.sp,
                                                    color = Tone.muted
                                                )
                                            }
                                            Icon(
                                                imageVector = if (planExpanded) Icons.Default.KeyboardArrowUp else Icons.Default.KeyboardArrowDown,
                                                contentDescription = null,
                                                tint = Tone.faint,
                                                modifier = Modifier.size(18.dp)
                                            )
                                        }
                                        if (planExpanded) {
                                            HorizontalDivider(color = Tone.sunken)
                                            Text(
                                                text = plan,
                                                fontSize = 13.sp,
                                                color = Tone.ink,
                                                lineHeight = 19.sp,
                                                modifier = Modifier.padding(14.dp)
                                            )
                                        }
                                    }
                                }
                            }
                        }
                    }

                    // Recorded measurements (Vitals)
                    if (vitals != null) {
                        var vitalsExpanded by remember { mutableStateOf(true) }
                        Surface(
                            shape = RoundedCornerShape(12.dp),
                            color = MaterialTheme.colorScheme.surface,
                            border = androidx.compose.foundation.BorderStroke(1.dp, Tone.line),
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Column(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .padding(12.dp),
                                verticalArrangement = Arrangement.spacedBy(10.dp)
                            ) {
                                Row(
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .clickable { vitalsExpanded = !vitalsExpanded },
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                                ) {
                                    Icon(
                                        imageVector = if (vitalsExpanded) Icons.Default.KeyboardArrowDown else Icons.Default.KeyboardArrowRight,
                                        contentDescription = null,
                                        tint = Tone.ink,
                                        modifier = Modifier.size(20.dp)
                                    )
                                    Text(
                                        text = "Recorded measurements",
                                        fontSize = 12.sp,
                                        fontWeight = FontWeight.SemiBold,
                                        color = Tone.ink
                                    )
                                }

                                if (vitalsExpanded) {
                                    Row(
                                        modifier = Modifier.fillMaxWidth(),
                                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                                    ) {
                                        vitals.bloodPressure?.let { bp ->
                                            Surface(
                                                shape = RoundedCornerShape(8.dp),
                                                color = Tone.sunken,
                                                border = androidx.compose.foundation.BorderStroke(1.dp, Tone.sunken),
                                                modifier = Modifier.weight(1f)
                                            ) {
                                                Column(Modifier.padding(10.dp)) {
                                                    Text("Blood pressure", fontSize = 11.sp, color = Tone.muted)
                                                    Spacer(Modifier.height(4.dp))
                                                    Text(bp, fontSize = 13.sp, fontWeight = FontWeight.SemiBold, color = Tone.ink)
                                                }
                                            }
                                        }
                                        vitals.heartRate?.let { hr ->
                                            Surface(
                                                shape = RoundedCornerShape(8.dp),
                                                color = Tone.sunken,
                                                border = androidx.compose.foundation.BorderStroke(1.dp, Tone.sunken),
                                                modifier = Modifier.weight(1f)
                                            ) {
                                                Column(Modifier.padding(10.dp)) {
                                                    Text("Heart rate", fontSize = 11.sp, color = Tone.muted)
                                                    Spacer(Modifier.height(4.dp))
                                                    Text(hr, fontSize = 13.sp, fontWeight = FontWeight.SemiBold, color = Tone.ink)
                                                }
                                            }
                                        }
                                        vitals.temperature?.let { temp ->
                                            Surface(
                                                shape = RoundedCornerShape(8.dp),
                                                color = Tone.sunken,
                                                border = androidx.compose.foundation.BorderStroke(1.dp, Tone.sunken),
                                                modifier = Modifier.weight(1f)
                                            ) {
                                                Column(Modifier.padding(10.dp)) {
                                                    Text("Temperature", fontSize = 11.sp, color = Tone.muted)
                                                    Spacer(Modifier.height(4.dp))
                                                    Text(temp, fontSize = 13.sp, fontWeight = FontWeight.SemiBold, color = Tone.ink)
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }

                    // Doctor amendments / updates (if any)
                    if (addendaArr.isNotEmpty()) {
                        Surface(
                            shape = RoundedCornerShape(12.dp),
                            color = Tone.sunken,
                            border = androidx.compose.foundation.BorderStroke(1.dp, Tone.line),
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Column(
                                modifier = Modifier.padding(12.dp),
                                verticalArrangement = Arrangement.spacedBy(6.dp)
                            ) {
                                Text(
                                    text = "Doctor updates (${addendaArr.size})",
                                    fontSize = 12.sp,
                                    fontWeight = FontWeight.SemiBold,
                                    color = Tone.muted
                                )
                                addendaArr.forEach { update ->
                                    Text(
                                        text = formatClinicDate(update.day),
                                        fontSize = 11.sp,
                                        color = Tone.ink
                                    )
                                    Text(
                                        text = update.text,
                                        fontSize = 12.sp,
                                        color = Tone.ink,
                                        lineHeight = 17.sp
                                    )
                                }
                            }
                        }
                    }
                } else {
                    // Non-finalized visit notice
                    Surface(
                        shape = RoundedCornerShape(12.dp),
                        color = Tone.sunken,
                        border = androidx.compose.foundation.BorderStroke(1.dp, Tone.line),
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Column(
                            modifier = Modifier.padding(14.dp),
                            verticalArrangement = Arrangement.spacedBy(4.dp)
                        ) {
                            Text(
                                text = when (patientVisitState(status)) {
                                    "progress" -> "Visit notes are not finalized yet"
                                    "completed" -> "Historical completed visit"
                                    "cancelled" -> "Cancelled visit record"
                                    else -> "Visit status is not recorded"
                                },
                                fontSize = 13.sp,
                                fontWeight = FontWeight.SemiBold,
                                color = Tone.ink
                            )
                            Text(
                                text = patientVisitNotice(status),
                                fontSize = 12.sp,
                                color = Tone.muted,
                                lineHeight = 17.sp
                            )
                        }
                    }
                }
            }
        }
    }
}



@Composable

private fun PatientDocumentCard(row: JsonObject, onOpenDoc: (String) -> Unit, onReplace: (String) -> Unit) {

    val name = cleanClinicalText(row.text("test") ?: row.text("name") ?: "Medical Document")

    val category = when (row.text("documentCategory")) {

        "laboratory" -> "Laboratory report"

        "imaging" -> "Imaging report"

        else -> "Medical document"

    }

    val date = formatClinicDate(row.text("reportedAt") ?: row.text("date"))

    val reviewState = row.text("documentReviewState") ?: "awaiting-review"

    val replacementReason = cleanClinicalText(row.text("replacementReason"))



    ElevatedCard(

        modifier = Modifier.fillMaxWidth(),

        shape = RoundedCornerShape(20.dp),

        colors = CardDefaults.elevatedCardColors(containerColor = MaterialTheme.colorScheme.surface),

        elevation = CardDefaults.elevatedCardElevation(defaultElevation = 1.dp)

    ) {

        Column(Modifier.padding(18.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {

            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {

                Text(name, fontWeight = FontWeight.Bold, fontSize = 15.sp, modifier = Modifier.weight(1f))

                PatientGenericBadge(

                    label = when (reviewState) {

                        "reviewed" -> "Reviewed by doctor"

                        "replacement-requested" -> "Replacement requested"

                        else -> "Awaiting doctor review"

                    },

                    containerColor = when (reviewState) {

                        "reviewed" -> Tone.successContainer

                        "replacement-requested" -> Tone.problemContainer

                        else -> Tone.sunken

                    },

                    contentColor = when (reviewState) {

                        "reviewed" -> Tone.success

                        "replacement-requested" -> Tone.problem

                        else -> Tone.muted

                    }

                )

            }



            Text("$category · $date", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)



            if (reviewState == "replacement-requested" && replacementReason.isNotBlank()) {

                Surface(

                    shape = RoundedCornerShape(10.dp),

                    color = Tone.problemContainer,

                    border = androidx.compose.foundation.BorderStroke(1.dp, Tone.problemBorder),

                    modifier = Modifier.fillMaxWidth()

                ) {

                    Column(Modifier.padding(10.dp), verticalArrangement = Arrangement.spacedBy(2.dp)) {

                        Text("Doctor's replacement request note:", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = Tone.problem)

                        Text(replacementReason, fontSize = 12.sp, color = Tone.problem)

                    }

                }

            }



            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {

                Button(

                    onClick = { onOpenDoc(requireNotNull(row.recordId())) },

                    shape = RoundedCornerShape(10.dp),

                    modifier = Modifier.weight(1f).heightIn(min = 40.dp)

                ) {

                    Icon(Icons.Default.Visibility, contentDescription = null, modifier = Modifier.size(16.dp))

                    Spacer(Modifier.width(6.dp))

                    Text("Open document", fontSize = 12.sp)

                }

                if (reviewState == "replacement-requested" && row.text("replacedBy").isNullOrBlank()) {

                    OutlinedButton(

                        onClick = { onReplace(requireNotNull(row.recordId())) },

                        shape = RoundedCornerShape(10.dp),

                        modifier = Modifier.weight(1f).heightIn(min = 40.dp)

                    ) {

                        Text("Provide replacement", fontSize = 12.sp)

                    }

                }

            }

        }

    }

}



@Composable

private fun PatientRequestCard(

    row: JsonObject,

    onOpenDoc: (String) -> Unit,

    onOpenDetails: (JsonObject) -> Unit

) {

    val type = cleanClinicalText(row.text("type") ?: "Document Request")

    val date = formatClinicDate(patientRecordDay(row["date"]).ifBlank { patientRecordDay(row["requestedAt"]) })

    val targetDate = patientRecordDay(row["dueDate"]).ifBlank { patientRecordDay(row["targetDate"]) }.takeIf { it.isNotBlank() }?.let { formatClinicDate(it) }

    val reason = cleanClinicalText(row.text("reason"))

    val status = row.text("status") ?: "Submitted"

    val pres = requestStatusPresentation(status, com.example.ehrnexus.ui.theme.LocalStatusPalette.current)



    ElevatedCard(

        modifier = Modifier.fillMaxWidth(),

        shape = RoundedCornerShape(20.dp),

        colors = CardDefaults.elevatedCardColors(containerColor = MaterialTheme.colorScheme.surface),

        elevation = CardDefaults.elevatedCardElevation(defaultElevation = 1.dp)

    ) {

        Column(Modifier.padding(18.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {

            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {

                Text(type, fontWeight = FontWeight.Bold, fontSize = 15.sp, modifier = Modifier.weight(1f))

                Surface(

                    shape = RoundedCornerShape(20.dp),

                    color = pres.containerColor

                ) {

                    Row(

                        modifier = Modifier.padding(horizontal = 10.dp, vertical = 4.dp),

                        verticalAlignment = Alignment.CenterVertically,

                        horizontalArrangement = Arrangement.spacedBy(4.dp)

                    ) {

                        Icon(pres.icon, contentDescription = null, tint = pres.contentColor, modifier = Modifier.size(13.dp))

                        Text(pres.label, fontSize = 11.sp, fontWeight = FontWeight.SemiBold, color = pres.contentColor)

                    }

                }

            }



            if (reason.isNotBlank()) {

                Surface(

                    shape = RoundedCornerShape(8.dp),

                    color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.35f),

                    modifier = Modifier.fillMaxWidth()

                ) {

                    Text("\"$reason\"", fontSize = 12.sp, fontStyle = FontStyle.Italic, modifier = Modifier.padding(10.dp), color = MaterialTheme.colorScheme.onSurfaceVariant)

                }

            }



            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {

                Text("Submitted: $date", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

                if (targetDate != null) {

                    Text("Target: $targetDate", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

                }

            }



            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {

                if (status.equals("released", ignoreCase = true)) {

                    Button(

                        onClick = { onOpenDoc(requireNotNull(row.recordId())) },

                        shape = RoundedCornerShape(10.dp),

                        modifier = Modifier.weight(1f).heightIn(min = 40.dp)

                    ) {

                        Icon(Icons.Default.Download, contentDescription = null, modifier = Modifier.size(16.dp))

                        Spacer(Modifier.width(6.dp))

                        Text("Download document", fontSize = 12.sp)

                    }

                }

                OutlinedButton(

                    onClick = { onOpenDetails(row) },

                    shape = RoundedCornerShape(10.dp),

                    modifier = if (status.equals("released", ignoreCase = true)) Modifier.weight(1f).heightIn(min = 40.dp) else Modifier.fillMaxWidth().heightIn(min = 40.dp)

                ) {

                    Text("View details", fontSize = 12.sp)

                }

            }

        }

    }

}



@Composable

private fun PatientGenericCard(row: JsonObject, section: String, onOpen: (String) -> Unit) {

    ElevatedCard(

        modifier = Modifier.fillMaxWidth(),

        shape = RoundedCornerShape(20.dp),

        colors = CardDefaults.elevatedCardColors(containerColor = MaterialTheme.colorScheme.surface),

        elevation = CardDefaults.elevatedCardElevation(defaultElevation = 1.dp)

    ) {

        Column(Modifier.padding(18.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {

            Text(row.text("name") ?: row.text("type") ?: section, fontWeight = FontWeight.Bold, fontSize = 15.sp)

            row.recordId()?.let { id ->

                Button(onClick = { onOpen(id) }, shape = RoundedCornerShape(10.dp)) {

                    Text("View full record", fontSize = 12.sp)

                }

            }

        }

    }

}



@OptIn(ExperimentalMaterial3Api::class)
@Composable private fun PatientRecordRequestDialog(initialType: String = "Medical Certificate", close: () -> Unit) {

    val store = patientStore() ?: return

    val context = LocalContext.current

    val model = patientModel(store, "patient-record-request") {

        PatientRecordRequestState(store, RetrofitClient.getInstance(context).getApiService(), initialType)

    }

    if (!model.current()) return

    LaunchedEffect(model) { model.load() }

    PatientPanel("Request a clinic document", model.busy, close) {

        WorkflowStatus(model.busy, model.message)

        if (!model.ready) OutlinedButton(onClick = { model.load() }, enabled = !model.busy) { Text("Retry private recovery") }

        if (model.saved != null) {

            Surface(

                shape = RoundedCornerShape(12.dp),

                color = Tone.successContainer,

                border = androidx.compose.foundation.BorderStroke(1.dp, Tone.successBorder),

                modifier = Modifier.fillMaxWidth()

            ) {

                Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {

                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {

                        Icon(Icons.Default.CheckCircle, contentDescription = null, tint = Tone.success, modifier = Modifier.size(20.dp))

                        Text("Request Submitted Successfully", fontWeight = FontWeight.Bold, fontSize = 14.sp, color = Tone.success)

                    }

                    Text("Your request has been received by clinic staff. Official records and certificates take 1 to 3 business days to prepare and certify.", fontSize = 12.sp, color = Tone.success)

                }

            }

            RecordFields(requireNotNull(model.saved), listOf("id", "type", "status", "reason"))

            TextButton(onClick = { model.another() }, enabled = !model.busy) { Text("Start another document request") }

        } else if (model.pending != null) {

            Text("An exact request is retained and locked.")

            RecordFields(requireNotNull(model.pending), listOf("type", "reason"))

            OutlinedButton(onClick = { model.check() }, enabled = !model.busy) { Text("Check saved request") }

            Button(onClick = { model.submit() }, enabled = !model.busy && model.ready) { Text("Retry unchanged request") }

        } else {
            var typeExpanded by remember { mutableStateOf(false) }
            ExposedDropdownMenuBox(
                expanded = typeExpanded,
                onExpandedChange = { if (model.ready && !model.busy) typeExpanded = it },
                modifier = Modifier.fillMaxWidth()
            ) {
                OutlinedTextField(
                    value = model.type,
                    onValueChange = {},
                    readOnly = true,
                    label = { Text("Document type", fontSize = 12.sp) },
                    trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = typeExpanded) },
                    shape = RoundedCornerShape(12.dp),
                    colors = OutlinedTextFieldDefaults.colors(
                        focusedContainerColor = MaterialTheme.colorScheme.surface,
                        unfocusedContainerColor = MaterialTheme.colorScheme.surface
                    ),
                    modifier = Modifier
                        .menuAnchor()
                        .fillMaxWidth()
                )
                ExposedDropdownMenu(
                    expanded = typeExpanded,
                    onDismissRequest = { typeExpanded = false }
                ) {
                    PatientRecords.requestTypes.forEach { t ->
                        DropdownMenuItem(
                            text = {
                                Text(
                                    text = t,
                                    fontSize = 13.sp,
                                    fontWeight = if (t == model.type) FontWeight.Bold else FontWeight.Normal
                                )
                            },
                            onClick = {
                                model.type = t
                                typeExpanded = false
                            }
                        )
                    }
                }
            }

            WorkflowField("Reason for request (e.g., employment, school, travel, referral)", model.reason, 3000, model.ready && !model.busy) { model.reason = it }

            Text("${model.reason.length} / 3000 characters", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

            Button(
                onClick = { model.submit() },
                enabled = model.ready && !model.busy && model.reason.isNotBlank(),
                shape = RoundedCornerShape(12.dp),
                colors = ButtonDefaults.buttonColors(containerColor = Tone.accent),
                modifier = Modifier.fillMaxWidth()
            ) {
                Text("Send document request", fontWeight = FontWeight.SemiBold)
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun PatientOriginalUploadDialog(order: String?, replacement: String?, close: () -> Unit) {
    val store = patientStore() ?: return
    val context = LocalContext.current
    val model = patientModel(store, "patient-original-upload:$order:$replacement") {
        PatientUploadState(store, RetrofitClient.getInstance(context).getApiService(), context.applicationContext)
    }

    if (!model.current()) return

    val picker = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null) model.select(uri)
    }

    LaunchedEffect(model) {
        model.load(order, replacement)
    }

    val api = remember { RetrofitClient.getInstance(context).getApiService() }
    var availableOrders by remember { mutableStateOf<List<JsonObject>>(emptyList()) }
    var ordersLoading by remember { mutableStateOf(false) }

    LaunchedEffect(Unit) {
        ordersLoading = true
        try {
            val res = api.getPatientOrderPage(size = 50)
            if (res.isSuccessful) {
                val items = res.body()?.items ?: emptyList()
                availableOrders = items.filter { item ->
                    val type = item.text("type").orEmpty().lowercase()
                    (type.contains("lab") || type == "laboratory request") &&
                    item.text("status")?.lowercase() !in listOf("completed", "cancelled") &&
                    item.text("resultUrl").isNullOrEmpty()
                }
            }
        } catch (_: Exception) {
        } finally {
            ordersLoading = false
        }
    }

    var categoryExpanded by remember { mutableStateOf(false) }
    var orderExpanded by remember { mutableStateOf(false) }

    val categoryOptions = listOf(
        "laboratory" to "Laboratory report",
        "imaging" to "Imaging report",
        "other" to "Medical document"
    )
    val selectedCategoryLabel = categoryOptions.firstOrNull { it.first == model.category }?.second ?: "Laboratory report"

    val calendar = remember { java.util.Calendar.getInstance() }
    val datePickerDialog = remember {
        android.app.DatePickerDialog(
            context,
            { _, y, m, d ->
                model.reportedAt = String.format(Locale.US, "%04d-%02d-%02d", y, m + 1, d)
            },
            calendar.get(java.util.Calendar.YEAR),
            calendar.get(java.util.Calendar.MONTH),
            calendar.get(java.util.Calendar.DAY_OF_MONTH)
        )
    }

    val titleText = if (replacement != null) "Upload replacement" else if (!order.isNullOrBlank()) "Upload lab result" else "Upload a document"

    Dialog(
        onDismissRequest = { if (!model.busy) close() },
        properties = DialogProperties(usePlatformDefaultWidth = false)
    ) {
        Surface(
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp)
                .wrapContentHeight()
                .heightIn(max = 700.dp),
            shape = RoundedCornerShape(20.dp),
            color = MaterialTheme.colorScheme.surface,
            tonalElevation = 6.dp
        ) {
            Column(
                modifier = Modifier
                    .padding(20.dp)
                    .verticalScroll(rememberScrollState()),
                verticalArrangement = Arrangement.spacedBy(14.dp)
            ) {
                // Header with Title and Close button
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text(
                        text = titleText,
                        style = MaterialTheme.typography.titleLarge,
                        fontWeight = FontWeight.Bold,
                        color = Tone.ink
                    )
                    IconButton(onClick = close, enabled = !model.busy) {
                        Icon(Icons.Default.Close, contentDescription = "Close", tint = Tone.muted)
                    }
                }

                if (model.submitted != null) {
                    Surface(
                        shape = RoundedCornerShape(12.dp),
                        color = Tone.successContainer,
                        border = androidx.compose.foundation.BorderStroke(1.dp, Tone.successBorder),
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                Icon(Icons.Default.CheckCircle, contentDescription = null, tint = Tone.success, modifier = Modifier.size(22.dp))
                                Text("Document Submitted Successfully", fontWeight = FontWeight.Bold, fontSize = 15.sp, color = Tone.success)
                            }
                            Text("Your document has been submitted and is awaiting doctor review.", fontSize = 12.sp, color = Tone.success)
                        }
                    }
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.End
                    ) {
                        Button(
                            onClick = close,
                            shape = RoundedCornerShape(10.dp),
                            colors = ButtonDefaults.buttonColors(containerColor = Tone.accent)
                        ) {
                            Text("Done")
                        }
                    }
                } else {
                    Text(
                        text = "This document will be linked to your patient record for doctor review. You do not need to enter lab results.",
                        fontSize = 13.sp,
                        color = Tone.muted,
                        lineHeight = 18.sp
                    )

                    model.replacement?.let { rep ->
                        Surface(
                            shape = RoundedCornerShape(12.dp),
                            color = Tone.sunken,
                            border = androidx.compose.foundation.BorderStroke(1.dp, Tone.line),
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                Text("Replacement requested", fontWeight = FontWeight.Bold, fontSize = 13.sp, color = Tone.ink)
                                Text(rep.text("replacementReason") ?: "Please provide a clearer or correct report.", fontSize = 12.sp, color = Tone.ink)
                            }
                        }
                    }

                    val dashColor = Tone.line
                    // Dashed file choose box
                    Box(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clip(RoundedCornerShape(14.dp))
                            .background(Tone.sunken)
                            .drawBehind {
                                val stroke = Stroke(
                                    width = 2.dp.toPx(),
                                    pathEffect = PathEffect.dashPathEffect(floatArrayOf(12f, 8f), 0f)
                                )
                                drawRoundRect(
                                    color = dashColor,
                                    cornerRadius = CornerRadius(14.dp.toPx(), 14.dp.toPx()),
                                    style = stroke
                                )
                            }
                            .padding(vertical = 24.dp, horizontal = 16.dp),
                        contentAlignment = Alignment.Center
                    ) {
                        Column(
                            horizontalAlignment = Alignment.CenterHorizontally,
                            verticalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            Icon(
                                imageVector = Icons.Default.Description,
                                contentDescription = null,
                                tint = Tone.accent,
                                modifier = Modifier.size(36.dp)
                            )
                            Text(
                                text = model.selectedFileName ?: "Choose or drop your report",
                                fontSize = 14.sp,
                                fontWeight = FontWeight.SemiBold,
                                color = Tone.ink,
                                textAlign = TextAlign.Center
                            )
                            Text(
                                text = "PDF or image, up to 15 MB. Security scanning must finish before preview, reading or submission.",
                                fontSize = 11.sp,
                                color = Tone.muted,
                                textAlign = TextAlign.Center,
                                lineHeight = 15.sp,
                                modifier = Modifier.padding(horizontal = 8.dp)
                            )
                            Spacer(modifier = Modifier.height(4.dp))
                            OutlinedButton(
                                onClick = {
                                    if (model.canDiscardSelection) {
                                        model.discardSelection()
                                    }
                                    picker.launch(arrayOf("application/pdf", "image/png", "image/jpeg", "image/webp", "image/bmp"))
                                },
                                enabled = !model.busy,
                                shape = RoundedCornerShape(10.dp),
                                colors = ButtonDefaults.outlinedButtonColors(contentColor = Tone.ink),
                                border = androidx.compose.foundation.BorderStroke(1.dp, Tone.line)
                            ) {
                                Text(
                                    text = if (model.command != null || model.selectedFileName != null) "Change file" else "Choose file",
                                    fontSize = 13.sp,
                                    fontWeight = FontWeight.SemiBold
                                )
                            }
                        }
                    }

                    // Form Fields
                    // Document category dropdown
                    ExposedDropdownMenuBox(
                        expanded = categoryExpanded,
                        onExpandedChange = { if (!model.busy && model.replacement == null && order.isNullOrBlank()) categoryExpanded = it },
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        OutlinedTextField(
                            value = selectedCategoryLabel,
                            onValueChange = {},
                            readOnly = true,
                            enabled = model.replacement == null && order.isNullOrBlank(),
                            label = { Text("Document category", fontSize = 12.sp) },
                            trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = categoryExpanded) },
                            shape = RoundedCornerShape(12.dp),
                            colors = OutlinedTextFieldDefaults.colors(
                                focusedContainerColor = MaterialTheme.colorScheme.surface,
                                unfocusedContainerColor = MaterialTheme.colorScheme.surface
                            ),
                            modifier = Modifier
                                .menuAnchor()
                                .fillMaxWidth()
                        )
                        ExposedDropdownMenu(
                            expanded = categoryExpanded,
                            onDismissRequest = { categoryExpanded = false }
                        ) {
                            categoryOptions.forEach { (key, label) ->
                                DropdownMenuItem(
                                    text = {
                                        Text(
                                            text = label,
                                            fontSize = 13.sp,
                                            fontWeight = if (key == model.category) FontWeight.Bold else FontWeight.Normal
                                        )
                                    },
                                    onClick = {
                                        model.updateCategory(key)
                                        if (key != "laboratory") model.updateOrderId("")
                                        categoryExpanded = false
                                    }
                                )
                            }
                        }
                    }

                    // Report date field (optional)
                    OutlinedTextField(
                        value = model.reportedAt,
                        onValueChange = { model.reportedAt = it },
                        readOnly = false,
                        label = { Text("Report date (optional)", fontSize = 12.sp) },
                        placeholder = { Text("YYYY-MM-DD", fontSize = 12.sp) },
                        trailingIcon = {
                            IconButton(onClick = { datePickerDialog.show() }) {
                                Icon(Icons.Default.CalendarToday, contentDescription = "Pick date", modifier = Modifier.size(18.dp))
                            }
                        },
                        shape = RoundedCornerShape(12.dp),
                        colors = OutlinedTextFieldDefaults.colors(
                            focusedContainerColor = MaterialTheme.colorScheme.surface,
                            unfocusedContainerColor = MaterialTheme.colorScheme.surface
                        ),
                        modifier = Modifier.fillMaxWidth()
                    )

                    // Link to a lab order (optional) - if category is laboratory
                    if (model.replacement == null && model.category == "laboratory") {
                        val currentOrderLabel = if (model.orderId.isBlank()) {
                            "No order / external report"
                        } else {
                            val matching = availableOrders.firstOrNull { it.recordId() == model.orderId }
                            if (matching != null) {
                                val t = matching.text("test") ?: matching.text("details") ?: matching.text("name") ?: "Laboratory request"
                                val d = matching.text("date") ?: matching.text("created_at")
                                if (!d.isNullOrBlank()) "$t / ${d.take(10)}" else t
                            } else {
                                "Linked order: ${model.orderId}"
                            }
                        }

                        ExposedDropdownMenuBox(
                            expanded = orderExpanded,
                            onExpandedChange = { if (!model.busy && !ordersLoading) orderExpanded = it },
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            OutlinedTextField(
                                value = if (ordersLoading) "Loading orders..." else currentOrderLabel,
                                onValueChange = {},
                                readOnly = true,
                                label = { Text("Link to a lab order (optional)", fontSize = 12.sp) },
                                trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = orderExpanded) },
                                shape = RoundedCornerShape(12.dp),
                                colors = OutlinedTextFieldDefaults.colors(
                                    focusedContainerColor = MaterialTheme.colorScheme.surface,
                                    unfocusedContainerColor = MaterialTheme.colorScheme.surface
                                ),
                                modifier = Modifier
                                    .menuAnchor()
                                    .fillMaxWidth()
                            )
                            ExposedDropdownMenu(
                                expanded = orderExpanded,
                                onDismissRequest = { orderExpanded = false }
                            ) {
                                DropdownMenuItem(
                                    text = {
                                        Text(
                                            text = "No order / external report",
                                            fontSize = 13.sp,
                                            fontWeight = if (model.orderId.isBlank()) FontWeight.Bold else FontWeight.Normal
                                        )
                                    },
                                    onClick = {
                                        model.updateOrderId("")
                                        orderExpanded = false
                                    }
                                )
                                availableOrders.forEach { ord ->
                                    val id = ord.recordId() ?: ""
                                    val t = ord.text("test") ?: ord.text("details") ?: ord.text("name") ?: "Laboratory request"
                                    val d = ord.text("date") ?: ord.text("created_at")
                                    val label = if (!d.isNullOrBlank()) "$t / ${d.take(10)}" else t
                                    DropdownMenuItem(
                                        text = {
                                            Text(
                                                text = label,
                                                fontSize = 13.sp,
                                                fontWeight = if (id == model.orderId) FontWeight.Bold else FontWeight.Normal
                                            )
                                        },
                                        onClick = {
                                            model.updateOrderId(id)
                                            orderExpanded = false
                                        }
                                    )
                                }
                            }
                        }
                    }

                    // Note to the clinic (optional)
                    OutlinedTextField(
                        value = model.notes,
                        onValueChange = { if (it.length <= 2000) model.notes = it },
                        label = { Text("Note to the clinic (optional)", fontSize = 12.sp) },
                        placeholder = { Text("Anything the clinic should know about this document.", fontSize = 12.sp) },
                        minLines = 3,
                        maxLines = 5,
                        shape = RoundedCornerShape(12.dp),
                        colors = OutlinedTextFieldDefaults.colors(
                            focusedContainerColor = MaterialTheme.colorScheme.surface,
                            unfocusedContainerColor = MaterialTheme.colorScheme.surface
                        ),
                        modifier = Modifier.fillMaxWidth()
                    )

                    // Error or status message
                    if (!model.message.isNullOrBlank()) {
                        Surface(
                            shape = RoundedCornerShape(10.dp),
                            color = Tone.problemContainer,
                            border = androidx.compose.foundation.BorderStroke(1.dp, Tone.problemBorder),
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Text(
                                text = model.message ?: "",
                                fontSize = 12.sp,
                                color = Tone.problem,
                                modifier = Modifier.padding(10.dp)
                            )
                        }
                    }

                    // Bottom Action buttons
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(top = 8.dp),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        TextButton(
                            onClick = close,
                            enabled = !model.busy
                        ) {
                            Text("Cancel", color = Tone.muted, fontSize = 14.sp)
                        }

                        Button(
                            onClick = { model.uploadAndSubmit() },
                            enabled = !model.busy && (model.command != null || model.selectedFileName != null),
                            colors = ButtonDefaults.buttonColors(containerColor = Tone.accent),
                            shape = RoundedCornerShape(12.dp)
                        ) {
                            if (model.busy) {
                                CircularProgressIndicator(
                                    modifier = Modifier.size(16.dp),
                                    color = Color.White,
                                    strokeWidth = 2.dp
                                )
                                Spacer(Modifier.width(6.dp))
                                Text("Submitting...", fontSize = 13.sp)
                            } else {
                                Icon(Icons.Default.Upload, contentDescription = null, modifier = Modifier.size(16.dp))
                                Spacer(Modifier.width(6.dp))
                                Text("Submit for doctor review", fontWeight = FontWeight.SemiBold, fontSize = 13.sp)
                            }
                        }
                    }
                }
            }
        }
    }
}

