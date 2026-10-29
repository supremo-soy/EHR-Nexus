package com.example.ehrnexus.ui.screens.doctor

import com.example.ehrnexus.data.api.*
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import com.example.ehrnexus.ui.state.NativeOrderFormViewModel
import com.example.ehrnexus.ui.state.DoctorOrdersState
import com.example.ehrnexus.ui.state.DoctorOrderPatientState
import com.example.ehrnexus.data.model.text
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.ui.window.DialogProperties

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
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
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import com.example.ehrnexus.data.api.RetrofitClient
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.ClinicalOrder
import com.example.ehrnexus.data.model.CreateOrderRequest
import com.example.ehrnexus.data.model.Patient
import com.example.ehrnexus.data.model.documentGuidance
import com.example.ehrnexus.ui.components.*
import com.example.ehrnexus.ui.theme.*
import kotlinx.coroutines.launch
import java.text.SimpleDateFormat
import java.util.Locale

fun parseOrderDateToMillis(order: ClinicalOrder): Long {
    when (val d = order.date) {
        is Map<*, *> -> {
            val seconds = (d["_seconds"] as? Number)?.toLong() ?: 0L
            if (seconds > 0) return seconds * 1000L
        }
        is String -> {
            val str = d.trim()
            if (str.isNotBlank()) {
                val formats = listOf(
                    SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss", Locale.US),
                    SimpleDateFormat("yyyy-MM-dd", Locale.US),
                    SimpleDateFormat("MMM dd, yyyy", Locale.US),
                    SimpleDateFormat("MM/dd/yyyy", Locale.US)
                )
                for (sdf in formats) {
                    try {
                        val parsed = sdf.parse(str)
                        if (parsed != null) return parsed.time
                    } catch (_: Exception) {}
                }
            }
        }
        is Number -> return d.toLong()
        else -> {}
    }
    return 0L
}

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

    val doctorName = remember { sessionManager.getUserName() }

    val queue=doctorModel(sessionManager,"doctor-orders-pages"){DoctorOrdersState(sessionManager,RetrofitClient.getInstance(context).getApiService())}
    if(!queue.current())return
    val page by queue.pager.pages.collectAsState()
    val orders=page.items
    val isLoading=page.busy

    // Tab state: "pending", "completed", "all"
    var activeTab by remember { mutableStateOf("pending") }

    // Search and Filters
    var searchQuery by remember { mutableStateOf("") }
    var priorityFilter by remember { mutableStateOf("All") }
    var typeFilter by remember { mutableStateOf("All") }
    var sortField by remember { mutableStateOf("date") }
    var sortDirection by remember { mutableStateOf("desc") }
    var showFilterDialog by remember { mutableStateOf(false) }

    // Dialogs
    val orderForm: NativeOrderFormViewModel = viewModel(key = "native-order:${sessionManager.getUserId()}:${sessionManager.serverSnapshot()}", factory = object: ViewModelProvider.Factory {
        @Suppress("UNCHECKED_CAST")
        override fun <T: ViewModel> create(modelClass: Class<T>): T = NativeOrderFormViewModel(sessionManager) as T
    })
    val orderSubmission = orderForm.submission
    var showNewOrderDialog by remember { mutableStateOf(false) }
    var selectedOrderForDetails by remember { mutableStateOf<ClinicalOrder?>(null) }

    fun loadData(){queue.refresh(activeTab)}
    LaunchedEffect(queue){queue.start()}
    DoctorReadLifecycle(queue,{queue.pause()},{queue.refresh(activeTab)})

    // Status is server-filtered; the remaining controls describe the current page.
    val filteredOrders = remember(orders, activeTab, searchQuery, priorityFilter, typeFilter, sortField, sortDirection) {
        val filtered = orders.filter { order ->
            val matchesTab = when (activeTab) {
                "pending" -> order.status?.lowercase() == "pending"
                "completed" -> order.status?.lowercase() == "completed"
                else -> true
            }

            val query = searchQuery.trim().lowercase()
            val matchesSearch = query.isEmpty() ||
                    (order.patient?.lowercase()?.contains(query) == true) ||
                    (order.details?.lowercase()?.contains(query) == true) ||
                    (order.type?.lowercase()?.contains(query) == true)

            val matchesPriority = priorityFilter == "All" || order.priority?.equals(priorityFilter, ignoreCase = true) == true
            val matchesType = when (typeFilter) {
                "All" -> true
                "Medication", "Prescription" -> order.isPrescription || order.type?.contains("Medication", ignoreCase = true) == true || order.type?.contains("Prescription", ignoreCase = true) == true
                "Laboratory" -> order.isLaboratory || order.type?.contains("Laboratory", ignoreCase = true) == true || order.type?.contains("Lab", ignoreCase = true) == true
                "Imaging" -> order.type?.contains("Imaging", ignoreCase = true) == true
                else -> order.type?.contains(typeFilter, ignoreCase = true) == true
            }

            matchesTab && matchesSearch && matchesPriority && matchesType
        }

        filtered.sortedWith { a, b ->
            val comp = when (sortField) {
                "patient" -> a.patient.orEmpty().compareTo(b.patient.orEmpty(), ignoreCase = true)
                "type" -> a.type.orEmpty().compareTo(b.type.orEmpty(), ignoreCase = true)
                "priority" -> {
                    val pA = if (a.priority.equals("STAT", true) || a.priority.equals("Urgent", true)) 2 else 1
                    val pB = if (b.priority.equals("STAT", true) || b.priority.equals("Urgent", true)) 2 else 1
                    pA.compareTo(pB)
                }
                else -> { // "date" default
                    val timeA = parseOrderDateToMillis(a)
                    val timeB = parseOrderDateToMillis(b)
                    if (timeA != 0L && timeB != 0L) {
                        timeA.compareTo(timeB)
                    } else {
                        a.displayDate.compareTo(b.displayDate, ignoreCase = true)
                    }
                }
            }

            if (sortDirection == "asc") comp else -comp
        }
    }

    val pendingCount = remember(orders) { orders.count { it.status?.lowercase() == "pending" } }
    val completedCount = remember(orders) { orders.count { it.status?.lowercase() == "completed" } }

        Scaffold(
            modifier=Modifier.fillMaxSize(),
            snackbarHost = { SnackbarHost(snackbarHostState) },
            topBar = {NativeAppBar("Orders",onBack=onBack,onRefresh={loadData()})},
            floatingActionButton = {
                ExtendedFloatingActionButton(onClick={showNewOrderDialog=true},modifier=Modifier.sizeIn(minWidth=144.dp,minHeight=56.dp).testTag("new-order-action"),icon={Icon(Icons.Default.Add,null)},text={Text("New Order")})
            },
            containerColor = MaterialTheme.colorScheme.background
        ) { innerPadding ->
            Column(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(innerPadding)
            ) {
                Row(Modifier.fillMaxWidth().padding(horizontal=20.dp,vertical=8.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)) {CareIcon(Icons.Default.Assignment,tone=2);Column(Modifier.weight(1f)){Text("CLINICAL ORDERS",style=MaterialTheme.typography.labelSmall,color=MaterialTheme.colorScheme.primary);Text("Decisions into action",style=MaterialTheme.typography.titleMedium,fontWeight=FontWeight.Bold)}}
                // Tab Selection Bar (Pending, Completed, All)
                Surface(
                    modifier = Modifier.fillMaxWidth(),
                    color = MaterialTheme.colorScheme.surface,
                    border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant)
                ) {
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(horizontal = 16.dp, vertical = 8.dp),
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        TabChip(
                            label = "Pending",
                            count = pendingCount,
                            isSelected = activeTab == "pending",
                            selectedColor = Color(0xFFF59E0B),
                            onClick = { activeTab = "pending";queue.refresh(activeTab) },
                            modifier = Modifier.weight(1f)
                        )
                        TabChip(
                            label = "Completed",
                            count = completedCount,
                            isSelected = activeTab == "completed",
                            selectedColor = SuccessGreen,
                            onClick = { activeTab = "completed";queue.refresh(activeTab) },
                            modifier = Modifier.weight(1f)
                        )
                        TabChip(
                            label = "All Orders",
                            count = orders.size,
                            isSelected = activeTab == "all",
                            selectedColor = MaterialTheme.colorScheme.primary,
                            onClick = { activeTab = "all";queue.refresh(activeTab) },
                            modifier = Modifier.weight(1f)
                        )
                    }
                }

                // Search & Filter Row
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = 16.dp, vertical = 10.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    OutlinedTextField(
                        value = searchQuery,
                        onValueChange = { searchQuery = it },
                        placeholder = { Text("Search by patient or details...", fontSize = 13.sp) },
                        leadingIcon = {
                            Icon(Icons.Default.Search, contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.size(18.dp))
                        },
                        trailingIcon = {
                            if (searchQuery.isNotEmpty()) {
                                IconButton(onClick = { searchQuery = "" }) {
                                    Icon(Icons.Default.Clear, contentDescription = "Clear", modifier = Modifier.size(16.dp))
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

                    // Filter Button
                    Box {
                        Surface(
                            shape = RoundedCornerShape(12.dp),
                            color = if (priorityFilter != "All" || typeFilter != "All") MaterialTheme.colorScheme.primary.copy(alpha = 0.1f) else MaterialTheme.colorScheme.surface,
                            border = androidx.compose.foundation.BorderStroke(
                                1.dp,
                                if (priorityFilter != "All" || typeFilter != "All") MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outlineVariant
                            ),
                            modifier = Modifier
                                .size(48.dp)
                                .clip(RoundedCornerShape(12.dp))
                                .clickable { showFilterDialog = true }
                        ) {
                            Box(contentAlignment = Alignment.Center) {
                                Icon(
                                    Icons.Default.FilterList,
                                    contentDescription = "Filter",
                                    tint = if (priorityFilter != "All" || typeFilter != "All") MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurface
                                )
                                if (priorityFilter != "All" || typeFilter != "All") {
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
                }

                // Quick Sort Controls (matching Web table headers)
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = 16.dp, vertical = 2.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    Text(
                        text = "Sort:",
                        fontSize = 11.sp,
                        fontWeight = FontWeight.Bold,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )

                    listOf(
                        "date" to "Date",
                        "patient" to "Patient",
                        "priority" to "Priority",
                        "type" to "Type"
                    ).forEach { (field, label) ->
                        val isSelected = sortField == field
                        val arrow = if (isSelected) (if (sortDirection == "desc") " ↓" else " ↑") else ""
                        Surface(
                            onClick = {
                                if (sortField == field) {
                                    sortDirection = if (sortDirection == "asc") "desc" else "asc"
                                } else {
                                    sortField = field
                                    sortDirection = if (field == "date") "desc" else "asc"
                                }
                            },
                            shape = RoundedCornerShape(8.dp),
                            color = if (isSelected) MaterialTheme.colorScheme.primary.copy(alpha = 0.12f) else MaterialTheme.colorScheme.surface,
                            border = androidx.compose.foundation.BorderStroke(
                                1.dp,
                                if (isSelected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outlineVariant
                            )
                        ) {
                            Text(
                                text = "$label$arrow",
                                fontSize = 11.sp,
                                fontWeight = if (isSelected) FontWeight.Bold else FontWeight.Medium,
                                color = if (isSelected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurface,
                                modifier = Modifier.padding(horizontal = 8.dp, vertical = 6.dp)
                            )
                        }
                    }
                }

                // Active filter chips indicator
                if (priorityFilter != "All" || typeFilter != "All" || sortField != "date" || sortDirection != "desc") {
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(horizontal = 16.dp, vertical = 2.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(6.dp)
                    ) {
                        Text("Active:", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant, fontWeight = FontWeight.Bold)
                        if (priorityFilter != "All") {
                            FilterTag(text = "Priority: $priorityFilter", onRemove = { priorityFilter = "All" })
                        }
                        if (typeFilter != "All") {
                            FilterTag(text = "Type: $typeFilter", onRemove = { typeFilter = "All" })
                        }
                        if (sortField != "date" || sortDirection != "desc") {
                            val sortLabel = when (sortField) {
                                "patient" -> "Patient"
                                "priority" -> "Priority"
                                "type" -> "Type"
                                else -> "Date"
                            }
                            val dirLabel = if (sortDirection == "desc") "Desc" else "Asc"
                            FilterTag(text = "Sort: $sortLabel ($dirLabel)", onRemove = {
                                sortField = "date"
                                sortDirection = "desc"
                            })
                        }
                        Spacer(modifier = Modifier.weight(1f))
                        Surface(
                            onClick = {
                                priorityFilter = "All"
                                typeFilter = "All"
                                sortField = "date"
                                sortDirection = "desc"
                            },
                            shape = RoundedCornerShape(6.dp),
                            color = DangerRed.copy(alpha = 0.08f)
                        ) {
                            Text(
                                text = "Reset",
                                fontSize = 11.sp,
                                fontWeight = FontWeight.Bold,
                                color = DangerRed,
                                modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp)
                            )
                        }
                    }
                }

                Column(Modifier.fillMaxWidth().padding(horizontal=16.dp),verticalArrangement=Arrangement.spacedBy(4.dp)) {
                    Text("Page ${page.number}: ${orders.size} records. Counts, search, sorting and priority/type filters describe this page; the status tab filters on the server.",style=MaterialTheme.typography.bodySmall)
                    page.error?.let {Text(it,color=MaterialTheme.colorScheme.error)}
                    Row(horizontalArrangement=Arrangement.spacedBy(8.dp)) {
                        OutlinedButton(onClick={queue.previous()},enabled=page.previous && !page.busy){Text("Previous")}
                        OutlinedButton(onClick={queue.next()},enabled=page.hasMore && !page.busy){Text("Next page")}
                        if(page.error!=null)TextButton(onClick={queue.retry()},enabled=!page.busy){Text("Retry page")}
                    }
                    if(page.previous)Text("Back navigation retains the latest 32 page positions. Refresh returns to the first page.",style=MaterialTheme.typography.bodySmall)
                }
                // Content list or Loading / Empty States
                if (isLoading) {
                    Box(modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                        CircularProgressIndicator(color = MaterialTheme.colorScheme.primary)
                    }
                } else if (filteredOrders.isEmpty()) {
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
                                text = "No Orders Found",
                                fontSize = 17.sp,
                                fontWeight = FontWeight.Bold,
                                color = MaterialTheme.colorScheme.onSurface
                            )
                            Spacer(modifier = Modifier.height(6.dp))
                            Text(
                                text = if (searchQuery.isNotBlank() || priorityFilter != "All" || typeFilter != "All")
                                    "Try adjusting your search query or active filters."
                                else
                                    "No matching orders on this page. Continue to the next page when available.",
                                fontSize = 13.sp,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                                textAlign = androidx.compose.ui.text.style.TextAlign.Center
                            )
                            if (searchQuery.isNotBlank() || priorityFilter != "All" || typeFilter != "All" || sortField != "date" || sortDirection != "desc") {
                                Spacer(modifier = Modifier.height(12.dp))
                                TextButton(onClick = {
                                    searchQuery = ""
                                    priorityFilter = "All"
                                    typeFilter = "All"
                                    sortField = "date"
                                    sortDirection = "desc"
                                }) {
                                    Text("Clear All Filters", color = MaterialTheme.colorScheme.primary, fontWeight = FontWeight.Bold)
                                }
                            }
                        }
                    }
                } else {
                    LazyColumn(
                        modifier = Modifier.fillMaxSize(),
                        contentPadding = PaddingValues(start=16.dp,end=16.dp,top=8.dp,bottom=96.dp),
                        verticalArrangement = Arrangement.spacedBy(10.dp)
                    ) {
                        items(filteredOrders, key = { it.id ?: it.hashCode().toString() }) { order ->
                            OrderCard(
                                order = order,
                                isSigning = false,
                                onSign = { selectedOrderForDetails=order },
                                onClick = { selectedOrderForDetails = order }
                            )
                        }
                    }
                }
            }
        }

    // Filter Dialog
    if (showFilterDialog) {
        FilterOrdersDialog(
            currentPriority = priorityFilter,
            currentType = typeFilter,
            currentSortField = sortField,
            currentSortDirection = sortDirection,
            onApply = { prio, type, sField, sDir ->
                priorityFilter = prio
                typeFilter = type
                sortField = sField
                sortDirection = sDir
                showFilterDialog = false
            },
            onDismiss = { showFilterDialog = false }
        )
    }

    // New Order Dialog
    if (showNewOrderDialog) {
        NewOrderDialog(
            form = orderForm,
            onDismiss = { showNewOrderDialog = false },
            onOrderCreated = { createdOrder ->
                queue.refresh(activeTab)
                orderForm.confirmed()
                showNewOrderDialog = false
                scope.launch {
                    snackbarHostState.showSnackbar("Order created successfully!")
                }
            }
        )
    }

    // Order Details Dialog
    selectedOrderForDetails?.let { order ->
        order.id?.let {id->ClinicalOrderDialog(id){selectedOrderForDetails=null;queue.reload()}}
    }
}

@Composable
fun TabChip(
    label: String,
    count: Int,
    isSelected: Boolean,
    selectedColor: Color,
    onClick: () -> Unit,
    modifier: Modifier = Modifier
) {
    Surface(
        shape = RoundedCornerShape(10.dp),
        color = if (isSelected) selectedColor.copy(alpha = 0.12f) else MaterialTheme.colorScheme.background,
        border = androidx.compose.foundation.BorderStroke(
            1.dp,
            if (isSelected) selectedColor else MaterialTheme.colorScheme.outlineVariant
        ),
        modifier = modifier
            .clip(RoundedCornerShape(10.dp))
            .clickable { onClick() }
    ) {
        Row(
            modifier = Modifier.padding(vertical = 8.dp, horizontal = 10.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.Center
        ) {
            Text(
                text = label,
                fontSize = 12.sp,
                fontWeight = if (isSelected) FontWeight.Bold else FontWeight.Medium,
                color = if (isSelected) selectedColor else MaterialTheme.colorScheme.onSurface
            )
            Spacer(modifier = Modifier.width(6.dp))
            Box(
                modifier = Modifier
                    .clip(CircleShape)
                    .background(if (isSelected) selectedColor else MaterialTheme.colorScheme.outlineVariant)
                    .padding(horizontal = 6.dp, vertical = 2.dp)
            ) {
                Text(
                    text = count.toString(),
                    fontSize = 10.sp,
                    fontWeight = FontWeight.Bold,
                    color = MaterialTheme.colorScheme.surface
                )
            }
        }
    }
}

@Composable
fun FilterTag(text: String, onRemove: () -> Unit) {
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
                contentDescription = "Remove",
                tint = MaterialTheme.colorScheme.primary,
                modifier = Modifier
                    .size(12.dp)
                    .clickable { onRemove() }
            )
        }
    }
}

@Composable
fun OrderCard(
    order: ClinicalOrder,
    isSigning: Boolean,
    onSign: () -> Unit,
    onClick: () -> Unit
) {
    val isPending = order.status?.lowercase() == "pending"
    val isUrgent = order.priority?.equals("Urgent", ignoreCase = true) == true || order.priority?.equals("STAT", ignoreCase = true) == true

    Surface(
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(24.dp))
            .clickable { onClick() },
        shape = RoundedCornerShape(24.dp),
        color = MaterialTheme.colorScheme.surface,
        shadowElevation = 1.dp
    ) {
        Column(modifier = Modifier.padding(20.dp)) {
            // Top Row: ID, Priority, Status
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text(
                        text = "Clinical order",
                        fontSize = 12.sp,
                        fontWeight = FontWeight.Bold,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )

                    // Type Badge
                    Surface(
                        shape = RoundedCornerShape(6.dp),
                        color = when {
                            order.isPrescription -> MaterialTheme.colorScheme.primary.copy(alpha = 0.1f)
                            order.isLaboratory -> MaterialTheme.colorScheme.secondaryContainer
                            else -> MaterialTheme.colorScheme.tertiaryContainer
                        }
                    ) {
                        Text(
                            text = order.type ?: "General Order",
                            fontSize = 11.sp,
                            fontWeight = FontWeight.Bold,
                            color = when {
                                order.isPrescription -> MaterialTheme.colorScheme.primary
                                order.isLaboratory -> MaterialTheme.colorScheme.onSecondaryContainer
                                else -> MaterialTheme.colorScheme.onTertiaryContainer
                            },
                            modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp)
                        )
                    }
                }

                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    // Priority Badge
                    Surface(
                        shape = RoundedCornerShape(6.dp),
                        color = if (isUrgent) MaterialTheme.colorScheme.errorContainer else MaterialTheme.colorScheme.background,
                        border = androidx.compose.foundation.BorderStroke(
                            1.dp,
                            if (isUrgent) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.outlineVariant
                        )
                    ) {
                        Row(
                            modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            if (isUrgent) {
                                Icon(Icons.Default.Warning, contentDescription = null, tint = MaterialTheme.colorScheme.onErrorContainer, modifier = Modifier.size(11.dp))
                                Spacer(modifier = Modifier.width(3.dp))
                            }
                            Text(
                                text = order.priority ?: "Routine",
                                fontSize = 10.sp,
                                fontWeight = FontWeight.Bold,
                                color = if (isUrgent) MaterialTheme.colorScheme.onErrorContainer else MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                    }

                    // Status Badge
                    Surface(
                        shape = RoundedCornerShape(6.dp),
                        color = if (isPending) MaterialTheme.colorScheme.tertiaryContainer else MaterialTheme.colorScheme.secondaryContainer
                    ) {
                        Row(
                            modifier = Modifier.padding(horizontal = 8.dp, vertical = 3.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Box(
                                modifier = Modifier
                                    .size(6.dp)
                                    .clip(CircleShape)
                                    .background(if (isPending) MaterialTheme.colorScheme.onTertiaryContainer else MaterialTheme.colorScheme.onSecondaryContainer)
                            )
                            Spacer(modifier = Modifier.width(4.dp))
                            Text(
                                text = order.status?.replaceFirstChar { it.uppercase() } ?: "Unknown",
                                fontSize = 11.sp,
                                fontWeight = FontWeight.Bold,
                                color = if (isPending) MaterialTheme.colorScheme.onTertiaryContainer else MaterialTheme.colorScheme.onSecondaryContainer
                            )
                        }
                    }
                }
            }

            Spacer(modifier = Modifier.height(10.dp))

            // Patient Name
            Text(
                text = order.displayPatient,
                fontSize = 16.sp,
                fontWeight = FontWeight.ExtraBold,
                color = MaterialTheme.colorScheme.onSurface
            )

            // Order Details / Medication text
            val detailsText = order.details ?: order.medications?.joinToString("; ") { it.displaySummary } ?: "No details provided"
            Text(
                text = detailsText,
                fontSize = 13.sp,
                color = MaterialTheme.colorScheme.onSurface.copy(alpha = 0.8f),
                maxLines = 2,
                overflow = TextOverflow.Ellipsis,
                modifier = Modifier.padding(vertical = 4.dp)
            )

            HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.5f), modifier = Modifier.padding(vertical = 8.dp))

            // Bottom row: Date, Doctor, Action
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                Column {
                    Text(
                        text = "Date: ${order.displayDate}",
                        fontSize = 11.sp,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    if (!order.doctorName.isNullOrBlank()) {
                        Text(
                            text = "By: ${order.doctorName}",
                            fontSize = 11.sp,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                }

                if (order.isPrescription && order.documentStatus == "requires-review") {
                    Text(order.documentGuidance(), color = MaterialTheme.colorScheme.error, fontSize = 12.sp, modifier = Modifier.weight(1f))
                } else if (order.needsDocumentGeneration) {
                    Button(
                        onClick = onSign,
                        enabled = !isSigning,
                        colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.primary),
                        shape = RoundedCornerShape(8.dp),
                        contentPadding = PaddingValues(horizontal = 14.dp, vertical = 6.dp)
                    ) {
                        if (isSigning) {
                            CircularProgressIndicator(
                                modifier = Modifier.size(14.dp),
                                color = MaterialTheme.colorScheme.surface,
                                strokeWidth = 2.dp
                            )
                        } else {
                            Icon(Icons.Default.Check, contentDescription = null, modifier = Modifier.size(14.dp))
                            Spacer(modifier = Modifier.width(4.dp))
                            Text("Generate PDF", fontSize = 12.sp, fontWeight = FontWeight.Bold)
                        }
                    }
                } else {
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        modifier = Modifier.padding(end = 4.dp)
                    ) {
                        Icon(Icons.Default.CheckCircle, contentDescription = null, tint = MaterialTheme.colorScheme.secondary, modifier = Modifier.size(16.dp))
                        Spacer(modifier = Modifier.width(4.dp))
                        Text(if (order.isPrescription) "PDF: ${order.documentStatus ?: "unavailable"}" else order.status ?: "Unknown", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
            }
        }
    }
}

@Composable
fun FilterOrdersDialog(
    currentPriority: String,
    currentType: String,
    currentSortField: String,
    currentSortDirection: String,
    onApply: (priority: String, type: String, sortField: String, sortDirection: String) -> Unit,
    onDismiss: () -> Unit
) {
    var selectedPriority by remember { mutableStateOf(currentPriority) }
    var selectedType by remember { mutableStateOf(currentType) }
    var selectedSortField by remember { mutableStateOf(currentSortField) }
    var selectedSortDirection by remember { mutableStateOf(currentSortDirection) }

    val priorities = listOf("All", "Urgent", "Routine", "STAT")
    val types = listOf("All", "Medication", "Laboratory", "Imaging", "Referral")
    val sortFields = listOf("date" to "Date", "patient" to "Patient", "priority" to "Priority", "type" to "Type")

    Dialog(onDismissRequest = onDismiss) {
        Surface(
            shape = RoundedCornerShape(18.dp),
            color = MaterialTheme.colorScheme.surface,
            modifier = Modifier.fillMaxWidth()
        ) {
            Column(modifier = Modifier.padding(20.dp)) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text("Filter & Sort Orders", fontSize = 17.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurface)
                    IconButton(onClick = onDismiss) {
                        Icon(Icons.Default.Close, contentDescription = "Close", tint = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }

                Spacer(modifier = Modifier.height(14.dp))

                // Sort By Section
                Text("SORT BY", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurfaceVariant, letterSpacing = 0.5.sp)
                Spacer(modifier = Modifier.height(8.dp))
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    sortFields.forEach { (field, label) ->
                        val selected = selectedSortField == field
                        Surface(
                            shape = RoundedCornerShape(8.dp),
                            color = if (selected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.background,
                            border = androidx.compose.foundation.BorderStroke(1.dp, if (selected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outlineVariant),
                            modifier = Modifier
                                .weight(1f)
                                .clip(RoundedCornerShape(8.dp))
                                .clickable { selectedSortField = field }
                        ) {
                            Text(
                                text = label,
                                fontSize = 11.sp,
                                fontWeight = FontWeight.Bold,
                                color = if (selected) MaterialTheme.colorScheme.surface else MaterialTheme.colorScheme.onSurface,
                                textAlign = androidx.compose.ui.text.style.TextAlign.Center,
                                modifier = Modifier.padding(vertical = 8.dp)
                            )
                        }
                    }
                }

                Spacer(modifier = Modifier.height(14.dp))

                // Sort Direction
                Text("ORDER / DIRECTION", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurfaceVariant, letterSpacing = 0.5.sp)
                Spacer(modifier = Modifier.height(8.dp))
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    val isDesc = selectedSortDirection == "desc"
                    Surface(
                        shape = RoundedCornerShape(8.dp),
                        color = if (isDesc) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.background,
                        border = androidx.compose.foundation.BorderStroke(1.dp, if (isDesc) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outlineVariant),
                        modifier = Modifier
                            .weight(1f)
                            .clip(RoundedCornerShape(8.dp))
                            .clickable { selectedSortDirection = "desc" }
                    ) {
                        Text(
                            text = "Descending (↓)",
                            fontSize = 11.sp,
                            fontWeight = FontWeight.Bold,
                            color = if (isDesc) MaterialTheme.colorScheme.surface else MaterialTheme.colorScheme.onSurface,
                            textAlign = androidx.compose.ui.text.style.TextAlign.Center,
                            modifier = Modifier.padding(vertical = 8.dp)
                        )
                    }

                    val isAsc = selectedSortDirection == "asc"
                    Surface(
                        shape = RoundedCornerShape(8.dp),
                        color = if (isAsc) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.background,
                        border = androidx.compose.foundation.BorderStroke(1.dp, if (isAsc) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outlineVariant),
                        modifier = Modifier
                            .weight(1f)
                            .clip(RoundedCornerShape(8.dp))
                            .clickable { selectedSortDirection = "asc" }
                    ) {
                        Text(
                            text = "Ascending (↑)",
                            fontSize = 11.sp,
                            fontWeight = FontWeight.Bold,
                            color = if (isAsc) MaterialTheme.colorScheme.surface else MaterialTheme.colorScheme.onSurface,
                            textAlign = androidx.compose.ui.text.style.TextAlign.Center,
                            modifier = Modifier.padding(vertical = 8.dp)
                        )
                    }
                }

                Spacer(modifier = Modifier.height(14.dp))

                // Priority Options
                Text("PRIORITY", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurfaceVariant, letterSpacing = 0.5.sp)
                Spacer(modifier = Modifier.height(8.dp))
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    priorities.forEach { prio ->
                        val selected = selectedPriority == prio
                        Surface(
                            shape = RoundedCornerShape(8.dp),
                            color = if (selected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.background,
                            border = androidx.compose.foundation.BorderStroke(1.dp, if (selected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outlineVariant),
                            modifier = Modifier
                                .weight(1f)
                                .clip(RoundedCornerShape(8.dp))
                                .clickable { selectedPriority = prio }
                        ) {
                            Text(
                                text = prio,
                                fontSize = 11.sp,
                                fontWeight = FontWeight.Bold,
                                color = if (selected) MaterialTheme.colorScheme.surface else MaterialTheme.colorScheme.onSurface,
                                textAlign = androidx.compose.ui.text.style.TextAlign.Center,
                                modifier = Modifier.padding(vertical = 8.dp)
                            )
                        }
                    }
                }

                Spacer(modifier = Modifier.height(14.dp))

                // Type Options
                Text("ORDER TYPE", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurfaceVariant, letterSpacing = 0.5.sp)
                Spacer(modifier = Modifier.height(8.dp))
                Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    types.forEach { typ ->
                        val selected = selectedType == typ
                        Surface(
                            shape = RoundedCornerShape(8.dp),
                            color = if (selected) MaterialTheme.colorScheme.primary.copy(alpha = 0.1f) else MaterialTheme.colorScheme.background,
                            border = androidx.compose.foundation.BorderStroke(1.dp, if (selected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outlineVariant),
                            modifier = Modifier
                                .fillMaxWidth()
                                .clip(RoundedCornerShape(8.dp))
                                .clickable { selectedType = typ }
                        ) {
                            Row(
                                modifier = Modifier.padding(horizontal = 12.dp, vertical = 8.dp),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.SpaceBetween
                            ) {
                                Text(
                                    text = typ,
                                    fontSize = 13.sp,
                                    fontWeight = if (selected) FontWeight.Bold else FontWeight.Normal,
                                    color = if (selected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurface
                                )
                                if (selected) {
                                    Icon(Icons.Default.Check, contentDescription = null, tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(16.dp))
                                }
                            }
                        }
                    }
                }

                Spacer(modifier = Modifier.height(20.dp))

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    OutlinedButton(
                        onClick = {
                            selectedPriority = "All"
                            selectedType = "All"
                            selectedSortField = "date"
                            selectedSortDirection = "desc"
                        },
                        shape = RoundedCornerShape(10.dp),
                        modifier = Modifier.weight(1f)
                    ) {
                        Text("Reset", color = MaterialTheme.colorScheme.onSurface)
                    }

                    Button(
                        onClick = { onApply(selectedPriority, selectedType, selectedSortField, selectedSortDirection) },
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
fun NewOrderDialog(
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
    var errorMessage by remember { mutableStateOf<String?>(form.recoveryError.value ?: if (uncertain) "A retained request needs confirmation. Check saved orders before creating another request." else null) }

    var expandedTypeDropdown by remember { mutableStateOf(false) }
    var expandedPriorityDropdown by remember { mutableStateOf(false) }

    val orderTypes = NativeOrderKind.values().map { it.label }
    val priorities = listOf("Routine", "Urgent", "STAT")

    val owner=doctorStore()?:return
    val selector=doctorModel(owner,"order-patient-selector"){DoctorOrderPatientState(owner,RetrofitClient.getInstance(context).getApiService())}
    if(!selector.current() || !form.currentAccountMatches())return
    val patientPage by selector.pager.pages.collectAsState()
    val selectedPatient=selector.patient?.takeIf {it.id==selectedPatientId}
    var showPatients by remember {mutableStateOf(false)}
    LaunchedEffect(selectedPatientId){if(selectedPatientId.isNotBlank())selector.choose(selectedPatientId)}
    DisposableEffect(selector){onDispose {selector.pause()}}

    Dialog(onDismissRequest = { if (!isSubmitting && !commandInFlight) onDismiss() },properties=DialogProperties(usePlatformDefaultWidth=false)) {
        Surface(
            shape = RoundedCornerShape(20.dp),
            color = MaterialTheme.colorScheme.surface,
            modifier = Modifier.fillMaxWidth()
        ) {
            Column(
                modifier = Modifier
                    .padding(20.dp)
                    .fillMaxWidth().heightIn(max=680.dp).verticalScroll(rememberScrollState())
            ) {
                Text(
                    text = "Create Clinical Order",
                    fontSize = 18.sp,
                    fontWeight = FontWeight.Bold,
                    color = MaterialTheme.colorScheme.onSurface
                )
                Text(
                    text = "Request a laboratory test, imaging or referral",
                    fontSize = 12.sp,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )

                Spacer(modifier = Modifier.height(14.dp))

                Text("Patient",style=MaterialTheme.typography.titleSmall)
                Text(selectedPatient?.displayName ?: selectedPatientId.takeIf {it.isNotBlank()}?.let {"Selected record: $it (reload details before a new order)"} ?: "No patient selected")
                if(selector.busy)LinearProgressIndicator(Modifier.fillMaxWidth())
                selector.message?.let {Text(it,color=MaterialTheme.colorScheme.error)}
                if(!uncertain)OutlinedButton(onClick={showPatients=true;selector.start()},enabled=!isSubmitting && !commandInFlight && !recoveryBlocked){Text("Search / choose patient")}
                if(selectedPatientId.isNotBlank())TextButton(onClick={selector.choose(selectedPatientId)},enabled=!selector.busy && !isSubmitting && !commandInFlight){Text("Reload selected patient")}
                Spacer(modifier = Modifier.height(10.dp))

                // Type & Priority Row
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    // Type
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
                                        text = { Text(t, fontSize = 12.sp) },
                                        onClick = {
                                            orderType = t
                                            expandedTypeDropdown = false
                                        }
                                    )
                                }
                            }
                        }
                    }

                    // Priority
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
                                        text = { Text(pr, fontSize = 12.sp) },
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

                Spacer(modifier = Modifier.height(10.dp))

                // Details / Instructions
                Text("ORDER DETAILS / INSTRUCTIONS *", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Spacer(modifier = Modifier.height(4.dp))
                OutlinedTextField(
                    enabled = !isSubmitting && !commandInFlight && !uncertain && !recoveryBlocked,
                    value = details,
                    onValueChange = { if(it.length<=3000){details = it; errorMessage = null} },
                    placeholder = { Text("e.g. Complete Blood Count (CBC) with differential...", fontSize = 13.sp) },
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(100.dp),
                    shape = RoundedCornerShape(10.dp)
                )

                errorMessage?.let {
                    Spacer(modifier = Modifier.height(8.dp))
                    Text(text = it, color = DangerRed, fontSize = 12.sp)
                }

                Spacer(modifier = Modifier.height(18.dp))

                // Submit Row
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
                            if (selectedPatientId.isBlank() || details.isBlank()) {
                                errorMessage = "Please select a patient and fill in details."
                                return@Button
                            }
                            isSubmitting = true
                            errorMessage = null
                            scope.launch {
                                try {
                                    val api = RetrofitClient.getInstance(context).getApiService()
                                    val result = if (uncertain) {
                                        val owner = SessionManager(context).getUserId() ?: throw java.io.IOException("Account unavailable")
                                        submission.reconcileExact(owner) {id->
                                            val response=api.getOrderReceipt(id)
                                            if(response.code()==404)null else response.requiredBody().checked(id)
                                        }
                                    } else {
                                        requireNotNull(selectedPatient) {"Reload the selected patient before submitting"}
                                        val request = CreateOrderRequest(
                                            patientId = selectedPatientId,
                                            patient = selectedPatient?.displayName ?: "Patient",
                                            consultationId = submission.pending?.consultationId,
                                            type = NativeOrderKind.fromLabel(orderType).apiValue,
                                            details = details.trim(), priority = priority
                                        )
                                        submission.submit(request) { api.createOrder(it) }
                                    }
                                    if(!form.currentAccountMatches())throw SessionChangedException()
                                    when (result) {
                                        is OrderSubmissionResult.Confirmed -> onOrderCreated(result.order)
                                        is OrderSubmissionResult.Rejected -> errorMessage = result.message
                                        is OrderSubmissionResult.Unconfirmed -> errorMessage = result.message
                                    }
                                } catch (error: kotlinx.coroutines.CancellationException) { throw error }
                                catch (_: Exception) { errorMessage = "Order outcome could not be confirmed. Review saved orders before repeating this action." }
                                finally { isSubmitting = false }
                            }
                        },
                        enabled = !isSubmitting && !commandInFlight && !recoveryBlocked && (uncertain || selectedPatient!=null),
                        colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.primary),
                        shape = RoundedCornerShape(10.dp),
                        modifier = Modifier.weight(1f)
                    ) {
                        if (isSubmitting || commandInFlight) {
                            CircularProgressIndicator(modifier = Modifier.size(16.dp), color = MaterialTheme.colorScheme.surface, strokeWidth = 2.dp)
                        } else {
                            Text(if (uncertain) "Check saved order" else "Submit Order")
                        }
                    }
                }
            }
        }
    }
    if(showPatients)Dialog(onDismissRequest={showPatients=false},properties=DialogProperties(usePlatformDefaultWidth=false)) {
        Surface(Modifier.fillMaxSize(),color=MaterialTheme.colorScheme.surface){Column(Modifier.padding(16.dp),verticalArrangement=Arrangement.spacedBy(8.dp)) {
            Text("Choose patient",style=MaterialTheme.typography.titleLarge)
            WorkflowField("Patient name prefix",selector.query,150,!patientPage.busy){selector.query=it}
            Button(onClick={selector.search()},enabled=!patientPage.busy){Text("Search active patients")}
            WorkflowStatus(patientPage.busy,patientPage.error)
            Text("Page ${patientPage.number}; ${patientPage.items.size} matches for ${selector.applied.ifBlank {"all active patients"}}. Selected patient stays unchanged while paging.")
            Row(horizontalArrangement=Arrangement.spacedBy(8.dp)) {
                OutlinedButton(onClick={selector.previous()},enabled=patientPage.previous && !patientPage.busy){Text("Previous")}
                OutlinedButton(onClick={selector.next()},enabled=patientPage.hasMore && !patientPage.busy){Text("Next matches")}
                if(patientPage.error!=null)TextButton(onClick={selector.retry()},enabled=!patientPage.busy){Text("Retry")}
            }
            LazyColumn(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(8.dp)) {
                if(patientPage.started && patientPage.items.isEmpty())item {Text("No matches on this page.")}
                items(patientPage.items,key={it.id}) {patient->OutlinedButton(onClick={selectedPatientId=patient.id;showPatients=false},enabled=!isSubmitting && !commandInFlight && !uncertain && !recoveryBlocked,modifier=Modifier.fillMaxWidth()) {
                    Column {Text(patient.displayName);Text("MRN: ${patient.mrn ?: "Not recorded"} ? Record ${patient.id}",style=MaterialTheme.typography.bodySmall)}
                }}
            }
            TextButton(onClick={showPatients=false}){Text("Back to order")}
        }}
    }

}

@Composable
fun OrderDetailsDialog(
    order: ClinicalOrder,
    isSigning: Boolean,
    onSign: () -> Unit,
    onDismiss: () -> Unit
) {
    val isPending = order.status?.lowercase() == "pending"

    Dialog(onDismissRequest = onDismiss) {
        Surface(
            shape = RoundedCornerShape(20.dp),
            color = MaterialTheme.colorScheme.surface,
            modifier = Modifier.fillMaxWidth()
        ) {
            Column(modifier = Modifier.padding(20.dp)) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Column {
                        Text("Order Details", fontSize = 18.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurface)
                        Text("Clinical order", fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    IconButton(onClick = onDismiss) {
                        Icon(Icons.Default.Close, contentDescription = "Close", tint = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }

                HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant, modifier = Modifier.padding(vertical = 12.dp))

                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    DetailRow(label = "Patient", value = order.displayPatient)
                    DetailRow(label = "Order Type", value = order.type ?: "General")
                    DetailRow(label = "Priority", value = order.priority ?: "Routine")
                    DetailRow(label = "Status", value = order.status?.replaceFirstChar { it.uppercase() } ?: "Pending")
                    if (order.isPrescription) {
                        DetailRow(label = "Document", value = order.documentStatus ?: "Unavailable")
                        Text(order.documentGuidance(), fontSize = 12.sp, color = if (order.documentStatus == "requires-review") MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    DetailRow(label = "Date", value = order.displayDate)
                    if (!order.doctorName.isNullOrBlank()) {
                        DetailRow(label = "Prescribing Doctor", value = order.doctorName)
                    }
                }

                Spacer(modifier = Modifier.height(14.dp))

                Text("INSTRUCTIONS & DETAILS", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Surface(
                    shape = RoundedCornerShape(10.dp),
                    color = MaterialTheme.colorScheme.background,
                    border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(top = 4.dp)
                ) {
                    Text(
                        text = order.details ?: "No instructions specified.",
                        fontSize = 13.sp,
                        color = MaterialTheme.colorScheme.onSurface,
                        modifier = Modifier.padding(12.dp)
                    )
                }

                if (!order.medications.isNullOrEmpty()) {
                    Spacer(modifier = Modifier.height(12.dp))
                    Text("MEDICATIONS", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    Spacer(modifier = Modifier.height(4.dp))
                    order.medications.forEach { med ->
                        Surface(
                            shape = RoundedCornerShape(8.dp),
                            color = MaterialTheme.colorScheme.primary.copy(alpha = 0.06f),
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(vertical = 2.dp)
                        ) {
                            Text(
                                text = "• ${med.displaySummary}",
                                fontSize = 12.sp,
                                color = MaterialTheme.colorScheme.onSurface,
                                modifier = Modifier.padding(8.dp)
                            )
                        }
                    }
                }

                Spacer(modifier = Modifier.height(20.dp))

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    OutlinedButton(
                        onClick = onDismiss,
                        shape = RoundedCornerShape(10.dp),
                        modifier = Modifier.weight(1f)
                    ) {
                        Text("Close", color = MaterialTheme.colorScheme.onSurface)
                    }

                    if (order.needsDocumentGeneration) {
                        Button(
                            onClick = onSign,
                            enabled = !isSigning,
                            colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.primary),
                            shape = RoundedCornerShape(10.dp),
                            modifier = Modifier.weight(1f)
                        ) {
                            if (isSigning) {
                                CircularProgressIndicator(modifier = Modifier.size(16.dp), color = MaterialTheme.colorScheme.surface, strokeWidth = 2.dp)
                            } else {
                                Icon(Icons.Default.Check, contentDescription = null, modifier = Modifier.size(16.dp))
                                Spacer(modifier = Modifier.width(4.dp))
                                Text("Generate PDF")
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
fun DetailRow(label: String, value: String) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween
    ) {
        Text(text = label, fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
        Text(text = value, fontSize = 13.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurface)
    }
}
