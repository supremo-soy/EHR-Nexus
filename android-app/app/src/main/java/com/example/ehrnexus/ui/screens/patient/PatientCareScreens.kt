package com.example.ehrnexus.ui.screens.patient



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

        } catch (_: Exception) {

            error = "Your health overview is currently unavailable. Please refresh to retry."

        } finally {

            loading = false

        }

    }



    fun refresh() {

        load()

    }

}



@Composable

fun PatientDashboardScreen(onNavigate: (String) -> Unit, onLogout: () -> Unit) {

    val store = patientStore() ?: return

    val context = LocalContext.current

    val model = patientModel(store, "patient-dashboard") {

        PatientDashboardState(store, RetrofitClient.getInstance(context).getApiService())

    }

    val today = clinicToday()



    LaunchedEffect(model) { model.start() }

    PatientResume(model, { model.refresh() })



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

                onRefresh = { model.refresh() },

                actions = {

                    IconButton(onClick = onLogout, modifier = Modifier.size(48.dp)) {

                        Icon(Icons.AutoMirrored.Filled.Logout, contentDescription = "Log out")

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



            // Quick Actions & Metrics

            item {

                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {

                    DashboardSummaryTile(

                        label = "Appointments",

                        count = confirmedAppts.size.toString(),

                        note = if (confirmedAppts.isNotEmpty()) "Upcoming confirmed" else "No confirmed",

                        icon = Icons.Default.CalendarToday,

                        tone = Color(0xFF1D4ED8),

                        bgColor = Color(0xFFEFF6FF),

                        onClick = { onNavigate("patient_appointments") },

                        modifier = Modifier.weight(1f)

                    )

                    DashboardSummaryTile(

                        label = "Active orders",

                        count = activeOrders.size.toString(),

                        note = if (activeOrders.isNotEmpty()) "Needs completion" else "All orders current",

                        icon = Icons.AutoMirrored.Filled.Assignment,

                        tone = Color(0xFF0F766E),

                        bgColor = Color(0xFFF0FDFA),

                        onClick = { onNavigate("patient_orders") },

                        modifier = Modifier.weight(1f)

                    )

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

                                color = if (isConfirmed) Color(0xFFEFF6FF) else Color(0xFFFFFBEB),

                                border = androidx.compose.foundation.BorderStroke(1.dp, if (isConfirmed) Color(0xFFBFDBFE) else Color(0xFFFDE68A)),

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

                                        Text("This is your requested time. The clinic still needs to confirm your appointment.", style = MaterialTheme.typography.bodySmall, color = Color(0xFFB45309))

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

                                Icon(Icons.AutoMirrored.Filled.Assignment, contentDescription = null, tint = Color(0xFF0F766E), modifier = Modifier.size(18.dp))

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

                                            Surface(shape = RoundedCornerShape(8.dp), color = Color(0xFFF0FDFA), modifier = Modifier.size(36.dp)) {

                                                Box(contentAlignment = Alignment.Center) {

                                                    Icon(Icons.AutoMirrored.Filled.Assignment, contentDescription = null, tint = Color(0xFF0F766E), modifier = Modifier.size(18.dp))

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

                    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {

                        RecordShortcutCard(

                            title = "Clinical diagnoses",

                            description = "Assessments from doctor",

                            icon = Icons.Default.MedicalServices,

                            tone = Color(0xFF6D28D9),

                            bgColor = Color(0xFFF5F3FF),

                            onClick = { onNavigate("patient_diagnoses") },

                            modifier = Modifier.weight(1f)

                        )

                        RecordShortcutCard(

                            title = "Medications",

                            description = "Prescription records",

                            icon = Icons.Default.Medication,

                            tone = Color(0xFF0F766E),

                            bgColor = Color(0xFFF0FDFA),

                            onClick = { onNavigate("patient_medications") },

                            modifier = Modifier.weight(1f)

                        )

                    }

                    RecordShortcutCard(

                        title = "Records & certificates",

                        description = "Request and download official clinic documents and test reports.",

                        icon = Icons.Default.Description,

                        tone = Color(0xFF1D4ED8),

                        bgColor = Color(0xFFEFF6FF),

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

                        Surface(shape = CircleShape, color = Color(0xFFDBEAFE), modifier = Modifier.size(40.dp)) {

                            Box(contentAlignment = Alignment.Center) {

                                Icon(Icons.Default.History, contentDescription = null, tint = Color(0xFF1D4ED8), modifier = Modifier.size(20.dp))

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

                Text(label, fontSize = 12.sp, fontWeight = FontWeight.Medium, color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.weight(1f))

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

                Text(note, fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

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

                Text(description, fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 2)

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

            Text(value, fontSize = 20.sp, fontWeight = FontWeight.Bold, maxLines = 1)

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

            Surface(shape = RoundedCornerShape(8.dp), color = Color(0xFFEFF6FF), modifier = Modifier.size(32.dp)) {

                Box(contentAlignment = Alignment.Center) {

                    Icon(icon, contentDescription = null, tint = Color(0xFF1D4ED8), modifier = Modifier.size(18.dp))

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



fun labPresentation(row: JsonObject): LabStatusPresentation {

    val status = row.text("status")?.trim()?.lowercase(Locale.ENGLISH) ?: ""

    val attached = !row.text("resultUrl").isNullOrBlank() || !row.text("resultId").isNullOrBlank()

    val cancelled = status in listOf("cancelled", "canceled")

    val isCompleted = status == "completed"

    val isSubmitted = attached || status == "submitted"

    val canUpload = !cancelled && !isCompleted && !isSubmitted && !attached



    return when {

        cancelled -> LabStatusPresentation(

            label = "Cancelled",

            containerColor = Color(0xFFF1F5F9),

            contentColor = Color(0xFF475569),

            canUpload = false

        )

        isCompleted -> LabStatusPresentation(

            label = "Reviewed by clinic",

            containerColor = Color(0xFFECFDF5),

            contentColor = Color(0xFF047857),

            canUpload = false

        )

        isSubmitted -> LabStatusPresentation(

            label = "Submitted for review",

            containerColor = Color(0xFFEFF6FF),

            contentColor = Color(0xFF1D4ED8),

            canUpload = false

        )

        else -> LabStatusPresentation(

            label = "Awaiting upload",

            containerColor = Color(0xFFFFFBEB),

            contentColor = Color(0xFFB45309),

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
    val presentation = patientVisitStatus(status)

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

                            color = Color(0xFFF8FAFC),

                            border = androidx.compose.foundation.BorderStroke(1.dp, Color(0xFFE2E8F0)),

                            modifier = Modifier.fillMaxWidth()

                        ) {

                            Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {

                                Text(presentation.label, fontWeight = FontWeight.Bold, fontSize = 13.sp, color = Color(0xFF334155))

                                Text(

                                    patientVisitNotice(status),

                                    fontSize = 12.sp,

                                    color = Color(0xFF64748B)

                                )

                            }

                        }

                    }

                } else {

                    if (diagnosis.isNotBlank()) {

                        item {

                            Surface(

                                shape = RoundedCornerShape(12.dp),

                                color = Color(0xFFF5F3FF),

                                border = androidx.compose.foundation.BorderStroke(1.dp, Color(0xFFDDD6FE)),

                                modifier = Modifier.fillMaxWidth()

                            ) {

                                Column(Modifier.padding(12.dp)) {

                                    Text("RECORDED DIAGNOSIS", fontSize = 10.sp, fontWeight = FontWeight.Bold, color = Color(0xFF6D28D9), letterSpacing = 1.sp)

                                    Spacer(Modifier.height(4.dp))

                                    Text(diagnosis, fontSize = 14.sp, fontWeight = FontWeight.Bold, color = Color(0xFF4C1D95))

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

                                color = Color(0xFFFFFBEB),

                                border = androidx.compose.foundation.BorderStroke(1.dp, Color(0xFFFDE68A)),

                                modifier = Modifier.fillMaxWidth()

                            ) {

                                Column(Modifier.padding(10.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {

                                    Text("Addenda / Amendments from Clinician", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = Color(0xFFB45309))

                                    addendaArr.forEach { update ->
                                        Text(formatClinicDate(update.day), fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                        Text(update.text, fontSize = 12.sp, color = Color(0xFF92400E))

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

    val pres = requestStatusPresentation(status)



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
        if (section == "Visits") page.items.sortedByDescending { patientEncounterDay(it) } else page.items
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

    val latestDiagnosisDate = remember(page.items) {

        page.items.firstOrNull { PatientRecords.diagnosis(it) != null }?.let {

            formatClinicDate(it.text("encounterDate") ?: it.text("date"))

        } ?: "None recorded"

    }



    val activeMedsCount = remember(page.items) {

        page.items.count { PatientRecords.medicationStatus(it) == "active" }

    }

    val pastMedsCount = remember(page.items) {

        page.items.count { PatientRecords.medicationStatus(it) in listOf("completed", "discontinued") }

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

                                color = Color(0xFF0F766E),

                                bgColor = Color(0xFFF0FDFA),

                                modifier = Modifier.weight(1f).clickable {

                                    model.filter = if (model.filter == "prescriptions") "all" else "prescriptions"

                                }

                            )

                            CareMetricTile(

                                label = "Lab requests",

                                value = orderLabsCount.toString(),

                                note = "Ordered by doctor",

                                icon = Icons.Default.Science,

                                color = Color(0xFF6D28D9),

                                bgColor = Color(0xFFF5F3FF),

                                modifier = Modifier.weight(1f).clickable {

                                    model.filter = if (model.filter == "labs") "all" else "labs"

                                }

                            )

                            CareMetricTile(

                                label = "Awaiting upload",

                                value = orderAwaitingCount.toString(),

                                note = "Needs test file",

                                icon = Icons.Default.UploadFile,

                                color = Color(0xFFB45309),

                                bgColor = Color(0xFFFFFBEB),

                                modifier = Modifier.weight(1f).clickable {

                                    model.filter = if (model.filter == "awaiting") "all" else "awaiting"

                                }

                            )

                        }



                        Surface(

                            shape = RoundedCornerShape(14.dp),

                            color = Color(0xFFF0FDFA),

                            border = androidx.compose.foundation.BorderStroke(1.dp, Color(0xFFCCFBF1)),

                            modifier = Modifier.fillMaxWidth().clickable { onNavigate("patient_medications") }

                        ) {

                            Row(

                                modifier = Modifier.padding(12.dp),

                                verticalAlignment = Alignment.CenterVertically,

                                horizontalArrangement = Arrangement.spacedBy(8.dp)

                            ) {

                                Icon(Icons.Default.Medication, contentDescription = null, tint = Color(0xFF0F766E), modifier = Modifier.size(18.dp))

                                Text("Looking for your active prescriptions and instructions? View My Medications", fontSize = 12.sp, fontWeight = FontWeight.Medium, color = Color(0xFF0F766E), modifier = Modifier.weight(1f))

                                Icon(Icons.AutoMirrored.Filled.ArrowForward, contentDescription = null, tint = Color(0xFF0F766E), modifier = Modifier.size(16.dp))

                            }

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

                            color = Color(0xFF6D28D9),

                            bgColor = Color(0xFFF5F3FF),

                            modifier = Modifier.weight(1f)

                        )

                        CareMetricTile(

                            label = "Latest diagnosis",

                            value = latestDiagnosisDate,

                            note = "Most recent assessment",

                            icon = Icons.Default.CalendarToday,

                            color = Color(0xFF0F766E),

                            bgColor = Color(0xFFF0FDFA),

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

                                color = Color(0xFF047857),

                                bgColor = Color(0xFFECFDF5),

                                modifier = Modifier.weight(1f)

                            )

                            CareMetricTile(

                                label = "Previous prescriptions",

                                value = pastMedsCount.toString(),

                                note = "Completed or stopped",

                                icon = Icons.Default.History,

                                color = Color(0xFF1D4ED8),

                                bgColor = Color(0xFFEFF6FF),

                                modifier = Modifier.weight(1f)

                            )

                        }



                        Surface(

                            shape = RoundedCornerShape(14.dp),

                            color = Color(0xFFF0FDFA),

                            border = androidx.compose.foundation.BorderStroke(1.dp, Color(0xFFCCFBF1)),

                            modifier = Modifier.fillMaxWidth().clickable { onNavigate("patient_orders") }

                        ) {

                            Row(

                                modifier = Modifier.padding(12.dp),

                                verticalAlignment = Alignment.CenterVertically,

                                horizontalArrangement = Arrangement.spacedBy(8.dp)

                            ) {

                                Icon(Icons.AutoMirrored.Filled.Assignment, contentDescription = null, tint = Color(0xFF0F766E), modifier = Modifier.size(18.dp))

                                Text("Looking for doctor's lab or prescription orders? View Doctor's Orders", fontSize = 12.sp, fontWeight = FontWeight.Medium, color = Color(0xFF0F766E), modifier = Modifier.weight(1f))

                                Icon(Icons.AutoMirrored.Filled.ArrowForward, contentDescription = null, tint = Color(0xFF0F766E), modifier = Modifier.size(16.dp))

                            }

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

                            color = Color(0xFF1D4ED8),

                            bgColor = Color(0xFFEFF6FF),

                            modifier = Modifier.weight(1f)

                        )

                        CareMetricTile(

                            label = "Finalized",

                            value = finalizedVisitsCount.toString(),

                            note = "Signed by doctor",

                            icon = Icons.Default.CheckCircle,

                            color = Color(0xFF047857),

                            bgColor = Color(0xFFECFDF5),

                            modifier = Modifier.weight(1f)

                        )

                        CareMetricTile(

                            label = "Latest visit",

                            value = latestVisitDate,

                            note = "Most recent",

                            icon = Icons.Default.CalendarToday,

                            color = Color(0xFF6D28D9),

                            bgColor = Color(0xFFF5F3FF),

                            modifier = Modifier.weight(1f)

                        )

                    }

                }

            } else if (section == "Requests") {

                item {

                    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {

                        Text("Quick Request", fontSize = 13.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurfaceVariant)

                        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {

                            QuickRequestCard(

                                title = "Medical Certificate",

                                subtitle = "Work or school",

                                icon = Icons.AutoMirrored.Filled.Assignment,

                                onClick = { requestType = "Medical Certificate"; request = true },

                                modifier = Modifier.weight(1f)

                            )

                            QuickRequestCard(

                                title = "Lab Reports",

                                subtitle = "Certified copies",

                                icon = Icons.Default.Science,

                                onClick = { requestType = "Lab Report"; request = true },

                                modifier = Modifier.weight(1f)

                            )

                            QuickRequestCard(

                                title = "Referral Letters",

                                subtitle = "Specialist endorse",

                                icon = Icons.AutoMirrored.Filled.Send,

                                onClick = { requestType = "Referral Letter"; request = true },

                                modifier = Modifier.weight(1f)

                            )

                        }



                        if (onRecordsTab == null) Surface(

                            shape = RoundedCornerShape(14.dp),

                            color = Color(0xFFEFF6FF),

                            border = androidx.compose.foundation.BorderStroke(1.dp, Color(0xFFBFDBFE)),

                            modifier = Modifier.fillMaxWidth().clickable { onNavigate("patient_documents") }

                        ) {

                            Row(

                                modifier = Modifier.padding(12.dp),

                                verticalAlignment = Alignment.CenterVertically,

                                horizontalArrangement = Arrangement.spacedBy(8.dp)

                            ) {

                                Icon(Icons.Default.UploadFile, contentDescription = null, tint = Color(0xFF1D4ED8), modifier = Modifier.size(18.dp))

                                Text("Need to upload lab or imaging files for your doctor? View Uploaded Documents", fontSize = 12.sp, fontWeight = FontWeight.Medium, color = Color(0xFF1D4ED8), modifier = Modifier.weight(1f))

                                Icon(Icons.AutoMirrored.Filled.ArrowForward, contentDescription = null, tint = Color(0xFF1D4ED8), modifier = Modifier.size(16.dp))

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

                            color = Color(0xFFF5F3FF),

                            border = androidx.compose.foundation.BorderStroke(1.dp, Color(0xFFDDD6FE)),

                            modifier = Modifier.fillMaxWidth().clickable { onNavigate("patient_records") }

                        ) {

                            Row(

                                modifier = Modifier.padding(12.dp),

                                verticalAlignment = Alignment.CenterVertically,

                                horizontalArrangement = Arrangement.spacedBy(8.dp)

                            ) {

                                Icon(Icons.Default.FolderOpen, contentDescription = null, tint = Color(0xFF6D28D9), modifier = Modifier.size(18.dp))

                                Text("Need an official clinic certificate or test copy? Request Clinic Documents", fontSize = 12.sp, fontWeight = FontWeight.Medium, color = Color(0xFF6D28D9), modifier = Modifier.weight(1f))

                                Icon(Icons.AutoMirrored.Filled.ArrowForward, contentDescription = null, tint = Color(0xFF6D28D9), modifier = Modifier.size(16.dp))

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

                            LazyRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {

                                val filterOptions = listOf(

                                    "all" to "All records",

                                    "prescriptions" to "With prescriptions",

                                    "labs" to "With lab requests",

                                    "awaiting" to "Awaiting lab upload",

                                    "other" to "With other orders"

                                )

                                items(filterOptions) { (key, label) ->

                                    FilterChip(

                                        selected = model.filter == key || (model.filter == "All" && key == "all"),

                                        onClick = { model.filter = key },

                                        label = { Text(label, fontSize = 11.sp) }

                                    )

                                }

                            }

                        }



                        // Filters for medications

                        if (section == "Medications") {

                            LazyRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {

                                items(listOf("All", "Active", "Past", "Completed", "Discontinued")) { f ->

                                    FilterChip(

                                        selected = model.filter == f,

                                        onClick = { model.filter = f },

                                        label = { Text(f, fontSize = 11.sp) }

                                    )

                                }

                            }

                        }



                        // Filters for visits

                        if (section == "Visits") {

                            LazyRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {

                                items(listOf("All", "Finalized", "In progress", "Draft", "Completed", "Cancelled", "Status not recorded")) { f ->

                                    FilterChip(

                                        selected = model.filter == f,

                                        onClick = { model.filter = f },

                                        label = { Text(f, fontSize = 11.sp) }

                                    )

                                }

                            }

                        }



                        // Filters for documents

                        if (section == "Documents") {

                            LazyRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {

                                items(listOf("All", "Awaiting review", "Reviewed", "Replacement requested")) { f ->

                                    FilterChip(

                                        selected = model.filter == f,

                                        onClick = { model.filter = f },

                                        label = { Text(f, fontSize = 11.sp) }

                                    )

                                }

                            }

                        }



                        // Filters for requests

                        if (section == "Requests") {

                            LazyRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {

                                items(listOf("All", "Ready for download", "In progress", "Approved", "Submitted")) { f ->

                                    FilterChip(

                                        selected = model.filter == f,

                                        onClick = { model.filter = f },

                                        label = { Text(f, fontSize = 11.sp) }

                                    )

                                }

                            }

                        }



                        // Year filter chips if multiple years exist

                        if (allYears.size > 1) {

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

            item {

                when (section) {

                    "Orders" -> CareNote("Open each attached document from its order. Uploading a lab file submits it for clinic review.", Icons.Default.Description)

                    "Diagnoses" -> CareNote("Diagnoses shown here come exclusively from clinician-finalized consultations. Preliminary drafts and unfinalized notes are withheld for safety.", Icons.Default.MedicalServices)

                    "Visits" -> CareNote("Consultation notes, diagnoses, and care plans are published only once finalized by your clinician. In-progress consultations display their status until review is complete.", Icons.Default.History)

                    "Medications" -> CareNote("Follow your clinician's active instructions carefully. To renew an expired prescription, please contact the clinic or schedule an appointment. This portal does not authorize refills automatically.", Icons.Default.HealthAndSafety)

                    "Documents" -> CareNote("Uploaded files are quarantined and scanned for safety before clinical review. Clinic staff review all documents before clinical use.", Icons.Default.Shield)

                    "Requests" -> CareNote("Clinic staff review, certify, and release official documents. Standard turnaround is 1 to 3 business days. Released documents can be downloaded immediately.", Icons.Default.FolderOpen)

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

                        onOpenDoc = { id -> document = "order" to id },

                        onUpload = { orderId -> uploadOrder = orderId; replacement = null; upload = true },

                        onNavigate = onNavigate

                    )

                }

            } else {

                items(visible, key = { it.recordId() ?: it.hashCode().toString() }) { row ->

                    when (section) {

                        "Medications" -> PatientMedicationCard(

                            row = row,

                            onOpenVisit = { id -> model.open("Visits", id) },

                            onOpenOrder = { id -> model.open("Orders", id) }

                        )

                        "Diagnoses" -> PatientDiagnosisCard(

                            row = row,

                            onOpen = { id -> model.open("Visits", id) }

                        )

                        "Visits" -> PatientVisitCard(

                            row = row,

                            onOpen = { id -> model.open("Visits", id) }

                        )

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

                    containerColor = if (group.linked) Color(0xFFEFF6FF) else Color(0xFFF1F5F9),

                    contentColor = if (group.linked) Color(0xFF1D4ED8) else Color(0xFF475569)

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

                        color = Color(0xFF0F766E),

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

                        color = Color(0xFF6D28D9),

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

        color = Color(0xFFF0FDFA).copy(alpha = 0.5f),

        border = androidx.compose.foundation.BorderStroke(1.dp, Color(0xFFCCFBF1)),

        modifier = Modifier.fillMaxWidth()

    ) {

        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {

            Row(

                modifier = Modifier.fillMaxWidth(),

                horizontalArrangement = Arrangement.SpaceBetween,

                verticalAlignment = Alignment.CenterVertically

            ) {

                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {

                    Surface(shape = RoundedCornerShape(8.dp), color = Color(0xFFCCFBF1), modifier = Modifier.size(28.dp)) {

                        Box(contentAlignment = Alignment.Center) {

                            Icon(Icons.Default.Medication, contentDescription = null, tint = Color(0xFF0F766E), modifier = Modifier.size(16.dp))

                        }

                    }

                    Column {

                        Text("Prescription", fontWeight = FontWeight.Bold, fontSize = 14.sp)

                        Text(day, fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

                    }

                }

                PatientGenericBadge(

                    label = status.replaceFirstChar { it.uppercase() },

                    containerColor = Color(0xFFECFDF5),

                    contentColor = Color(0xFF047857)

                )

            }



            if (meds.isNotEmpty()) {

                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {

                    meds.forEachIndexed { idx, med ->

                        if (idx > 0) HorizontalDivider(color = Color(0xFFCCFBF1).copy(alpha = 0.6f))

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

                                Text("Instructions: ${med.sig}", fontSize = 11.sp, color = Color(0xFF134E4A))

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

    val state = labPresentation(order)

    val orderId = order.recordId() ?: ""

    val resultId = order.text("resultId")

    val resultNotes = cleanClinicalText(order.text("resultNotes"))

    val hasPdf = order.text("documentStatus") == "ready" || !order.text("pdfUrl").isNullOrBlank()



    Surface(

        shape = RoundedCornerShape(14.dp),

        color = Color(0xFFF5F3FF).copy(alpha = 0.5f),

        border = androidx.compose.foundation.BorderStroke(1.dp, Color(0xFFDDD6FE)),

        modifier = Modifier.fillMaxWidth()

    ) {

        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {

            Row(

                modifier = Modifier.fillMaxWidth(),

                horizontalArrangement = Arrangement.SpaceBetween,

                verticalAlignment = Alignment.Top

            ) {

                Row(verticalAlignment = Alignment.Top, horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.weight(1f)) {

                    Surface(shape = RoundedCornerShape(8.dp), color = Color(0xFFDDD6FE), modifier = Modifier.size(28.dp).padding(top = 2.dp)) {

                        Box(contentAlignment = Alignment.Center) {

                            Icon(Icons.Default.Science, contentDescription = null, tint = Color(0xFF6D28D9), modifier = Modifier.size(16.dp))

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

                    color = Color(0xFF1D4ED8)

                )

            }



            // Action buttons

            Row(

                modifier = Modifier.fillMaxWidth(),

                horizontalArrangement = Arrangement.spacedBy(8.dp)

            ) {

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

                PatientGenericBadge(status, Color(0xFFF1F5F9), Color(0xFF475569))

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

private fun PatientMedicationCard(row: JsonObject, onOpenVisit: (String) -> Unit, onOpenOrder: (String) -> Unit) {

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

                        else -> "Inactive"

                    },

                    containerColor = when (status) {

                        "active" -> Color(0xFFECFDF5)

                        "completed" -> Color(0xFFEFF6FF)

                        "discontinued" -> Color(0xFFFEF2F2)

                        else -> Color(0xFFF1F5F9)

                    },

                    contentColor = when (status) {

                        "active" -> Color(0xFF047857)

                        "completed" -> Color(0xFF1D4ED8)

                        "discontinued" -> Color(0xFFB91C1C)

                        else -> Color(0xFF475569)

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

                    color = Color(0xFFFFFBEB),

                    modifier = Modifier.fillMaxWidth()

                ) {

                    Text("Clinic note: $reconciliationReason", fontSize = 11.sp, color = Color(0xFF92400E), modifier = Modifier.padding(8.dp))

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



            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {

                row.text("orderId")?.takeIf { it.isNotBlank() }?.let { oId ->

                    TextButton(onClick = { onOpenOrder(oId) }, contentPadding = PaddingValues(0.dp)) {

                        Text("View prescription order", fontSize = 12.sp)

                    }

                }



                row.text("consultationId")?.takeIf { it.isNotBlank() }?.let { vId ->

                    TextButton(onClick = { onOpenVisit(vId) }, contentPadding = PaddingValues(0.dp)) {

                        Text("View source consultation", fontSize = 12.sp)

                    }

                }

            }

        }

    }

}



@Composable

private fun PatientDiagnosisCard(row: JsonObject, onOpen: (String) -> Unit) {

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

                PatientGenericBadge("Finalized visit", Color(0xFFECFDF5), Color(0xFF047857), Icons.Default.CheckCircle)

            }



            Surface(shape = RoundedCornerShape(12.dp), color = Color(0xFFF5F3FF), border = androidx.compose.foundation.BorderStroke(1.dp, Color(0xFFDDD6FE)), modifier = Modifier.fillMaxWidth()) {

                Column(Modifier.padding(14.dp)) {

                    Text("RECORDED DIAGNOSIS", fontSize = 10.sp, fontWeight = FontWeight.Bold, color = Color(0xFF6D28D9), letterSpacing = 1.sp)

                    Spacer(Modifier.height(4.dp))

                    Text(diagnosis, fontSize = 15.sp, fontWeight = FontWeight.Bold, color = Color(0xFF4C1D95))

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

                TextButton(onClick = { expanded = !expanded }, contentPadding = PaddingValues(0.dp)) {

                    Text(if (expanded) "Hide care instructions" else "Read assessment & instructions", fontSize = 12.sp)

                }

            }



            // Doctor Addenda / Updates

            row.getAsJsonArray("addenda")?.takeIf { it.size() > 0 }?.let { addendaArr ->

                Surface(

                    shape = RoundedCornerShape(10.dp),

                    color = Color(0xFFFFFBEB),

                    border = androidx.compose.foundation.BorderStroke(1.dp, Color(0xFFFDE68A)),

                    modifier = Modifier.fillMaxWidth()

                ) {

                    Column(Modifier.padding(10.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {

                        Text("Updates from doctor", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = Color(0xFFB45309))

                        addendaArr.forEach { item ->

                            val text = item.asJsonObject.text("text") ?: ""

                            Text(cleanClinicalText(text), fontSize = 12.sp, color = Color(0xFF92400E))

                        }

                    }

                }

            }



            val consultId = row.text("id") ?: row.text("consultationId")

            if (!consultId.isNullOrBlank()) {

                Button(

                    onClick = { onOpen(consultId) },

                    shape = RoundedCornerShape(10.dp),

                    modifier = Modifier.fillMaxWidth().heightIn(min = 40.dp)

                ) {

                    Text("View full consultation in history", fontSize = 12.sp)

                }

            }

        }

    }

}



@Composable

private fun PatientVisitCard(row: JsonObject, onOpen: (String) -> Unit) {

    val date = formatClinicDate(patientEncounterDay(row))

    val time = formatClinicTime(row.text("time"))

    val doctor = patientVisitDoctor(row)

    val type = cleanClinicalText(row.text("type") ?: "Consultation")

    val status = row.text("status")
    val presentation = patientVisitStatus(status)

    val isFinalized = patientVisitState(status) == "finalized"

    val diagnosis = cleanClinicalText(row.text("finalDiagnosis"))

    val soapObj = row["soap"]?.takeIf { it.isJsonObject }?.asJsonObject

    val assessment = cleanClinicalText(soapObj?.text("assessment"))

    val plan = cleanClinicalText(soapObj?.text("plan"))

    val vitals = patientEncounterVitals(row)

    var expanded by remember { mutableStateOf(false) }



    ElevatedCard(

        modifier = Modifier.fillMaxWidth(),

        shape = RoundedCornerShape(20.dp),

        colors = CardDefaults.elevatedCardColors(containerColor = MaterialTheme.colorScheme.surface),

        elevation = CardDefaults.elevatedCardElevation(defaultElevation = 1.dp)

    ) {

        Column(Modifier.padding(18.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {

            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {

                Column(Modifier.weight(1f)) {

                    Text(date, fontWeight = FontWeight.Bold, fontSize = 15.sp)

                    Text("$time · Asia/Manila", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

                }

                PatientGenericBadge(

                    label = presentation.label,

                    containerColor = presentation.containerColor,

                    contentColor = presentation.contentColor,

                    icon = presentation.icon

                )

            }



            Text("Clinician: $doctor · $type", fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)



            // Strict Clinical Privacy Boundary: Unfinalized visits withhold clinical notes

            if (!isFinalized) {

                Surface(

                    shape = RoundedCornerShape(12.dp),

                    color = Color(0xFFF8FAFC),

                    border = androidx.compose.foundation.BorderStroke(1.dp, Color(0xFFE2E8F0)),

                    modifier = Modifier.fillMaxWidth()

                ) {

                    Row(

                        modifier = Modifier.padding(12.dp),

                        verticalAlignment = Alignment.CenterVertically,

                        horizontalArrangement = Arrangement.spacedBy(8.dp)

                    ) {

                        Icon(Icons.Default.Info, contentDescription = null, tint = Color(0xFF64748B), modifier = Modifier.size(18.dp))

                        Text(

                            patientVisitNotice(status),

                            fontSize = 12.sp,

                            color = Color(0xFF475569)

                        )

                    }

                }

            } else {

                if (diagnosis.isNotBlank()) {

                    Surface(shape = RoundedCornerShape(10.dp), color = Color(0xFFF5F3FF), border = androidx.compose.foundation.BorderStroke(1.dp, Color(0xFFDDD6FE)), modifier = Modifier.fillMaxWidth()) {

                        Column(Modifier.padding(10.dp)) {

                            Text("RECORDED DIAGNOSIS", fontSize = 9.sp, fontWeight = FontWeight.Bold, color = Color(0xFF6D28D9), letterSpacing = 0.8.sp)

                            Spacer(Modifier.height(2.dp))

                            Text(diagnosis, fontWeight = FontWeight.Bold, fontSize = 14.sp, color = Color(0xFF4C1D95))

                        }

                    }

                }



                if (vitals != null) {

                    PatientVitalsSummaryRow(vitals, date)

                }



                if (assessment.isNotBlank() || plan.isNotBlank()) {

                    if (expanded) {

                        Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {

                            if (assessment.isNotBlank()) {

                                Text("Doctor assessment", fontSize = 11.sp, fontWeight = FontWeight.SemiBold, color = MaterialTheme.colorScheme.onSurfaceVariant)

                                Text(assessment, fontSize = 12.sp)

                            }

                            if (plan.isNotBlank()) {

                                Text("Care plan", fontSize = 11.sp, fontWeight = FontWeight.SemiBold, color = MaterialTheme.colorScheme.onSurfaceVariant)

                                Text(plan, fontSize = 12.sp)

                            }

                        }

                    }

                    TextButton(onClick = { expanded = !expanded }, contentPadding = PaddingValues(0.dp)) {

                        Text(if (expanded) "Hide consultation notes" else "Read consultation notes", fontSize = 12.sp)

                    }

                }



                // Doctor Addenda / Updates

                patientVisitAddenda(row).takeIf { it.isNotEmpty() }?.let { addendaArr ->

                    Surface(

                        shape = RoundedCornerShape(10.dp),

                        color = Color(0xFFFFFBEB),

                        border = androidx.compose.foundation.BorderStroke(1.dp, Color(0xFFFDE68A)),

                        modifier = Modifier.fillMaxWidth()

                    ) {

                        Column(Modifier.padding(10.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {

                            Text("Doctor amendments", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = Color(0xFFB45309))

                            addendaArr.forEach { update ->
                                        Text(formatClinicDate(update.day), fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                        Text(update.text, fontSize = 12.sp, color = Color(0xFF92400E))

                            }

                        }

                    }

                }

            }



            row.recordId()?.takeIf { isFinalized }?.let { id ->

                OutlinedButton(onClick = { onOpen(id) }, modifier = Modifier.fillMaxWidth().heightIn(min = 40.dp), shape = RoundedCornerShape(10.dp)) {

                    Text("View full consultation details", fontSize = 12.sp)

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

                        "reviewed" -> Color(0xFFECFDF5)

                        "replacement-requested" -> Color(0xFFFEF2F2)

                        else -> Color(0xFFFFFBEB)

                    },

                    contentColor = when (reviewState) {

                        "reviewed" -> Color(0xFF047857)

                        "replacement-requested" -> Color(0xFFB91C1C)

                        else -> Color(0xFFB45309)

                    }

                )

            }



            Text("$category · $date", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)



            if (reviewState == "replacement-requested" && replacementReason.isNotBlank()) {

                Surface(

                    shape = RoundedCornerShape(10.dp),

                    color = Color(0xFFFEF2F2),

                    border = androidx.compose.foundation.BorderStroke(1.dp, Color(0xFFFECACA)),

                    modifier = Modifier.fillMaxWidth()

                ) {

                    Column(Modifier.padding(10.dp), verticalArrangement = Arrangement.spacedBy(2.dp)) {

                        Text("Doctor's replacement request note:", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = Color(0xFFB91C1C))

                        Text(replacementReason, fontSize = 12.sp, color = Color(0xFF991B1B))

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

    val pres = requestStatusPresentation(status)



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

                color = Color(0xFFECFDF5),

                border = androidx.compose.foundation.BorderStroke(1.dp, Color(0xFFA7F3D0)),

                modifier = Modifier.fillMaxWidth()

            ) {

                Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {

                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {

                        Icon(Icons.Default.CheckCircle, contentDescription = null, tint = Color(0xFF047857), modifier = Modifier.size(20.dp))

                        Text("Request Submitted Successfully", fontWeight = FontWeight.Bold, fontSize = 14.sp, color = Color(0xFF065F46))

                    }

                    Text("Your request has been received by clinic staff. Official records and certificates take 1 to 3 business days to prepare and certify.", fontSize = 12.sp, color = Color(0xFF047857))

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

            DoctorChoices("Document type", model.type, PatientRecords.requestTypes, model.ready && !model.busy) { model.type = it }

            WorkflowField("Reason for request (e.g., employment, school, travel, referral)", model.reason, 3000, model.ready && !model.busy) { model.reason = it }

            Text("${model.reason.length} / 3000 characters", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

            Button(onClick = { model.submit() }, enabled = model.ready && !model.busy && model.reason.isNotBlank()) { Text("Send document request") }

        }

    }

}



@Composable private fun PatientOriginalUploadDialog(order: String?, replacement: String?, close: () -> Unit) {

    val store = patientStore() ?: return

    val context = LocalContext.current

    val model = patientModel(store, "patient-original-upload:$order:$replacement") { PatientUploadState(store, RetrofitClient.getInstance(context).getApiService(), context.applicationContext) }

    if (!model.current()) return

    val picker = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri -> if (uri != null) model.select(uri) }

    LaunchedEffect(model) { model.load(order, replacement) }

    PatientPanel("Submit an original medical document", model.busy, close) {

        WorkflowStatus(model.busy, model.message)

        Text("PDF, PNG, JPEG/JFIF, WebP or BMP; up to 15 MB. Originals stay quarantined until the scanner clears them. Clinic staff review their contents.")

        if (!model.ready || !model.targetReady && model.command == null) OutlinedButton(onClick = { model.load(order, replacement) }, enabled = !model.busy) { Text("Reload account and target") }

        if (model.submitted != null) {

            RecordFields(requireNotNull(model.submitted), listOf("id", "test", "status", "state", "documentReviewState", "observationVerificationState"))

            TextButton(onClick = { model.another() }, enabled = !model.busy) { Text("Start another standalone upload") }

        } else if (model.command == null) {

            model.replacement?.let { Text("Replacement document selected; the original order, category and revision stay linked.") }

            if (model.orderId.isNotBlank()) Text("This upload is linked to the selected clinical order.")

            Button(onClick = { picker.launch(arrayOf("application/pdf", "image/png", "image/jpeg", "image/webp", "image/bmp")) }, enabled = model.ready && model.targetReady && !model.busy) { Text("Choose original with device file picker") }

        } else {

            Text("One original is retained. A failed response does not authorize creating another upload.")

            if (!model.locked && model.orderId.isBlank() && model.replacement == null) DoctorChoices("Document category", model.category, listOf("laboratory", "imaging", "other"), !model.busy) { model.category = it }

            WorkflowField("Document notes", model.notes, 3000, !model.busy && !model.locked) { model.notes = it }

            WorkflowField("Report date (YYYY-MM-DD, optional)", model.reportedAt, 10, !model.busy && !model.locked, valid = model.reportedAt.isBlank() || DoctorBookingPolicy.date(model.reportedAt)) { model.reportedAt = it }

            if (model.locked) {

                Text("The exact submission is locked for recovery.")

                RecordFields(requireNotNull(model.command).getAsJsonObject("submission"), listOf("documentCategory", "notes", "reportedAt", "orderId", "replacesId"))

            }

            OutlinedButton(onClick = { model.upload() }, enabled = !model.busy && !model.locked) { Text("Upload / recover the same original") }

            if (model.canDiscardSelection) TextButton(onClick = { model.discardSelection() }, enabled = !model.busy) { Text("Remove unsent local selection") }

            OutlinedButton(onClick = { model.check() }, enabled = !model.busy) { Text("Check upload and scanner status") }

            model.scan?.let { scan ->

                RecordFields(scan, listOf("scanState", "message", "retryable"))

                if (scan.get("retryable")?.let { it.isJsonPrimitive && it.asJsonPrimitive.isBoolean && it.asBoolean } == true) TextButton(onClick = { model.retryScan() }, enabled = !model.busy) { Text("Request scan retry") }

            }

            Button(onClick = { model.submit() }, enabled = !model.busy && (model.locked || model.scan?.text("scanState") == "clean")) { Text(if (model.locked) "Retry exact submission" else "Submit cleared original to clinic") }

        }

    }

}

