package com.example.ehrnexus.ui.screens.doctor

import com.example.ehrnexus.ui.theme.Tone

import android.os.SystemClock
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
import androidx.compose.material.icons.automirrored.filled.Assignment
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
import androidx.compose.ui.text.style.TextOverflow
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewmodel.compose.viewModel
import com.example.ehrnexus.data.api.*
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.*
import com.example.ehrnexus.ui.components.*
import com.example.ehrnexus.ui.state.NotificationViewModel
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.launch

class DoctorDashboardCache {
    internal var stats: DashboardStats? = null
    internal var refreshedAt: Long? = null
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DoctorDashboardScreen(
    onNavigateToPatients: () -> Unit,
    onNavigateToConsultations: () -> Unit,
    onNavigateToOrders: () -> Unit,
    onNavigateToDiagnostics: () -> Unit,
    onNavigateToScheduling: () -> Unit,
    onNavigateToStaff: () -> Unit = {},
    onNavigateToApprovals: () -> Unit,
    onStartConsultation: (String, String, String?) -> Unit,
    onOpenPatientChart: (String) -> Unit,
    onOpenWorklistRecord: (String, String, String) -> Unit,
    onLogout: () -> Unit,
    unreadNotifications: Int? = null,
    onNavigateToNotifications: () -> Unit = {},
    cache: DoctorDashboardCache? = null
) {
    val context = LocalContext.current
    val store = remember { SessionManager(context) }
    val scope = rememberCoroutineScope()
    val fallbackCache = remember(store.snapshot().generation) { DoctorDashboardCache() }
    val dashboardCache = cache ?: fallbackCache
    var stats by remember(dashboardCache) { mutableStateOf(dashboardCache.stats) }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    var worklistFilter by remember { mutableStateOf("all") } // "all", "document", "order"

    val owner = store.getUserId()
    val role = store.getUserRole() ?: "Doctor"
    val notifScope = remember(owner, role, store.snapshot().generation, store.getBaseUrl()) {
        NativeReadScope(owner ?: "", role, store.getBaseUrl(), store.snapshot().generation)
    }
    val notifModel = viewModel<NotificationViewModel>(
        key = "${owner}:${store.getBaseUrl()}:${store.snapshot().generation}:doctor-dashboard-notifications",
        factory = object : ViewModelProvider.Factory {
            @Suppress("UNCHECKED_CAST")
            override fun <T : ViewModel> create(modelClass: Class<T>): T {
                return NotificationViewModel(notifScope, RetrofitClient.getInstance(context).getApiService()) as T
            }
        }
    )
    val notifPage by notifModel.pager.pages.collectAsState()
    var showNotificationMenu by remember { mutableStateOf(false) }
    var notifFilter by remember { mutableStateOf("all") }

    fun load(force: Boolean = false) {
        if (busy || (!force && dashboardCache.refreshedAt?.let { SystemClock.elapsedRealtime() - it < 60_000L } == true)) return
        busy = true
        val owner = store.getUserId()
        val server = store.serverSnapshot()
        val generation = store.snapshot().generation
        fun current() = store.isLoggedIn() && store.getUserId() == owner && store.serverSnapshot() == server && store.snapshot().generation == generation
        scope.launch {
            try {
                val result = RetrofitClient.getInstance(context).getApiService().getDashboardStats().requiredBody()
                if (current()) {
                    dashboardCache.stats = result
                    dashboardCache.refreshedAt = SystemClock.elapsedRealtime()
                    stats = result
                    error = null
                }
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (failure: Exception) {
                if (current()) {
                    error = safeFailureMessage(failure, "The overview could not be refreshed. Previously loaded records may be out of date.")
                }
            } finally {
                busy = false
            }
        }
    }

    LaunchedEffect(Unit) { load() }
    DoctorReadLifecycle(store, {}, { load() })

    Scaffold(
        topBar = {
            NativeAppBar(
                title = "Clinical overview",
                onRefresh = { load(force = true) },
                actions = {
                    Box {
                        val unreadCount = if (notifPage.started) notifPage.items.count { !it.read } else (unreadNotifications ?: 0)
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
                                    val dest = notificationDestination(item, "Doctor")
                                    notifModel.mark(item.id) {
                                        showNotificationMenu = false
                                        when (dest) {
                                            "scheduling" -> onNavigateToScheduling()
                                            "consultations" -> onNavigateToConsultations()
                                            "document_approvals" -> onNavigateToApprovals()
                                            "staff" -> {}
                                            "orders" -> onNavigateToOrders()
                                            "diagnostics" -> onNavigateToDiagnostics()
                                            "patient_list" -> onNavigateToPatients()
                                            else -> if (dest != null) onNavigateToNotifications()
                                        }
                                    }
                                },
                                onClose = { showNotificationMenu = false },
                                onOpenAll = {
                                    showNotificationMenu = false
                                    onNavigateToNotifications()
                                }
                            )
                        }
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
            // 1. Clinical Overview Welcome & Actions Header
            item {
                Column(
                    modifier = Modifier.fillMaxWidth(),
                    verticalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    Text(
                        text = "Clinical overview",
                        style = MaterialTheme.typography.headlineMedium,
                        fontWeight = FontWeight.Bold
                    )
                    Text(
                        text = "Welcome back, ${store.getUserName().ifBlank { "colleague" }}. Here's what's happening today.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(top = 4.dp),
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        OutlinedButton(
                            onClick = onNavigateToPatients,
                            shape = RoundedCornerShape(12.dp),
                            contentPadding = PaddingValues(horizontal = 12.dp, vertical = 8.dp)
                        ) {
                            Icon(Icons.Default.Search, contentDescription = null, modifier = Modifier.size(16.dp))
                            Spacer(Modifier.width(6.dp))
                            Text("Find Patient", fontSize = 13.sp)
                        }
                        Button(
                            onClick = onNavigateToConsultations,
                            shape = RoundedCornerShape(12.dp),
                            contentPadding = PaddingValues(horizontal = 12.dp, vertical = 8.dp)
                        ) {
                            Icon(Icons.Default.PlayCircle, contentDescription = null, modifier = Modifier.size(16.dp))
                            Spacer(Modifier.width(6.dp))
                            Text("Start Consultation", fontSize = 13.sp)
                        }
                    }
                }
            }

            // Stale Data Warning or Full Error
            if (error != null) {
                item {
                    OutlinedCard(
                        modifier = Modifier.fillMaxWidth(),
                        colors = CardDefaults.outlinedCardColors(containerColor = MaterialTheme.colorScheme.surface),
                        border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.error.copy(alpha = 0.5f))
                    ) {
                        Column(
                            modifier = Modifier.padding(16.dp),
                            verticalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            Text(
                                text = error ?: "The overview could not be loaded.",
                                style = MaterialTheme.typography.bodyMedium,
                                color = MaterialTheme.colorScheme.error
                            )
                            TextButton(
                                onClick = { load() },
                                enabled = !busy
                            ) {
                                Text("Retry overview")
                            }
                        }
                    }
                }
            }

            if (busy) {
                item {
                    LinearProgressIndicator(modifier = Modifier.fillMaxWidth())
                }
            }

            stats?.let { data ->
                // 2. Dashboard Stat Metric Cards (Exact match to web StatCard row)
                item {
                    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.spacedBy(12.dp)
                        ) {
                            DashboardMetricCard(
                                title = "Today's Appointments",
                                value = data.stats?.appointments?.value ?: "0",
                                description = "Open today's schedule",
                                icon = Icons.Default.CalendarToday,
                                badgeBackgroundColor = Tone.infoContainer,
                                badgeIconColor = Tone.accent,
                                onClick = onNavigateToScheduling,
                                modifier = Modifier.weight(1f)
                            )
                            DashboardMetricCard(
                                title = "Draft Consultations",
                                value = data.stats?.consultations?.value ?: "0",
                                description = "Continue unfinished visit notes",
                                icon = Icons.Default.EditNote,
                                badgeBackgroundColor = Tone.violetContainer,
                                badgeIconColor = Tone.violet,
                                onClick = onNavigateToConsultations,
                                modifier = Modifier.weight(1f)
                            )
                        }
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.spacedBy(12.dp)
                        ) {
                            DashboardMetricCard(
                                title = "Documents Awaiting Review",
                                value = data.stats?.labResults?.value ?: "0",
                                description = "Review uploaded patient documents",
                                icon = Icons.Default.Science,
                                badgeBackgroundColor = Tone.successContainer,
                                badgeIconColor = Tone.success,
                                onClick = onNavigateToDiagnostics,
                                modifier = Modifier.weight(1f)
                            )
                            DashboardMetricCard(
                                title = "Active Patients",
                                value = data.stats?.activePatients?.value ?: "0",
                                description = "Browse your patient directory",
                                icon = Icons.Default.People,
                                badgeBackgroundColor = Tone.sunken,
                                badgeIconColor = Tone.muted,
                                onClick = onNavigateToPatients,
                                modifier = Modifier.weight(1f)
                            )
                        }
                    }
                }

                // 3. Waiting Room Queue (Today's Appointments - matches WaitingRoomQueue.jsx)
                item {
                    DoctorPanel {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Column(modifier = Modifier.weight(1f)) {
                                Row(
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                                ) {
                                    Icon(
                                        Icons.Default.CalendarToday,
                                        contentDescription = null,
                                        tint = MaterialTheme.colorScheme.primary,
                                        modifier = Modifier.size(18.dp)
                                    )
                                    Text(
                                        text = "Today's appointments",
                                        style = MaterialTheme.typography.titleMedium,
                                        fontWeight = FontWeight.Bold
                                    )
                                }
                                Text(
                                    text = data.clinicDate?.let { "$it · First 5 open appointments today" } ?: "First 5 open appointments today",
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            }
                            TextButton(onClick = onNavigateToScheduling) {
                                Text("View schedule", fontSize = 12.sp)
                                Spacer(Modifier.width(4.dp))
                                Icon(Icons.AutoMirrored.Filled.ArrowForward, contentDescription = null, modifier = Modifier.size(14.dp))
                            }
                        }

                        HorizontalDivider(
                            modifier = Modifier.padding(vertical = 4.dp),
                            color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.5f)
                        )

                        if (data.upNext.isNotEmpty()) {
                            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                                data.upNext.forEachIndexed { index, patient ->
                                    Surface(
                                        modifier = Modifier.fillMaxWidth(),
                                        shape = RoundedCornerShape(12.dp),
                                        color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.4f)
                                    ) {
                                        Row(
                                            modifier = Modifier
                                                .fillMaxWidth()
                                                .padding(12.dp),
                                            verticalAlignment = Alignment.CenterVertically,
                                            horizontalArrangement = Arrangement.spacedBy(12.dp)
                                        ) {
                                            Box(
                                                modifier = Modifier
                                                    .size(32.dp)
                                                    .clip(RoundedCornerShape(8.dp))
                                                    .background(MaterialTheme.colorScheme.primaryContainer),
                                                contentAlignment = Alignment.Center
                                            ) {
                                                Text(
                                                    text = "${index + 1}",
                                                    fontWeight = FontWeight.Bold,
                                                    fontSize = 13.sp,
                                                    color = MaterialTheme.colorScheme.onPrimaryContainer
                                                )
                                            }
                                            Column(modifier = Modifier.weight(1f)) {
                                                Text(
                                                    text = patient.name ?: "Unknown patient",
                                                    fontWeight = FontWeight.SemiBold,
                                                    fontSize = 14.sp
                                                )
                                                Text(
                                                    text = listOfNotNull(
                                                        patient.age?.toString()?.takeIf { it.isNotBlank() }?.let { "Age $it" },
                                                        patient.gender?.takeIf { it.isNotBlank() },
                                                        patient.reason?.takeIf { it.isNotBlank() }
                                                    ).joinToString(" · ").ifBlank { "General consultation" },
                                                    fontSize = 12.sp,
                                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                                )
                                                patient.time?.let {
                                                    Row(
                                                        verticalAlignment = Alignment.CenterVertically,
                                                        horizontalArrangement = Arrangement.spacedBy(4.dp),
                                                        modifier = Modifier.padding(top = 2.dp)
                                                    ) {
                                                        Icon(Icons.Default.Schedule, contentDescription = null, modifier = Modifier.size(12.dp), tint = MaterialTheme.colorScheme.onSurfaceVariant)
                                                        Text("$it (Asia/Manila)", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                                    }
                                                }
                                            }
                                            FilledTonalButton(
                                                onClick = {
                                                    onStartConsultation(patient.id, patient.name ?: "Patient", patient.time)
                                                },
                                                contentPadding = PaddingValues(horizontal = 10.dp, vertical = 6.dp),
                                                shape = RoundedCornerShape(8.dp)
                                            ) {
                                                Text("Start consult", fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
                                            }
                                        }
                                    }
                                }
                            }
                        } else {
                            Row(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .padding(vertical = 12.dp),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(12.dp)
                            ) {
                                Box(
                                    modifier = Modifier
                                        .size(40.dp)
                                        .clip(RoundedCornerShape(10.dp))
                                        .background(MaterialTheme.colorScheme.surfaceVariant),
                                    contentAlignment = Alignment.Center
                                ) {
                                    Icon(Icons.Default.CalendarToday, contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant)
                                }
                                Column {
                                    Text("No open appointments today", fontWeight = FontWeight.SemiBold, fontSize = 14.sp)
                                    Text("Check the schedule to view or book an appointment.", fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                }
                            }
                        }
                    }
                }

                // 4. Signed Visit Activity Chart (matches PatientVolumeChart.jsx)
                item {
                    DoctorPanel {
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            Icon(Icons.Default.TrendingUp, contentDescription = null, tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(18.dp))
                            Text("Signed visit activity", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                        }
                        Text(
                            text = "Distinct patients per clinic day · Last 7 clinic days (Asia/Manila)",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )

                        val chart = data.chartData
                        val maxCount = chart.maxOfOrNull { it.patients }?.coerceAtLeast(1) ?: 1
                        val avgCount = if (chart.isNotEmpty()) "%.1f".format(chart.sumOf { it.patients }.toDouble() / chart.size) else "0.0"
                        val peakCount = chart.maxOfOrNull { it.patients } ?: 0

                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(vertical = 6.dp),
                            horizontalArrangement = Arrangement.spacedBy(16.dp)
                        ) {
                            Text(
                                text = "Daily average: $avgCount",
                                fontSize = 12.sp,
                                fontWeight = FontWeight.Medium,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                            Text(
                                text = "Peak day: $peakCount",
                                fontSize = 12.sp,
                                fontWeight = FontWeight.Medium,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }

                        if (chart.isNotEmpty() && chart.any { it.patients > 0 }) {
                            Column(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .padding(top = 4.dp),
                                verticalArrangement = Arrangement.spacedBy(8.dp)
                            ) {
                                chart.forEach { point ->
                                    Row(
                                        modifier = Modifier.fillMaxWidth(),
                                        verticalAlignment = Alignment.CenterVertically,
                                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                                    ) {
                                        Text(
                                            text = point.name ?: point.patients.toString(),
                                            fontSize = 11.sp,
                                            fontWeight = FontWeight.Medium,
                                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                                            modifier = Modifier.width(60.dp)
                                        )
                                        Box(
                                            modifier = Modifier
                                                .weight(1f)
                                                .height(18.dp)
                                                .clip(RoundedCornerShape(4.dp))
                                                .background(MaterialTheme.colorScheme.surfaceVariant)
                                        ) {
                                            val fraction = (point.patients.toFloat() / maxCount.toFloat()).coerceIn(0f, 1f)
                                            if (fraction > 0f) {
                                                Box(
                                                    modifier = Modifier
                                                        .fillMaxHeight()
                                                        .fillMaxWidth(fraction)
                                                        .clip(RoundedCornerShape(4.dp))
                                                        .background(MaterialTheme.colorScheme.primary)
                                                )
                                            }
                                        }
                                        Text(
                                            text = "${point.patients}",
                                            fontSize = 12.sp,
                                            fontWeight = FontWeight.Bold,
                                            modifier = Modifier.width(28.dp)
                                        )
                                    }
                                }
                            }
                        } else {
                            Surface(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .padding(vertical = 8.dp),
                                shape = RoundedCornerShape(12.dp),
                                color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.3f)
                            ) {
                                Column(
                                    modifier = Modifier.padding(16.dp),
                                    horizontalAlignment = Alignment.CenterHorizontally,
                                    verticalArrangement = Arrangement.spacedBy(4.dp)
                                ) {
                                    Icon(Icons.Default.TrendingUp, contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.size(28.dp))
                                    Text("No signed visits in this period", fontWeight = FontWeight.SemiBold, fontSize = 13.sp)
                                    Text("Activity appears when signed consultations are completed.", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                }
                            }
                        }
                    }
                }

                // 5. Review Worklist Panel (matches AiInsightsPanel.jsx)
                item {
                    DoctorPanel {
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            Icon(Icons.Default.FactCheck, contentDescription = null, tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(18.dp))
                            Text("Review worklist", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                        }
                        Text(
                            text = "Documents and pending orders returned for your account.",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )

                        // Category Filter Chips
                        val documentAlerts = data.alerts.filter { it.resourceKind == "document" }
                        val orderAlerts = data.alerts.filter { it.resourceKind == "order" }
                        val shownAlerts = when (worklistFilter) {
                            "document" -> documentAlerts
                            "order" -> orderAlerts
                            else -> data.alerts
                        }

                        if (data.alerts.isNotEmpty()) {
                            Row(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .padding(top = 4.dp),
                                horizontalArrangement = Arrangement.spacedBy(6.dp)
                            ) {
                                FilterChip(
                                    selected = worklistFilter == "all",
                                    onClick = { worklistFilter = "all" },
                                    label = { Text("All (${data.alerts.size})", fontSize = 11.sp) }
                                )
                                FilterChip(
                                    selected = worklistFilter == "document",
                                    onClick = { worklistFilter = "document" },
                                    label = { Text("Documents (${documentAlerts.size})", fontSize = 11.sp) }
                                )
                                FilterChip(
                                    selected = worklistFilter == "order",
                                    onClick = { worklistFilter = "order" },
                                    label = { Text("Orders (${orderAlerts.size})", fontSize = 11.sp) }
                                )
                            }
                        }

                        HorizontalDivider(
                            modifier = Modifier.padding(vertical = 4.dp),
                            color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.5f)
                        )

                        if (shownAlerts.isNotEmpty()) {
                            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                                shownAlerts.forEach { alert ->
                                    val isDocument = alert.resourceKind == "document"
                                    Surface(
                                        modifier = Modifier.fillMaxWidth(),
                                        shape = RoundedCornerShape(12.dp),
                                        color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.4f)
                                    ) {
                                        Row(
                                            modifier = Modifier
                                                .fillMaxWidth()
                                                .padding(12.dp),
                                            verticalAlignment = Alignment.CenterVertically,
                                            horizontalArrangement = Arrangement.spacedBy(12.dp)
                                        ) {
                                            Box(
                                                modifier = Modifier
                                                    .size(36.dp)
                                                    .clip(RoundedCornerShape(8.dp))
                                                    .background(
                                                        if (isDocument) MaterialTheme.colorScheme.secondaryContainer
                                                        else MaterialTheme.colorScheme.tertiaryContainer
                                                    ),
                                                contentAlignment = Alignment.Center
                                            ) {
                                                Icon(
                                                    imageVector = if (isDocument) Icons.Default.Science else Icons.AutoMirrored.Filled.Assignment,
                                                    contentDescription = null,
                                                    tint = if (isDocument) MaterialTheme.colorScheme.onSecondaryContainer else MaterialTheme.colorScheme.onTertiaryContainer,
                                                    modifier = Modifier.size(20.dp)
                                                )
                                            }
                                            Column(modifier = Modifier.weight(1f)) {
                                                Row(
                                                    modifier = Modifier.fillMaxWidth(),
                                                    horizontalArrangement = Arrangement.SpaceBetween,
                                                    verticalAlignment = Alignment.CenterVertically
                                                ) {
                                                    Text(
                                                        text = if (isDocument) "Document awaiting review" else "Pending order",
                                                        fontSize = 11.sp,
                                                        fontWeight = FontWeight.Medium,
                                                        color = MaterialTheme.colorScheme.onSurfaceVariant
                                                    )
                                                    alert.time?.let {
                                                        Text(text = it, fontSize = 10.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                                    }
                                                }
                                                Text(
                                                    text = alert.patient ?: "Unknown patient",
                                                    fontWeight = FontWeight.Bold,
                                                    fontSize = 14.sp
                                                )
                                                Text(
                                                    text = alert.message ?: alert.title ?: "Clinical review item",
                                                    fontSize = 12.sp,
                                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                                )
                                            }
                                            FilledTonalButton(
                                                onClick = {
                                                    val patientId = alert.patientId
                                                    val resId = alert.resourceId
                                                    val kind = alert.resourceKind
                                                    if (!patientId.isNullOrBlank() && !resId.isNullOrBlank() && kind != null) {
                                                        onOpenWorklistRecord(patientId, kind, resId)
                                                    } else if (isDocument) {
                                                        onNavigateToDiagnostics()
                                                    } else {
                                                        onNavigateToOrders()
                                                    }
                                                },
                                                contentPadding = PaddingValues(horizontal = 8.dp, vertical = 6.dp),
                                                shape = RoundedCornerShape(8.dp)
                                            ) {
                                                Text(
                                                    text = if (isDocument) "Review" else "Open",
                                                    fontSize = 12.sp,
                                                    fontWeight = FontWeight.SemiBold
                                                )
                                            }
                                        }
                                    }
                                }
                            }
                        } else {
                            Row(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .padding(vertical = 12.dp),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(12.dp)
                            ) {
                                Box(
                                    modifier = Modifier
                                        .size(40.dp)
                                        .clip(RoundedCornerShape(10.dp))
                                        .background(MaterialTheme.colorScheme.surfaceVariant),
                                    contentAlignment = Alignment.Center
                                ) {
                                    Icon(Icons.Default.CheckCircle, contentDescription = null, tint = MaterialTheme.colorScheme.primary)
                                }
                                Column {
                                    Text("Nothing waiting for review", fontWeight = FontWeight.SemiBold, fontSize = 14.sp)
                                    Text("Pending orders and uploaded documents will appear here.", fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                }
                            }
                        }

                        // Worklist Footer Links
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(top = 4.dp),
                            horizontalArrangement = Arrangement.spacedBy(16.dp)
                        ) {
                            TextButton(onClick = onNavigateToOrders) {
                                Text("All orders", fontSize = 12.sp)
                                Spacer(Modifier.width(4.dp))
                                Icon(Icons.AutoMirrored.Filled.ArrowForward, contentDescription = null, modifier = Modifier.size(13.dp))
                            }
                            TextButton(onClick = onNavigateToDiagnostics) {
                                Text("All documents", fontSize = 12.sp)
                                Spacer(Modifier.width(4.dp))
                                Icon(Icons.AutoMirrored.Filled.ArrowForward, contentDescription = null, modifier = Modifier.size(13.dp))
                            }
                        }
                    }
                }

                // Scope description footnote
                data.scope?.let { scopeText ->
                    item {
                        Text(
                            text = scopeText,
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.padding(horizontal = 4.dp)
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun DashboardMetricCard(
    title: String,
    value: String,
    description: String,
    icon: ImageVector,
    badgeBackgroundColor: Color,
    badgeIconColor: Color,
    onClick: () -> Unit,
    modifier: Modifier = Modifier
) {
    ElevatedCard(
        onClick = onClick,
        modifier = modifier.fillMaxWidth(),
        shape = RoundedCornerShape(18.dp),
        colors = CardDefaults.elevatedCardColors(containerColor = MaterialTheme.colorScheme.surface),
        elevation = CardDefaults.elevatedCardElevation(defaultElevation = 1.dp)
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.Top
            ) {
                Text(
                    text = title,
                    style = MaterialTheme.typography.titleSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    fontWeight = FontWeight.Medium,
                    maxLines = 2,
                    modifier = Modifier
                        .weight(1f)
                        .padding(end = 6.dp)
                )
                Surface(
                    modifier = Modifier.size(36.dp),
                    shape = RoundedCornerShape(10.dp),
                    color = badgeBackgroundColor
                ) {
                    Box(contentAlignment = Alignment.Center) {
                        Icon(
                            imageVector = icon,
                            contentDescription = null,
                            tint = badgeIconColor,
                            modifier = Modifier.size(18.dp)
                        )
                    }
                }
            }
            Text(
                text = value,
                style = MaterialTheme.typography.headlineMedium,
                fontWeight = FontWeight.Bold
            )
            Text(
                text = description,
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                maxLines = 2,
                lineHeight = 16.sp
            )
        }
    }
}

@Composable
internal fun NotificationDropdownContent(
    notifPage: NativePageState<NotificationItem>,
    marking: Boolean,
    filter: String,
    onFilterChange: (String) -> Unit,
    onRefresh: () -> Unit,
    onMarkRead: (String) -> Unit,
    onMarkAllRead: () -> Unit,
    onOpenItem: (NotificationItem) -> Unit,
    onClose: () -> Unit,
    onOpenAll: () -> Unit = {},
    role: String = "Doctor"
) {
    val unreadCount = notifPage.items.count { !it.read }
    val filteredItems = remember(notifPage.items, filter) {
        if (filter == "unread") notifPage.items.filter { !it.read }
        else notifPage.items
    }

    Column(
        modifier = Modifier
            .fillMaxWidth()
            .padding(vertical = 4.dp),
        verticalArrangement = Arrangement.spacedBy(4.dp)
    ) {
        // 1. Header Row
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 14.dp, vertical = 6.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(10.dp)
            ) {
                Surface(
                    shape = RoundedCornerShape(10.dp),
                    color = MaterialTheme.colorScheme.primaryContainer.copy(alpha = 0.6f),
                    modifier = Modifier.size(32.dp)
                ) {
                    Box(contentAlignment = Alignment.Center) {
                        Icon(
                            imageVector = Icons.Default.Notifications,
                            contentDescription = null,
                            tint = MaterialTheme.colorScheme.primary,
                            modifier = Modifier.size(18.dp)
                        )
                    }
                }
                Column {
                    Text(
                        text = "Notifications",
                        fontWeight = FontWeight.Bold,
                        style = MaterialTheme.typography.titleMedium
                    )
                    Text(
                        text = if (notifPage.busy) "Checking for updates…"
                               else if (unreadCount > 0) "$unreadCount unread ${if (unreadCount == 1) "update" else "updates"}"
                               else "You're all caught up",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }
            IconButton(
                onClick = onClose,
                modifier = Modifier.size(28.dp)
            ) {
                Icon(Icons.Default.Close, contentDescription = "Close notifications", modifier = Modifier.size(16.dp))
            }
        }

        // 2. Filter Pills & Refresh Action
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 14.dp, vertical = 2.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                FilterChip(
                    selected = filter == "all",
                    onClick = { onFilterChange("all") },
                    label = { Text("All", fontSize = 11.sp) }
                )
                FilterChip(
                    selected = filter == "unread",
                    onClick = { onFilterChange("unread") },
                    label = {
                        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                            Text("Unread", fontSize = 11.sp)
                            if (unreadCount > 0) {
                                Surface(
                                    shape = CircleShape,
                                    color = MaterialTheme.colorScheme.primary,
                                    modifier = Modifier.padding(start = 2.dp)
                                ) {
                                    Text(
                                        text = unreadCount.toString(),
                                        color = MaterialTheme.colorScheme.onPrimary,
                                        fontSize = 9.sp,
                                        fontWeight = FontWeight.Bold,
                                        modifier = Modifier.padding(horizontal = 4.dp, vertical = 1.dp)
                                    )
                                }
                            }
                        }
                    }
                )
            }
            IconButton(
                onClick = onRefresh,
                enabled = !notifPage.busy && !marking,
                modifier = Modifier.size(32.dp)
            ) {
                Icon(
                    imageVector = Icons.Default.Refresh,
                    contentDescription = "Refresh notifications",
                    modifier = Modifier.size(16.dp)
                )
            }
        }

        HorizontalDivider(modifier = Modifier.padding(vertical = 4.dp))

        // Progress bar if refreshing
        if (notifPage.busy || marking) {
            LinearProgressIndicator(modifier = Modifier.fillMaxWidth().height(2.dp))
        }

        // 3. Notification Items List
        if (notifPage.busy && notifPage.items.isEmpty()) {
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(24.dp),
                contentAlignment = Alignment.Center
            ) {
                Text("Loading notifications…", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        } else if (filteredItems.isEmpty()) {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 20.dp, vertical = 16.dp),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(4.dp)
            ) {
                Icon(
                    imageVector = Icons.Default.NotificationsOff,
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.size(28.dp)
                )
                Text(
                    text = if (filter == "unread") "No unread notifications" else "No notifications yet",
                    fontWeight = FontWeight.SemiBold,
                    fontSize = 12.sp
                )
                Text(
                    text = if (filter == "unread") "You've seen every update." else "System and document updates will appear here.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
        } else {
            // Take up to 8 loaded items so it stays responsive
            filteredItems.take(8).forEach { item ->
                val hasDestination = notificationDestination(item, role) != null

                Surface(
                    shape = RoundedCornerShape(8.dp),
                    color = if (!item.read) MaterialTheme.colorScheme.primaryContainer.copy(alpha = 0.25f)
                            else MaterialTheme.colorScheme.surface,
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = 8.dp, vertical = 2.dp)
                ) {
                    Column(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clickable {
                                if (hasDestination) onOpenItem(item)
                                else if (!item.read && item.id != null) onMarkRead(item.id)
                            }
                            .padding(8.dp),
                        verticalArrangement = Arrangement.spacedBy(3.dp)
                    ) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Row(
                                modifier = Modifier.weight(1f),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(6.dp)
                            ) {
                                if (!item.read) {
                                    Box(
                                        modifier = Modifier
                                            .size(6.dp)
                                            .clip(CircleShape)
                                            .background(MaterialTheme.colorScheme.primary)
                                    )
                                }
                                Text(
                                    text = item.title ?: "Notification",
                                    fontWeight = if (item.read) FontWeight.Normal else FontWeight.Bold,
                                    fontSize = 12.sp,
                                    maxLines = 1,
                                    overflow = TextOverflow.Ellipsis
                                )
                            }
                            item.timestamp?.take(10)?.let { timeStr ->
                                Text(
                                    text = timeStr,
                                    style = MaterialTheme.typography.labelSmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            }
                        }

                        item.message?.let { msg ->
                            Text(
                                text = msg,
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                                maxLines = 3,
                                overflow = TextOverflow.Ellipsis
                            )
                        }

                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.End,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            if (!item.read && item.id != null) {
                                TextButton(
                                    onClick = { onMarkRead(item.id) },
                                    enabled = !marking,
                                    contentPadding = PaddingValues(horizontal = 6.dp, vertical = 0.dp)
                                ) {
                                    Icon(Icons.Default.Check, contentDescription = null, modifier = Modifier.size(12.dp))
                                    Spacer(Modifier.width(2.dp))
                                    Text("Mark read", fontSize = 10.sp)
                                }
                            }
                            if (hasDestination) {
                                TextButton(
                                    onClick = { onOpenItem(item) },
                                    enabled = !marking,
                                    contentPadding = PaddingValues(horizontal = 6.dp, vertical = 0.dp)
                                ) {
                                    Text("Open update", fontSize = 10.sp, fontWeight = FontWeight.SemiBold)
                                    Spacer(Modifier.width(2.dp))
                                    Icon(Icons.AutoMirrored.Filled.ArrowForward, contentDescription = null, modifier = Modifier.size(12.dp))
                                }
                            }
                        }
                    }
                }
            }
        }

        HorizontalDivider(modifier = Modifier.padding(vertical = 4.dp))

        // 4. Footer Actions
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 12.dp, vertical = 2.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text(
                text = "${notifPage.items.size} loaded",
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )

            Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                if (unreadCount > 0) {
                    TextButton(
                        onClick = onMarkAllRead,
                        enabled = !marking && !notifPage.busy,
                        contentPadding = PaddingValues(horizontal = 6.dp, vertical = 0.dp)
                    ) {
                        Icon(Icons.Default.DoneAll, contentDescription = null, modifier = Modifier.size(13.dp))
                        Spacer(Modifier.width(3.dp))
                        Text("Mark all read", fontSize = 10.sp)
                    }
                }
                TextButton(
                    onClick = onOpenAll,
                    contentPadding = PaddingValues(horizontal = 6.dp, vertical = 0.dp)
                ) {
                    Text("Full view", fontSize = 10.sp)
                }
            }
        }
    }
}
