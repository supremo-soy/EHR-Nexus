package com.example.ehrnexus.ui.screens.doctor

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowForward
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Image
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import com.google.gson.JsonArray
import com.google.gson.JsonElement
import com.google.gson.JsonObject
import java.util.UUID
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import com.example.ehrnexus.data.api.*
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.*
import com.example.ehrnexus.ui.components.*
import com.example.ehrnexus.ui.state.*

@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
fun ConsultationListScreen(
    onBack: () -> Unit,
    onStartConsultation: (String, String, String?) -> Unit,
    onNavigateToScheduling: () -> Unit = {},
    onNavigateToPatients: () -> Unit = {},
    onOpenPatientChart: (String) -> Unit = {}
) {
    val store = doctorStore() ?: return
    val context = LocalContext.current
    val api = remember { RetrofitClient.getInstance(context).getApiService() }

    val queueState = doctorModel(store, "consultation-queue") { DoctorQueueState(store, api) }
    val historyState = doctorModel(store, "consultation-history") { DoctorHistoryState(store, api) }
    if (!queueState.current() || !historyState.current()) return

    var activeTab by rememberSaveable { mutableStateOf("Queue") } // "Queue", "Drafts", "History"
    var queueSearch by rememberSaveable { mutableStateOf("") }
    var queueStatusFilter by rememberSaveable { mutableStateOf("all") } // "all", "confirmed", "pending", "unassigned"

    val queuePage by queueState.pager.pages.collectAsState()
    val historyPage by historyState.pager.pages.collectAsState()

    LaunchedEffect(Unit) { queueState.refresh() }
    LaunchedEffect(activeTab) {
        if (activeTab == "History") historyState.start()
        else queueState.refresh()
    }
    DoctorReadLifecycle(queueState, { queueState.pause() }, { queueState.refresh() })
    DoctorReadLifecycle(historyState, { historyState.pause() })

    // Separate appointments and drafts from queue
    val allAppointments = remember(queuePage.items) {
        queuePage.items.mapNotNull { it.appointment }
    }
    val allDrafts = remember(queuePage.items) {
        queuePage.items.mapNotNull { it.draft }
    }

    // Filter queue appointments
    val filteredAppointments = remember(allAppointments, queueSearch, queueStatusFilter) {
        val query = queueSearch.trim().lowercase()
        allAppointments.filter { app ->
            val matchesSearch = query.isBlank() ||
                    (app.patientName?.lowercase()?.contains(query) == true) ||
                    (app.type?.lowercase()?.contains(query) == true) ||
                    (app.reason?.lowercase()?.contains(query) == true)

            val matchesStatus = when (queueStatusFilter) {
                "confirmed" -> app.status?.equals("confirmed", ignoreCase = true) == true
                "pending" -> app.status?.equals("pending", ignoreCase = true) == true
                "unassigned" -> app.needsAssignment == true
                else -> true
            }

            matchesSearch && matchesStatus
        }
    }

    // Filter drafts by patient
    val filteredDrafts = remember(allDrafts, queueSearch) {
        val query = queueSearch.trim().lowercase()
        if (query.isBlank()) allDrafts
        else allDrafts.filter { it.patientName?.lowercase()?.contains(query) == true }
    }

    val confirmedCount = remember(allAppointments) {
        allAppointments.count { it.status?.equals("confirmed", ignoreCase = true) == true }
    }
    val pendingCount = remember(allAppointments) {
        allAppointments.count { it.status?.equals("pending", ignoreCase = true) == true }
    }

    val sortedHistoryItems = remember(historyPage.items) {
        historyPage.items.sortedWith { a, b ->
            val timeA = getConsultationSortTimestamp(a)
            val timeB = getConsultationSortTimestamp(b)
            if (timeA != timeB) {
                timeB.compareTo(timeA)
            } else {
                val idA = a.recordId().orEmpty()
                val idB = b.recordId().orEmpty()
                idB.compareTo(idA)
            }
        }
    }

    Scaffold(
        topBar = {
            NativeAppBar(
                title = "Consultations",
                onBack = onBack,
                onRefresh = {
                    if (activeTab == "History") historyState.apply()
                    else queueState.refresh()
                },
                actions = {
                    IconButton(onClick = onNavigateToScheduling) {
                        Icon(Icons.Default.CalendarToday, contentDescription = "Schedule", modifier = Modifier.size(20.dp))
                    }
                }
            )
        }
    ) { padding ->
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding),
            contentPadding = PaddingValues(start = 20.dp, end = 20.dp, top = 8.dp, bottom = 48.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            // Header Intro
            item {
                Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Text(
                        text = "Consultations",
                        style = MaterialTheme.typography.headlineMedium,
                        fontWeight = FontWeight.Bold
                    )
                    Text(
                        text = "Open scheduled visits, continue saved notes, and review past consultations.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(top = 4.dp),
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        OutlinedButton(
                            onClick = onNavigateToScheduling,
                            shape = RoundedCornerShape(10.dp),
                            contentPadding = PaddingValues(horizontal = 10.dp, vertical = 6.dp)
                        ) {
                            Icon(Icons.Default.CalendarToday, contentDescription = null, modifier = Modifier.size(14.dp))
                            Spacer(Modifier.width(6.dp))
                            Text("View schedule", fontSize = 12.sp)
                        }
                        OutlinedButton(
                            onClick = onNavigateToPatients,
                            shape = RoundedCornerShape(10.dp),
                            contentPadding = PaddingValues(horizontal = 10.dp, vertical = 6.dp)
                        ) {
                            Icon(Icons.Default.Search, contentDescription = null, modifier = Modifier.size(14.dp))
                            Spacer(Modifier.width(6.dp))
                            Text("Find patient", fontSize = 12.sp)
                        }
                    }
                }
            }

            // Stat Summary Cards (matches web 4 stat tiles)
            if (activeTab != "History") {
                item {
                    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.spacedBy(10.dp)
                        ) {
                            ConsultationStatCard(
                                label = "Today's bookings",
                                count = allAppointments.size.toString(),
                                subtext = "Within the current queue page",
                                icon = Icons.Default.CalendarToday,
                                onClick = { activeTab = "Queue"; queueStatusFilter = "all" },
                                modifier = Modifier.weight(1f)
                            )
                            ConsultationStatCard(
                                label = "Need confirmation",
                                count = pendingCount.toString(),
                                subtext = "Within the current queue page",
                                icon = Icons.Default.Schedule,
                                onClick = { activeTab = "Queue"; queueStatusFilter = "pending" },
                                modifier = Modifier.weight(1f)
                            )
                        }
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.spacedBy(10.dp)
                        ) {
                            ConsultationStatCard(
                                label = "Saved drafts",
                                count = allDrafts.size.toString(),
                                subtext = "Your private saved notes",
                                icon = Icons.Default.EditNote,
                                onClick = { activeTab = "Drafts" },
                                modifier = Modifier.weight(1f)
                            )
                            ConsultationStatCard(
                                label = "Completed today",
                                count = queueState.completedToday?.toString() ?: "--",
                                subtext = "Completed bookings on this page",
                                icon = Icons.Default.CheckCircle,
                                onClick = {},
                                isStatic = true,
                                modifier = Modifier.weight(1f)
                            )
                        }
                    }
                }
            }

            // Consultation Section Dropdown Menu
            item {
                var sectionMenuExpanded by remember { mutableStateOf(false) }

                val sectionOptions = listOf(
                    Triple("Queue", "Active Queue", Icons.Default.Schedule),
                    Triple("Drafts", "Saved drafts (${allDrafts.size})", Icons.Default.EditNote),
                    Triple("History", "History", Icons.Default.History)
                )

                val selectedSection = sectionOptions.firstOrNull { it.first == activeTab } ?: sectionOptions[0]

                ExposedDropdownMenuBox(
                    expanded = sectionMenuExpanded,
                    onExpandedChange = { sectionMenuExpanded = !sectionMenuExpanded },
                    modifier = Modifier.fillMaxWidth()
                ) {
                    OutlinedTextField(
                        value = selectedSection.second,
                        onValueChange = {},
                        readOnly = true,
                        label = { Text("Consultation section") },
                        leadingIcon = {
                            Icon(
                                imageVector = selectedSection.third,
                                contentDescription = null,
                                tint = MaterialTheme.colorScheme.primary,
                                modifier = Modifier.size(20.dp)
                            )
                        },
                        trailingIcon = {
                            ExposedDropdownMenuDefaults.TrailingIcon(expanded = sectionMenuExpanded)
                        },
                        modifier = Modifier
                            .menuAnchor()
                            .fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp),
                        singleLine = true
                    )

                    ExposedDropdownMenu(
                        expanded = sectionMenuExpanded,
                        onDismissRequest = { sectionMenuExpanded = false }
                    ) {
                        sectionOptions.forEach { (tabKey, label, icon) ->
                            DropdownMenuItem(
                                text = {
                                    Text(
                                        text = label,
                                        fontWeight = if (tabKey == activeTab) FontWeight.Bold else FontWeight.Normal,
                                        fontSize = 14.sp
                                    )
                                },
                                leadingIcon = {
                                    Icon(
                                        imageVector = icon,
                                        contentDescription = null,
                                        tint = if (tabKey == activeTab) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurfaceVariant,
                                        modifier = Modifier.size(20.dp)
                                    )
                                },
                                onClick = {
                                    activeTab = tabKey
                                    sectionMenuExpanded = false
                                },
                                contentPadding = ExposedDropdownMenuDefaults.ItemContentPadding
                            )
                        }
                    }
                }
            }

            // 1. ACTIVE QUEUE VIEW
            if (activeTab == "Queue") {
                item {
                    DoctorPanel {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Column(modifier = Modifier.weight(1f)) {
                                Text("Today's appointments", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                                Text(
                                    text = queueState.clinicDay?.let { "$it · Confirmed bookings and requests needing confirmation." } ?: "Schedule and saved notes are loading.",
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            }
                            Surface(
                                shape = RoundedCornerShape(8.dp),
                                color = MaterialTheme.colorScheme.primaryContainer
                            ) {
                                Text(
                                    text = "$confirmedCount confirmed",
                                    fontSize = 11.sp,
                                    fontWeight = FontWeight.Bold,
                                    color = MaterialTheme.colorScheme.onPrimaryContainer,
                                    modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp)
                                )
                            }
                        }

                        // Queue Search Field
                        OutlinedTextField(
                            value = queueSearch,
                            onValueChange = { queueSearch = it },
                            label = { Text("Find a patient") },
                            placeholder = { Text("Search patient, visit type or reason...") },
                            leadingIcon = { Icon(Icons.Default.Search, contentDescription = null) },
                            trailingIcon = {
                                if (queueSearch.isNotEmpty()) {
                                    IconButton(onClick = { queueSearch = "" }) {
                                        Icon(Icons.Default.Clear, contentDescription = "Clear search")
                                    }
                                }
                            },
                            singleLine = true,
                            modifier = Modifier.fillMaxWidth(),
                            shape = RoundedCornerShape(12.dp)
                        )

                        // Booking Status Dropdown
                        BookingStatusDropdown(
                            selectedValue = queueStatusFilter,
                            onSelect = { queueStatusFilter = it }
                        )

                        if (queueSearch.isNotBlank() || queueStatusFilter != "all") {
                            TextButton(onClick = { queueSearch = ""; queueStatusFilter = "all" }) {
                                Text("Clear queue filters", color = MaterialTheme.colorScheme.primary)
                            }
                        }
                    }
                }

                if (queuePage.busy || queueState.busy) {
                    item { LinearProgressIndicator(modifier = Modifier.fillMaxWidth()) }
                }

                queuePage.error?.let { err ->
                    item {
                        OutlinedCard(
                            modifier = Modifier.fillMaxWidth(),
                            colors = CardDefaults.outlinedCardColors(containerColor = MaterialTheme.colorScheme.surface),
                            border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.error.copy(alpha = 0.5f))
                        ) {
                            Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                Text("Queue unavailable", fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.error)
                                Text(err, style = MaterialTheme.typography.bodySmall)
                                TextButton(onClick = { queueState.refresh() }) { Text("Reload queue") }
                            }
                        }
                    }
                }

                if (filteredAppointments.isEmpty() && !queuePage.busy && queuePage.error == null) {
                    item {
                        DoctorPanel {
                            Column(
                                modifier = Modifier.fillMaxWidth().padding(24.dp),
                                horizontalAlignment = Alignment.CenterHorizontally,
                                verticalArrangement = Arrangement.spacedBy(8.dp)
                            ) {
                                Icon(Icons.Default.CalendarToday, contentDescription = null, tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(36.dp))
                                Text(
                                    text = if (allAppointments.isNotEmpty()) "No bookings match these filters" else "No open appointments on this page",
                                    fontWeight = FontWeight.Bold
                                )
                                Text(
                                    text = if (allAppointments.isNotEmpty()) "Clear the filters or try another patient name." else "Check Scheduling for bookings, or find a patient to open their workspace.",
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                                Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.padding(top = 8.dp)) {
                                    OutlinedButton(onClick = onNavigateToScheduling) { Text("View schedule") }
                                    Button(onClick = onNavigateToPatients) { Text("Find patient") }
                                }
                            }
                        }
                    }
                }

                items(filteredAppointments, key = { it.id ?: "" }) { app ->
                    val matchingDraft = allDrafts.firstOrNull { it.patientId == app.patientId }
                    val isConfirmed = app.status?.equals("confirmed", ignoreCase = true) == true
                    val isPending = app.status?.equals("pending", ignoreCase = true) == true
                    val canStart = app.canStart == true

                    DoctorCard {
                        Column(
                            modifier = Modifier.fillMaxWidth().padding(16.dp),
                            verticalArrangement = Arrangement.spacedBy(10.dp)
                        ) {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                verticalAlignment = Alignment.Top,
                                horizontalArrangement = Arrangement.spacedBy(12.dp)
                            ) {
                                Box(
                                    modifier = Modifier
                                        .size(40.dp)
                                        .clip(RoundedCornerShape(10.dp))
                                        .background(MaterialTheme.colorScheme.primaryContainer),
                                    contentAlignment = Alignment.Center
                                ) {
                                    Icon(Icons.Default.CalendarToday, contentDescription = null, tint = MaterialTheme.colorScheme.onPrimaryContainer, modifier = Modifier.size(20.dp))
                                }
                                Column(modifier = Modifier.weight(1f)) {
                                    Text(
                                        text = app.patientName ?: "Patient",
                                        style = MaterialTheme.typography.titleMedium,
                                        fontWeight = FontWeight.Bold
                                    )
                                    Row(
                                        verticalAlignment = Alignment.CenterVertically,
                                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                                        modifier = Modifier.padding(top = 2.dp)
                                    ) {
                                        Text(
                                            text = "🕒 ${app.time ?: "Time not recorded"}",
                                            fontSize = 12.sp,
                                            color = MaterialTheme.colorScheme.onSurfaceVariant
                                        )
                                        Text("·", color = MaterialTheme.colorScheme.onSurfaceVariant)
                                        Text(
                                            text = app.type ?: "General visit",
                                            fontSize = 12.sp,
                                            color = MaterialTheme.colorScheme.onSurfaceVariant
                                        )
                                    }
                                    app.reason?.takeIf { it.isNotBlank() }?.let { reason ->
                                        Text(
                                            text = reason,
                                            style = MaterialTheme.typography.bodySmall,
                                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                                            maxLines = 2,
                                            modifier = Modifier.padding(top = 4.dp)
                                        )
                                    }

                                    // Badges row
                                    Row(
                                        modifier = Modifier.padding(top = 6.dp),
                                        horizontalArrangement = Arrangement.spacedBy(6.dp)
                                    ) {
                                        Surface(
                                            shape = RoundedCornerShape(6.dp),
                                            color = if (isConfirmed) MaterialTheme.colorScheme.primaryContainer else MaterialTheme.colorScheme.errorContainer.copy(alpha = 0.5f)
                                        ) {
                                            Text(
                                                text = if (isConfirmed) "Confirmed" else "Needs confirmation",
                                                fontSize = 10.sp,
                                                fontWeight = FontWeight.Bold,
                                                color = if (isConfirmed) MaterialTheme.colorScheme.onPrimaryContainer else MaterialTheme.colorScheme.error,
                                                modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp)
                                            )
                                        }
                                        if (app.needsAssignment == true) {
                                            Surface(
                                                shape = RoundedCornerShape(6.dp),
                                                color = MaterialTheme.colorScheme.errorContainer.copy(alpha = 0.5f)
                                            ) {
                                                Text(
                                                    text = "Doctor assignment required",
                                                    fontSize = 10.sp,
                                                    fontWeight = FontWeight.Bold,
                                                    color = MaterialTheme.colorScheme.error,
                                                    modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp)
                                                )
                                            }
                                        }
                                        if (app.otherDoctor == true) {
                                            Surface(
                                                shape = RoundedCornerShape(6.dp),
                                                color = MaterialTheme.colorScheme.surfaceVariant
                                            ) {
                                                Text(
                                                    text = "Assigned to another doctor",
                                                    fontSize = 10.sp,
                                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                                    modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp)
                                                )
                                            }
                                        }
                                        if (matchingDraft != null) {
                                            Surface(
                                                shape = RoundedCornerShape(6.dp),
                                                color = MaterialTheme.colorScheme.tertiaryContainer
                                            ) {
                                                Text(
                                                    text = "Draft saved",
                                                    fontSize = 10.sp,
                                                    fontWeight = FontWeight.Bold,
                                                    color = MaterialTheme.colorScheme.onTertiaryContainer,
                                                    modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp)
                                                )
                                            }
                                        }
                                    }
                                }
                            }

                            HorizontalDivider(
                                color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.4f),
                                modifier = Modifier.padding(vertical = 2.dp)
                            )

                            // Actions Row
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                OutlinedButton(
                                    onClick = {
                                        app.patientId?.let { onOpenPatientChart(it) } ?: onNavigateToPatients()
                                    },
                                    shape = RoundedCornerShape(8.dp),
                                    contentPadding = PaddingValues(horizontal = 10.dp, vertical = 6.dp)
                                ) {
                                    Text("Patient record", fontSize = 12.sp)
                                    Spacer(Modifier.width(4.dp))
                                    Icon(Icons.AutoMirrored.Filled.ArrowForward, contentDescription = null, modifier = Modifier.size(13.dp))
                                }

                                if (matchingDraft != null) {
                                    Button(
                                        onClick = {
                                            val pid = matchingDraft.patientId ?: app.patientId.orEmpty()
                                            val name = matchingDraft.patientName ?: app.patientName ?: "Patient"
                                            val aid = matchingDraft.appointmentId ?: app.id
                                            onStartConsultation(pid, name, aid)
                                        },
                                        shape = RoundedCornerShape(8.dp),
                                        contentPadding = PaddingValues(horizontal = 12.dp, vertical = 6.dp)
                                    ) {
                                        Icon(Icons.Default.EditNote, contentDescription = null, modifier = Modifier.size(16.dp))
                                        Spacer(Modifier.width(4.dp))
                                        Text(if (matchingDraft.canResume == true) "Resume draft" else "Review draft", fontSize = 12.sp, fontWeight = FontWeight.Bold)
                                    }
                                } else if (canStart) {
                                    Button(
                                        onClick = {
                                            val pid = app.patientId.orEmpty()
                                            val name = app.patientName ?: "Patient"
                                            onStartConsultation(pid, name, app.id)
                                        },
                                        shape = RoundedCornerShape(8.dp),
                                        contentPadding = PaddingValues(horizontal = 12.dp, vertical = 6.dp)
                                    ) {
                                        Icon(Icons.Default.PlayCircle, contentDescription = null, modifier = Modifier.size(16.dp))
                                        Spacer(Modifier.width(4.dp))
                                        Text("Start consultation", fontSize = 12.sp, fontWeight = FontWeight.Bold)
                                    }
                                } else {
                                    FilledTonalButton(
                                        onClick = onNavigateToScheduling,
                                        shape = RoundedCornerShape(8.dp),
                                        contentPadding = PaddingValues(horizontal = 10.dp, vertical = 6.dp)
                                    ) {
                                        Text("Review booking", fontSize = 12.sp)
                                    }
                                }
                            }
                        }
                    }
                }

                if (queuePage.hasMore || queuePage.error != null) {
                    item {
                        OutlinedButton(
                            onClick = { queueState.more() },
                            enabled = !queuePage.busy && !queueState.busy,
                            modifier = Modifier.fillMaxWidth().heightIn(min = 44.dp),
                            shape = RoundedCornerShape(12.dp)
                        ) {
                            Text(if (queuePage.error != null) "Retry queue batch" else "Load more queue records")
                        }
                    }
                }
            }

            // 2. SAVED DRAFTS VIEW
            if (activeTab == "Drafts") {
                item {
                    DoctorPanel {
                        Text("Continue your saved notes", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                        Text(
                            text = "Open a draft to review and restore it in the patient workspace.",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                        OutlinedTextField(
                            value = queueSearch,
                            onValueChange = { queueSearch = it },
                            label = { Text("Find saved draft by patient") },
                            placeholder = { Text("Search patient name...") },
                            leadingIcon = { Icon(Icons.Default.Search, contentDescription = null) },
                            trailingIcon = {
                                if (queueSearch.isNotEmpty()) {
                                    IconButton(onClick = { queueSearch = "" }) {
                                        Icon(Icons.Default.Clear, contentDescription = "Clear search")
                                    }
                                }
                            },
                            singleLine = true,
                            modifier = Modifier.fillMaxWidth(),
                            shape = RoundedCornerShape(12.dp)
                        )
                    }
                }

                if (filteredDrafts.isEmpty()) {
                    item {
                        DoctorPanel {
                            Column(
                                modifier = Modifier.fillMaxWidth().padding(24.dp),
                                horizontalAlignment = Alignment.CenterHorizontally,
                                verticalArrangement = Arrangement.spacedBy(8.dp)
                            ) {
                                Icon(Icons.Default.EditNote, contentDescription = null, tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(36.dp))
                                Text(
                                    text = if (queueSearch.isNotBlank()) "No saved drafts match this patient" else "No saved drafts on this page",
                                    fontWeight = FontWeight.Bold
                                )
                                Text(
                                    text = "Saved clinical notes appear here until cleared or finalized.",
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            }
                        }
                    }
                }

                items(filteredDrafts, key = { it.id ?: "" }) { draft ->
                    DoctorCard {
                        Column(
                            modifier = Modifier.fillMaxWidth().padding(16.dp),
                            verticalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Text(
                                    text = draft.patientName ?: "Patient",
                                    style = MaterialTheme.typography.titleMedium,
                                    fontWeight = FontWeight.Bold
                                )
                                Surface(
                                    shape = RoundedCornerShape(6.dp),
                                    color = MaterialTheme.colorScheme.tertiaryContainer
                                ) {
                                    Text(
                                        text = if (draft.canResume != true) "Needs review" else if (draft.appointmentId != null) "Linked to booking" else "Unscheduled draft",
                                        fontSize = 11.sp,
                                        fontWeight = FontWeight.Bold,
                                        color = MaterialTheme.colorScheme.onTertiaryContainer,
                                        modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp)
                                    )
                                }
                            }
                            draft.savedAt?.let {
                                Text("Saved: $it · Asia/Manila", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            }
                            draft.blockedReason?.takeIf { it.isNotBlank() }?.let { reason ->
                                Text(reason, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error)
                            }
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.End
                            ) {
                                Button(
                                    onClick = {
                                        val pid = draft.patientId.orEmpty()
                                        val name = draft.patientName ?: "Patient"
                                        onStartConsultation(pid, name, draft.appointmentId)
                                    },
                                    shape = RoundedCornerShape(8.dp),
                                    contentPadding = PaddingValues(horizontal = 12.dp, vertical = 6.dp)
                                ) {
                                    Icon(Icons.Default.EditNote, contentDescription = null, modifier = Modifier.size(16.dp))
                                    Spacer(Modifier.width(4.dp))
                                    Text(if (draft.canResume == true) "Resume draft" else "Review draft", fontSize = 12.sp, fontWeight = FontWeight.Bold)
                                }
                            }
                        }
                    }
                }
            }

            // 3. HISTORY VIEW
            if (activeTab == "History") {
                item {
                    DoctorPanel {
                        Text("Consultation history", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                        Text(
                            text = "Browse finalized visits and signed clinical records.",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )

                        WorkflowField("From date (YYYY-MM-DD, optional)", historyState.start, 10, valid = historyState.validRange()) { historyState.start = it }
                        WorkflowField("To date (YYYY-MM-DD, optional)", historyState.end, 10, valid = historyState.validRange()) { historyState.end = it }

                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Button(
                                onClick = { historyState.apply() },
                                enabled = historyState.validRange() && !historyState.busy,
                                shape = RoundedCornerShape(10.dp)
                            ) {
                                Icon(Icons.Default.Search, contentDescription = null, modifier = Modifier.size(16.dp))
                                Spacer(Modifier.width(6.dp))
                                Text("Filter")
                            }
                            if (historyState.start.isNotBlank() || historyState.end.isNotBlank()) {
                                TextButton(onClick = { historyState.start = ""; historyState.end = ""; historyState.apply() }) {
                                    Text("Clear history filters")
                                }
                            }
                        }

                        val countText = if (historyPage.hasMore) {
                            "${historyPage.loadedCount} records on this page - More records remain"
                        } else {
                            "${historyPage.loadedCount} records on this page"
                        }
                        Text(countText, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        WorkflowStatus(historyPage.busy || historyState.busy, historyPage.error ?: historyState.message)
                    }
                }

                if (historyPage.started && historyPage.items.isEmpty() && !historyPage.hasMore && historyPage.error == null) {
                    item {
                        DoctorPanel {
                            Column(
                                modifier = Modifier.fillMaxWidth().padding(24.dp),
                                horizontalAlignment = Alignment.CenterHorizontally,
                                verticalArrangement = Arrangement.spacedBy(8.dp)
                            ) {
                                Icon(Icons.Default.History, contentDescription = null, tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(36.dp))
                                Text("No consultations found", fontWeight = FontWeight.Bold)
                                Text("Try adjusting the date range.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            }
                        }
                    }
                }

                items(sortedHistoryItems, key = { requireNotNull(it.recordId()) }) { row ->
                    DoctorConsultationHistoryCard(
                        summary = row,
                        api = api,
                        currentDoctorId = store.getUserId()
                    )
                }

                if (historyPage.hasMore || historyPage.error != null) {
                    item {
                        OutlinedButton(
                            onClick = { historyState.more() },
                            enabled = !historyPage.busy && !historyState.busy,
                            modifier = Modifier.fillMaxWidth().heightIn(min = 44.dp),
                            shape = RoundedCornerShape(12.dp)
                        ) {
                            Text(if (historyPage.error != null) "Retry history page" else "Load more history")
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun ConsultationStatCard(
    label: String,
    count: String,
    subtext: String,
    icon: ImageVector,
    onClick: () -> Unit,
    isStatic: Boolean = false,
    modifier: Modifier = Modifier
) {
    ElevatedCard(
        onClick = onClick,
        enabled = !isStatic,
        modifier = modifier.fillMaxWidth(),
        shape = RoundedCornerShape(14.dp),
        colors = CardDefaults.elevatedCardColors(containerColor = MaterialTheme.colorScheme.surface),
        elevation = CardDefaults.elevatedCardElevation(defaultElevation = 1.dp)
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(12.dp),
            verticalArrangement = Arrangement.spacedBy(4.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = label,
                    fontSize = 11.sp,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    fontWeight = FontWeight.Medium
                )
                CareIcon(icon, tone = 0)
            }
            Text(
                text = count,
                fontSize = 20.sp,
                fontWeight = FontWeight.Bold
            )
            Text(
                text = subtext,
                fontSize = 10.sp,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                maxLines = 1
            )
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun BookingStatusDropdown(
    selectedValue: String,
    onSelect: (String) -> Unit,
    modifier: Modifier = Modifier
) {
    var expanded by remember { mutableStateOf(false) }

    val options = listOf(
        "all" to "All open bookings",
        "confirmed" to "Confirmed",
        "pending" to "Needs confirmation",
        "unassigned" to "Needs doctor assignment"
    )

    val currentLabel = options.firstOrNull { it.first == selectedValue }?.second ?: selectedValue

    ExposedDropdownMenuBox(
        expanded = expanded,
        onExpandedChange = { expanded = !expanded },
        modifier = modifier.fillMaxWidth()
    ) {
        OutlinedTextField(
            value = currentLabel,
            onValueChange = {},
            readOnly = true,
            label = { Text("Booking status") },
            trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = expanded) },
            modifier = Modifier
                .menuAnchor()
                .fillMaxWidth(),
            shape = RoundedCornerShape(12.dp),
            singleLine = true
        )
        ExposedDropdownMenu(
            expanded = expanded,
            onDismissRequest = { expanded = false }
        ) {
            options.forEach { (key, optLabel) ->
                DropdownMenuItem(
                    text = {
                        Text(
                            text = optLabel,
                            fontWeight = if (key == selectedValue) FontWeight.Bold else FontWeight.Normal,
                            fontSize = 14.sp
                        )
                    },
                    onClick = {
                        onSelect(key)
                        expanded = false
                    },
                    contentPadding = ExposedDropdownMenuDefaults.ItemContentPadding
                )
            }
        }
    }
}

private fun extractPatientName(summary: JsonObject): String {
    val patientEl = summary.get("patient")
    if (patientEl != null) {
        if (patientEl.isJsonObject) {
            val name = patientEl.asJsonObject.text("name")
            if (!name.isNullOrBlank() && name != "unknown" && name != "none") return name
        } else if (patientEl.isJsonPrimitive && patientEl.asJsonPrimitive.isString) {
            val name = patientEl.asString.trim()
            if (name.isNotBlank() && name != "unknown" && name != "none") return name
        }
    }
    val fallback = summary.text("patientName")
    return if (!fallback.isNullOrBlank() && fallback != "unknown" && fallback != "none") fallback else "Patient name unavailable"
}

private fun formatHistoryCardDate(dateValue: Any?): String {
    if (dateValue == null) return "Date not recorded"
    return runCatching {
        val zone = java.time.ZoneId.of("Asia/Manila")
        val str = when (dateValue) {
            is com.google.gson.JsonPrimitive -> if (dateValue.isString) dateValue.asString else dateValue.toString()
            is com.google.gson.JsonObject -> {
                val sec = (dateValue.get("_seconds") ?: dateValue.get("seconds"))?.asLong
                if (sec != null) {
                    return java.time.Instant.ofEpochSecond(sec).atZone(zone).toLocalDate()
                        .format(java.time.format.DateTimeFormatter.ofPattern("MMM d, yyyy", java.util.Locale.ENGLISH))
                }
                dateValue.toString()
            }
            else -> dateValue.toString()
        }.trim()

        if (str.isBlank()) return "Date not recorded"

        if (str.length >= 10 && str.matches(Regex("^\\d{4}-\\d{2}-\\d{2}.*"))) {
            val ymd = str.substring(0, 10)
            return java.time.LocalDate.parse(ymd)
                .format(java.time.format.DateTimeFormatter.ofPattern("MMM d, yyyy", java.util.Locale.ENGLISH))
        }

        val parsed = runCatching {
            java.time.Instant.parse(str).atZone(zone).toLocalDate()
        }.getOrNull() ?: runCatching {
            java.time.ZonedDateTime.parse(str).withZoneSameInstant(zone).toLocalDate()
        }.getOrNull()

        parsed?.format(java.time.format.DateTimeFormatter.ofPattern("MMM d, yyyy", java.util.Locale.ENGLISH))
            ?: str
    }.getOrElse {
        dateValue.toString().takeIf { it.isNotBlank() } ?: "Date not recorded"
    }
}

private fun extractRecordedTimestamp(summary: JsonObject, isFinalized: Boolean): String? {
    val keys = if (isFinalized) {
        listOf("finalizedAt", "savedAt", "updated_at", "created_at", "date")
    } else {
        listOf("savedAt", "updated_at", "created_at", "finalizedAt", "date")
    }
    for (k in keys) {
        val el = summary.get(k) ?: continue
        if (el.isJsonPrimitive) {
            val s = el.asString.trim()
            if (s.contains('T') || s.contains(':')) return s
        } else if (el.isJsonObject) {
            val sec = (el.asJsonObject.get("_seconds") ?: el.asJsonObject.get("seconds"))?.asLong
            if (sec != null) {
                return java.time.Instant.ofEpochSecond(sec).toString()
            }
        }
    }
    return null
}

private fun formatRecordedTime(value: String?): String? {
    if (value.isNullOrBlank()) return null
    return runCatching {
        val zone = java.time.ZoneId.of("Asia/Manila")
        val clean = value.trim()
        val instant = runCatching {
            java.time.Instant.parse(clean)
        }.getOrNull() ?: runCatching {
            java.time.OffsetDateTime.parse(clean).toInstant()
        }.getOrNull() ?: runCatching {
            java.time.ZonedDateTime.parse(clean).toInstant()
        }.getOrNull() ?: runCatching {
            if (clean.contains(' ')) {
                val ldt = java.time.LocalDateTime.parse(clean.replace(' ', 'T'))
                ldt.atZone(zone).toInstant()
            } else null
        }.getOrNull()

        val zdt = instant?.atZone(zone)
        val formatter = java.time.format.DateTimeFormatter.ofPattern("MMM d, yyyy, h:mm a", java.util.Locale.ENGLISH)
        zdt?.format(formatter)
    }.getOrNull()
}

private fun getConsultationSortTimestamp(item: JsonObject): Long {
    val status = (item.text("status") ?: "").trim().lowercase()
    val isFinalized = status == "finalized"

    // Primary: finalizedAt or savedAt for exact completion ordering
    val timeStr = extractRecordedTimestamp(item, isFinalized)
    if (!timeStr.isNullOrBlank()) {
        val epochMs = runCatching {
            java.time.Instant.parse(timeStr).toEpochMilli()
        }.getOrNull() ?: runCatching {
            java.time.OffsetDateTime.parse(timeStr).toInstant().toEpochMilli()
        }.getOrNull() ?: runCatching {
            java.time.ZonedDateTime.parse(timeStr).toInstant().toEpochMilli()
        }.getOrNull()
        if (epochMs != null) return epochMs
    }

    // Secondary: date field (number, object with _seconds, or string)
    val dateEl = item.get("date")
    if (dateEl != null) {
        if (dateEl.isJsonPrimitive && dateEl.asJsonPrimitive.isNumber) {
            return dateEl.asLong * 1000L
        } else if (dateEl.isJsonObject) {
            val sec = (dateEl.asJsonObject.get("_seconds") ?: dateEl.asJsonObject.get("seconds"))?.asLong
            if (sec != null) return sec * 1000L
        } else if (dateEl.isJsonPrimitive && dateEl.asJsonPrimitive.isString) {
            val s = dateEl.asString.trim()
            val parsedMs = runCatching {
                java.time.Instant.parse(s).toEpochMilli()
            }.getOrNull() ?: runCatching {
                java.time.OffsetDateTime.parse(s).toInstant().toEpochMilli()
            }.getOrNull() ?: runCatching {
                java.time.ZonedDateTime.parse(s).toInstant().toEpochMilli()
            }.getOrNull() ?: runCatching {
                if (s.length >= 10 && s.matches(Regex("^\\d{4}-\\d{2}-\\d{2}.*"))) {
                    val localDate = java.time.LocalDate.parse(s.substring(0, 10))
                    localDate.atStartOfDay(java.time.ZoneId.of("Asia/Manila")).toInstant().toEpochMilli()
                } else null
            }.getOrNull()
            if (parsedMs != null) return parsedMs
        }
    }

    // Tertiary: fallback timestamp
    val fallbackTimeStr = if (isFinalized) item.text("savedAt") else item.text("finalizedAt")
    if (!fallbackTimeStr.isNullOrBlank()) {
        val epochMs = runCatching {
            java.time.Instant.parse(fallbackTimeStr).toEpochMilli()
        }.getOrNull() ?: runCatching {
            java.time.OffsetDateTime.parse(fallbackTimeStr).toInstant().toEpochMilli()
        }.getOrNull() ?: runCatching {
            java.time.ZonedDateTime.parse(fallbackTimeStr).toInstant().toEpochMilli()
        }.getOrNull()
        if (epochMs != null) return epochMs
    }

    return Long.MIN_VALUE
}

data class ParsedHistoryMedication(
    val name: String,
    val dosage: String = "",
    val sig: String = "",
    val quantity: String = ""
)

@Composable
fun DoctorConsultationHistoryCard(
    summary: JsonObject,
    api: EhrApiService,
    currentDoctorId: String?,
    modifier: Modifier = Modifier
) {
    val context = LocalContext.current
    val coroutineScope = rememberCoroutineScope()
    var expanded by remember { mutableStateOf(false) }
    var record by remember { mutableStateOf<JsonObject?>(null) }
    var loading by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }

    val summaryId = summary.recordId().orEmpty()
    val patientName = remember(summary) { extractPatientName(summary) }
    val dateLabel = remember(summary) { formatHistoryCardDate(summary.get("date")?.asString ?: summary.text("date")) }
    val status = (summary.text("status") ?: "").trim()
    val isFinalized = status.equals("finalized", ignoreCase = true)
    val isDraft = status.equals("draft", ignoreCase = true)
    val diagnosis = summary.text("finalDiagnosis")?.trim().orEmpty()

    val rawTime = remember(summary, isFinalized) { extractRecordedTimestamp(summary, isFinalized) }
    val formattedTime = remember(rawTime) { formatRecordedTime(rawTime) }
    val timeLabel = remember(formattedTime, isFinalized, isDraft) {
        when {
            formattedTime != null -> "${if (isFinalized) "Completed and saved" else "Saved"}: $formattedTime (Asia/Manila)"
            isDraft -> "Save time not recorded"
            else -> "Completion time not recorded"
        }
    }

    fun loadRecord() {
        if (summaryId.isBlank()) return
        loading = true
        error = null
        coroutineScope.launch {
            try {
                val response = api.getSignedRecordRaw(summaryId)
                if (response.isSuccessful && response.body() != null) {
                    val body = response.body()!!
                    if (body.has("consultation") && body["consultation"].isJsonObject) {
                        record = body
                    } else {
                        error = "The consultation record could not be confirmed. Please retry."
                    }
                } else {
                    error = response.errorBody()?.string()?.takeIf { it.isNotBlank() }
                        ?: "Failed to load consultation record."
                }
            } catch (e: Exception) {
                error = e.message ?: "Failed to load consultation record. Please retry."
            } finally {
                loading = false
            }
        }
    }

    Card(
        modifier = modifier.fillMaxWidth(),
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(containerColor = Color.White),
        border = BorderStroke(1.dp, Color(0xFFE2E8F0)),
        elevation = CardDefaults.cardElevation(defaultElevation = 1.dp)
    ) {
        Column(modifier = Modifier.fillMaxWidth()) {
            // Header clickable container
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .clickable {
                        val next = !expanded
                        expanded = next
                        if (next && record == null && !loading) {
                            loadRecord()
                        }
                    }
                    .padding(14.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                // Top Row: Blue Document Icon + Patient Name on left, View/Close Button on right
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.SpaceBetween
                ) {
                    Row(
                        modifier = Modifier
                            .weight(1f, fill = false)
                            .padding(end = 8.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(10.dp)
                    ) {
                        Box(
                            modifier = Modifier
                                .size(42.dp)
                                .background(Color(0xFFEFF6FF), RoundedCornerShape(12.dp)),
                            contentAlignment = Alignment.Center
                        ) {
                            Icon(
                                imageVector = Icons.Default.Description,
                                contentDescription = null,
                                tint = Color(0xFF2563EB),
                                modifier = Modifier.size(22.dp)
                            )
                        }

                        Text(
                            text = patientName,
                            style = MaterialTheme.typography.titleMedium,
                            fontWeight = FontWeight.Bold,
                            color = Color(0xFF1E293B),
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis
                        )
                    }

                    // View / Close consultation action button + Chevron
                    Surface(
                        shape = RoundedCornerShape(10.dp),
                        color = Color(0xFFEFF6FF),
                        border = BorderStroke(1.dp, Color(0xFFBFDBFE))
                    ) {
                        Row(
                            modifier = Modifier.padding(horizontal = 8.dp, vertical = 6.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(4.dp)
                        ) {
                            Text(
                                text = if (expanded) "Close consultation" else "View consultation",
                                fontSize = 11.sp,
                                fontWeight = FontWeight.Bold,
                                color = Color(0xFF1D4ED8),
                                maxLines = 1,
                                softWrap = false
                            )
                            Icon(
                                imageVector = if (expanded) Icons.Default.KeyboardArrowUp else Icons.Default.KeyboardArrowDown,
                                contentDescription = null,
                                tint = Color(0xFF2563EB),
                                modifier = Modifier.size(16.dp)
                            )
                        }
                    }
                }

                // Details Column: Spanning full width (indented to align with patient name)
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(start = 52.dp),
                    verticalArrangement = Arrangement.spacedBy(4.dp)
                ) {
                    // Line 2: Status badge BELOW patient name, and BETWEEN name and date
                    Surface(
                        shape = RoundedCornerShape(50),
                        color = when {
                            isFinalized -> Color(0xFFECFDF5)
                            isDraft -> Color(0xFFF5F3FF)
                            else -> Color(0xFFF1F5F9)
                        },
                        border = BorderStroke(
                            1.dp,
                            when {
                                isFinalized -> Color(0xFFA7F3D0)
                                isDraft -> Color(0xFFDDD6FE)
                                else -> Color(0xFFE2E8F0)
                            }
                        )
                    ) {
                        Text(
                            text = when {
                                isFinalized -> "Signed / finalized"
                                isDraft -> "draft"
                                else -> status.ifBlank { "Legacy record" }
                            },
                            style = MaterialTheme.typography.labelSmall,
                            fontWeight = FontWeight.SemiBold,
                            color = when {
                                isFinalized -> Color(0xFF065F46)
                                isDraft -> Color(0xFF5B21B6)
                                else -> Color(0xFF475569)
                            },
                            modifier = Modifier.padding(horizontal = 8.dp, vertical = 2.dp)
                        )
                    }

                    // Line 3: Date of the consultation
                    Text(
                        text = dateLabel,
                        style = MaterialTheme.typography.bodySmall,
                        fontSize = 12.sp,
                        color = Color(0xFF64748B)
                    )

                    // Line 4: Time completed / saved (FULL text, no ellipsis cutoff)
                    Text(
                        text = timeLabel,
                        style = MaterialTheme.typography.bodySmall,
                        fontSize = 11.5.sp,
                        color = Color(0xFF64748B)
                    )

                    // Line 5: Final diagnosis
                    if (isFinalized && diagnosis.isNotBlank()) {
                        Text(
                            text = diagnosis,
                            style = MaterialTheme.typography.bodySmall,
                            fontSize = 12.sp,
                            color = Color(0xFF64748B)
                        )
                    }
                }
            }

            // Expanded Consultation Body (Photos 3, 4, 5)
            if (expanded) {
                HorizontalDivider(thickness = 1.dp, color = Color(0xFFF1F5F9))

                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(14.dp),
                    verticalArrangement = Arrangement.spacedBy(14.dp)
                ) {
                    if (loading) {
                        Box(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(28.dp),
                            contentAlignment = Alignment.Center
                        ) {
                            Row(
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(10.dp)
                            ) {
                                CircularProgressIndicator(modifier = Modifier.size(20.dp), strokeWidth = 2.dp, color = Color(0xFF2563EB))
                                Text("Loading consultation record...", style = MaterialTheme.typography.bodySmall, color = Color(0xFF64748B))
                            }
                        }
                    } else if (error != null) {
                        Surface(
                            modifier = Modifier.fillMaxWidth(),
                            shape = RoundedCornerShape(10.dp),
                            color = Color(0xFFFEF2F2),
                            border = BorderStroke(1.dp, Color(0xFFFECACA))
                        ) {
                            Column(
                                modifier = Modifier.padding(12.dp),
                                verticalArrangement = Arrangement.spacedBy(8.dp)
                            ) {
                                Text(
                                    text = error ?: "An error occurred",
                                    style = MaterialTheme.typography.bodySmall,
                                    color = Color(0xFF991B1B)
                                )
                                OutlinedButton(
                                    onClick = { loadRecord() },
                                    shape = RoundedCornerShape(8.dp)
                                ) {
                                    Text("Retry", fontSize = 12.sp)
                                }
                            }
                        }
                    } else if (record != null) {
                        val consultation = record!!.getAsJsonObject("consultation") ?: JsonObject()
                        val ordersArray = record!!.getAsJsonArray("orders") ?: JsonArray()
                        val ordersList = remember(ordersArray) {
                            val list = mutableListOf<JsonObject>()
                            ordersArray.forEach { if (it.isJsonObject) list.add(it.asJsonObject) }
                            list
                        }

                        // 1. Consultation Header (Photo 3)
                        Card(
                            modifier = Modifier.fillMaxWidth(),
                            shape = RoundedCornerShape(12.dp),
                            colors = CardDefaults.cardColors(containerColor = Color(0xFFF8FAFC)),
                            border = BorderStroke(1.dp, Color(0xFFE2E8F0))
                        ) {
                            Column(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .padding(14.dp),
                                verticalArrangement = Arrangement.spacedBy(4.dp)
                            ) {
                                Row(
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                                ) {
                                    Icon(
                                        imageVector = Icons.Default.Description,
                                        contentDescription = null,
                                        tint = Color(0xFF2563EB),
                                        modifier = Modifier.size(18.dp)
                                    )
                                    Text(
                                        text = "Consultation - $patientName",
                                        style = MaterialTheme.typography.titleMedium,
                                        fontWeight = FontWeight.Bold,
                                        color = Color(0xFF1E293B)
                                    )
                                }
                                Text(
                                    text = dateLabel,
                                    style = MaterialTheme.typography.bodySmall,
                                    color = Color(0xFF64748B)
                                )
                                Row(
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(4.dp)
                                ) {
                                    Icon(
                                        imageVector = Icons.Default.Business,
                                        contentDescription = null,
                                        tint = Color(0xFF64748B),
                                        modifier = Modifier.size(14.dp)
                                    )
                                    Text(
                                        text = "EHR Nexus Clinic / Hospital",
                                        style = MaterialTheme.typography.bodySmall,
                                        color = Color(0xFF64748B)
                                    )
                                }
                            }
                        }

                        // 2. Signed note & Addenda Section (Photo 3)
                        val consultStatus = consultation.text("status")?.lowercase() ?: ""
                        if (consultStatus == "finalized") {
                            var addendumText by remember { mutableStateOf("") }
                            var isSavingAddendum by remember { mutableStateOf(false) }
                            var addendumMsg by remember { mutableStateOf<String?>(null) }
                            var localAddenda by remember(consultation) {
                                val list = mutableListOf<String>()
                                consultation.getAsJsonArray("addenda")?.forEach { el ->
                                    if (el.isJsonObject) {
                                        val t = el.asJsonObject.text("text")
                                        if (!t.isNullOrBlank()) list.add(t)
                                    } else if (el.isJsonPrimitive && el.asJsonPrimitive.isString) {
                                        list.add(el.asString)
                                    }
                                }
                                mutableStateOf(list)
                            }

                            Card(
                                modifier = Modifier.fillMaxWidth(),
                                shape = RoundedCornerShape(12.dp),
                                colors = CardDefaults.cardColors(containerColor = Color.White),
                                border = BorderStroke(1.dp, Color(0xFFE2E8F0))
                            ) {
                                Column(
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .padding(14.dp),
                                    verticalArrangement = Arrangement.spacedBy(10.dp)
                                ) {
                                    val signingDoctor = consultation.text("doctorName") ?: "Signing clinician"
                                    Text(
                                        text = "Signed note · $signingDoctor. Signed content is retained.",
                                        style = MaterialTheme.typography.bodySmall,
                                        color = Color(0xFF334155),
                                        fontWeight = FontWeight.Medium
                                    )

                                    if (localAddenda.isNotEmpty()) {
                                        Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                                            localAddenda.forEach { itemText ->
                                                Surface(
                                                    modifier = Modifier.fillMaxWidth(),
                                                    shape = RoundedCornerShape(8.dp),
                                                    color = Color(0xFFF8FAFC),
                                                    border = BorderStroke(1.dp, Color(0xFFE2E8F0))
                                                ) {
                                                    Text(
                                                        text = "Addendum: $itemText",
                                                        style = MaterialTheme.typography.bodySmall,
                                                        color = Color(0xFF334155),
                                                        modifier = Modifier.padding(10.dp)
                                                    )
                                                }
                                            }
                                        }
                                    }

                                    Text(
                                        text = "Signed addendum",
                                        style = MaterialTheme.typography.bodySmall,
                                        fontWeight = FontWeight.Bold,
                                        color = Color(0xFF1E293B)
                                    )

                                    OutlinedTextField(
                                        value = addendumText,
                                        onValueChange = { addendumText = it },
                                        placeholder = { Text("Enter clinical addendum to append to signed record...", fontSize = 12.sp) },
                                        modifier = Modifier.fillMaxWidth(),
                                        minLines = 3,
                                        shape = RoundedCornerShape(10.dp)
                                    )

                                    if (addendumMsg != null) {
                                        Text(
                                            text = addendumMsg!!,
                                            style = MaterialTheme.typography.labelSmall,
                                            color = if (addendumMsg!!.contains("Failed") || addendumMsg!!.contains("error", ignoreCase = true)) Color(0xFFDC2626) else Color(0xFF16A34A)
                                        )
                                    }

                                    Button(
                                        onClick = {
                                            if (addendumText.isNotBlank() && !isSavingAddendum) {
                                                isSavingAddendum = true
                                                addendumMsg = null
                                                coroutineScope.launch {
                                                    try {
                                                        val req = mapOf(
                                                            "text" to addendumText.trim(),
                                                            "idempotencyKey" to UUID.randomUUID().toString()
                                                        )
                                                        val res = api.appendSignedAddendum(consultation.recordId()!!, req)
                                                        if (res.isSuccessful) {
                                                            localAddenda = (localAddenda + addendumText.trim()).toMutableList()
                                                            addendumText = ""
                                                            addendumMsg = "Addendum appended successfully."
                                                        } else {
                                                            addendumMsg = res.errorBody()?.string()?.takeIf { it.isNotBlank() } ?: "Failed to append addendum."
                                                        }
                                                    } catch (e: Exception) {
                                                        addendumMsg = e.message ?: "Failed to append addendum."
                                                    } finally {
                                                        isSavingAddendum = false
                                                    }
                                                }
                                            }
                                        },
                                        enabled = addendumText.isNotBlank() && !isSavingAddendum,
                                        shape = RoundedCornerShape(10.dp),
                                        colors = ButtonDefaults.buttonColors(containerColor = Color(0xFF2563EB))
                                    ) {
                                        Text(if (isSavingAddendum) "Appending..." else "Append signed addendum", fontSize = 12.sp, fontWeight = FontWeight.Bold)
                                    }
                                }
                            }
                        }

                        // 3. Progress Notes (Photos 3, 4)
                        val soap = consultation.getAsJsonObject("soap")
                        Card(
                            modifier = Modifier.fillMaxWidth(),
                            shape = RoundedCornerShape(12.dp),
                            colors = CardDefaults.cardColors(containerColor = Color.White),
                            border = BorderStroke(1.dp, Color(0xFFE2E8F0))
                        ) {
                            Column(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .padding(14.dp),
                                verticalArrangement = Arrangement.spacedBy(12.dp)
                            ) {
                                Text(
                                    text = "Progress Notes",
                                    style = MaterialTheme.typography.titleMedium,
                                    fontWeight = FontWeight.Bold,
                                    color = Color(0xFF1E293B)
                                )

                                listOf("subjective", "objective", "assessment", "plan").forEach { field ->
                                    Column(verticalArrangement = Arrangement.spacedBy(3.dp)) {
                                        Text(
                                            text = field.uppercase(),
                                            style = MaterialTheme.typography.labelSmall,
                                            fontWeight = FontWeight.Bold,
                                            letterSpacing = 0.5.sp,
                                            color = Color(0xFF64748B)
                                        )

                                        val rawVal = soap?.text(field).orEmpty()
                                        val cleanVal = remember(rawVal) { cleanClinicalText(rawVal) }
                                        if (cleanVal.isNotBlank()) {
                                            Text(
                                                text = cleanVal,
                                                style = MaterialTheme.typography.bodySmall,
                                                color = Color(0xFF1E293B),
                                                lineHeight = 18.sp
                                            )
                                        } else {
                                            Text(
                                                text = "None",
                                                style = MaterialTheme.typography.bodySmall,
                                                fontStyle = FontStyle.Italic,
                                                color = Color(0xFF94A3B8)
                                            )
                                        }
                                    }
                                }
                            }
                        }

                        // 4. Issued Medical Documents & Prescriptions (Photos 4, 5)
                        val prescriptions = ordersList.filter { it.text("type")?.equals("Prescription", ignoreCase = true) == true }
                        val labs = ordersList.filter {
                            val t = it.text("type")?.lowercase() ?: ""
                            t in listOf("laboratory request", "lab", "lab test")
                        }

                        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Row(
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(8.dp)
                            ) {
                                Icon(
                                    imageVector = Icons.Default.DriveFileRenameOutline,
                                    contentDescription = null,
                                    tint = Color(0xFF2563EB),
                                    modifier = Modifier.size(18.dp)
                                )
                                Text(
                                    text = "Issued Medical Documents & Prescriptions",
                                    style = MaterialTheme.typography.titleSmall,
                                    fontWeight = FontWeight.Bold,
                                    color = Color(0xFF1E293B)
                                )
                            }

                            if (prescriptions.isEmpty()) {
                                Surface(
                                    modifier = Modifier.fillMaxWidth(),
                                    shape = RoundedCornerShape(12.dp),
                                    color = Color(0xFFF8FAFC),
                                    border = BorderStroke(1.dp, Color(0xFFE2E8F0))
                                ) {
                                    Text(
                                        text = "No medical documents or prescriptions issued for this consultation.",
                                        style = MaterialTheme.typography.bodySmall,
                                        fontStyle = FontStyle.Italic,
                                        color = Color(0xFF94A3B8),
                                        modifier = Modifier.padding(20.dp),
                                        textAlign = TextAlign.Center
                                    )
                                }
                            } else {
                                prescriptions.forEach { rxOrder ->
                                    HistoricalPrescriptionPad(
                                        order = rxOrder,
                                        consultation = consultation,
                                        fallbackPatientName = patientName,
                                        fallbackDate = dateLabel
                                    )
                                }
                            }

                            // 5. Laboratory Requests (Photo 5)
                            if (labs.isNotEmpty()) {
                                Spacer(Modifier.height(4.dp))
                                Row(
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                                ) {
                                    Icon(
                                        imageVector = Icons.Default.Science,
                                        contentDescription = null,
                                        tint = Color(0xFF9333EA),
                                        modifier = Modifier.size(16.dp)
                                    )
                                    Text(
                                        text = "LABORATORY REQUESTS (${labs.size})",
                                        style = MaterialTheme.typography.labelSmall,
                                        fontWeight = FontWeight.Bold,
                                        letterSpacing = 0.5.sp,
                                        color = Color(0xFF9333EA)
                                    )
                                }

                                labs.forEach { lab ->
                                    val testName = lab.text("details") ?: lab.text("name") ?: "Laboratory Request"
                                    val priority = lab.text("priority") ?: "Routine"
                                    val resultUrl = lab.text("resultUrl")
                                    val hasResult = !resultUrl.isNullOrBlank()

                                    Card(
                                        modifier = Modifier.fillMaxWidth(),
                                        shape = RoundedCornerShape(12.dp),
                                        colors = CardDefaults.cardColors(containerColor = Color.White),
                                        border = BorderStroke(1.dp, Color(0xFFF3E8FF))
                                    ) {
                                        Row(
                                            modifier = Modifier
                                                .fillMaxWidth()
                                                .padding(12.dp),
                                            horizontalArrangement = Arrangement.SpaceBetween,
                                            verticalAlignment = Alignment.CenterVertically
                                        ) {
                                            Column(
                                                modifier = Modifier.weight(1f),
                                                verticalArrangement = Arrangement.spacedBy(4.dp)
                                            ) {
                                                Row(
                                                    verticalAlignment = Alignment.CenterVertically,
                                                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                                                ) {
                                                    Icon(
                                                        imageVector = Icons.Default.Science,
                                                        contentDescription = null,
                                                        tint = Color(0xFF9333EA),
                                                        modifier = Modifier.size(16.dp)
                                                    )
                                                    Text(
                                                        text = testName,
                                                        style = MaterialTheme.typography.bodyMedium,
                                                        fontWeight = FontWeight.Bold,
                                                        color = Color(0xFF1E293B)
                                                    )
                                                }

                                                Row(
                                                    verticalAlignment = Alignment.CenterVertically,
                                                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                                                ) {
                                                    Text(
                                                        text = priority,
                                                        style = MaterialTheme.typography.labelSmall,
                                                        color = Color(0xFF64748B)
                                                    )

                                                    if (hasResult) {
                                                        Row(
                                                            verticalAlignment = Alignment.CenterVertically,
                                                            horizontalArrangement = Arrangement.spacedBy(3.dp)
                                                        ) {
                                                            Icon(
                                                                imageVector = Icons.Default.CheckCircle,
                                                                contentDescription = null,
                                                                tint = Color(0xFF059669),
                                                                modifier = Modifier.size(12.dp)
                                                            )
                                                            Text(
                                                                text = "Result Available",
                                                                fontSize = 11.sp,
                                                                fontWeight = FontWeight.Bold,
                                                                color = Color(0xFF059669)
                                                            )
                                                        }
                                                    } else {
                                                        Row(
                                                            verticalAlignment = Alignment.CenterVertically,
                                                            horizontalArrangement = Arrangement.spacedBy(3.dp)
                                                        ) {
                                                            Icon(
                                                                imageVector = Icons.Default.Schedule,
                                                                contentDescription = null,
                                                                tint = Color(0xFFD97706),
                                                                modifier = Modifier.size(12.dp)
                                                            )
                                                            Text(
                                                                text = "Awaiting Result",
                                                                fontSize = 11.sp,
                                                                fontWeight = FontWeight.Bold,
                                                                color = Color(0xFFD97706)
                                                            )
                                                        }
                                                    }
                                                }
                                            }

                                            if (hasResult) {
                                                OutlinedButton(
                                                    onClick = {
                                                        runCatching {
                                                            val intent = Intent(Intent.ACTION_VIEW, Uri.parse(resultUrl))
                                                            context.startActivity(intent)
                                                        }
                                                    },
                                                    shape = RoundedCornerShape(8.dp),
                                                    colors = ButtonDefaults.outlinedButtonColors(
                                                        containerColor = Color(0xFFEFF6FF),
                                                        contentColor = Color(0xFF2563EB)
                                                    ),
                                                    border = BorderStroke(1.dp, Color(0xFFBFDBFE)),
                                                    contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp)
                                                ) {
                                                    Icon(Icons.Default.Visibility, contentDescription = null, modifier = Modifier.size(12.dp))
                                                    Spacer(Modifier.width(4.dp))
                                                    Text("View Result", fontSize = 11.sp, fontWeight = FontWeight.Bold)
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }

                        // 6. Unresolved Legacy Orders Banner
                        if (record!!.get("unresolvedLegacyOrders")?.asBoolean == true) {
                            Surface(
                                modifier = Modifier.fillMaxWidth(),
                                shape = RoundedCornerShape(10.dp),
                                color = Color(0xFFFEF3C7),
                                border = BorderStroke(1.dp, Color(0xFFFDE68A))
                            ) {
                                Text(
                                    text = "Older orders for this date could not be linked to a single visit. Review them in Clinical Orders before assigning them to this consultation.",
                                    style = MaterialTheme.typography.bodySmall,
                                    color = Color(0xFF92400E),
                                    modifier = Modifier.padding(12.dp)
                                )
                            }
                        }
                    }
                }
            }
        }
    }
}

private fun JsonElement?.asAgeString(): String? {
    if (this == null || this.isJsonNull) return null
    val str = if (this.isJsonPrimitive) this.asString.trim() else return null
    if (str.isEmpty() || str == "--") return null
    return if (str.matches(Regex("""^\d+$"""))) "$str years" else str
}

@Composable
fun HistoricalPrescriptionPad(
    order: JsonObject,
    consultation: JsonObject,
    fallbackPatientName: String,
    fallbackDate: String,
    modifier: Modifier = Modifier
) {
    val context = LocalContext.current
    val snapshot = order.getAsJsonObject("prescriptionSnapshot")
    val docSnap = snapshot?.getAsJsonObject("doctor")
    val patientSnap = snapshot?.getAsJsonObject("patient")
    val clinicSnap = snapshot?.getAsJsonObject("clinic")

    val docRaw = docSnap?.text("name") ?: order.text("doctorName") ?: consultation.text("doctorName") ?: "Doctor not recorded"
    val formattedDocName = if (docRaw.isBlank() || docRaw == "User") "Doctor not recorded" else docRaw

    val specialty = docSnap?.text("specialty")?.takeIf { it.isNotBlank() } ?: "Not recorded"
    val prcNo = docSnap?.text("prcNumber")?.takeIf { it.isNotBlank() } ?: "Not recorded"
    val ptrNo = docSnap?.text("ptrNumber")?.takeIf { it.isNotBlank() } ?: "Not recorded"
    val licNo = docSnap?.text("license")?.takeIf { it.isNotBlank() } ?: "Not recorded"

    val clinicName = clinicSnap?.text("name")?.takeIf { it.isNotBlank() } ?: "Clinic details not recorded"
    val clinicAddress = clinicSnap?.text("address").orEmpty()
    val clinicContact = clinicSnap?.text("contact").orEmpty()

    val rxPatientName = patientSnap?.text("name") ?: order.text("patient") ?: fallbackPatientName
    val rxAge = patientSnap?.get("age").asAgeString()
        ?: consultation.get("encounterAge").asAgeString()
        ?: consultation.get("patientAge").asAgeString()
        ?: consultation.getAsJsonObject("patient")?.get("age").asAgeString()
        ?: consultation.getAsJsonObject("clinicalSnapshot")?.get("patientAge").asAgeString()
        ?: consultation.getAsJsonObject("clinicalSnapshot")?.get("age").asAgeString()
        ?: "Age not recorded at visit"

    val rxGender = patientSnap?.text("gender")?.takeIf { it.isNotBlank() }
        ?: consultation.getAsJsonObject("clinicalSnapshot")?.text("gender")?.takeIf { it.isNotBlank() }
        ?: consultation.getAsJsonObject("patient")?.text("gender")?.takeIf { it.isNotBlank() }
        ?: "Not recorded"

    val rxMrn = patientSnap?.text("mrn") ?: order.text("patientMrn").orEmpty()
    val rxDate = order.text("date")?.takeIf { it.isNotBlank() } ?: fallbackDate
    val pdfUrl = order.text("pdfUrl")

    val signatureUrl = order.text("previewSignatureUrl")
        ?: docSnap?.text("signatureUrl")
        ?: order.text("signatureUrl")
    val signatureNotice = if (!order.text("previewSignatureUrl").isNullOrBlank()) {
        "Current profile signature shown in preview.\nThe issued PDF keeps its original signature."
    } else if (!docSnap?.text("signatureUrl").isNullOrBlank()) {
        "Signature saved when this prescription was signed."
    } else ""

    var signatureBitmap by remember(signatureUrl) { mutableStateOf<Bitmap?>(null) }
    LaunchedEffect(signatureUrl) {
        if (!signatureUrl.isNullOrBlank()) {
            withContext(Dispatchers.IO) {
                runCatching {
                    if (signatureUrl.startsWith("data:", ignoreCase = true)) {
                        val base64 = signatureUrl.substringAfter("base64,")
                        val bytes = android.util.Base64.decode(base64, android.util.Base64.DEFAULT)
                        BitmapFactory.decodeByteArray(bytes, 0, bytes.size)
                    } else if (signatureUrl.startsWith("http://", ignoreCase = true) || signatureUrl.startsWith("https://", ignoreCase = true)) {
                        java.net.URL(signatureUrl).openStream().use { BitmapFactory.decodeStream(it) }
                    } else {
                        val baseUrl = SessionManager(context).getBaseUrl().removeSuffix("/api/v1/").removeSuffix("/api/v1").removeSuffix("/")
                        val fullUrl = if (signatureUrl.startsWith("/")) "$baseUrl$signatureUrl" else "$baseUrl/$signatureUrl"
                        java.net.URL(fullUrl).openStream().use { BitmapFactory.decodeStream(it) }
                    }
                }.getOrNull()?.let {
                    signatureBitmap = it
                }
            }
        }
    }

    val medList = remember(order) {
        val list = mutableListOf<ParsedHistoryMedication>()
        val medsEl = order.get("medications") ?: order.get("details")
        if (medsEl != null && medsEl.isJsonArray) {
            medsEl.asJsonArray.forEach { el ->
                if (el.isJsonObject) {
                    val obj = el.asJsonObject
                    val name = obj.text("name") ?: obj.text("genericName").orEmpty()
                    val dosage = obj.text("dosage").orEmpty()
                    val freq = obj.text("frequency").orEmpty()
                    val dur = obj.text("duration").orEmpty()
                    val sig = obj.text("sig")?.takeIf { it.isNotBlank() } ?: run {
                        val parts = listOfNotNull(freq.takeIf { it.isNotBlank() }, dur.takeIf { it.isNotBlank() })
                        if (parts.isNotEmpty()) parts.joinToString(" for ") else ""
                    }
                    val qty = obj.text("quantity").orEmpty()
                    if (name.isNotBlank()) {
                        list.add(ParsedHistoryMedication(name, dosage, sig, qty))
                    }
                } else if (el.isJsonPrimitive && el.asJsonPrimitive.isString) {
                    val s = el.asString.trim()
                    if (s.isNotBlank()) list.add(ParsedHistoryMedication(s))
                }
            }
        } else if (medsEl != null && medsEl.isJsonPrimitive && medsEl.asJsonPrimitive.isString) {
            val str = medsEl.asString
            str.split(Regex("[;\n]")).forEach { s ->
                val trimmed = s.trim()
                if (trimmed.isNotBlank()) list.add(ParsedHistoryMedication(trimmed))
            }
        }
        list
    }

    Card(
        modifier = modifier.fillMaxWidth(),
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(containerColor = Color.White),
        border = BorderStroke(1.dp, Color(0xFFCBD5E1)),
        elevation = CardDefaults.cardElevation(defaultElevation = 2.dp)
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(18.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp)
        ) {
            // Optional Top Action Bar with Download Rx PDF Button
            if (!pdfUrl.isNullOrBlank()) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.End
                ) {
                    Button(
                        onClick = {
                            runCatching {
                                val intent = Intent(Intent.ACTION_VIEW, Uri.parse(pdfUrl))
                                context.startActivity(intent)
                            }
                        },
                        shape = RoundedCornerShape(8.dp),
                        colors = ButtonDefaults.buttonColors(containerColor = Color(0xFF2563EB)),
                        contentPadding = PaddingValues(horizontal = 14.dp, vertical = 6.dp)
                    ) {
                        Icon(Icons.Default.Download, contentDescription = null, modifier = Modifier.size(14.dp), tint = Color.White)
                        Spacer(Modifier.width(6.dp))
                        Text("Download Rx PDF", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = Color.White)
                    }
                }
            }

            // Hospital / Clinic Letterhead Header (Matches Web BrandLogo + clinicName)
            Column(
                modifier = Modifier.fillMaxWidth(),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(4.dp)
            ) {
                EhrNexusLogo(modifier = Modifier.width(190.dp))
                Text(
                    text = clinicName,
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.ExtraBold,
                    color = Color(0xFF0F172A),
                    textAlign = TextAlign.Center
                )
                if (clinicAddress.isNotBlank()) {
                    Text(
                        text = clinicAddress,
                        style = MaterialTheme.typography.bodySmall,
                        color = Color(0xFF334155),
                        textAlign = TextAlign.Center
                    )
                }
                if (clinicContact.isNotBlank()) {
                    Text(
                        text = "Contact: $clinicContact",
                        style = MaterialTheme.typography.bodySmall,
                        color = Color(0xFF334155),
                        textAlign = TextAlign.Center
                    )
                }
            }

            // Doctor Details & Date
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                Column(
                    verticalArrangement = Arrangement.spacedBy(2.dp),
                    modifier = Modifier.weight(1.3f)
                ) {
                    Text("Doctor: $formattedDocName", style = MaterialTheme.typography.bodySmall, fontWeight = FontWeight.Bold, color = Color(0xFF1E293B))
                    Text("Specialty: $specialty", style = MaterialTheme.typography.bodySmall, color = Color(0xFF334155))
                    Text("PRC No: $prcNo", style = MaterialTheme.typography.bodySmall, color = Color(0xFF334155))
                    Text("PTR No: $ptrNo", style = MaterialTheme.typography.bodySmall, color = Color(0xFF334155))
                }
                Column(
                    horizontalAlignment = Alignment.End,
                    verticalArrangement = Arrangement.spacedBy(2.dp),
                    modifier = Modifier.weight(0.7f)
                ) {
                    Text("Date: $rxDate", style = MaterialTheme.typography.bodySmall, fontWeight = FontWeight.Bold, color = Color(0xFF1E293B))
                }
            }

            // Horizontal Divider (Thick Line)
            HorizontalDivider(thickness = 2.dp, color = Color(0xFF1E293B))

            // Patient Details Grid
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                Column(
                    verticalArrangement = Arrangement.spacedBy(2.dp),
                    modifier = Modifier.weight(1.3f)
                ) {
                    Text("Patient Name: $rxPatientName", style = MaterialTheme.typography.bodySmall, fontWeight = FontWeight.Bold, color = Color(0xFF1E293B))
                    Text("Age: $rxAge", style = MaterialTheme.typography.bodySmall, color = Color(0xFF334155))
                }
                Column(
                    horizontalAlignment = Alignment.End,
                    verticalArrangement = Arrangement.spacedBy(2.dp),
                    modifier = Modifier.weight(0.7f)
                ) {
                    if (rxMrn.isNotBlank()) {
                        Text("MRN: $rxMrn", style = MaterialTheme.typography.bodySmall, color = Color(0xFF334155))
                    }
                    Text("Sex: $rxGender", style = MaterialTheme.typography.bodySmall, color = Color(0xFF334155))
                }
            }

            // Rx Symbol
            Text(
                text = "Rx",
                style = androidx.compose.ui.text.TextStyle(
                    fontFamily = FontFamily.Serif,
                    fontStyle = FontStyle.Italic,
                    fontWeight = FontWeight.Bold,
                    fontSize = 36.sp,
                    color = Color(0xFF0F172A)
                ),
                modifier = Modifier.padding(top = 4.dp, bottom = 4.dp)
            )

            // Medications List
            if (medList.isEmpty()) {
                Surface(
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(10.dp),
                    color = Color(0xFFF8FAFC),
                    border = BorderStroke(1.dp, Color(0xFFCBD5E1))
                ) {
                    Text(
                        text = "No medications prescribed yet.",
                        style = MaterialTheme.typography.bodySmall,
                        fontStyle = FontStyle.Italic,
                        color = Color(0xFF94A3B8),
                        modifier = Modifier.padding(20.dp),
                        textAlign = TextAlign.Center
                    )
                }
            } else {
                Column(
                    modifier = Modifier.fillMaxWidth().padding(start = 4.dp),
                    verticalArrangement = Arrangement.spacedBy(14.dp)
                ) {
                    medList.forEach { med ->
                        Column(
                            modifier = Modifier.fillMaxWidth(),
                            verticalArrangement = Arrangement.spacedBy(2.dp)
                        ) {
                            Row(
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(6.dp)
                            ) {
                                Text(
                                    text = med.name,
                                    style = MaterialTheme.typography.bodyLarge,
                                    fontWeight = FontWeight.Bold,
                                    color = Color(0xFF0F172A)
                                )
                                if (med.dosage.isNotBlank()) {
                                    Text(
                                        text = med.dosage,
                                        style = MaterialTheme.typography.bodyLarge,
                                        fontWeight = FontWeight.SemiBold,
                                        color = Color(0xFF1E293B)
                                    )
                                }
                            }
                            if (med.sig.isNotBlank()) {
                                Text(
                                    text = "Sig: ${med.sig}",
                                    style = MaterialTheme.typography.bodySmall,
                                    fontWeight = FontWeight.Medium,
                                    color = Color(0xFF475569)
                                )
                            }
                        }
                    }
                }
            }

            // Doctor Signature Block (Bottom Right)
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(top = 16.dp),
                horizontalAlignment = Alignment.End
            ) {
                Column(
                    horizontalAlignment = Alignment.CenterHorizontally,
                    modifier = Modifier.width(220.dp),
                    verticalArrangement = Arrangement.spacedBy(3.dp)
                ) {
                    if (signatureBitmap != null) {
                        Image(
                            bitmap = signatureBitmap!!.asImageBitmap(),
                            contentDescription = "Doctor signature",
                            modifier = Modifier
                                .height(60.dp)
                                .fillMaxWidth(),
                            contentScale = ContentScale.Fit
                        )
                    } else {
                        Spacer(Modifier.height(12.dp))
                    }
                    HorizontalDivider(thickness = 1.5.dp, color = Color(0xFF1E293B))
                    Text(
                        text = formattedDocName,
                        style = MaterialTheme.typography.bodySmall,
                        fontWeight = FontWeight.Bold,
                        color = Color(0xFF0F172A)
                    )
                    if (licNo.isNotBlank() && licNo != "Not recorded") {
                        Text(
                            text = "Lic No: $licNo",
                            style = MaterialTheme.typography.labelSmall,
                            color = Color(0xFF64748B)
                        )
                    }
                    if (signatureNotice.isNotBlank()) {
                        Text(
                            text = signatureNotice,
                            fontSize = 10.sp,
                            fontStyle = FontStyle.Italic,
                            color = Color(0xFF64748B),
                            textAlign = TextAlign.Center,
                            lineHeight = 14.sp,
                            modifier = Modifier.padding(top = 2.dp)
                        )
                    }
                }
            }
        }
    }
}
