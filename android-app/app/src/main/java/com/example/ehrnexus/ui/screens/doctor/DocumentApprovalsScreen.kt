package com.example.ehrnexus.ui.screens.doctor

import com.example.ehrnexus.ui.theme.Tone

import android.net.Uri
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Undo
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
import com.example.ehrnexus.data.model.*
import com.example.ehrnexus.ui.components.*
import com.example.ehrnexus.ui.state.DoctorApprovalQueueState
import com.example.ehrnexus.ui.state.DoctorApprovalState

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DocumentApprovalsScreen(
    onBack: () -> Unit = {},
    onReauthenticate: () -> Unit = {}
) {
    val store = doctorStore() ?: return
    val context = LocalContext.current
    val model = doctorModel(store, "document-approval-queue") {
        DoctorApprovalQueueState(store, RetrofitClient.getInstance(context).getApiService())
    }
    if (!model.current()) return

    val page by model.pager.pages.collectAsState()
    var selectedActionTarget by remember { mutableStateOf<Pair<String, String>?>(null) } // Pair(id, action: "finalize" | "approve" | "return" | "decline" | "history")

    LaunchedEffect(model) { model.start() }
    DoctorReadLifecycle(model, { model.pause() }, { model.refresh() })

    // Normalize requests
    val presentedList = remember(page.items) {
        page.items.map { DocumentApprovalPresentation.presentRequest(it) }
    }

    val metrics = remember(presentedList) {
        DocumentApprovalPresentation.queueMetrics(presentedList)
    }

    val filteredList = remember(presentedList, model.search, model.status, model.overdueOnly) {
        DocumentApprovalPresentation.filterRequests(
            rows = presentedList,
            search = model.search,
            statusFilter = if (model.status == "all") "All" else model.status,
            overdueOnly = model.overdueOnly
        )
    }

    Scaffold(
        topBar = {
            NativeAppBar(
                title = "Document approvals",
                onBack = onBack,
                onRefresh = { model.refresh() }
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
                    eyebrow = "Clinical review",
                    title = "Document approvals",
                    description = "Review assigned documents, verify source records, and sign the final version.",
                    icon = Icons.Default.FactCheck
                )
            }

            // Metrics Cards (2 at the top, 2 below - matching dashboard style)
            item {
                Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(12.dp)
                    ) {
                        ApprovalMetricCard(
                            title = "Open requests",
                            count = metrics.openCount.toString(),
                            note = "Awaiting completion",
                            icon = Icons.Default.Inbox,
                            badgeBackgroundColor = Tone.infoContainer,
                            badgeIconColor = Tone.accent,
                            modifier = Modifier.weight(1f)
                        )
                        ApprovalMetricCard(
                            title = "Overdue",
                            count = metrics.overdueCount.toString(),
                            note = if (metrics.overdueCount > 0) "Needs attention" else "No overdue requests",
                            icon = Icons.Default.Schedule,
                            badgeBackgroundColor = if (metrics.overdueCount > 0) Tone.sunken else Tone.sunken,
                            badgeIconColor = if (metrics.overdueCount > 0) Tone.muted else Tone.muted,
                            modifier = Modifier.weight(1f)
                        )
                    }
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(12.dp)
                    ) {
                        ApprovalMetricCard(
                            title = "Released",
                            count = metrics.releasedCount.toString(),
                            note = "Available to patients",
                            icon = Icons.Default.CheckCircle,
                            badgeBackgroundColor = Tone.successContainer,
                            badgeIconColor = Tone.success,
                            modifier = Modifier.weight(1f)
                        )
                        ApprovalMetricCard(
                            title = "Average turnaround",
                            count = metrics.averageTurnaroundText,
                            note = "From submission to completion",
                            icon = Icons.Default.Timer,
                            badgeBackgroundColor = Tone.violetContainer,
                            badgeIconColor = Tone.violet,
                            modifier = Modifier.weight(1f)
                        )
                    }
                }
            }

            // Filters & Controls Card
            item {
                DoctorCard(Modifier.fillMaxWidth()) {
                    Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Row(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalAlignment = Alignment.CenterVertically) {
                                Text("Assigned requests", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                                Badge(containerColor = MaterialTheme.colorScheme.surfaceVariant) {
                                    Text("${filteredList.size}", fontSize = 11.sp, fontWeight = FontWeight.Bold, modifier = Modifier.padding(horizontal = 4.dp))
                                }
                            }
                            Text(
                                text = if (metrics.overdueCount > 0) "Overdue appear first" else "Select a request",
                                fontSize = 11.sp,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }

                        // Search Bar
                        OutlinedTextField(
                            value = model.search,
                            onValueChange = { model.search = it },
                            placeholder = { Text("Search patient, document or reason...", fontSize = 13.sp) },
                            leadingIcon = { Icon(Icons.Default.Search, contentDescription = null, modifier = Modifier.size(18.dp)) },
                            singleLine = true,
                            modifier = Modifier.fillMaxWidth(),
                            shape = RoundedCornerShape(10.dp)
                        )

                        // Status Filter & Overdue Toggle
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.spacedBy(8.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            var statusMenuOpen by remember { mutableStateOf(false) }
                            Box(modifier = Modifier.weight(1f)) {
                                OutlinedButton(
                                    onClick = { statusMenuOpen = true },
                                    shape = RoundedCornerShape(10.dp),
                                    modifier = Modifier.fillMaxWidth().height(44.dp)
                                ) {
                                    Text(
                                        text = if (model.status == "all" || model.status == "All") "All statuses" else DocumentApprovalPresentation.statusLabel(model.status),
                                        fontSize = 12.sp,
                                        maxLines = 1,
                                        overflow = TextOverflow.Ellipsis
                                    )
                                    Icon(Icons.Default.ArrowDropDown, contentDescription = null)
                                }
                                DropdownMenu(
                                    expanded = statusMenuOpen,
                                    onDismissRequest = { statusMenuOpen = false }
                                ) {
                                    DocumentApprovalPresentation.allStatuses.forEach { st ->
                                        DropdownMenuItem(
                                            text = { Text(if (st == "All") "All statuses" else DocumentApprovalPresentation.statusLabel(st)) },
                                            onClick = {
                                                model.status = if (st == "All") "all" else st
                                                model.refresh()
                                                statusMenuOpen = false
                                            }
                                        )
                                    }
                                }
                            }

                            // Overdue Only Toggle
                            FilterChip(
                                selected = model.overdueOnly,
                                onClick = { model.overdueOnly = !model.overdueOnly },
                                label = { Text("Overdue only", fontSize = 11.sp) },
                                leadingIcon = {
                                    Icon(Icons.Default.Schedule, contentDescription = null, modifier = Modifier.size(14.dp))
                                },
                                shape = RoundedCornerShape(10.dp),
                                modifier = Modifier.height(44.dp)
                            )
                        }

                        // Clear filters action
                        if (model.search.isNotBlank() || model.status != "all" || model.overdueOnly) {
                            TextButton(
                                onClick = { model.clearFilters() },
                                modifier = Modifier.align(Alignment.End),
                                contentPadding = PaddingValues(0.dp)
                            ) {
                                Icon(Icons.Default.Close, contentDescription = null, modifier = Modifier.size(14.dp))
                                Spacer(Modifier.width(4.dp))
                                Text("Clear filters", fontSize = 12.sp)
                            }
                        }
                    }
                }
            }

            // Requests Queue List
            if (filteredList.isEmpty()) {
                item {
                    DoctorCard(Modifier.fillMaxWidth()) {
                        Column(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(28.dp),
                            horizontalAlignment = Alignment.CenterHorizontally,
                            verticalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            Icon(Icons.Default.Inbox, contentDescription = null, modifier = Modifier.size(36.dp), tint = MaterialTheme.colorScheme.primary)
                            Text(
                                if (model.search.isNotBlank() || model.status != "all" || model.overdueOnly) "No matching requests" else "No assigned document requests",
                                fontWeight = FontWeight.Bold
                            )
                            Text(
                                if (model.search.isNotBlank() || model.status != "all" || model.overdueOnly) "Try another search term or clear filters." else "Requests assigned to you will appear here.",
                                fontSize = 12.sp,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                            if (model.search.isNotBlank() || model.status != "all" || model.overdueOnly) {
                                Button(onClick = { model.clearFilters() }, modifier = Modifier.padding(top = 8.dp)) {
                                    Text("Clear filters")
                                }
                            }
                        }
                    }
                }
            } else {
                items(filteredList, key = { it.id }) { row ->
                    DoctorApprovalRequestCard(
                        row = row,
                        onAction = { action ->
                            selectedActionTarget = Pair(row.id, action)
                        }
                    )
                }
            }

            // Continuation & Loaded Record Info
            item {
                DoctorCard(Modifier.fillMaxWidth()) {
                    Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        Text(
                            text = "Showing ${filteredList.size} of ${presentedList.size} loaded requests. ${if (page.hasMore) "More records available on server." else "All records loaded."}",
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
                                    Text("Loading requests...")
                                } else {
                                    Text(if (page.error != null) "Retry page" else "Load more requests")
                                }
                            }
                        }
                        Text(
                            text = "An assigned Doctor approves or returns a request. Clinic staff release the approved version afterward.",
                            fontSize = 11.sp,
                            color = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.8f)
                        )
                    }
                }
            }
        }
    }

    // Doctor Action & Review Dialog
    selectedActionTarget?.let { (id, action) ->
        DoctorRequestActionDialog(
            id = id,
            initialAction = action,
            onReauthenticate = onReauthenticate,
            onClose = { mutated ->
                selectedActionTarget = null
                if (mutated) {
                    model.refresh()
                }
            }
        )
    }
}

@Composable
private fun ApprovalMetricCard(
    title: String,
    count: String,
    note: String,
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    badgeBackgroundColor: Color,
    badgeIconColor: Color,
    modifier: Modifier = Modifier
) {
    ElevatedCard(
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
                text = count,
                style = MaterialTheme.typography.headlineMedium,
                fontWeight = FontWeight.Bold
            )
            Text(
                text = note,
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                maxLines = 2,
                lineHeight = 16.sp
            )
        }
    }
}

@Composable
private fun DoctorApprovalRequestCard(
    row: PresentedDocumentRequest,
    onAction: (String) -> Unit
) {
    val actions = remember(row) {
        DocumentApprovalPresentation.actionsFor(row)
    }

    DoctorCard(
        modifier = Modifier
            .fillMaxWidth()
            .then(
                if (row.isOverdue) Modifier.border(1.dp, Tone.muted, RoundedCornerShape(12.dp))
                else Modifier
            )
    ) {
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
                        text = row.patient,
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.Bold,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                    Text(
                        text = row.type,
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.primary,
                        fontWeight = FontWeight.SemiBold
                    )
                }
                ApprovalStatusChip(row.status, row.statusLabel)
            }

            if (!row.assignedDoctorName.isNullOrBlank()) {
                Text(
                    text = "Reviewer: ${row.assignedDoctorName}",
                    fontSize = 12.sp,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }

            // Submitted & Due Date Row
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = "Submitted: ${row.date ?: "Date not recorded"}",
                    fontSize = 12.sp,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                    Text(
                        text = "Target: ${row.formattedDueDate ?: "Not set"}",
                        fontSize = 12.sp,
                        fontWeight = if (row.isOverdue) FontWeight.Bold else FontWeight.Normal,
                        color = if (row.isOverdue) Tone.muted else MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    if (row.isOverdue) {
                        Surface(
                            color = Tone.sunken,
                            shape = RoundedCornerShape(4.dp)
                        ) {
                            Text("Overdue", color = Tone.ink, fontSize = 10.sp, fontWeight = FontWeight.Bold, modifier = Modifier.padding(horizontal = 4.dp, vertical = 2.dp))
                        }
                    }
                }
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

            // Actions Row
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(top = 4.dp),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                // Primary Action
                val primaryAction = actions.firstOrNull { it.isPrimary }
                if (primaryAction != null) {
                    Button(
                        onClick = { onAction(primaryAction.action) },
                        modifier = Modifier.weight(1f)
                    ) {
                        Text(primaryAction.label, fontSize = 12.sp)
                    }
                }

                // Secondary / History Actions Dropdown or Menu
                var menuOpen by remember { mutableStateOf(false) }
                val secondaryActions = actions.filter { !it.isPrimary }

                if (secondaryActions.size == 1) {
                    OutlinedButton(
                        onClick = { onAction(secondaryActions.first().action) },
                        modifier = if (primaryAction != null) Modifier.wrapContentWidth() else Modifier.fillMaxWidth()
                    ) {
                        Text(secondaryActions.first().label, fontSize = 12.sp)
                    }
                } else if (secondaryActions.size > 1) {
                    Box {
                        OutlinedButton(
                            onClick = { menuOpen = true },
                            modifier = if (primaryAction != null) Modifier.wrapContentWidth() else Modifier.fillMaxWidth()
                        ) {
                            Text("Actions", fontSize = 12.sp)
                            Icon(Icons.Default.ArrowDropDown, contentDescription = null)
                        }
                        DropdownMenu(
                            expanded = menuOpen,
                            onDismissRequest = { menuOpen = false }
                        ) {
                            secondaryActions.forEach { act ->
                                DropdownMenuItem(
                                    text = {
                                        Text(
                                            act.label,
                                            color = if (act.isDanger) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.onSurface
                                        )
                                    },
                                    onClick = {
                                        menuOpen = false
                                        onAction(act.action)
                                    }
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
fun ApprovalStatusChip(rawStatus: String, label: String) {
    val (bg, fg) = when (rawStatus) {
        "Pending Review", "Pending" -> Tone.sunken to Tone.ink
        "Processing" -> Tone.infoContainer to Tone.info
        "Awaiting Doctor Approval" -> Tone.violetContainer to Tone.violet
        "Approved" -> Tone.tealContainer to Tone.teal
        "Released" -> Tone.successContainer to Tone.success
        "Declined" -> Tone.problemContainer to Tone.problem
        else -> Tone.sunken to Tone.muted
    }

    Surface(
        color = bg,
        shape = RoundedCornerShape(12.dp)
    ) {
        Text(
            text = label,
            color = fg,
            fontSize = 11.sp,
            fontWeight = FontWeight.Bold,
            modifier = Modifier.padding(horizontal = 8.dp, vertical = 3.dp)
        )
    }
}

@Composable
private fun DoctorRequestActionDialog(
    id: String,
    initialAction: String,
    onReauthenticate: () -> Unit,
    onClose: (mutated: Boolean) -> Unit
) {
    val store = doctorStore() ?: return
    val context = LocalContext.current
    val model = doctorModel(store, "document-approval:$id") {
        DoctorApprovalState(store, RetrofitClient.getInstance(context).getApiService(), context.applicationContext, id)
    }
    if (!model.current()) return

    var currentAction by remember { mutableStateOf(initialAction) }
    var mutated by remember { mutableStateOf(false) }
    var previewDoc by remember { mutableStateOf<Triple<String, String, String>?>(null) }
    var selectedPdfUri by remember { mutableStateOf<Uri?>(null) }
    val pdfPicker = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        selectedPdfUri = uri
    }

    LaunchedEffect(model.message) {
        if (model.message?.contains("confirmed by the server") == true) {
            mutated = true
        }
    }

    BackHandler(enabled = !model.busy) {
        onClose(mutated)
    }

    LaunchedEffect(selectedPdfUri, model.ready, model.busy) {
        val uri = selectedPdfUri
        if (uri != null && model.ready && !model.busy) {
            selectedPdfUri = null
            model.choosePdf(uri)
        }
    }

    LaunchedEffect(model) { model.load() }
    DoctorReadLifecycle(model, { model.pause() }, { model.load() })

    val row = model.row
    val pres = remember(row) {
        row?.let { DocumentApprovalPresentation.presentRequest(it) }
    }

    Dialog(
        onDismissRequest = { if (!model.busy) onClose(mutated) },
        properties = DialogProperties(usePlatformDefaultWidth = false)
    ) {
        Surface(
            modifier = Modifier.fillMaxSize(),
            color = MaterialTheme.colorScheme.surface
        ) {
            Scaffold(
                topBar = {
                    NativeAppBar(
                        title = when (currentAction) {
                            "finalize" -> "Review & sign draft"
                            "approve" -> "Review & approve signed PDF"
                            "return" -> "Return for changes"
                            "decline" -> "Decline request"
                            "history" -> "Request status history"
                            else -> "Document review"
                        },
                        onBack = { if (!model.busy) onClose(mutated) }
                    )
                }
            ) { pad ->
                Column(
                    modifier = Modifier
                        .fillMaxSize()
                        .padding(pad)
                        .padding(16.dp)
                        .verticalScroll(rememberScrollState()),
                    verticalArrangement = Arrangement.spacedBy(14.dp)
                ) {
                    // Header / Summary Card
                    if (pres != null) {
                        DoctorCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                    Text(pres.patient, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                                    ApprovalStatusChip(pres.status, pres.statusLabel)
                                }
                                Text("${pres.type} · ${pres.reason ?: "No reason provided"}", fontSize = 12.sp)
                                if (pres.dueDate != null) {
                                    Text("Target date: ${pres.formattedDueDate} ${if (pres.isOverdue) "(Overdue)" else ""}", fontSize = 12.sp, color = if (pres.isOverdue) Tone.muted else MaterialTheme.colorScheme.onSurfaceVariant)
                                }
                            }
                        }
                    }

                    // Error & Conflict Handling
                    if (!model.message.isNullOrBlank()) {
                        DoctorCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(12.dp)) {
                                Text(model.message.orEmpty(), fontSize = 12.sp)
                                Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.padding(top = 6.dp)) {
                                    OutlinedButton(onClick = { model.load() }, enabled = !model.busy) {
                                        Text("Reload request", fontSize = 12.sp)
                                    }
                                    TextButton(onClick = onReauthenticate, enabled = !model.busy) {
                                        Text("Re-authenticate", fontSize = 12.sp)
                                    }
                                }
                            }
                        }
                    }

                    // Retained Action Notice
                    model.pending?.let { pending ->
                        DoctorCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                Text("Retained Action: ${pending.text("kind")}", fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.primary)
                                Text("An unconfirmed action is retained. Check server state or retry before creating another action.", fontSize = 12.sp)
                                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    Button(onClick = { model.check() }, enabled = !model.busy) {
                                        Text("Check server")
                                    }
                                    OutlinedButton(onClick = { model.retry() }, enabled = !model.busy) {
                                        Text("Retry exact action")
                                    }
                                    TextButton(onClick = { model.acknowledgeChanged() }, enabled = !model.busy) {
                                        Text("Acknowledge changed")
                                    }
                                }
                            }
                        }
                    }

                    // Action Specific Body
                    when (currentAction) {
                        "finalize" -> {
                            DoctorCard(Modifier.fillMaxWidth()) {
                                Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                                    Text("Generated Draft Sign-off", fontWeight = FontWeight.Bold, style = MaterialTheme.typography.titleSmall)
                                    val draftUrl = row?.text("draftFileUrl")
                                    val draftDigest = row?.text("draftDigest")
                                    if (!draftUrl.isNullOrBlank() && !draftDigest.isNullOrBlank()) {
                                        Button(
                                            onClick = { previewDoc = Triple("approval-draft", id, draftDigest) },
                                            modifier = Modifier.fillMaxWidth()
                                        ) {
                                            Icon(Icons.Default.Visibility, contentDescription = null, modifier = Modifier.size(16.dp))
                                            Spacer(Modifier.width(6.dp))
                                            Text("Open draft for clinical review")
                                        }
                                    }

                                    if (model.isReferral) {
                                        OutlinedTextField(
                                            value = model.referredSpecialty,
                                            onValueChange = { model.referredSpecialty = it.take(150); model.acknowledged = false },
                                            label = { Text("Referred specialty (required)") },
                                            placeholder = { Text("e.g. Pediatrics, Cardiology") },
                                            singleLine = true,
                                            modifier = Modifier.fillMaxWidth()
                                        )
                                        OutlinedTextField(
                                            value = model.referredDoctor,
                                            onValueChange = { model.referredDoctor = it.take(150); model.acknowledged = false },
                                            label = { Text("Referred doctor (optional)") },
                                            singleLine = true,
                                            modifier = Modifier.fillMaxWidth()
                                        )
                                    }
                                    OutlinedTextField(
                                        value = model.statement,
                                        onValueChange = {
                                            model.statement = it
                                            model.acknowledged = false
                                        },
                                        label = { Text(if (model.isReferral) "Remarks (optional, max 6,000 chars)" else "Clinician statement (max 6,000 chars)") },
                                        placeholder = { Text(if (model.isReferral) "Anything the receiving doctor should know." else "Enter the certification wording, dates and instructions clinically confirmed.") },
                                        minLines = 4,
                                        maxLines = 8,
                                        modifier = Modifier.fillMaxWidth()
                                    )

                                    Row(
                                        verticalAlignment = Alignment.CenterVertically,
                                        modifier = Modifier
                                            .fillMaxWidth()
                                            .clip(RoundedCornerShape(8.dp))
                                            .clickable { model.acknowledged = !model.acknowledged }
                                            .padding(4.dp)
                                    ) {
                                        Checkbox(
                                            checked = model.acknowledged,
                                            onCheckedChange = { model.acknowledged = it },
                                            enabled = model.actionable && model.viewedDigest == draftDigest
                                        )
                                        Spacer(Modifier.width(4.dp))
                                        Text(
                                            "I reviewed the draft and source record, confirm this statement, and authorize applying my saved signature to the final PDF.",
                                            fontSize = 12.sp
                                        )
                                    }

                                    Button(
                                        onClick = { model.actOnRequest("finalize") },
                                        enabled = model.actionable && model.acknowledged && model.statement.length <= 6000 && (if (model.isReferral) model.referredSpecialty.isNotBlank() else model.statement.trim().isNotEmpty()),
                                        modifier = Modifier.fillMaxWidth()
                                    ) {
                                        Text(if (model.busy) "Signing..." else "Sign and approve final document")
                                    }
                                }
                            }
                        }

                        "approve" -> {
                            DoctorCard(Modifier.fillMaxWidth()) {
                                Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                                    Text("Signed PDF Approval", fontWeight = FontWeight.Bold, style = MaterialTheme.typography.titleSmall)
                                    val draftUrl = row?.text("draftFileUrl") ?: row?.text("finalFileUrl")
                                    if (!draftUrl.isNullOrBlank()) {
                                        OutlinedButton(
                                            onClick = { previewDoc = Triple("approval-draft", id, row?.text("draftDigest").orEmpty()) },
                                            modifier = Modifier.fillMaxWidth()
                                        ) {
                                            Text("Open prepared document for review")
                                        }
                                    }

                                    if (model.upload == null) {
                                        Button(
                                            onClick = { pdfPicker.launch(arrayOf("application/pdf")) },
                                            enabled = model.actionable && model.sourceCurrent,
                                            modifier = Modifier.fillMaxWidth()
                                        ) {
                                            Icon(Icons.Default.UploadFile, contentDescription = null, modifier = Modifier.size(16.dp))
                                            Spacer(Modifier.width(6.dp))
                                            Text("Choose signed final PDF")
                                        }
                                    } else {
                                        val upload = model.upload
                                        Text("Signed PDF selected (SHA-256: ${upload?.text("sha256")?.take(12)}...)", fontSize = 12.sp)
                                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                            OutlinedButton(onClick = { model.uploadPdf() }, enabled = !model.busy) {
                                                Text("Upload PDF")
                                            }
                                            OutlinedButton(onClick = { model.checkScan() }, enabled = !model.busy) {
                                                Text("Check scan")
                                            }
                                        }

                                        val scan = model.scan
                                        if (scan != null) {
                                            Text("Scan state: ${scan.text("scanState")}", fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
                                        }

                                        val receipt = upload?.getAsJsonObject("receipt")
                                        val filename = receipt?.text("filename")
                                        if (filename != null && scan?.text("scanState") == "clean") {
                                            Button(
                                                onClick = { previewDoc = Triple("approval-upload", filename, upload.text("sha256").orEmpty()) },
                                                modifier = Modifier.fillMaxWidth()
                                            ) {
                                                Text("Review cleared signed final PDF")
                                            }
                                        }
                                    }

                                    OutlinedTextField(
                                        value = model.reason,
                                        onValueChange = { model.reason = it },
                                        label = { Text("Review note (optional, max 3,000 chars)") },
                                        maxLines = 3,
                                        modifier = Modifier.fillMaxWidth()
                                    )

                                    Row(
                                        verticalAlignment = Alignment.CenterVertically,
                                        modifier = Modifier
                                            .fillMaxWidth()
                                            .clip(RoundedCornerShape(8.dp))
                                            .clickable { model.acknowledged = !model.acknowledged }
                                            .padding(4.dp)
                                    ) {
                                        Checkbox(
                                            checked = model.acknowledged,
                                            onCheckedChange = { model.acknowledged = it },
                                            enabled = model.actionable && model.scan?.text("scanState") == "clean" && model.viewedSignedDigest == model.upload?.text("sha256")
                                        )
                                        Spacer(Modifier.width(4.dp))
                                        Text(
                                            "I reviewed and signed this exact final document and approve it for release.",
                                            fontSize = 12.sp
                                        )
                                    }

                                    Button(
                                        onClick = { model.actOnRequest("approve") },
                                        enabled = model.actionable && model.sourceCurrent && model.acknowledged && model.scan?.text("scanState") == "clean" && model.viewedSignedDigest == model.upload?.text("sha256"),
                                        modifier = Modifier.fillMaxWidth()
                                    ) {
                                        Text(if (model.busy) "Approving..." else "Approve signed PDF")
                                    }
                                }
                            }
                        }

                        "return" -> {
                            DoctorCard(Modifier.fillMaxWidth()) {
                                Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                                    Text("Return for changes", fontWeight = FontWeight.Bold, style = MaterialTheme.typography.titleSmall)
                                    Text("Specify what changes or corrections are needed before doctor approval.", fontSize = 12.sp)

                                    OutlinedTextField(
                                        value = model.reason,
                                        onValueChange = { model.reason = it },
                                        label = { Text("Changes required (required, max 3,000 chars)") },
                                        minLines = 3,
                                        maxLines = 6,
                                        modifier = Modifier.fillMaxWidth()
                                    )

                                    Button(
                                        onClick = { model.actOnRequest("return") },
                                        enabled = model.actionable && model.reason.trim().isNotEmpty() && model.reason.length <= 3000,
                                        colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.primary),
                                        modifier = Modifier.fillMaxWidth()
                                    ) {
                                        Text(if (model.busy) "Returning..." else "Return to front desk")
                                    }
                                }
                            }
                        }

                        "decline" -> {
                            DoctorCard(Modifier.fillMaxWidth()) {
                                Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                                    Text("Decline document request", fontWeight = FontWeight.Bold, style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.error)
                                    Text("This closes the request. The Patient will be able to see the decline reason in the patient portal.", fontSize = 12.sp)

                                    OutlinedTextField(
                                        value = model.reason,
                                        onValueChange = { model.reason = it },
                                        label = { Text("Decline reason (required, max 3,000 chars)") },
                                        minLines = 3,
                                        maxLines = 6,
                                        modifier = Modifier.fillMaxWidth()
                                    )

                                    Button(
                                        onClick = { model.actOnRequest("decline") },
                                        enabled = model.actionable && model.reason.trim().isNotEmpty() && model.reason.length <= 3000,
                                        colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.error),
                                        modifier = Modifier.fillMaxWidth()
                                    ) {
                                        Text(if (model.busy) "Declining..." else "Confirm decline")
                                    }
                                }
                            }
                        }
                    }

                    // Request History Section
                    if (pres != null) {
                        DoctorCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                Text("Request status history", style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)

                                if (!pres.formattedDueDate.isNullOrBlank()) {
                                    Row(
                                        modifier = Modifier.fillMaxWidth(),
                                        horizontalArrangement = Arrangement.SpaceBetween,
                                        verticalAlignment = Alignment.CenterVertically
                                    ) {
                                        Text("Target date: ${pres.formattedDueDate}", fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                        if (pres.isOverdue) {
                                            Surface(color = Tone.sunken, shape = RoundedCornerShape(4.dp)) {
                                                Text("Overdue", color = Tone.ink, fontSize = 10.sp, fontWeight = FontWeight.Bold, modifier = Modifier.padding(horizontal = 4.dp, vertical = 2.dp))
                                            }
                                        }
                                    }
                                }

                                val declineReason = row?.text("declineReason")
                                if (!declineReason.isNullOrBlank()) {
                                    Surface(
                                        color = Tone.problemContainer,
                                        shape = RoundedCornerShape(8.dp),
                                        modifier = Modifier.fillMaxWidth()
                                    ) {
                                        Text("Decline reason: $declineReason", color = Tone.problem, fontSize = 12.sp, modifier = Modifier.padding(10.dp))
                                    }
                                }

                                val approvalObj = row?.getAsJsonObject("approval")
                                if (approvalObj != null) {
                                    val doctorName = approvalObj.text("doctorName") ?: "Doctor"
                                    Surface(
                                        color = Tone.successContainer,
                                        shape = RoundedCornerShape(8.dp),
                                        modifier = Modifier.fillMaxWidth()
                                    ) {
                                        Text("Reviewed and signed by $doctorName.", color = Tone.success, fontSize = 12.sp, modifier = Modifier.padding(10.dp))
                                    }
                                }

                                if (pres.history.isEmpty()) {
                                    Text("Earlier status history was not recorded.", fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                } else {
                                    pres.history.forEach { entry ->
                                        Column(
                                            modifier = Modifier
                                                .fillMaxWidth()
                                                .padding(vertical = 4.dp)
                                        ) {
                                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                                Text(entry.event ?: DocumentApprovalPresentation.statusLabel(entry.status), fontWeight = FontWeight.SemiBold, fontSize = 12.sp)
                                                Text(entry.formattedAt ?: "", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                            }
                                            Text("${entry.actorName ?: entry.role ?: "System"}", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                            if (!entry.reason.isNullOrBlank()) {
                                                Text("Note: ${entry.reason}", fontSize = 11.sp, color = MaterialTheme.colorScheme.primary)
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }

                    // Visible Close / Back button to ensure clear return navigation
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(top = 4.dp),
                        horizontalArrangement = Arrangement.End
                    ) {
                        Button(
                            onClick = { if (!model.busy) onClose(mutated) },
                            enabled = !model.busy
                        ) {
                            Text("Close")
                        }
                    }
                }
            }
        }
    }

    // Protected Document Dialog viewer
    previewDoc?.let { (kind, recId, digest) ->
        ProtectedDocumentDialog(
            kind = kind,
            id = recId,
            onViewed = {
                if (kind == "approval-draft") model.viewed(digest)
                else if (kind == "approval-upload") model.viewedSigned(digest)
            },
            onDismiss = { previewDoc = null }
        )
    }
}
