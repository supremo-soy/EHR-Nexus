package com.example.ehrnexus.ui.screens.doctor

import com.example.ehrnexus.data.api.loadAppointments
import com.example.ehrnexus.data.api.loadOrders
import com.example.ehrnexus.data.api.loadDoctorConsultationsHistory

import android.widget.Toast
import androidx.compose.animation.*
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material.icons.Icons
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
import com.example.ehrnexus.data.api.RetrofitClient
import com.example.ehrnexus.ui.components.LocalDoctorDrawerOpen
import com.example.ehrnexus.data.model.*
import com.example.ehrnexus.ui.theme.*
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.launch
import java.text.SimpleDateFormat
import java.util.*

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun LegacyConsultationListScreen(
    onBack: () -> Unit,
    onStartConsultation: (patientId: String, patientName: String, appointmentId: String?) -> Unit
) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val api = remember { RetrofitClient.getInstance(context).getApiService() }

    var activeTab by remember { mutableIntStateOf(0) } // 0 = Active Queue, 1 = History

    // Active Queue States
    var queueLoading by remember { mutableStateOf(true) }
    var allAppointments by remember { mutableStateOf<List<Appointment>>(emptyList()) }
    var queueFilterMode by remember { mutableStateOf("today") } // "today" or "all"

    // History States
    var historyLoading by remember { mutableStateOf(false) }
    var historyList by remember { mutableStateOf<List<ConsultationHistoryItem>>(emptyList()) }
    var ordersList by remember { mutableStateOf<List<ClinicalOrder>>(emptyList()) }
    var searchQuery by remember { mutableStateOf("") }
    var editingConsultation by remember { mutableStateOf<ConsultationHistoryItem?>(null) }

    val todayStr = remember {
        val sdf = SimpleDateFormat("yyyy-MM-dd", Locale.getDefault())
        sdf.format(Date())
    }

    // Function to load Queue
    fun loadQueue() {
        queueLoading = true
        scope.launch {
            try {
                val res = api.loadAppointments()
                if (res.isSuccessful) {
                    allAppointments = res.body() ?: emptyList()
                } else {
                    Toast.makeText(context, "The queue could not be loaded. Please refresh.", Toast.LENGTH_SHORT).show()
                }
            } catch (e: Exception) {
                Toast.makeText(context, "Network error loading queue", Toast.LENGTH_SHORT).show()
            } finally {
                queueLoading = false
            }
        }
    }

    // Function to load History
    fun loadHistory() {
        historyLoading = true
        scope.launch {
            try {
                coroutineScope {
                    val consDeferred = async { api.loadDoctorConsultationsHistory() }
                    val ordersDeferred = async { api.loadOrders() }

                    val consRes = consDeferred.await()
                    val ordersRes = ordersDeferred.await()

                    if (consRes.isSuccessful) {
                        historyList = consRes.body() ?: emptyList()
                    }
                    if (ordersRes.isSuccessful) {
                        ordersList = ordersRes.body() ?: emptyList()
                    }
                }
            } catch (e: Exception) {
                Toast.makeText(context, "Network error loading history", Toast.LENGTH_SHORT).show()
            } finally {
                historyLoading = false
            }
        }
    }

    // Load initial data
    LaunchedEffect(activeTab) {
        if (activeTab == 0) {
            loadQueue()
        } else {
            loadHistory()
        }
    }

    // Filtered Queue
    val filteredQueue = remember(allAppointments, queueFilterMode) {
        val activeStatuses = setOf("confirmed", "approved", "pending")
        allAppointments.filter { app ->
            val isActive = activeStatuses.contains(app.status?.lowercase())
            if (queueFilterMode == "today") {
                isActive && app.displayDate == todayStr
            } else {
                isActive
            }
        }.sortedBy { it.time ?: "99:99" }
    }

    // Filtered History
    val filteredHistory = remember(historyList, searchQuery) {
        if (searchQuery.isBlank()) {
            historyList
        } else {
            val q = searchQuery.trim().lowercase()
            historyList.filter { item ->
                (item.patient?.name?.lowercase()?.contains(q) == true) ||
                (item.finalDiagnosis?.lowercase()?.contains(q) == true) ||
                (item.soap?.assessment?.lowercase()?.contains(q) == true)
            }
        }
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = {
                    Column {
                        Text(
                            text = "Consultations",
                            fontSize = 20.sp,
                            fontWeight = FontWeight.Bold,
                            color = TextDark
                        )
                        Text(
                            text = "Active queue & clinical history",
                            fontSize = 12.sp,
                            color = TextMuted
                        )
                    }
                },
                navigationIcon = {
                    val openDrawer = LocalDoctorDrawerOpen.current
                    IconButton(onClick = { openDrawer?.invoke() ?: onBack() }) {
                        Icon(if (LocalDoctorDrawerOpen.current != null) Icons.Default.Menu else Icons.Default.ArrowBack, contentDescription = "Navigation menu", tint = PrimaryBlue)
                    }
                },
                actions = {
                    IconButton(
                        onClick = {
                            if (activeTab == 0) loadQueue() else loadHistory()
                        }
                    ) {
                        Icon(Icons.Default.Refresh, contentDescription = "Refresh", tint = PrimaryBlue)
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(containerColor = SurfaceWhite)
            )
        },
        containerColor = BackgroundSlate
    ) { paddingValues ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(paddingValues)
        ) {
            // Segmented Tab Selector matching Web
            Box(
                modifier = Modifier
                    .padding(horizontal = 16.dp, vertical = 12.dp)
                    .fillMaxWidth()
                    .background(Color(0xFFE2E8F0), shape = RoundedCornerShape(12.dp))
                    .padding(4.dp)
            ) {
                Row(modifier = Modifier.fillMaxWidth()) {
                    // Active Queue Tab
                    Box(
                        modifier = Modifier
                            .weight(1f)
                            .clip(RoundedCornerShape(8.dp))
                            .background(if (activeTab == 0) SurfaceWhite else Color.Transparent)
                            .clickable { activeTab = 0 }
                            .padding(vertical = 10.dp),
                        contentAlignment = Alignment.Center
                    ) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Text(
                                text = "Active Queue",
                                fontWeight = FontWeight.Bold,
                                fontSize = 14.sp,
                                color = if (activeTab == 0) PrimaryBlue else TextMuted
                            )
                            if (filteredQueue.isNotEmpty()) {
                                Spacer(modifier = Modifier.width(6.dp))
                                Box(
                                    modifier = Modifier
                                        .background(if (activeTab == 0) PrimaryBlue else Color(0xFFCBD5E1), shape = CircleShape)
                                        .padding(horizontal = 6.dp, vertical = 2.dp)
                                ) {
                                    Text(
                                        text = "${filteredQueue.size}",
                                        color = SurfaceWhite,
                                        fontSize = 11.sp,
                                        fontWeight = FontWeight.Bold
                                    )
                                }
                            }
                        }
                    }

                    // History Tab
                    Box(
                        modifier = Modifier
                            .weight(1f)
                            .clip(RoundedCornerShape(8.dp))
                            .background(if (activeTab == 1) SurfaceWhite else Color.Transparent)
                            .clickable { activeTab = 1 }
                            .padding(vertical = 10.dp),
                        contentAlignment = Alignment.Center
                    ) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Text(
                                text = "History",
                                fontWeight = FontWeight.Bold,
                                fontSize = 10.sp,
                                color = if (activeTab == 1) PrimaryBlue else TextMuted
                            )
                            if (historyList.isNotEmpty()) {
                                Spacer(modifier = Modifier.width(6.dp))
                                Box(
                                    modifier = Modifier
                                        .background(if (activeTab == 1) PrimaryBlue else Color(0xFFCBD5E1), shape = CircleShape)
                                        .padding(horizontal = 6.dp, vertical = 2.dp)
                                ) {
                                    Text(
                                        text = "${historyList.size}",
                                        color = SurfaceWhite,
                                        fontSize = 11.sp,
                                        fontWeight = FontWeight.Bold
                                    )
                                }
                            }
                        }
                    }
                }
            }

            // Tab Content
            if (activeTab == 0) {
                // ACTIVE QUEUE TAB
                ActiveQueueContent(
                    isLoading = queueLoading,
                    queue = filteredQueue,
                    filterMode = queueFilterMode,
                    onFilterChange = { queueFilterMode = it },
                    onStartSession = { app ->
                        val pId = app.patientId ?: app.id ?: ""
                        onStartConsultation(pId, app.displayPatientName, app.id)
                    },
                    onRefresh = { loadQueue() }
                )
            } else {
                // HISTORY TAB
                HistoryContent(
                    isLoading = historyLoading,
                    historyList = filteredHistory,
                    ordersList = ordersList,
                    searchQuery = searchQuery,
                    onSearchChange = { searchQuery = it },
                    onEditSoap = { item ->
                        scope.launch {
                            try {
                                val response = api.getConsultationRecord(item.id ?: throw java.io.IOException("Missing note ID"))
                                val detail = response.body()?.consultation
                                if (!response.isSuccessful || detail == null || detail.id != item.id) throw java.io.IOException("Note unavailable")
                                editingConsultation = detail
                            } catch (error: Exception) {
                                Toast.makeText(context, "Full notes could not be loaded. Refresh before editing.", Toast.LENGTH_SHORT).show()
                            }
                        }
                    },
                    onRefresh = { loadHistory() }
                )
            }
        }
    }

    // Edit SOAP Dialog
    editingConsultation?.let { consultation ->
        EditSoapNotesDialog(
            consultation = consultation,
            onDismiss = { editingConsultation = null },
            onSaveSuccess = {
                editingConsultation = null
                loadHistory()
            }
        )
    }
}

// -------------------------------------------------------------
// 1. ACTIVE QUEUE TAB CONTENT
// -------------------------------------------------------------
@Composable
private fun ActiveQueueContent(
    isLoading: Boolean,
    queue: List<Appointment>,
    filterMode: String,
    onFilterChange: (String) -> Unit,
    onStartSession: (Appointment) -> Unit,
    onRefresh: () -> Unit
) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(horizontal = 16.dp)
    ) {
        // Filter Chips Row
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(bottom = 12.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            FilterChip(
                selected = filterMode == "today",
                onClick = { onFilterChange("today") },
                label = { Text("Today's Queue") },
                leadingIcon = { Icon(Icons.Default.Today, contentDescription = null, modifier = Modifier.size(16.dp)) },
                colors = FilterChipDefaults.filterChipColors(
                    selectedContainerColor = PrimaryBlue,
                    selectedLabelColor = SurfaceWhite,
                    selectedLeadingIconColor = SurfaceWhite
                )
            )

            FilterChip(
                selected = filterMode == "all",
                onClick = { onFilterChange("all") },
                label = { Text("All Active Queue") },
                leadingIcon = { Icon(Icons.Default.FormatListNumbered, contentDescription = null, modifier = Modifier.size(16.dp)) },
                colors = FilterChipDefaults.filterChipColors(
                    selectedContainerColor = PrimaryBlue,
                    selectedLabelColor = SurfaceWhite,
                    selectedLeadingIconColor = SurfaceWhite
                )
            )

            Spacer(modifier = Modifier.weight(1f))
            Text(
                text = "${queue.size} Waiting",
                fontSize = 12.sp,
                fontWeight = FontWeight.SemiBold,
                color = TextMuted
            )
        }

        if (isLoading) {
            Box(modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                CircularProgressIndicator(color = PrimaryBlue)
            }
        } else if (queue.isEmpty()) {
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .weight(1f)
                    .background(SurfaceWhite, shape = RoundedCornerShape(16.dp))
                    .border(1.dp, BorderSlate, RoundedCornerShape(16.dp))
                    .padding(32.dp),
                contentAlignment = Alignment.Center
            ) {
                Column(horizontalAlignment = Alignment.CenterHorizontally) {
                    Icon(
                        Icons.Default.CheckCircle,
                        contentDescription = null,
                        modifier = Modifier.size(54.dp),
                        tint = Color(0xFFCBD5E1)
                    )
                    Spacer(modifier = Modifier.height(12.dp))
                    Text(
                        text = if (filterMode == "today") "No patients in today's queue." else "No pending patients in queue.",
                        fontWeight = FontWeight.Bold,
                        fontSize = 16.sp,
                        color = TextDark
                    )
                    Spacer(modifier = Modifier.height(6.dp))
                    Text(
                        text = if (filterMode == "today") "Try checking 'All Active Queue' or schedule a new appointment." else "All scheduled appointments are completed.",
                        fontSize = 13.sp,
                        color = TextMuted
                    )
                }
            }
        } else {
            LazyColumn(
                modifier = Modifier.fillMaxSize(),
                verticalArrangement = Arrangement.spacedBy(10.dp),
                contentPadding = PaddingValues(bottom = 24.dp)
            ) {
                items(queue, key = { it.id ?: it.hashCode().toString() }) { appointment ->
                    QueueAppointmentCard(
                        appointment = appointment,
                        onStartSession = { onStartSession(appointment) }
                    )
                }
            }
        }
    }
}

@Composable
private fun QueueAppointmentCard(
    appointment: Appointment,
    onStartSession: () -> Unit
) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(containerColor = SurfaceWhite),
        elevation = CardDefaults.cardElevation(defaultElevation = 1.dp)
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically
            ) {
                // Avatar
                Box(
                    modifier = Modifier
                        .size(46.dp)
                        .clip(CircleShape)
                        .background(Color(0xFFEFF6FF)),
                    contentAlignment = Alignment.Center
                ) {
                    Icon(
                        Icons.Default.Person,
                        contentDescription = null,
                        tint = PrimaryBlue,
                        modifier = Modifier.size(24.dp)
                    )
                }

                Spacer(modifier = Modifier.width(14.dp))

                // Patient Info
                Column(modifier = Modifier.weight(1f)) {
                    Text(
                        text = appointment.displayPatientName,
                        fontWeight = FontWeight.Bold,
                        fontSize = 16.sp,
                        color = TextDark
                    )
                    Spacer(modifier = Modifier.height(4.dp))
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(12.dp)
                    ) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Icon(
                                Icons.Default.Schedule,
                                contentDescription = null,
                                modifier = Modifier.size(13.dp),
                                tint = TextMuted
                            )
                            Spacer(modifier = Modifier.width(4.dp))
                            Text(
                                text = appointment.time ?: "Pending",
                                fontSize = 12.sp,
                                color = TextMuted
                            )
                        }

                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Icon(
                                Icons.Default.Description,
                                contentDescription = null,
                                modifier = Modifier.size(13.dp),
                                tint = TextMuted
                            )
                            Spacer(modifier = Modifier.width(4.dp))
                            Text(
                                text = appointment.type ?: "Consultation",
                                fontSize = 12.sp,
                                color = TextMuted
                            )
                        }
                    }
                }
            }

            Spacer(modifier = Modifier.height(14.dp))
            Divider(color = BorderSlate.copy(alpha = 0.6f))
            Spacer(modifier = Modifier.height(12.dp))

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                if (appointment.displayDate.isNotBlank()) {
                    Text(
                        text = "Date: ${appointment.displayDate}",
                        fontSize = 12.sp,
                        fontWeight = FontWeight.Medium,
                        color = TextMuted
                    )
                } else {
                    Spacer(modifier = Modifier.width(1.dp))
                }

                Button(
                    onClick = onStartSession,
                    colors = ButtonDefaults.buttonColors(containerColor = PrimaryBlue),
                    shape = RoundedCornerShape(10.dp),
                    contentPadding = PaddingValues(horizontal = 16.dp, vertical = 8.dp)
                ) {
                    Icon(
                        Icons.Default.PlayArrow,
                        contentDescription = null,
                        modifier = Modifier.size(16.dp),
                        tint = SurfaceWhite
                    )
                    Spacer(modifier = Modifier.width(6.dp))
                    Text(
                        text = "Start Session",
                        fontSize = 13.sp,
                        fontWeight = FontWeight.Bold,
                        color = SurfaceWhite
                    )
                }
            }
        }
    }
}

// -------------------------------------------------------------
// 2. HISTORY TAB CONTENT
// -------------------------------------------------------------
@Composable
private fun HistoryContent(
    isLoading: Boolean,
    historyList: List<ConsultationHistoryItem>,
    ordersList: List<ClinicalOrder>,
    searchQuery: String,
    onSearchChange: (String) -> Unit,
    onEditSoap: (ConsultationHistoryItem) -> Unit,
    onRefresh: () -> Unit
) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(horizontal = 16.dp)
    ) {
        // Search Input
        OutlinedTextField(
            value = searchQuery,
            onValueChange = onSearchChange,
            placeholder = { Text("Search by patient name or diagnosis...", fontSize = 13.sp) },
            leadingIcon = {
                Icon(Icons.Default.Search, contentDescription = null, tint = TextMuted, modifier = Modifier.size(18.dp))
            },
            trailingIcon = {
                if (searchQuery.isNotEmpty()) {
                    IconButton(onClick = { onSearchChange("") }) {
                        Icon(Icons.Default.Clear, contentDescription = "Clear", modifier = Modifier.size(16.dp))
                    }
                }
            },
            modifier = Modifier
                .fillMaxWidth()
                .padding(bottom = 12.dp),
            shape = RoundedCornerShape(12.dp),
            colors = OutlinedTextFieldDefaults.colors(
                focusedContainerColor = SurfaceWhite,
                unfocusedContainerColor = SurfaceWhite,
                focusedBorderColor = PrimaryBlue,
                unfocusedBorderColor = BorderSlate
            ),
            singleLine = true
        )

        if (isLoading) {
            Box(modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                CircularProgressIndicator(color = PrimaryBlue)
            }
        } else if (historyList.isEmpty()) {
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .weight(1f)
                    .background(SurfaceWhite, shape = RoundedCornerShape(16.dp))
                    .border(1.dp, BorderSlate, RoundedCornerShape(16.dp))
                    .padding(32.dp),
                contentAlignment = Alignment.Center
            ) {
                Column(horizontalAlignment = Alignment.CenterHorizontally) {
                    Icon(
                        Icons.Default.Description,
                        contentDescription = null,
                        modifier = Modifier.size(54.dp),
                        tint = Color(0xFFCBD5E1)
                    )
                    Spacer(modifier = Modifier.height(12.dp))
                    Text(
                        text = "No completed consultations found.",
                        fontWeight = FontWeight.Bold,
                        fontSize = 16.sp,
                        color = TextDark
                    )
                    Spacer(modifier = Modifier.height(6.dp))
                    Text(
                        text = "Completed clinical sessions will appear here.",
                        fontSize = 13.sp,
                        color = TextMuted
                    )
                }
            }
        } else {
            LazyColumn(
                modifier = Modifier.fillMaxSize(),
                verticalArrangement = Arrangement.spacedBy(14.dp),
                contentPadding = PaddingValues(bottom = 24.dp)
            ) {
                items(historyList, key = { it.id ?: it.hashCode().toString() }) { consultation ->
                    // Match orders strictly or by patient
                    val matchedOrders = ordersList.filter { order ->
                        if (!order.consultationId.isNullOrBlank() && !consultation.id.isNullOrBlank()) {
                            order.consultationId == consultation.id
                        } else {
                            order.patientId == consultation.patientId
                        }
                    }

                    ConsultationHistoryCard(
                        consultation = consultation,
                        orders = matchedOrders,
                        onEditSoap = { onEditSoap(consultation) }
                    )
                }
            }
        }
    }
}

// -------------------------------------------------------------
// 3. CONSULTATION HISTORY CARD (Matching Web ConsultationCard)
// -------------------------------------------------------------
@Composable
private fun ConsultationHistoryCard(
    consultation: ConsultationHistoryItem,
    orders: List<ClinicalOrder>,
    onEditSoap: () -> Unit
) {
    val prescriptions = orders.filter { it.isPrescription }
    val labOrders = orders.filter { it.isLaboratory }
    val allMeds = prescriptions.flatMap { it.allMedications }

    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(containerColor = SurfaceWhite),
        elevation = CardDefaults.cardElevation(defaultElevation = 1.dp)
    ) {
        Column(modifier = Modifier.fillMaxWidth()) {
            // Header Bar
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .background(Color(0xFFF8FAFC))
                    .padding(16.dp),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Box(
                        modifier = Modifier
                            .size(38.dp)
                            .clip(RoundedCornerShape(8.dp))
                            .background(Color(0xFFEFF6FF)),
                        contentAlignment = Alignment.Center
                    ) {
                        Icon(
                            Icons.Default.Description,
                            contentDescription = null,
                            tint = PrimaryBlue,
                            modifier = Modifier.size(20.dp)
                        )
                    }

                    Spacer(modifier = Modifier.width(12.dp))

                    Column {
                        Text(
                            text = "Consultation - ${consultation.displayPatientName}",
                            fontWeight = FontWeight.Bold,
                            fontSize = 15.sp,
                            color = TextDark
                        )
                        Spacer(modifier = Modifier.height(2.dp))
                        Text(
                            text = "${consultation.displayDate} • EHR Nexus Hospital",
                            fontSize = 12.sp,
                            color = TextMuted
                        )
                    }
                }

                // Status Chip
                val isFinalized = consultation.displayStatus.equals("Finalized", ignoreCase = true)
                Box(
                    modifier = Modifier
                        .background(
                            if (isFinalized) Color(0xFFDCFCE7) else Color(0xFFFEF3C7),
                            shape = RoundedCornerShape(8.dp)
                        )
                        .padding(horizontal = 10.dp, vertical = 4.dp)
                ) {
                    Text(
                        text = consultation.displayStatus,
                        color = if (isFinalized) Color(0xFF15803D) else Color(0xFFB45309),
                        fontSize = 11.sp,
                        fontWeight = FontWeight.Bold
                    )
                }
            }

            Divider(color = BorderSlate)

            // Progress Notes (SOAP)
            Column(modifier = Modifier.padding(16.dp)) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text(
                        text = "Progress Notes (SOAP)",
                        fontWeight = FontWeight.Bold,
                        fontSize = 14.sp,
                        color = TextDark
                    )

                    IconButton(
                        onClick = onEditSoap,
                        modifier = Modifier.size(30.dp)
                    ) {
                        Icon(
                            Icons.Default.Edit,
                            contentDescription = "Open full SOAP notes",
                            tint = PrimaryBlue,
                            modifier = Modifier.size(16.dp)
                        )
                    }
                }

                Spacer(modifier = Modifier.height(8.dp))

                if (consultation.soap == null) Text("Open full notes to read this consultation.", color = TextMuted, fontSize = 12.sp)
                val soap = consultation.soap
                SoapFieldItem(title = "Subjective", content = soap?.cleanSubjective())
                SoapFieldItem(title = "Objective", content = soap?.cleanObjective())
                SoapFieldItem(
                    title = "Assessment",
                    content = if (!consultation.finalDiagnosis.isNullOrBlank()) {
                        "Diagnosis: ${consultation.finalDiagnosis}\n${soap?.cleanAssessment().orEmpty()}"
                    } else {
                        soap?.cleanAssessment()
                    }
                )
                SoapFieldItem(title = "Plan", content = soap?.cleanPlan())
            }

            Divider(color = BorderSlate.copy(alpha = 0.6f))

            // Prescriptions Section
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .background(Color(0xFFFAFAFA))
                    .padding(16.dp)
            ) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Icon(
                        Icons.Default.Medication,
                        contentDescription = null,
                        tint = PrimaryBlue,
                        modifier = Modifier.size(18.dp)
                    )
                    Text(
                        text = "Issued Prescriptions",
                        fontWeight = FontWeight.Bold,
                        fontSize = 13.sp,
                        color = TextDark
                    )
                }

                Spacer(modifier = Modifier.height(8.dp))

                if (allMeds.isNotEmpty()) {
                    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        allMeds.forEach { med ->
                            Row(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .background(SurfaceWhite, shape = RoundedCornerShape(8.dp))
                                    .border(1.dp, BorderSlate, RoundedCornerShape(8.dp))
                                    .padding(horizontal = 12.dp, vertical = 8.dp),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.SpaceBetween
                            ) {
                                Column(modifier = Modifier.weight(1f)) {
                                    Text(
                                        text = med.name ?: "Medication",
                                        fontWeight = FontWeight.Bold,
                                        fontSize = 13.sp,
                                        color = TextDark
                                    )
                                    if (!med.displaySummary.isNullOrBlank()) {
                                        Text(
                                            text = med.displaySummary,
                                            fontSize = 11.sp,
                                            color = TextMuted
                                        )
                                    }
                                }

                                // Rx Verified Badge
                                Row(
                                    verticalAlignment = Alignment.CenterVertically,
                                    modifier = Modifier
                                        .background(Color(0xFFEFF6FF), shape = RoundedCornerShape(6.dp))
                                        .padding(horizontal = 8.dp, vertical = 4.dp)
                                ) {
                                    Icon(
                                        Icons.Default.Check,
                                        contentDescription = null,
                                        tint = PrimaryBlue,
                                        modifier = Modifier.size(12.dp)
                                    )
                                    Spacer(modifier = Modifier.width(4.dp))
                                    Text(
                                        text = "Verified",
                                        fontSize = 10.sp,
                                        fontWeight = FontWeight.Bold,
                                        color = PrimaryBlue
                                    )
                                }
                            }
                        }
                    }
                } else {
                    Text(
                        text = "No prescriptions recorded for this session.",
                        fontSize = 12.sp,
                        color = TextMuted,
                        fontStyle = androidx.compose.ui.text.font.FontStyle.Italic
                    )
                }

                // Lab requests if any
                if (labOrders.isNotEmpty()) {
                    Spacer(modifier = Modifier.height(12.dp))
                    Text(
                        text = "Laboratory Requests (${labOrders.size})",
                        fontWeight = FontWeight.Bold,
                        fontSize = 12.sp,
                        color = Color(0xFF7E22CE)
                    )
                    Spacer(modifier = Modifier.height(6.dp))
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        labOrders.forEach { lab ->
                            Box(
                                modifier = Modifier
                                    .background(Color(0xFFF3E8FF), shape = RoundedCornerShape(6.dp))
                                    .border(1.dp, Color(0xFFD8B4FE), RoundedCornerShape(6.dp))
                                    .padding(horizontal = 8.dp, vertical = 4.dp)
                            ) {
                                Text(
                                    text = "${lab.details ?: "Lab Request"} (${lab.priority ?: "Routine"})",
                                    fontSize = 11.sp,
                                    fontWeight = FontWeight.Bold,
                                    color = Color(0xFF6B21A8)
                                )
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun SoapFieldItem(title: String, content: String?) {
    Column(modifier = Modifier.padding(bottom = 6.dp)) {
        Text(
            text = title.uppercase(),
            fontSize = 11.sp,
            fontWeight = FontWeight.Bold,
            color = Color(0xFF64748B),
            letterSpacing = 0.5.sp
        )
        Spacer(modifier = Modifier.height(2.dp))
        if (!content.isNullOrBlank()) {
            Text(
                text = content,
                fontSize = 13.sp,
                color = TextDark,
                lineHeight = 18.sp
            )
        } else {
            Text(
                text = "None",
                fontSize = 12.sp,
                color = Color(0xFF94A3B8),
                fontStyle = androidx.compose.ui.text.font.FontStyle.Italic
            )
        }
    }
}

// -------------------------------------------------------------
// 4. EDIT SOAP NOTES MODAL
// -------------------------------------------------------------
@Composable
private fun EditSoapNotesDialog(
    consultation: ConsultationHistoryItem,
    onDismiss: () -> Unit,
    onSaveSuccess: () -> Unit
) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val api = remember { RetrofitClient.getInstance(context).getApiService() }

    val signed = consultation.status == "Finalized"
    var addendum by remember { mutableStateOf("") }
    val addendumKey = remember { java.util.UUID.randomUUID().toString() }
    var subjective by remember { mutableStateOf(consultation.soap?.cleanSubjective() ?: "") }
    var objective by remember { mutableStateOf(consultation.soap?.cleanObjective() ?: "") }
    var assessment by remember { mutableStateOf(consultation.soap?.cleanAssessment() ?: "") }
    var plan by remember { mutableStateOf(consultation.soap?.cleanPlan() ?: "") }
    var isSaving by remember { mutableStateOf(false) }

    Dialog(onDismissRequest = onDismiss) {
        Card(
            modifier = Modifier
                .fillMaxWidth()
                .padding(8.dp),
            shape = RoundedCornerShape(16.dp),
            colors = CardDefaults.cardColors(containerColor = SurfaceWhite)
        ) {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(20.dp)
                    .verticalScroll(rememberScrollState())
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text(
                        text = if (signed) "Append Signed Addendum" else "Edit Progress Notes",
                        fontWeight = FontWeight.Bold,
                        fontSize = 17.sp,
                        color = TextDark
                    )
                    IconButton(onClick = onDismiss, modifier = Modifier.size(24.dp)) {
                        Icon(Icons.Default.Close, contentDescription = "Close", tint = TextMuted)
                    }
                }

                Spacer(modifier = Modifier.height(14.dp))

                if (signed) {
                    Text("Signed SOAP content is retained. Record a correction below.")
                    if (consultation.amendmentSummary.isNotBlank()) {
                        Text(consultation.amendmentSummary, modifier = Modifier.fillMaxWidth())
                        Spacer(Modifier.height(12.dp))
                    }
                    OutlinedTextField(value = addendum, onValueChange = { addendum = it }, label = { Text("Addendum") }, modifier = Modifier.fillMaxWidth(), minLines = 3)
                } else {
                OutlinedTextField(
                    value = subjective,
                    onValueChange = { subjective = it },
                    label = { Text("Subjective (Symptoms, Chief Complaint)") },
                    modifier = Modifier.fillMaxWidth(),
                    minLines = 2,
                    shape = RoundedCornerShape(8.dp)
                )

                Spacer(modifier = Modifier.height(10.dp))

                OutlinedTextField(
                    value = objective,
                    onValueChange = { objective = it },
                    label = { Text("Objective (Vitals, Observations)") },
                    modifier = Modifier.fillMaxWidth(),
                    minLines = 2,
                    shape = RoundedCornerShape(8.dp)
                )

                Spacer(modifier = Modifier.height(10.dp))

                OutlinedTextField(
                    value = assessment,
                    onValueChange = { assessment = it },
                    label = { Text("Assessment (Diagnosis)") },
                    modifier = Modifier.fillMaxWidth(),
                    minLines = 2,
                    shape = RoundedCornerShape(8.dp)
                )

                Spacer(modifier = Modifier.height(10.dp))

                OutlinedTextField(
                    value = plan,
                    onValueChange = { plan = it },
                    label = { Text("Plan (Treatments, Next Steps)") },
                    modifier = Modifier.fillMaxWidth(),
                    minLines = 2,
                    shape = RoundedCornerShape(8.dp)
                )

                Spacer(modifier = Modifier.height(20.dp))

                }
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.End,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    OutlinedButton(
                        onClick = onDismiss,
                        shape = RoundedCornerShape(8.dp)
                    ) {
                        Text("Cancel")
                    }

                    Spacer(modifier = Modifier.width(10.dp))

                    Button(
                        onClick = {
                            val id = consultation.id
                            if (id.isNullOrBlank()) {
                                Toast.makeText(context, "Cannot update: consultation not linked", Toast.LENGTH_SHORT).show()
                                return@Button
                            }

                            isSaving = true
                            scope.launch {
                                try {
                                    val soapPayload = mapOf(
                                        "subjective" to subjective,
                                        "objective" to objective,
                                        "assessment" to assessment,
                                        "plan" to plan
                                    )
                                    val body = mapOf(
                                        "expectedRevision" to consultation.revision,
                                        "soap" to soapPayload,
                                        "finalDiagnosis" to assessment
                                    )
                                    val res = if (signed) api.appendConsultationAddendum(id, mapOf("text" to addendum, "idempotencyKey" to addendumKey)) else api.updateConsultation(id, body)
                                    if (res.isSuccessful) {
                                        Toast.makeText(context, "Consultation updated successfully", Toast.LENGTH_SHORT).show()
                                        onSaveSuccess()
                                    } else {
                                        Toast.makeText(context, "The update was not confirmed. Refresh before retrying.", Toast.LENGTH_SHORT).show()
                                    }
                                } catch (e: Exception) {
                                    Toast.makeText(context, "Network error updating notes", Toast.LENGTH_SHORT).show()
                                } finally {
                                    isSaving = false
                                }
                            }
                        },
                        colors = ButtonDefaults.buttonColors(containerColor = PrimaryBlue),
                        shape = RoundedCornerShape(8.dp),
                        enabled = !isSaving
                    ) {
                        if (isSaving) {
                            CircularProgressIndicator(color = SurfaceWhite, modifier = Modifier.size(16.dp))
                        } else {
                            Text(if (signed) "Append Addendum" else "Save Notes")
                        }
                    }
                }
            }
        }
    }
}
