package com.example.ehrnexus.ui.screens.doctor

import com.example.ehrnexus.ui.theme.Tone

import androidx.compose.animation.AnimatedVisibility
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
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Assignment
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewmodel.compose.viewModel
import com.example.ehrnexus.data.api.*
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.*
import com.example.ehrnexus.ui.components.*
import com.example.ehrnexus.ui.state.*
import com.example.ehrnexus.ui.theme.*
import kotlinx.coroutines.launch
import kotlin.math.ceil
import kotlin.math.max
import kotlin.math.min

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ClinicalOrdersScreen(
    onBack: () -> Unit,
    onNavigate: (String) -> Unit,
    onLogout: () -> Unit
) {
    val context = LocalContext.current
    val sessionManager = doctorStore() ?: return
    val scope = rememberCoroutineScope()
    val snackbarHostState = remember { SnackbarHostState() }
    val currentDoctorId = remember { sessionManager.getUserId() }

    val model = doctorModel(sessionManager, "doctor-clinical-orders") {
        DoctorOrdersState(sessionManager, RetrofitClient.getInstance(context).getApiService())
    }
    if (!model.current()) return

    LaunchedEffect(model) { model.start() }
    DoctorReadLifecycle(model, { model.pause() }, { model.load() })

    val rawOrders = model.orders
    val presentedOrders = remember(rawOrders) {
        (rawOrders ?: emptyList()).map { presentClinicalOrder(it) }
    }

    // Workflow views: "open", "submitted", "urgent", "completed", "cancelled", "all"
    var activeView by remember { mutableStateOf("open") }

    // Search and Filters
    var searchQuery by remember { mutableStateOf("") }
    var priorityFilter by remember { mutableStateOf("all") }
    var typeFilter by remember { mutableStateOf("all") }
    var sortOrder by remember { mutableStateOf("newest") }
    var page by remember { mutableStateOf(0) }
    var pageSize by remember { mutableStateOf(10) }

    val isFiltered = typeFilter != "all" || priorityFilter != "all" || sortOrder != "newest"

    var showFilterSheet by remember { mutableStateOf(false) }
    var showNewOrderDialog by remember { mutableStateOf(false) }
    var selectedOrderForDetails by remember { mutableStateOf<PresentedClinicalOrder?>(null) }
    var documentToView by remember { mutableStateOf<Pair<String, String>?>(null) } // kind to id
    fun viewPrescriptionPdf(order: PresentedClinicalOrder) {
        if (order.kind == ClinicalOrderKind.LABORATORY) { documentToView = "lab-request" to order.id; return }
        if (order.pdfUrl.isNullOrBlank()) return
        val useCurrentSignature = order.kind == ClinicalOrderKind.PRESCRIPTION &&
            order.documentStatus == "ready" && !currentDoctorId.isNullOrBlank() &&
            order.doctorId == currentDoctorId
        documentToView = (if (useCurrentSignature) "order-preview" else "order") to order.id
    }

    val resetFilters = {
        searchQuery = ""
        typeFilter = "all"
        priorityFilter = "all"
        sortOrder = "newest"
        page = 0
    }

    // Filter and sort all loaded orders
    val matchingOrders = remember(presentedOrders, activeView, searchQuery, typeFilter, priorityFilter, sortOrder) {
        filterAndSortClinicalOrders(
            orders = presentedOrders,
            view = activeView,
            query = searchQuery,
            type = typeFilter,
            priority = priorityFilter,
            sort = sortOrder
        )
    }

    val maxPage = max(0, ceil(matchingOrders.size.toDouble() / pageSize).toInt() - 1)
    val currentPage = min(page, maxPage)
    val startIndex = currentPage * pageSize
    val endIndex = min(startIndex + pageSize, matchingOrders.size)
    val paginatedOrders = remember(matchingOrders, startIndex, endIndex) {
        if (matchingOrders.isEmpty()) emptyList() else matchingOrders.subList(startIndex, endIndex)
    }

    // Honest counts describing loaded orders
    val openCount = remember(presentedOrders) { presentedOrders.count { it.bucket == ClinicalOrderBucket.OPEN } }
    val submittedCount = remember(presentedOrders) { presentedOrders.count { it.bucket == ClinicalOrderBucket.SUBMITTED } }
    val urgentCount = remember(presentedOrders) { presentedOrders.count { it.urgent } }
    val completedCount = remember(presentedOrders) { presentedOrders.count { it.bucket == ClinicalOrderBucket.COMPLETED } }

    val orderForm: NativeOrderFormViewModel = viewModel(
        key = "native-order:${sessionManager.getUserId()}:${sessionManager.serverSnapshot()}",
        factory = object : ViewModelProvider.Factory {
            @Suppress("UNCHECKED_CAST")
            override fun <T : ViewModel> create(modelClass: Class<T>): T = NativeOrderFormViewModel(sessionManager) as T
        }
    )

    Scaffold(
        modifier = Modifier.fillMaxSize(),
        snackbarHost = { SnackbarHost(snackbarHostState) },
        topBar = {
            NativeAppBar(
                title = "Clinical orders",
                onBack = onBack,
                onRefresh = { model.load(force = true) }
            )
        },
        floatingActionButton = {
            ExtendedFloatingActionButton(
                onClick = { showNewOrderDialog = true },
                modifier = Modifier
                    .sizeIn(minWidth = 144.dp, minHeight = 56.dp)
                    .testTag("new-order-action"),
                icon = { Icon(Icons.Default.Add, contentDescription = null) },
                text = { Text("New Order", fontWeight = FontWeight.Bold) },
                containerColor = MaterialTheme.colorScheme.primary,
                contentColor = MaterialTheme.colorScheme.onPrimary
            )
        },
        containerColor = MaterialTheme.colorScheme.background
    ) { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
        ) {
            // Header Banner
            Row(
                Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 20.dp, vertical = 6.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                CareIcon(Icons.AutoMirrored.Filled.Assignment, tone = 2)
                Column(Modifier.weight(1f)) {
                    Text(
                        "CLINICAL ORDERS",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.primary,
                        fontWeight = FontWeight.Bold
                    )
                    Text(
                        "Decisions into action",
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.Bold
                    )
                }
            }

            // Metric Summary Cards (Open, Submitted, Urgent, Completed)
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 16.dp, vertical = 6.dp),
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                OrderMetricCard(
                    label = "Open",
                    count = if (rawOrders == null) "—" else openCount.toString(),
                    icon = Icons.Default.Schedule,
                    isSelected = activeView == "open",
                    color = MaterialTheme.colorScheme.primary,
                    onClick = { activeView = "open"; resetFilters() },
                    modifier = Modifier.weight(1f)
                )
                OrderMetricCard(
                    label = "Awaiting",
                    count = if (rawOrders == null) "—" else submittedCount.toString(),
                    icon = Icons.Default.FactCheck,
                    isSelected = activeView == "submitted",
                    color = Tone.violet, // Violet
                    onClick = { activeView = "submitted"; resetFilters() },
                    modifier = Modifier.weight(1f)
                )
                OrderMetricCard(
                    label = "Urgent",
                    count = if (rawOrders == null) "—" else urgentCount.toString(),
                    icon = Icons.Default.Warning,
                    isSelected = activeView == "urgent",
                    color = Tone.muted, // Amber
                    onClick = { activeView = "urgent"; resetFilters() },
                    modifier = Modifier.weight(1f)
                )
                OrderMetricCard(
                    label = "Done",
                    count = if (rawOrders == null) "—" else completedCount.toString(),
                    icon = Icons.Default.CheckCircle,
                    isSelected = activeView == "completed",
                    color = Tone.success, // Emerald
                    onClick = { activeView = "completed"; resetFilters() },
                    modifier = Modifier.weight(1f)
                )
            }

            // Error / Stale Notice Banners
            model.error?.let { err ->
                Surface(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = 16.dp, vertical = 4.dp),
                    shape = RoundedCornerShape(12.dp),
                    color = MaterialTheme.colorScheme.errorContainer.copy(alpha = 0.5f),
                    border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.error.copy(alpha = 0.5f))
                ) {
                    Row(
                        modifier = Modifier.padding(12.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.SpaceBetween
                    ) {
                        Text(
                            text = err,
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onErrorContainer,
                            modifier = Modifier.weight(1f)
                        )
                        Spacer(modifier = Modifier.width(8.dp))
                        TextButton(
                            onClick = { model.load(force = true) },
                            enabled = !model.isLoading && !model.isRefreshing
                        ) {
                            Text("Retry", fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.error)
                        }
                    }
                }
            }

            // Action Error Alert
            model.actionError?.let { actionErr ->
                Surface(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = 16.dp, vertical = 4.dp),
                    shape = RoundedCornerShape(12.dp),
                    color = Tone.sunken, // Amber 100
                    border = androidx.compose.foundation.BorderStroke(1.dp, Tone.muted)
                ) {
                    Row(
                        modifier = Modifier.padding(12.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.SpaceBetween
                    ) {
                        Text(
                            text = actionErr,
                            style = MaterialTheme.typography.bodySmall,
                            color = Tone.ink,
                            modifier = Modifier.weight(1f)
                        )
                        if (actionErr.contains("changed", ignoreCase = true)) {
                            TextButton(onClick = { model.load(force = true); model.clearActionError() }) {
                                Text("Reload", fontWeight = FontWeight.Bold, color = Tone.ink)
                            }
                        } else {
                            IconButton(onClick = { model.clearActionError() }, modifier = Modifier.size(24.dp)) {
                                Icon(Icons.Default.Close, contentDescription = "Dismiss", tint = Tone.ink, modifier = Modifier.size(16.dp))
                            }
                        }
                    }
                }
            }

            // Workflow View Tabs (Open, Awaiting review, Completed, Cancelled, All orders)
            Surface(
                modifier = Modifier.fillMaxWidth(),
                color = MaterialTheme.colorScheme.surface,
                border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.5f))
            ) {
                ScrollableTabRow(
                    selectedTabIndex = when (activeView) {
                        "open" -> 0
                        "submitted" -> 1
                        "completed" -> 2
                        "cancelled" -> 3
                        "all" -> 4
                        else -> 0
                    },
                    edgePadding = 16.dp,
                    divider = {},
                    modifier = Modifier.fillMaxWidth()
                ) {
                    val tabs = listOf(
                        "open" to "Open",
                        "submitted" to "Awaiting review",
                        "completed" to "Completed",
                        "cancelled" to "Cancelled",
                        "all" to "All orders"
                    )
                    tabs.forEachIndexed { index, (key, label) ->
                        val isSelected = activeView == key
                        Tab(
                            selected = isSelected,
                            onClick = {
                                activeView = key
                                page = 0
                            },
                            text = {
                                Text(
                                    text = label,
                                    fontWeight = if (isSelected) FontWeight.Bold else FontWeight.Medium,
                                    fontSize = 13.sp
                                )
                            }
                        )
                    }
                }
            }

            // Search Bar & Filter Button
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 16.dp, vertical = 8.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                OutlinedTextField(
                    value = searchQuery,
                    onValueChange = { searchQuery = it; page = 0 },
                    placeholder = { Text("Search patient, request, medication...", fontSize = 13.sp) },
                    leadingIcon = {
                        Icon(Icons.Default.Search, contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.size(18.dp))
                    },
                    trailingIcon = {
                        if (searchQuery.isNotEmpty()) {
                            IconButton(onClick = { searchQuery = ""; page = 0 }) {
                                Icon(Icons.Default.Clear, contentDescription = "Clear search", modifier = Modifier.size(16.dp))
                            }
                        }
                    },
                    singleLine = true,
                    shape = RoundedCornerShape(12.dp),
                    colors = OutlinedTextFieldDefaults.colors(
                        focusedContainerColor = MaterialTheme.colorScheme.surface,
                        unfocusedContainerColor = MaterialTheme.colorScheme.surface,
                        focusedBorderColor = MaterialTheme.colorScheme.primary,
                        unfocusedBorderColor = MaterialTheme.colorScheme.outlineVariant
                    ),
                    modifier = Modifier.weight(1f)
                )

                // Filter Button with Active Badge
                Surface(
                    shape = RoundedCornerShape(12.dp),
                    color = if (isFiltered) MaterialTheme.colorScheme.primary.copy(alpha = 0.12f) else MaterialTheme.colorScheme.surface,
                    border = androidx.compose.foundation.BorderStroke(
                        1.dp,
                        if (isFiltered) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outlineVariant
                    ),
                    modifier = Modifier
                        .size(48.dp)
                        .clip(RoundedCornerShape(12.dp))
                        .clickable { showFilterSheet = true }
                ) {
                    Box(contentAlignment = Alignment.Center) {
                        Icon(
                            Icons.Default.FilterList,
                            contentDescription = "Open filters",
                            tint = if (isFiltered) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurface
                        )
                        if (isFiltered) {
                            Box(
                                modifier = Modifier
                                    .align(Alignment.TopEnd)
                                    .padding(6.dp)
                                    .size(8.dp)
                                    .clip(CircleShape)
                                    .background(MaterialTheme.colorScheme.primary)
                            )
                        }
                    }
                }
            }

            // Active Filters Row (if any active filter)
            if (isFiltered || searchQuery.isNotBlank()) {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = 16.dp, vertical = 2.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    Text("Filters:", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant, fontWeight = FontWeight.Bold)
                    if (typeFilter != "all") {
                        val typeLabel = when (typeFilter) {
                            "prescription" -> "Prescriptions"
                            "laboratory" -> "Lab requests"
                            "imaging" -> "Imaging"
                            "referral" -> "Referrals"
                            "other" -> "Other"
                            else -> typeFilter
                        }
                        ActiveFilterTag(text = "Type: $typeLabel", onRemove = { typeFilter = "all"; page = 0 })
                    }
                    if (priorityFilter != "all") {
                        ActiveFilterTag(text = "Priority: $priorityFilter", onRemove = { priorityFilter = "all"; page = 0 })
                    }
                    if (sortOrder != "newest") {
                        val sortLabel = when (sortOrder) {
                            "oldest" -> "Oldest"
                            "patient" -> "Patient A–Z"
                            "priority" -> "Priority"
                            else -> sortOrder
                        }
                        ActiveFilterTag(text = "Sort: $sortLabel", onRemove = { sortOrder = "newest"; page = 0 })
                    }
                    Spacer(modifier = Modifier.weight(1f))
                    TextButton(onClick = resetFilters, contentPadding = PaddingValues(horizontal = 8.dp, vertical = 2.dp)) {
                        Text("Reset", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.error)
                    }
                }
            }

            // Content List / Loading / Empty States
            if (model.isLoading && model.orders == null) {
                Box(modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                    Column(horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        CircularProgressIndicator(color = MaterialTheme.colorScheme.primary)
                        Text("Loading clinical orders…", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
            } else if (rawOrders != null && matchingOrders.isEmpty()) {
                Box(
                    modifier = Modifier
                        .fillMaxSize()
                        .padding(32.dp),
                    contentAlignment = Alignment.Center
                ) {
                    Column(horizontalAlignment = Alignment.CenterHorizontally) {
                        Box(
                            modifier = Modifier
                                .size(64.dp)
                                .clip(CircleShape)
                                .background(MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.5f)),
                            contentAlignment = Alignment.Center
                        ) {
                            Icon(
                                Icons.AutoMirrored.Filled.Assignment,
                                contentDescription = null,
                                tint = MaterialTheme.colorScheme.onSurfaceVariant,
                                modifier = Modifier.size(32.dp)
                            )
                        }
                        Spacer(modifier = Modifier.height(16.dp))
                        Text(
                            text = if (presentedOrders.isNotEmpty()) "No orders match this view" else "No clinical orders yet",
                            fontSize = 17.sp,
                            fontWeight = FontWeight.Bold,
                            color = MaterialTheme.colorScheme.onSurface
                        )
                        Spacer(modifier = Modifier.height(6.dp))
                        Text(
                            text = if (presentedOrders.isNotEmpty()) "Try All orders or clear your filters." else "Create a request, or issue a prescription through a signed consultation.",
                            fontSize = 13.sp,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            textAlign = TextAlign.Center
                        )
                        if (presentedOrders.isNotEmpty()) {
                            Spacer(modifier = Modifier.height(14.dp))
                            Button(
                                onClick = {
                                    activeView = "all"
                                    resetFilters()
                                },
                                shape = RoundedCornerShape(10.dp)
                            ) {
                                Text("Show all orders")
                            }
                        }
                    }
                }
            } else if (rawOrders != null) {
                // Paginated List
                LazyColumn(
                    modifier = Modifier
                        .weight(1f)
                        .fillMaxWidth(),
                    contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = 8.dp, bottom = 16.dp),
                    verticalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    items(paginatedOrders, key = { it.id.ifBlank { it.hashCode().toString() } }) { order ->
                        ClinicalOrderCard(
                            order = order,
                            isWorking = model.working.containsKey(order.id),
                            workingAction = model.working[order.id],
                            isPdfRecovery = model.pdfRecovery.containsKey(order.id),
                            canGenerate = order.canGenerate(currentDoctorId),
                            onDetails = { selectedOrderForDetails = order },
                            onViewPdf = { viewPrescriptionPdf(order) },
                            onGeneratePdf = {
                                model.generatePdf(order.raw) {
                                    scope.launch { snackbarHostState.showSnackbar("Prescription PDF is ready.") }
                                }
                            },
                            onViewResult = {
                                if (!order.resultId.isNullOrBlank()) {
                                    documentToView = "document" to order.resultId
                                }
                            }
                        )
                    }
                }

                // Honest Pagination Footer
                Surface(
                    modifier = Modifier.fillMaxWidth(),
                    color = MaterialTheme.colorScheme.surface,
                    border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.5f))
                ) {
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(horizontal = 16.dp, vertical = 8.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.SpaceBetween
                    ) {
                        Text(
                            text = if (matchingOrders.isNotEmpty()) {
                                "Showing ${startIndex + 1}–$endIndex of ${matchingOrders.size} loaded orders"
                            } else "0 matching orders",
                            fontSize = 12.sp,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            OutlinedButton(
                                onClick = { page = max(0, currentPage - 1) },
                                enabled = currentPage > 0,
                                contentPadding = PaddingValues(horizontal = 12.dp, vertical = 4.dp),
                                shape = RoundedCornerShape(8.dp)
                            ) {
                                Text("Previous", fontSize = 12.sp)
                            }
                            OutlinedButton(
                                onClick = { page = currentPage + 1 },
                                enabled = endIndex < matchingOrders.size,
                                contentPadding = PaddingValues(horizontal = 12.dp, vertical = 4.dp),
                                shape = RoundedCornerShape(8.dp)
                            ) {
                                Text("Next", fontSize = 12.sp)
                            }
                        }
                    }
                }
            }
        }
    }

    // Filter Sheet / Dialog
    if (showFilterSheet) {
        ClinicalOrdersFilterDialog(
            currentType = typeFilter,
            currentPriority = priorityFilter,
            currentSort = sortOrder,
            currentPageSize = pageSize,
            onApply = { typ, prio, srt, sz ->
                typeFilter = typ
                priorityFilter = prio
                sortOrder = srt
                pageSize = sz
                page = 0
                showFilterSheet = false
            },
            onDismiss = { showFilterSheet = false }
        )
    }

    // New Order Dialog
    if (showNewOrderDialog) {
        NewClinicalOrderDialog(
            form = orderForm,
            onDismiss = { showNewOrderDialog = false },
            onOrderCreated = { createdOrder ->
                model.upsert(createdOrder)
                activeView = "open"
                resetFilters()
                orderForm.confirmed()
                showNewOrderDialog = false
                scope.launch { snackbarHostState.showSnackbar("Clinical order created.") }
            }
        )
    }

    // Order Details Surface (Phone-adapted modal sheet/dialog)
    selectedOrderForDetails?.let { order ->
        val liveOrder = presentedOrders.firstOrNull { it.id == order.id } ?: order
        ClinicalOrderDetailsDialog(
            order = liveOrder,
            isWorking = model.working.containsKey(liveOrder.id),
            workingAction = model.working[liveOrder.id],
            isPdfRecovery = model.pdfRecovery.containsKey(liveOrder.id),
            canGenerate = liveOrder.canGenerate(currentDoctorId),
            actionError = model.actionError,
            onDismiss = { selectedOrderForDetails = null },
            onReload = { model.load(force = true) },
            onNavigateToChart = {
                selectedOrderForDetails = null
                liveOrder.patientId?.takeIf { it.isNotBlank() }?.let { pid ->
                    onNavigate("patient_chart/${android.net.Uri.encode(pid)}")
                }
            },
            onViewPdf = { viewPrescriptionPdf(liveOrder) },
            onGeneratePdf = {
                model.generatePdf(liveOrder.raw) {
                    scope.launch { snackbarHostState.showSnackbar("Prescription PDF is ready.") }
                }
            },
            onViewResult = {
                if (!liveOrder.resultId.isNullOrBlank()) {
                    documentToView = "document" to liveOrder.resultId
                }
            },
            onUpdateStatus = { nextStatus ->
                model.updateOrderStatus(liveOrder.raw, nextStatus) {
                    scope.launch {
                        snackbarHostState.showSnackbar(
                            if (nextStatus == "cancelled") "Order cancelled." else "Order marked in progress."
                        )
                    }
                }
            }
        )
    }

    // Protected Document Dialog
    documentToView?.let { (kind, docId) ->
        ProtectedDocumentDialog(kind = kind, id = docId) {
            documentToView = null
        }
    }
}

@Composable
fun OrderMetricCard(
    label: String,
    count: String,
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    isSelected: Boolean,
    color: Color,
    onClick: () -> Unit,
    modifier: Modifier = Modifier
) {
    Surface(
        shape = RoundedCornerShape(14.dp),
        color = if (isSelected) color.copy(alpha = 0.12f) else MaterialTheme.colorScheme.surface,
        border = androidx.compose.foundation.BorderStroke(
            1.dp,
            if (isSelected) color else MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.6f)
        ),
        modifier = modifier
            .clip(RoundedCornerShape(14.dp))
            .clickable { onClick() }
    ) {
        Column(modifier = Modifier.padding(10.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                Text(
                    text = label,
                    fontSize = 11.sp,
                    fontWeight = FontWeight.Medium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Icon(icon, contentDescription = null, tint = color, modifier = Modifier.size(14.dp))
            }
            Spacer(modifier = Modifier.height(4.dp))
            Text(
                text = count,
                fontSize = 18.sp,
                fontWeight = FontWeight.Bold,
                color = MaterialTheme.colorScheme.onSurface
            )
            Text(
                text = "Loaded",
                fontSize = 9.sp,
                color = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.7f)
            )
        }
    }
}

@Composable
fun FilterTag(text: String, onRemove: () -> Unit) {
    ActiveFilterTag(text = text, onRemove = onRemove)
}

@Composable
fun ActiveFilterTag(text: String, onRemove: () -> Unit) {
    Surface(
        shape = RoundedCornerShape(6.dp),
        color = MaterialTheme.colorScheme.primary.copy(alpha = 0.1f),
        border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.primary.copy(alpha = 0.3f))
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text(text, fontSize = 11.sp, color = MaterialTheme.colorScheme.primary, fontWeight = FontWeight.SemiBold)
            Spacer(modifier = Modifier.width(4.dp))
            Icon(
                Icons.Default.Close,
                contentDescription = "Remove filter",
                tint = MaterialTheme.colorScheme.primary,
                modifier = Modifier
                    .size(12.dp)
                    .clickable { onRemove() }
            )
        }
    }
}

@Composable
fun ClinicalOrderCard(
    order: PresentedClinicalOrder,
    isWorking: Boolean,
    workingAction: String?,
    isPdfRecovery: Boolean,
    canGenerate: Boolean,
    onDetails: () -> Unit,
    onViewPdf: () -> Unit,
    onGeneratePdf: () -> Unit,
    onViewResult: () -> Unit
) {
    val isUrgent = order.urgent

    Surface(
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(16.dp))
            .clickable { onDetails() },
        shape = RoundedCornerShape(16.dp),
        color = MaterialTheme.colorScheme.surface,
        border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.5f)),
        shadowElevation = 0.5.dp
    ) {
        Column(modifier = Modifier.padding(16.dp)) {
            // Top Row: Patient Name & Status Badge
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                Text(
                    text = order.patient,
                    fontSize = 15.sp,
                    fontWeight = FontWeight.Bold,
                    color = MaterialTheme.colorScheme.onSurface,
                    modifier = Modifier.weight(1f)
                )
                Spacer(modifier = Modifier.width(8.dp))
                OrderStatusBadge(bucket = order.bucket, label = order.label)
            }

            Spacer(modifier = Modifier.height(6.dp))

            // Second Row: Order Type & Priority Badge
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                // Type Badge
                Surface(
                    shape = RoundedCornerShape(6.dp),
                    color = when (order.kind) {
                        ClinicalOrderKind.PRESCRIPTION -> MaterialTheme.colorScheme.primary.copy(alpha = 0.1f)
                        ClinicalOrderKind.LABORATORY -> Tone.violetContainer // Violet 100
                        ClinicalOrderKind.IMAGING -> Tone.infoContainer // Sky 100
                        ClinicalOrderKind.REFERRAL -> Tone.sunken // Amber 100
                        ClinicalOrderKind.OTHER -> MaterialTheme.colorScheme.surfaceVariant
                    }
                ) {
                    Text(
                        text = order.type,
                        fontSize = 11.sp,
                        fontWeight = FontWeight.SemiBold,
                        color = when (order.kind) {
                            ClinicalOrderKind.PRESCRIPTION -> MaterialTheme.colorScheme.primary
                            ClinicalOrderKind.LABORATORY -> Tone.violet
                            ClinicalOrderKind.IMAGING -> Tone.info
                            ClinicalOrderKind.REFERRAL -> Tone.muted
                            ClinicalOrderKind.OTHER -> MaterialTheme.colorScheme.onSurfaceVariant
                        },
                        modifier = Modifier.padding(horizontal = 8.dp, vertical = 2.dp)
                    )
                }

                // Priority Badge
                OrderPriorityBadge(priority = order.priority, isUrgent = isUrgent)
            }

            Spacer(modifier = Modifier.height(8.dp))

            // Instructions / Details Text (truncated to 2 lines for list preview)
            Text(
                text = order.details,
                fontSize = 13.sp,
                color = MaterialTheme.colorScheme.onSurface.copy(alpha = 0.85f),
                maxLines = 2,
                overflow = TextOverflow.Ellipsis,
                lineHeight = 18.sp
            )

            // Prescription Guidance / Warning if required
            if (order.kind == ClinicalOrderKind.PRESCRIPTION) {
                if (order.documentStatus == "requires-review") {
                    Spacer(modifier = Modifier.height(6.dp))
                    Text(
                        text = "This saved prescription requires clinician review and correction/reissue. Retrying the PDF cannot repair its signed data.",
                        fontSize = 11.sp,
                        color = Tone.muted
                    )
                } else if (order.pdfUrl.isNullOrBlank() && !canGenerate) {
                    Spacer(modifier = Modifier.height(4.dp))
                    Text(
                        text = "PDF not available for this order",
                        fontSize = 11.sp,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }

            HorizontalDivider(
                color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.4f),
                modifier = Modifier.padding(vertical = 10.dp)
            )

            // Bottom Row: Date & Actions
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                Column {
                    Text(
                        text = order.day,
                        fontSize = 11.sp,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    if (!order.doctorName.isNullOrBlank()) {
                        Text(
                            text = "By: ${order.doctorName}",
                            fontSize = 10.sp,
                            color = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.8f)
                        )
                    }
                }

                // Action Buttons Row
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalAlignment = Alignment.CenterVertically) {
                    // Details Button
                    OutlinedButton(
                        onClick = onDetails,
                        contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp),
                        shape = RoundedCornerShape(8.dp)
                    ) {
                        Icon(Icons.Default.Visibility, contentDescription = null, modifier = Modifier.size(13.dp))
                        Spacer(modifier = Modifier.width(4.dp))
                        Text("Details", fontSize = 11.sp, fontWeight = FontWeight.Bold)
                    }

                    // Lab request PDF (built by the server from the visit's lab orders)
                    if (order.kind == ClinicalOrderKind.LABORATORY && order.bucket != ClinicalOrderBucket.CANCELLED) {
                        Button(
                            onClick = onViewPdf,
                            colors = ButtonDefaults.buttonColors(containerColor = Tone.review),
                            contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp),
                            shape = RoundedCornerShape(8.dp)
                        ) {
                            Icon(Icons.Default.Description, contentDescription = null, modifier = Modifier.size(13.dp))
                            Spacer(modifier = Modifier.width(4.dp))
                            Text("Lab request", fontSize = 11.sp, fontWeight = FontWeight.Bold)
                        }
                    }
                    // PDF Button
                    if (!order.pdfUrl.isNullOrBlank() && !isPdfRecovery) {
                        Button(
                            onClick = onViewPdf,
                            colors = ButtonDefaults.buttonColors(containerColor = Tone.review), // Indigo
                            contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp),
                            shape = RoundedCornerShape(8.dp)
                        ) {
                            Icon(Icons.Default.Description, contentDescription = null, modifier = Modifier.size(13.dp))
                            Spacer(modifier = Modifier.width(4.dp))
                            Text("View PDF", fontSize = 11.sp, fontWeight = FontWeight.Bold)
                        }
                    } else if (canGenerate) {
                        Button(
                            onClick = onGeneratePdf,
                            enabled = !isWorking,
                            colors = ButtonDefaults.buttonColors(containerColor = Tone.review),
                            contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp),
                            shape = RoundedCornerShape(8.dp)
                        ) {
                            if (isWorking && workingAction == "pdf") {
                                CircularProgressIndicator(modifier = Modifier.size(12.dp), strokeWidth = 2.dp, color = MaterialTheme.colorScheme.surface)
                                Spacer(modifier = Modifier.width(4.dp))
                                Text("Preparing...", fontSize = 11.sp)
                            } else {
                                Icon(Icons.Default.Description, contentDescription = null, modifier = Modifier.size(13.dp))
                                Spacer(modifier = Modifier.width(4.dp))
                                Text(
                                    if (isPdfRecovery || order.documentStatus == "failed") "Retry PDF" else "Generate PDF",
                                    fontSize = 11.sp,
                                    fontWeight = FontWeight.Bold
                                )
                            }
                        }
                    }

                    // Linked Result Button
                    if (!order.resultId.isNullOrBlank() || !order.resultUrl.isNullOrBlank()) {
                        Button(
                            onClick = onViewResult,
                            colors = ButtonDefaults.buttonColors(containerColor = Tone.success), // Emerald
                            contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp),
                            shape = RoundedCornerShape(8.dp)
                        ) {
                            Icon(Icons.Default.CheckCircle, contentDescription = null, modifier = Modifier.size(13.dp))
                            Spacer(modifier = Modifier.width(4.dp))
                            Text(if (!order.resultId.isNullOrBlank()) "Review" else "Result", fontSize = 11.sp, fontWeight = FontWeight.Bold)
                        }
                    }
                }
            }
        }
    }
}

@Composable
fun OrderStatusBadge(bucket: ClinicalOrderBucket, label: String) {
    val (bgColor, fgColor, icon) = when (bucket) {
        ClinicalOrderBucket.OPEN -> Triple(Tone.sunken, Tone.ink, Icons.Default.Schedule)
        ClinicalOrderBucket.SUBMITTED -> Triple(Tone.violetContainer, Tone.violet, Icons.Default.FactCheck)
        ClinicalOrderBucket.COMPLETED -> Triple(Tone.successContainer, Tone.success, Icons.Default.CheckCircle)
        ClinicalOrderBucket.CANCELLED -> Triple(Tone.problemContainer, Tone.problem, Icons.Default.Cancel)
        ClinicalOrderBucket.OTHER -> Triple(MaterialTheme.colorScheme.surfaceVariant, MaterialTheme.colorScheme.onSurfaceVariant, null)
    }

    Surface(
        shape = RoundedCornerShape(12.dp),
        color = bgColor,
        border = androidx.compose.foundation.BorderStroke(1.dp, fgColor.copy(alpha = 0.3f))
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 8.dp, vertical = 3.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            if (icon != null) {
                Icon(icon, contentDescription = null, tint = fgColor, modifier = Modifier.size(11.dp))
                Spacer(modifier = Modifier.width(4.dp))
            }
            Text(
                text = label,
                fontSize = 11.sp,
                fontWeight = FontWeight.Bold,
                color = fgColor
            )
        }
    }
}

@Composable
fun OrderPriorityBadge(priority: String, isUrgent: Boolean) {
    val (bgColor, fgColor) = when (priority.uppercase()) {
        "STAT" -> Tone.problemContainer to Tone.problem
        "URGENT" -> Tone.sunken to Tone.ink
        "ROUTINE" -> Tone.infoContainer to Tone.info
        else -> MaterialTheme.colorScheme.surfaceVariant to MaterialTheme.colorScheme.onSurfaceVariant
    }

    Surface(
        shape = RoundedCornerShape(6.dp),
        color = bgColor,
        border = androidx.compose.foundation.BorderStroke(1.dp, fgColor.copy(alpha = 0.3f))
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            if (isUrgent) {
                Icon(Icons.Default.Warning, contentDescription = null, tint = fgColor, modifier = Modifier.size(10.dp))
                Spacer(modifier = Modifier.width(3.dp))
            }
            Text(
                text = priority,
                fontSize = 10.sp,
                fontWeight = FontWeight.Bold,
                color = fgColor
            )
        }
    }
}

@Composable
fun ClinicalOrdersFilterDialog(
    currentType: String,
    currentPriority: String,
    currentSort: String,
    currentPageSize: Int,
    onApply: (type: String, priority: String, sort: String, pageSize: Int) -> Unit,
    onDismiss: () -> Unit
) {
    var selectedType by remember { mutableStateOf(currentType) }
    var selectedPriority by remember { mutableStateOf(currentPriority) }
    var selectedSort by remember { mutableStateOf(currentSort) }
    var selectedPageSize by remember { mutableStateOf(currentPageSize) }

    val typeOptions = listOf(
        "all" to "All types",
        "prescription" to "Prescriptions",
        "laboratory" to "Laboratory requests",
        "imaging" to "Imaging",
        "referral" to "Referrals",
        "other" to "Other types"
    )

    val priorityOptions = listOf(
        "all" to "All priorities",
        "STAT" to "STAT",
        "Urgent" to "Urgent",
        "Routine" to "Routine"
    )

    val sortOptions = listOf(
        "newest" to "Newest first",
        "oldest" to "Oldest first",
        "patient" to "Patient A–Z",
        "priority" to "Priority first"
    )

    Dialog(onDismissRequest = onDismiss) {
        Surface(
            shape = RoundedCornerShape(20.dp),
            color = MaterialTheme.colorScheme.surface,
            modifier = Modifier
                .fillMaxWidth()
                .padding(vertical = 16.dp)
        ) {
            Column(
                modifier = Modifier
                    .padding(20.dp)
                    .verticalScroll(rememberScrollState()),
                verticalArrangement = Arrangement.spacedBy(14.dp)
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text("Filter & Sort Orders", fontSize = 18.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurface)
                    IconButton(onClick = onDismiss) {
                        Icon(Icons.Default.Close, contentDescription = "Close", tint = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }

                // Sort Section
                Text("SORT ORDERS", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    sortOptions.forEach { (key, label) ->
                        val selected = selectedSort == key
                        Surface(
                            shape = RoundedCornerShape(8.dp),
                            color = if (selected) MaterialTheme.colorScheme.primary.copy(alpha = 0.12f) else MaterialTheme.colorScheme.background,
                            border = androidx.compose.foundation.BorderStroke(
                                1.dp,
                                if (selected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outlineVariant
                            ),
                            modifier = Modifier
                                .fillMaxWidth()
                                .clip(RoundedCornerShape(8.dp))
                                .clickable { selectedSort = key }
                        ) {
                            Row(
                                modifier = Modifier.padding(horizontal = 12.dp, vertical = 8.dp),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.SpaceBetween
                            ) {
                                Text(label, fontSize = 12.sp, fontWeight = if (selected) FontWeight.Bold else FontWeight.Normal)
                                if (selected) {
                                    Icon(Icons.Default.Check, contentDescription = null, tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(16.dp))
                                }
                            }
                        }
                    }
                }

                // Type Section
                Text("ORDER TYPE", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    typeOptions.forEach { (key, label) ->
                        val selected = selectedType == key
                        Surface(
                            shape = RoundedCornerShape(8.dp),
                            color = if (selected) MaterialTheme.colorScheme.primary.copy(alpha = 0.12f) else MaterialTheme.colorScheme.background,
                            border = androidx.compose.foundation.BorderStroke(
                                1.dp,
                                if (selected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outlineVariant
                            ),
                            modifier = Modifier
                                .fillMaxWidth()
                                .clip(RoundedCornerShape(8.dp))
                                .clickable { selectedType = key }
                        ) {
                            Row(
                                modifier = Modifier.padding(horizontal = 12.dp, vertical = 8.dp),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.SpaceBetween
                            ) {
                                Text(label, fontSize = 12.sp, fontWeight = if (selected) FontWeight.Bold else FontWeight.Normal)
                                if (selected) {
                                    Icon(Icons.Default.Check, contentDescription = null, tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(16.dp))
                                }
                            }
                        }
                    }
                }

                // Priority Section
                Text("ORDER PRIORITY", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    priorityOptions.forEach { (key, label) ->
                        val selected = selectedPriority == key
                        Surface(
                            shape = RoundedCornerShape(8.dp),
                            color = if (selected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.background,
                            border = androidx.compose.foundation.BorderStroke(
                                1.dp,
                                if (selected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outlineVariant
                            ),
                            modifier = Modifier
                                .weight(1f)
                                .clip(RoundedCornerShape(8.dp))
                                .clickable { selectedPriority = key }
                        ) {
                            Text(
                                text = label,
                                fontSize = 11.sp,
                                fontWeight = FontWeight.Bold,
                                color = if (selected) MaterialTheme.colorScheme.surface else MaterialTheme.colorScheme.onSurface,
                                textAlign = TextAlign.Center,
                                modifier = Modifier.padding(vertical = 8.dp)
                            )
                        }
                    }
                }

                // Orders per page
                Text("ORDERS PER PAGE", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    listOf(10, 20, 50).forEach { size ->
                        val selected = selectedPageSize == size
                        Surface(
                            shape = RoundedCornerShape(8.dp),
                            color = if (selected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.background,
                            border = androidx.compose.foundation.BorderStroke(
                                1.dp,
                                if (selected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outlineVariant
                            ),
                            modifier = Modifier
                                .weight(1f)
                                .clip(RoundedCornerShape(8.dp))
                                .clickable { selectedPageSize = size }
                        ) {
                            Text(
                                text = "$size",
                                fontSize = 12.sp,
                                fontWeight = FontWeight.Bold,
                                color = if (selected) MaterialTheme.colorScheme.surface else MaterialTheme.colorScheme.onSurface,
                                textAlign = TextAlign.Center,
                                modifier = Modifier.padding(vertical = 8.dp)
                            )
                        }
                    }
                }

                // Action Buttons Row
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    OutlinedButton(
                        onClick = {
                            selectedType = "all"
                            selectedPriority = "all"
                            selectedSort = "newest"
                            selectedPageSize = 10
                        },
                        shape = RoundedCornerShape(10.dp),
                        modifier = Modifier.weight(1f)
                    ) {
                        Text("Reset filters", color = MaterialTheme.colorScheme.onSurface)
                    }

                    Button(
                        onClick = { onApply(selectedType, selectedPriority, selectedSort, selectedPageSize) },
                        colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.primary),
                        shape = RoundedCornerShape(10.dp),
                        modifier = Modifier.weight(1f)
                    ) {
                        Text("Apply")
                    }
                }
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun NewClinicalOrderDialog(
    form: NativeOrderFormViewModel,
    onDismiss: () -> Unit,
    onOrderCreated: (ClinicalOrder) -> Unit
) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()

    val submission = form.submission
    var selectedPatientId by form.patientId
    var orderType by form.orderType
    var priority by form.priority
    var details by form.details
    var isSubmitting by remember { mutableStateOf(false) }
    val uncertain by submission.uncertainty.collectAsState()
    val commandInFlight by submission.inFlight.collectAsState()
    val recoveryBlocked = form.recoveryError.value != null
    var errorMessage by remember {
        mutableStateOf<String?>(
            form.recoveryError.value ?: if (uncertain) "A retained request needs confirmation. Check saved orders before creating another request." else null
        )
    }

    var expandedTypeDropdown by remember { mutableStateOf(false) }
    var expandedPriorityDropdown by remember { mutableStateOf(false) }

    val orderTypes = NativeOrderKind.values().map { it.label }
    val priorities = listOf("Routine", "Urgent", "STAT")

    val owner = doctorStore() ?: return
    val selector = doctorModel(owner, "order-patient-selector") {
        DoctorOrderPatientState(owner, RetrofitClient.getInstance(context).getApiService())
    }
    if (!selector.current() || !form.currentAccountMatches()) return
    val patientPage by selector.pager.pages.collectAsState()
    val selectedPatient = selector.patient?.takeIf { it.id == selectedPatientId }
    var showPatients by remember { mutableStateOf(false) }

    LaunchedEffect(selectedPatientId) {
        if (selectedPatientId.isNotBlank()) selector.choose(selectedPatientId)
    }
    DisposableEffect(selector) {
        onDispose { selector.pause() }
    }

    Dialog(
        onDismissRequest = { if (!isSubmitting && !commandInFlight) onDismiss() },
        properties = DialogProperties(usePlatformDefaultWidth = false)
    ) {
        Surface(
            shape = RoundedCornerShape(20.dp),
            color = MaterialTheme.colorScheme.surface,
            modifier = Modifier
                .fillMaxWidth(0.95f)
                .padding(vertical = 16.dp)
        ) {
            Column(
                modifier = Modifier
                    .padding(20.dp)
                    .fillMaxWidth()
                    .heightIn(max = 680.dp)
                    .verticalScroll(rememberScrollState())
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Column {
                        Text(
                            text = "New clinical order",
                            fontSize = 18.sp,
                            fontWeight = FontWeight.Bold,
                            color = MaterialTheme.colorScheme.onSurface
                        )
                        Text(
                            text = "Request a laboratory test, imaging, or specialist referral.",
                            fontSize = 12.sp,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                    IconButton(onClick = { if (!isSubmitting && !commandInFlight) onDismiss() }) {
                        Icon(Icons.Default.Close, contentDescription = "Close", tint = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }

                Text(
                    text = "Prescriptions are issued when signing a consultation.",
                    fontSize = 11.sp,
                    color = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.8f),
                    modifier = Modifier.padding(top = 2.dp)
                )

                Spacer(modifier = Modifier.height(14.dp))

                // Patient Selection Field
                Surface(
                    shape = RoundedCornerShape(12.dp),
                    color = MaterialTheme.colorScheme.background,
                    border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        Text("ASSIGN TO PATIENT *", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        Text(
                            text = selectedPatient?.displayName
                                ?: selectedPatientId.takeIf { it.isNotBlank() }?.let { "Selected record: $it (tap reload to confirm)" }
                                ?: "Choose a patient",
                            fontSize = 14.sp,
                            fontWeight = if (selectedPatient != null) FontWeight.Bold else FontWeight.Normal,
                            color = if (selectedPatient != null) MaterialTheme.colorScheme.onSurface else MaterialTheme.colorScheme.onSurfaceVariant
                        )
                        if (selector.busy) {
                            LinearProgressIndicator(modifier = Modifier.fillMaxWidth())
                        }
                        selector.message?.let {
                            Text(it, color = MaterialTheme.colorScheme.error, fontSize = 11.sp)
                        }
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.padding(top = 4.dp)) {
                            if (!uncertain) {
                                OutlinedButton(
                                    onClick = { showPatients = true; selector.start() },
                                    enabled = !isSubmitting && !commandInFlight && !recoveryBlocked,
                                    shape = RoundedCornerShape(8.dp)
                                ) {
                                    Icon(Icons.Default.PersonSearch, contentDescription = null, modifier = Modifier.size(14.dp))
                                    Spacer(modifier = Modifier.width(4.dp))
                                    Text("Find patient", fontSize = 12.sp)
                                }
                            }
                            if (selectedPatientId.isNotBlank()) {
                                TextButton(
                                    onClick = { selector.choose(selectedPatientId) },
                                    enabled = !selector.busy && !isSubmitting && !commandInFlight
                                ) {
                                    Text("Reload patient", fontSize = 12.sp)
                                }
                            }
                        }
                    }
                }

                Spacer(modifier = Modifier.height(14.dp))

                // Order Type & Priority Row
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    // Type Dropdown
                    Column(modifier = Modifier.weight(1f)) {
                        Text("ORDER TYPE *", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        Spacer(modifier = Modifier.height(4.dp))
                        ExposedDropdownMenuBox(
                            expanded = expandedTypeDropdown,
                            onExpandedChange = { if (!isSubmitting && !commandInFlight && !uncertain) expandedTypeDropdown = !expandedTypeDropdown }
                        ) {
                            OutlinedTextField(
                                enabled = !isSubmitting && !commandInFlight && !uncertain && !recoveryBlocked,
                                value = orderType,
                                onValueChange = {},
                                readOnly = true,
                                trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = expandedTypeDropdown) },
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .menuAnchor(),
                                shape = RoundedCornerShape(10.dp)
                            )
                            ExposedDropdownMenu(
                                expanded = expandedTypeDropdown,
                                onDismissRequest = { expandedTypeDropdown = false }
                            ) {
                                orderTypes.forEach { t ->
                                    DropdownMenuItem(
                                        enabled = !isSubmitting && !commandInFlight && !uncertain && !recoveryBlocked,
                                        text = { Text(t, fontSize = 13.sp) },
                                        onClick = {
                                            orderType = t
                                            expandedTypeDropdown = false
                                        }
                                    )
                                }
                            }
                        }
                    }

                    // Priority Dropdown
                    Column(modifier = Modifier.weight(1f)) {
                        Text("PRIORITY *", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        Spacer(modifier = Modifier.height(4.dp))
                        ExposedDropdownMenuBox(
                            expanded = expandedPriorityDropdown,
                            onExpandedChange = { if (!isSubmitting && !commandInFlight && !uncertain) expandedPriorityDropdown = !expandedPriorityDropdown }
                        ) {
                            OutlinedTextField(
                                enabled = !isSubmitting && !commandInFlight && !uncertain && !recoveryBlocked,
                                value = priority,
                                onValueChange = {},
                                readOnly = true,
                                trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = expandedPriorityDropdown) },
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .menuAnchor(),
                                shape = RoundedCornerShape(10.dp)
                            )
                            ExposedDropdownMenu(
                                expanded = expandedPriorityDropdown,
                                onDismissRequest = { expandedPriorityDropdown = false }
                            ) {
                                priorities.forEach { pr ->
                                    DropdownMenuItem(
                                        enabled = !isSubmitting && !commandInFlight && !uncertain && !recoveryBlocked,
                                        text = { Text(pr, fontSize = 13.sp) },
                                        onClick = {
                                            priority = pr
                                            expandedPriorityDropdown = false
                                        }
                                    )
                                }
                            }
                        }
                    }
                }

                Spacer(modifier = Modifier.height(14.dp))

                // Request & Instructions (Web-equivalent 20,000 char max limit)
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text("REQUEST AND INSTRUCTIONS *", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    Text("${details.length} / 20000", fontSize = 10.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                Spacer(modifier = Modifier.height(4.dp))
                OutlinedTextField(
                    enabled = !isSubmitting && !commandInFlight && !uncertain && !recoveryBlocked,
                    value = details,
                    onValueChange = {
                        if (it.length <= 20000) {
                            details = it
                            errorMessage = null
                        }
                    },
                    placeholder = { Text("Specify the test, procedure or referral and the recorded instructions.", fontSize = 13.sp) },
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(120.dp),
                    shape = RoundedCornerShape(10.dp)
                )

                // Error Message Alert
                errorMessage?.let {
                    Spacer(modifier = Modifier.height(10.dp))
                    Surface(
                        shape = RoundedCornerShape(8.dp),
                        color = MaterialTheme.colorScheme.errorContainer.copy(alpha = 0.5f),
                        border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.error.copy(alpha = 0.5f)),
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Text(
                            text = it,
                            color = MaterialTheme.colorScheme.onErrorContainer,
                            fontSize = 12.sp,
                            modifier = Modifier.padding(10.dp)
                        )
                    }
                }

                Spacer(modifier = Modifier.height(20.dp))

                // Action Buttons Row
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    OutlinedButton(
                        onClick = onDismiss,
                        enabled = !isSubmitting && !commandInFlight,
                        shape = RoundedCornerShape(10.dp),
                        modifier = Modifier.weight(1f)
                    ) {
                        Text("Cancel", color = MaterialTheme.colorScheme.onSurface)
                    }

                    Button(
                        onClick = {
                            if (isSubmitting || commandInFlight || recoveryBlocked) return@Button
                            if (!form.currentAccountMatches()) {
                                errorMessage = "The account or server changed. Reopen orders after signing in."
                                return@Button
                            }
                            if (selectedPatientId.isBlank() || details.trim().isBlank()) {
                                errorMessage = "Choose a patient and enter the request instructions."
                                return@Button
                            }
                            isSubmitting = true
                            errorMessage = null
                            scope.launch {
                                try {
                                    val api = RetrofitClient.getInstance(context).getApiService()
                                    val result = if (uncertain) {
                                        val ownerId = SessionManager(context).getUserId() ?: throw java.io.IOException("Account unavailable")
                                        submission.reconcileExact(ownerId) { id ->
                                            val response = api.getOrderReceipt(id)
                                            if (response.code() == 404) null else response.requiredBody().checked(id)
                                        }
                                    } else {
                                        requireNotNull(selectedPatient) { "Reload the selected patient before submitting" }
                                        val canonicalType = NativeOrderKind.fromLabel(orderType).apiValue
                                        val request = CreateOrderRequest(
                                            patientId = selectedPatientId,
                                            patient = selectedPatient.displayName,
                                            consultationId = submission.pending?.consultationId,
                                            type = canonicalType,
                                            details = details.trim(),
                                            priority = priority
                                        )
                                        submission.submit(request) { api.createOrder(it) }
                                    }
                                    if (!form.currentAccountMatches()) throw SessionChangedException()
                                    when (result) {
                                        is OrderSubmissionResult.Confirmed -> onOrderCreated(result.order)
                                        is OrderSubmissionResult.Rejected -> errorMessage = result.message
                                        is OrderSubmissionResult.Unconfirmed -> errorMessage = result.message
                                    }
                                } catch (error: kotlinx.coroutines.CancellationException) {
                                    throw error
                                } catch (e: Exception) {
                                    errorMessage = "The order could not be created. Your entries are retained."
                                } finally {
                                    isSubmitting = false
                                }
                            }
                        },
                        enabled = !isSubmitting && !commandInFlight && !recoveryBlocked && (uncertain || (selectedPatient != null && details.trim().isNotBlank())),
                        colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.primary),
                        shape = RoundedCornerShape(10.dp),
                        modifier = Modifier.weight(1f)
                    ) {
                        if (isSubmitting || commandInFlight) {
                            CircularProgressIndicator(modifier = Modifier.size(16.dp), color = MaterialTheme.colorScheme.surface, strokeWidth = 2.dp)
                        } else {
                            Text(if (uncertain) "Check saved order" else "Create order", fontWeight = FontWeight.Bold)
                        }
                    }
                }
            }
        }
    }

    // Patient Directory Selector Dialog
    if (showPatients) {
        Dialog(
            onDismissRequest = { showPatients = false },
            properties = DialogProperties(usePlatformDefaultWidth = false)
        ) {
            Surface(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(16.dp),
                shape = RoundedCornerShape(16.dp),
                color = MaterialTheme.colorScheme.surface
            ) {
                Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    Text("Choose patient", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                    WorkflowField("Patient name prefix", selector.query, 150, !patientPage.busy) { selector.query = it }
                    Button(
                        onClick = { selector.search() },
                        enabled = !patientPage.busy,
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Text("Search active patients")
                    }
                    WorkflowStatus(patientPage.busy, patientPage.error)
                    Text(
                        "Page ${patientPage.number}: ${patientPage.items.size} matches for ${selector.applied.ifBlank { "all active patients" }}.",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedButton(onClick = { selector.previous() }, enabled = patientPage.previous && !patientPage.busy) {
                            Text("Previous")
                        }
                        OutlinedButton(onClick = { selector.next() }, enabled = patientPage.hasMore && !patientPage.busy) {
                            Text("Next matches")
                        }
                        if (patientPage.error != null) {
                            TextButton(onClick = { selector.retry() }, enabled = !patientPage.busy) {
                                Text("Retry")
                            }
                        }
                    }
                    LazyColumn(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        if (patientPage.started && patientPage.items.isEmpty()) {
                            item { Text("No matching active patients. Try the beginning of the full name.") }
                        }
                        items(patientPage.items, key = { it.id }) { patient ->
                            OutlinedButton(
                                onClick = {
                                    selectedPatientId = patient.id
                                    showPatients = false
                                },
                                enabled = !isSubmitting && !commandInFlight && !uncertain && !recoveryBlocked,
                                modifier = Modifier.fillMaxWidth(),
                                shape = RoundedCornerShape(10.dp)
                            ) {
                                Column(modifier = Modifier.fillMaxWidth(), horizontalAlignment = Alignment.Start) {
                                    Text(patient.displayName, fontWeight = FontWeight.Bold)
                                    Text("MRN: ${patient.mrn ?: "Not recorded"}", style = MaterialTheme.typography.bodySmall)
                                }
                            }
                        }
                    }
                    TextButton(onClick = { showPatients = false }, modifier = Modifier.align(Alignment.End)) {
                        Text("Back to order")
                    }
                }
            }
        }
    }
}

@Composable
fun ClinicalOrderDetailsDialog(
    order: PresentedClinicalOrder,
    isWorking: Boolean,
    workingAction: String?,
    isPdfRecovery: Boolean,
    canGenerate: Boolean,
    actionError: String?,
    onDismiss: () -> Unit,
    onReload: () -> Unit,
    onNavigateToChart: () -> Unit,
    onViewPdf: () -> Unit,
    onGeneratePdf: () -> Unit,
    onViewResult: () -> Unit,
    onUpdateStatus: (String) -> Unit
) {
    var showCancelConfirm by remember { mutableStateOf(false) }

    Dialog(
        onDismissRequest = { if (!isWorking) onDismiss() },
        properties = DialogProperties(usePlatformDefaultWidth = false)
    ) {
        Surface(
            shape = RoundedCornerShape(20.dp),
            color = MaterialTheme.colorScheme.surface,
            modifier = Modifier
                .fillMaxWidth(0.95f)
                .padding(vertical = 16.dp)
        ) {
            Column(
                modifier = Modifier
                    .padding(20.dp)
                    .verticalScroll(rememberScrollState()),
                verticalArrangement = Arrangement.spacedBy(14.dp)
            ) {
                // Header
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Column(modifier = Modifier.weight(1f)) {
                        Text(order.patient, fontSize = 18.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurface)
                        Text("${order.type} · ${order.day}", fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    IconButton(onClick = onDismiss, enabled = !isWorking) {
                        Icon(Icons.Default.Close, contentDescription = "Close", tint = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }

                // Action Error Alert with Reload Button
                actionError?.let { err ->
                    Surface(
                        shape = RoundedCornerShape(10.dp),
                        color = Tone.sunken,
                        border = androidx.compose.foundation.BorderStroke(1.dp, Tone.muted),
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            Text(err, fontSize = 12.sp, color = Tone.ink)
                            TextButton(onClick = onReload, contentPadding = PaddingValues(0.dp)) {
                                Text("Reload latest orders", fontWeight = FontWeight.Bold, color = Tone.ink)
                            }
                        }
                    }
                }

                // Status & Priority Badges Row
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    OrderStatusBadge(bucket = order.bucket, label = order.label)
                    OrderPriorityBadge(priority = order.priority, isUrgent = order.urgent)
                }

                // Full Instructions in Bounded Scroll Area
                Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Text("FULL INSTRUCTIONS", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    Surface(
                        shape = RoundedCornerShape(10.dp),
                        color = MaterialTheme.colorScheme.background,
                        border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Box(
                            modifier = Modifier
                                .fillMaxWidth()
                                .heightIn(max = 200.dp)
                                .verticalScroll(rememberScrollState())
                                .padding(12.dp)
                        ) {
                            Text(
                                text = order.details,
                                fontSize = 13.sp,
                                color = MaterialTheme.colorScheme.onSurface,
                                lineHeight = 19.sp
                            )
                        }
                    }
                }

                // Issued Medications (for prescriptions)
                if (order.medications.isNotEmpty()) {
                    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        Text("ISSUED MEDICATIONS", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        order.medications.forEach { med ->
                            Surface(
                                shape = RoundedCornerShape(10.dp),
                                color = MaterialTheme.colorScheme.background,
                                border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.6f)),
                                modifier = Modifier.fillMaxWidth()
                            ) {
                                Column(modifier = Modifier.padding(10.dp), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                                    Text(med.name ?: "Name not recorded", fontWeight = FontWeight.Bold, fontSize = 13.sp)
                                    med.dosage?.let { Text("Dosage: $it", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant) }
                                    med.frequency?.let { Text("Frequency: $it", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant) }
                                    med.duration?.let { Text("Duration: $it", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant) }
                                    med.sig?.let { Text("Instructions: $it", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant) }
                                    med.quantity?.let { Text("Quantity: $it", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant) }
                                }
                            }
                        }
                    }
                }

                // Prescribing Doctor
                if (!order.doctorName.isNullOrBlank()) {
                    Text(
                        text = "Prescribing doctor: ${order.doctorName}",
                        fontSize = 12.sp,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }

                // Prescription Status / PDF Notice
                if (order.kind == ClinicalOrderKind.PRESCRIPTION) {
                    if (order.documentStatus == "requires-review") {
                        Text(
                            text = "This saved prescription requires clinician review and correction/reissue. Retrying the PDF cannot repair its signed data.",
                            fontSize = 12.sp,
                            color = Tone.muted
                        )
                    } else if (order.pdfUrl.isNullOrBlank() && !canGenerate) {
                        Text(
                            text = "PDF not available for this order",
                            fontSize = 12.sp,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                    Text(
                        text = "Issued prescription instructions are read-only. Review medication changes in the patient chart.",
                        fontSize = 11.sp,
                        color = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.8f)
                    )
                }

                // PDF & Result Actions Row
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    if (!order.pdfUrl.isNullOrBlank() && !isPdfRecovery) {
                        Button(
                            onClick = onViewPdf,
                            colors = ButtonDefaults.buttonColors(containerColor = Tone.review),
                            shape = RoundedCornerShape(10.dp),
                            modifier = Modifier.weight(1f)
                        ) {
                            Icon(Icons.Default.Description, contentDescription = null, modifier = Modifier.size(14.dp))
                            Spacer(modifier = Modifier.width(4.dp))
                            Text("View PDF")
                        }
                    } else if (canGenerate) {
                        Button(
                            onClick = onGeneratePdf,
                            enabled = !isWorking,
                            colors = ButtonDefaults.buttonColors(containerColor = Tone.review),
                            shape = RoundedCornerShape(10.dp),
                            modifier = Modifier.weight(1f)
                        ) {
                            if (isWorking && workingAction == "pdf") {
                                CircularProgressIndicator(modifier = Modifier.size(14.dp), strokeWidth = 2.dp, color = MaterialTheme.colorScheme.surface)
                                Spacer(modifier = Modifier.width(4.dp))
                                Text("Preparing PDF...")
                            } else {
                                Icon(Icons.Default.Description, contentDescription = null, modifier = Modifier.size(14.dp))
                                Spacer(modifier = Modifier.width(4.dp))
                                Text(if (isPdfRecovery || order.documentStatus == "failed") "Retry PDF" else "Generate PDF")
                            }
                        }
                    }

                    if (!order.resultId.isNullOrBlank() || !order.resultUrl.isNullOrBlank()) {
                        Button(
                            onClick = onViewResult,
                            colors = ButtonDefaults.buttonColors(containerColor = Tone.success),
                            shape = RoundedCornerShape(10.dp),
                            modifier = Modifier.weight(1f)
                        ) {
                            Icon(Icons.Default.CheckCircle, contentDescription = null, modifier = Modifier.size(14.dp))
                            Spacer(modifier = Modifier.width(4.dp))
                            Text("Review result")
                        }
                    }
                }

                // Open Patient Chart Link
                OutlinedButton(
                    onClick = onNavigateToChart,
                    enabled = !order.patientId.isNullOrBlank(),
                    shape = RoundedCornerShape(10.dp),
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Icon(Icons.Default.Person, contentDescription = null, modifier = Modifier.size(16.dp))
                    Spacer(modifier = Modifier.width(6.dp))
                    Text("Open patient chart")
                }

                // Doctor Status Management Controls (for non-prescription requests)
                if (order.canManage) {
                    HorizontalDivider(
                        color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.5f),
                        modifier = Modifier.padding(vertical = 4.dp)
                    )
                    Text(
                        text = "Status changes affect this request. Laboratory completion follows result verification.",
                        fontSize = 11.sp,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )

                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        if (order.status == "pending") {
                            Button(
                                onClick = { onUpdateStatus("processing") },
                                enabled = !isWorking,
                                colors = ButtonDefaults.buttonColors(containerColor = Tone.muted),
                                shape = RoundedCornerShape(10.dp),
                                modifier = Modifier.weight(1f)
                            ) {
                                Text("Mark in progress")
                            }
                        }

                        OutlinedButton(
                            onClick = { showCancelConfirm = true },
                            enabled = !isWorking,
                            colors = ButtonDefaults.outlinedButtonColors(contentColor = MaterialTheme.colorScheme.error),
                            shape = RoundedCornerShape(10.dp),
                            modifier = Modifier.weight(1f)
                        ) {
                            Text("Cancel order")
                        }
                    }

                    // Cancellation Confirmation Box
                    if (showCancelConfirm) {
                        Surface(
                            shape = RoundedCornerShape(10.dp),
                            color = Tone.sunken,
                            border = androidx.compose.foundation.BorderStroke(1.dp, Tone.muted),
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                Text("Cancel this ${order.type.lowercase()} for ${order.patient}?", fontSize = 13.sp, fontWeight = FontWeight.SemiBold, color = Tone.ink)
                                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    Button(
                                        onClick = {
                                            showCancelConfirm = false
                                            onUpdateStatus("cancelled")
                                        },
                                        enabled = !isWorking,
                                        colors = ButtonDefaults.buttonColors(containerColor = Tone.problem),
                                        shape = RoundedCornerShape(8.dp)
                                    ) {
                                        Text("Confirm cancellation")
                                    }
                                    OutlinedButton(
                                        onClick = { showCancelConfirm = false },
                                        shape = RoundedCornerShape(8.dp)
                                    ) {
                                        Text("Keep order")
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
