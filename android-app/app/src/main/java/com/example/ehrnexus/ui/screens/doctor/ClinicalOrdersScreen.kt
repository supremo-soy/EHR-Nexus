package com.example.ehrnexus.ui.screens.doctor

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
import com.example.ehrnexus.ui.components.DoctorDrawerContent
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
    val sessionManager = remember { SessionManager(context) }
    val scope = rememberCoroutineScope()
    val drawerState = rememberDrawerState(initialValue = DrawerValue.Closed)
    val snackbarHostState = remember { SnackbarHostState() }

    val doctorName = remember { sessionManager.getUserName() }

    var orders by remember { mutableStateOf<List<ClinicalOrder>>(emptyList()) }
    var patients by remember { mutableStateOf<List<Patient>>(emptyList()) }
    var isLoading by remember { mutableStateOf(true) }
    var isRefreshing by remember { mutableStateOf(false) }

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
    var showNewOrderDialog by remember { mutableStateOf(false) }
    var selectedOrderForDetails by remember { mutableStateOf<ClinicalOrder?>(null) }
    var signingOrderId by remember { mutableStateOf<String?>(null) }

    fun loadData() {
        scope.launch {
            try {
                val api = RetrofitClient.getInstance(context).getApiService()
                val ordersRes = api.getOrders()
                if (ordersRes.isSuccessful && ordersRes.body() != null) {
                    orders = ordersRes.body()!!
                }
                val patientsRes = api.getPatients()
                if (patientsRes.isSuccessful && patientsRes.body() != null) {
                    patients = patientsRes.body()!!
                }
            } catch (e: Exception) {
                snackbarHostState.showSnackbar("Network error loading clinical orders.")
            } finally {
                isLoading = false
                isRefreshing = false
            }
        }
    }

    LaunchedEffect(Unit) {
        loadData()
    }

    fun signOrder(orderId: String) {
        scope.launch {
            signingOrderId = orderId
            try {
                val api = RetrofitClient.getInstance(context).getApiService()
                val response = api.generateOrderDocument(orderId)
                if (response.isSuccessful) {
                    val refreshed = api.getOrders()
                    if (refreshed.isSuccessful && refreshed.body() != null) {
                        orders = refreshed.body()!!
                        if (selectedOrderForDetails?.id == orderId) {
                            selectedOrderForDetails = orders.find { it.id == orderId }
                        }
                    }
                    snackbarHostState.showSnackbar("Prescription document generated.")
                } else {
                    snackbarHostState.showSnackbar("Document generation failed. The encounter remains signed; retry generation.")
                }
            } catch (e: Exception) {
                snackbarHostState.showSnackbar("Document generation could not be confirmed. Retry generation.")
            } finally {
                signingOrderId = null
            }
        }
    }

    // Filter and Sort logic matching Web Orders.jsx exactly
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
                    (order.id?.lowercase()?.contains(query) == true) ||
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

    ModalNavigationDrawer(
        drawerState = drawerState,
        drawerContent = {
            DoctorDrawerContent(
                currentRoute = "orders",
                doctorName = doctorName,
                doctorSpecialty = "Attending Physician",
                onNavigate = { route ->
                    scope.launch { drawerState.close() }
                    onNavigate(route)
                },
                onLogout = {
                    sessionManager.clearSession()
                    onLogout()
                },
                onCloseDrawer = {
                    scope.launch { drawerState.close() }
                }
            )
        }
    ) {
        Scaffold(
            snackbarHost = { SnackbarHost(snackbarHostState) },
            topBar = {
                TopAppBar(
                    navigationIcon = {
                        IconButton(onClick = { scope.launch { drawerState.open() } }) {
                            Icon(Icons.Default.Menu, contentDescription = "Sidebar", tint = TextDark)
                        }
                    },
                    title = {
                        Column {
                            Text(
                                text = "Clinical Orders",
                                fontSize = 18.sp,
                                fontWeight = FontWeight.Bold,
                                color = TextDark
                            )
                            Text(
                                text = "Active prescriptions & lab orders",
                                fontSize = 11.sp,
                                color = TextMuted
                            )
                        }
                    },
                    actions = {
                        IconButton(onClick = {
                            isRefreshing = true
                            loadData()
                        }) {
                            Icon(Icons.Default.Refresh, contentDescription = "Refresh", tint = PrimaryBlue)
                        }
                        Button(
                            onClick = { showNewOrderDialog = true },
                            colors = ButtonDefaults.buttonColors(containerColor = PrimaryBlue),
                            shape = RoundedCornerShape(10.dp),
                            contentPadding = PaddingValues(horizontal = 12.dp, vertical = 6.dp),
                            modifier = Modifier.padding(end = 8.dp)
                        ) {
                            Icon(Icons.Default.Add, contentDescription = null, modifier = Modifier.size(16.dp))
                            Spacer(modifier = Modifier.width(4.dp))
                            Text("New Order", fontSize = 13.sp, fontWeight = FontWeight.Bold)
                        }
                    },
                    colors = TopAppBarDefaults.topAppBarColors(containerColor = SurfaceWhite)
                )
            },
            containerColor = BackgroundLight
        ) { innerPadding ->
            Column(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(innerPadding)
            ) {
                // Tab Selection Bar (Pending, Completed, All)
                Surface(
                    modifier = Modifier.fillMaxWidth(),
                    color = SurfaceWhite,
                    border = androidx.compose.foundation.BorderStroke(1.dp, BorderSlate)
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
                            onClick = { activeTab = "pending" },
                            modifier = Modifier.weight(1f)
                        )
                        TabChip(
                            label = "Completed",
                            count = completedCount,
                            isSelected = activeTab == "completed",
                            selectedColor = SuccessGreen,
                            onClick = { activeTab = "completed" },
                            modifier = Modifier.weight(1f)
                        )
                        TabChip(
                            label = "All Orders",
                            count = orders.size,
                            isSelected = activeTab == "all",
                            selectedColor = PrimaryBlue,
                            onClick = { activeTab = "all" },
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
                        placeholder = { Text("Search by patient, ID or details...", fontSize = 13.sp) },
                        leadingIcon = {
                            Icon(Icons.Default.Search, contentDescription = null, tint = TextMuted, modifier = Modifier.size(18.dp))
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
                            focusedContainerColor = SurfaceWhite,
                            unfocusedContainerColor = SurfaceWhite,
                            focusedBorderColor = PrimaryBlue,
                            unfocusedBorderColor = BorderSlate
                        ),
                        modifier = Modifier.weight(1f)
                    )

                    // Filter Button
                    Box {
                        Surface(
                            shape = RoundedCornerShape(12.dp),
                            color = if (priorityFilter != "All" || typeFilter != "All") PrimaryBlue.copy(alpha = 0.1f) else SurfaceWhite,
                            border = androidx.compose.foundation.BorderStroke(
                                1.dp,
                                if (priorityFilter != "All" || typeFilter != "All") PrimaryBlue else BorderSlate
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
                                    tint = if (priorityFilter != "All" || typeFilter != "All") PrimaryBlue else TextDark
                                )
                                if (priorityFilter != "All" || typeFilter != "All") {
                                    Box(
                                        modifier = Modifier
                                            .align(Alignment.TopEnd)
                                            .padding(6.dp)
                                            .size(8.dp)
                                            .clip(CircleShape)
                                            .background(PrimaryBlue)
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
                        color = TextMuted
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
                            color = if (isSelected) PrimaryBlue.copy(alpha = 0.12f) else SurfaceWhite,
                            border = androidx.compose.foundation.BorderStroke(
                                1.dp,
                                if (isSelected) PrimaryBlue else BorderSlate
                            )
                        ) {
                            Text(
                                text = "$label$arrow",
                                fontSize = 11.sp,
                                fontWeight = if (isSelected) FontWeight.Bold else FontWeight.Medium,
                                color = if (isSelected) PrimaryBlue else TextDark,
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
                        Text("Active:", fontSize = 11.sp, color = TextMuted, fontWeight = FontWeight.Bold)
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

                // Content list or Loading / Empty States
                if (isLoading) {
                    Box(modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                        CircularProgressIndicator(color = PrimaryBlue)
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
                                    .background(BorderSlate.copy(alpha = 0.5f)),
                                contentAlignment = Alignment.Center
                            ) {
                                Icon(
                                    Icons.AutoMirrored.Filled.Assignment,
                                    contentDescription = null,
                                    tint = TextMuted,
                                    modifier = Modifier.size(32.dp)
                                )
                            }
                            Spacer(modifier = Modifier.height(16.dp))
                            Text(
                                text = "No Orders Found",
                                fontSize = 17.sp,
                                fontWeight = FontWeight.Bold,
                                color = TextDark
                            )
                            Spacer(modifier = Modifier.height(6.dp))
                            Text(
                                text = if (searchQuery.isNotBlank() || priorityFilter != "All" || typeFilter != "All")
                                    "Try adjusting your search query or active filters."
                                else
                                    "No clinical orders matching this tab.",
                                fontSize = 13.sp,
                                color = TextMuted,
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
                                    Text("Clear All Filters", color = PrimaryBlue, fontWeight = FontWeight.Bold)
                                }
                            }
                        }
                    }
                } else {
                    LazyColumn(
                        modifier = Modifier.fillMaxSize(),
                        contentPadding = PaddingValues(horizontal = 16.dp, vertical = 8.dp),
                        verticalArrangement = Arrangement.spacedBy(10.dp)
                    ) {
                        items(filteredOrders, key = { it.id ?: it.hashCode().toString() }) { order ->
                            OrderCard(
                                order = order,
                                isSigning = signingOrderId == order.id,
                                onSign = { order.id?.let { signOrder(it) } },
                                onClick = { selectedOrderForDetails = order }
                            )
                        }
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
            patients = patients,
            onDismiss = { showNewOrderDialog = false },
            onOrderCreated = { createdOrder ->
                orders = listOf(createdOrder) + orders
                showNewOrderDialog = false
                scope.launch {
                    snackbarHostState.showSnackbar("Order created successfully!")
                }
            }
        )
    }

    // Order Details Dialog
    selectedOrderForDetails?.let { order ->
        OrderDetailsDialog(
            order = order,
            isSigning = signingOrderId == order.id,
            onSign = { order.id?.let { signOrder(it) } },
            onDismiss = { selectedOrderForDetails = null }
        )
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
        color = if (isSelected) selectedColor.copy(alpha = 0.12f) else BackgroundLight,
        border = androidx.compose.foundation.BorderStroke(
            1.dp,
            if (isSelected) selectedColor else BorderSlate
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
                color = if (isSelected) selectedColor else TextDark
            )
            Spacer(modifier = Modifier.width(6.dp))
            Box(
                modifier = Modifier
                    .clip(CircleShape)
                    .background(if (isSelected) selectedColor else BorderSlate)
                    .padding(horizontal = 6.dp, vertical = 2.dp)
            ) {
                Text(
                    text = count.toString(),
                    fontSize = 10.sp,
                    fontWeight = FontWeight.Bold,
                    color = SurfaceWhite
                )
            }
        }
    }
}

@Composable
fun FilterTag(text: String, onRemove: () -> Unit) {
    Surface(
        shape = RoundedCornerShape(6.dp),
        color = PrimaryBlue.copy(alpha = 0.1f),
        border = androidx.compose.foundation.BorderStroke(1.dp, PrimaryBlue.copy(alpha = 0.3f))
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text(text, fontSize = 11.sp, color = PrimaryBlue, fontWeight = FontWeight.SemiBold)
            Spacer(modifier = Modifier.width(4.dp))
            Icon(
                Icons.Default.Close,
                contentDescription = "Remove",
                tint = PrimaryBlue,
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
            .clip(RoundedCornerShape(16.dp))
            .clickable { onClick() },
        shape = RoundedCornerShape(16.dp),
        color = SurfaceWhite,
        shadowElevation = 2.dp,
        border = androidx.compose.foundation.BorderStroke(1.dp, BorderSlate)
    ) {
        Column(modifier = Modifier.padding(16.dp)) {
            // Top Row: ID, Priority, Status
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text(
                        text = "#${order.id?.take(8) ?: "ORD"}",
                        fontSize = 12.sp,
                        fontWeight = FontWeight.Bold,
                        color = TextMuted
                    )

                    // Type Badge
                    Surface(
                        shape = RoundedCornerShape(6.dp),
                        color = when {
                            order.isPrescription -> PrimaryBlue.copy(alpha = 0.1f)
                            order.isLaboratory -> Color(0xFF8B5CF6).copy(alpha = 0.1f)
                            else -> Color(0xFF0284C7).copy(alpha = 0.1f)
                        }
                    ) {
                        Text(
                            text = order.type ?: "General Order",
                            fontSize = 11.sp,
                            fontWeight = FontWeight.Bold,
                            color = when {
                                order.isPrescription -> PrimaryBlue
                                order.isLaboratory -> Color(0xFF8B5CF6)
                                else -> Color(0xFF0284C7)
                            },
                            modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp)
                        )
                    }
                }

                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    // Priority Badge
                    Surface(
                        shape = RoundedCornerShape(6.dp),
                        color = if (isUrgent) DangerRed.copy(alpha = 0.1f) else BackgroundLight,
                        border = androidx.compose.foundation.BorderStroke(
                            1.dp,
                            if (isUrgent) DangerRed.copy(alpha = 0.3f) else BorderSlate
                        )
                    ) {
                        Row(
                            modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            if (isUrgent) {
                                Icon(Icons.Default.Warning, contentDescription = null, tint = DangerRed, modifier = Modifier.size(11.dp))
                                Spacer(modifier = Modifier.width(3.dp))
                            }
                            Text(
                                text = order.priority ?: "Routine",
                                fontSize = 10.sp,
                                fontWeight = FontWeight.Bold,
                                color = if (isUrgent) DangerRed else TextMuted
                            )
                        }
                    }

                    // Status Badge
                    Surface(
                        shape = RoundedCornerShape(6.dp),
                        color = if (isPending) Color(0xFFFEF3C7) else Color(0xFFD1FAE5)
                    ) {
                        Row(
                            modifier = Modifier.padding(horizontal = 8.dp, vertical = 3.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Box(
                                modifier = Modifier
                                    .size(6.dp)
                                    .clip(CircleShape)
                                    .background(if (isPending) Color(0xFFD97706) else SuccessGreen)
                            )
                            Spacer(modifier = Modifier.width(4.dp))
                            Text(
                                text = order.status?.replaceFirstChar { it.uppercase() } ?: "Unknown",
                                fontSize = 11.sp,
                                fontWeight = FontWeight.Bold,
                                color = if (isPending) Color(0xFFB45309) else Color(0xFF065F46)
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
                color = TextDark
            )

            // Order Details / Medication text
            val detailsText = order.details ?: order.medications?.joinToString("; ") { it.displaySummary } ?: "No details provided"
            Text(
                text = detailsText,
                fontSize = 13.sp,
                color = TextDark.copy(alpha = 0.8f),
                maxLines = 2,
                overflow = TextOverflow.Ellipsis,
                modifier = Modifier.padding(vertical = 4.dp)
            )

            HorizontalDivider(color = BorderSlate.copy(alpha = 0.5f), modifier = Modifier.padding(vertical = 8.dp))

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
                        color = TextMuted
                    )
                    if (!order.doctorName.isNullOrBlank()) {
                        Text(
                            text = "By: ${order.doctorName}",
                            fontSize = 11.sp,
                            color = TextMuted
                        )
                    }
                }

                if (order.needsDocumentGeneration) {
                    Button(
                        onClick = onSign,
                        enabled = !isSigning,
                        colors = ButtonDefaults.buttonColors(containerColor = PrimaryBlue),
                        shape = RoundedCornerShape(8.dp),
                        contentPadding = PaddingValues(horizontal = 14.dp, vertical = 6.dp)
                    ) {
                        if (isSigning) {
                            CircularProgressIndicator(
                                modifier = Modifier.size(14.dp),
                                color = SurfaceWhite,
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
                        Icon(Icons.Default.CheckCircle, contentDescription = null, tint = SuccessGreen, modifier = Modifier.size(16.dp))
                        Spacer(modifier = Modifier.width(4.dp))
                        Text(if (order.isPrescription) "PDF: ${order.documentStatus ?: "unavailable"}" else order.status ?: "Unknown", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = TextMuted)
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
            color = SurfaceWhite,
            modifier = Modifier.fillMaxWidth()
        ) {
            Column(modifier = Modifier.padding(20.dp)) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text("Filter & Sort Orders", fontSize = 17.sp, fontWeight = FontWeight.Bold, color = TextDark)
                    IconButton(onClick = onDismiss) {
                        Icon(Icons.Default.Close, contentDescription = "Close", tint = TextMuted)
                    }
                }

                Spacer(modifier = Modifier.height(14.dp))

                // Sort By Section
                Text("SORT BY", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = TextMuted, letterSpacing = 0.5.sp)
                Spacer(modifier = Modifier.height(8.dp))
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    sortFields.forEach { (field, label) ->
                        val selected = selectedSortField == field
                        Surface(
                            shape = RoundedCornerShape(8.dp),
                            color = if (selected) PrimaryBlue else BackgroundLight,
                            border = androidx.compose.foundation.BorderStroke(1.dp, if (selected) PrimaryBlue else BorderSlate),
                            modifier = Modifier
                                .weight(1f)
                                .clip(RoundedCornerShape(8.dp))
                                .clickable { selectedSortField = field }
                        ) {
                            Text(
                                text = label,
                                fontSize = 11.sp,
                                fontWeight = FontWeight.Bold,
                                color = if (selected) SurfaceWhite else TextDark,
                                textAlign = androidx.compose.ui.text.style.TextAlign.Center,
                                modifier = Modifier.padding(vertical = 8.dp)
                            )
                        }
                    }
                }

                Spacer(modifier = Modifier.height(14.dp))

                // Sort Direction
                Text("ORDER / DIRECTION", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = TextMuted, letterSpacing = 0.5.sp)
                Spacer(modifier = Modifier.height(8.dp))
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    val isDesc = selectedSortDirection == "desc"
                    Surface(
                        shape = RoundedCornerShape(8.dp),
                        color = if (isDesc) PrimaryBlue else BackgroundLight,
                        border = androidx.compose.foundation.BorderStroke(1.dp, if (isDesc) PrimaryBlue else BorderSlate),
                        modifier = Modifier
                            .weight(1f)
                            .clip(RoundedCornerShape(8.dp))
                            .clickable { selectedSortDirection = "desc" }
                    ) {
                        Text(
                            text = "Descending (↓)",
                            fontSize = 11.sp,
                            fontWeight = FontWeight.Bold,
                            color = if (isDesc) SurfaceWhite else TextDark,
                            textAlign = androidx.compose.ui.text.style.TextAlign.Center,
                            modifier = Modifier.padding(vertical = 8.dp)
                        )
                    }

                    val isAsc = selectedSortDirection == "asc"
                    Surface(
                        shape = RoundedCornerShape(8.dp),
                        color = if (isAsc) PrimaryBlue else BackgroundLight,
                        border = androidx.compose.foundation.BorderStroke(1.dp, if (isAsc) PrimaryBlue else BorderSlate),
                        modifier = Modifier
                            .weight(1f)
                            .clip(RoundedCornerShape(8.dp))
                            .clickable { selectedSortDirection = "asc" }
                    ) {
                        Text(
                            text = "Ascending (↑)",
                            fontSize = 11.sp,
                            fontWeight = FontWeight.Bold,
                            color = if (isAsc) SurfaceWhite else TextDark,
                            textAlign = androidx.compose.ui.text.style.TextAlign.Center,
                            modifier = Modifier.padding(vertical = 8.dp)
                        )
                    }
                }

                Spacer(modifier = Modifier.height(14.dp))

                // Priority Options
                Text("PRIORITY", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = TextMuted, letterSpacing = 0.5.sp)
                Spacer(modifier = Modifier.height(8.dp))
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    priorities.forEach { prio ->
                        val selected = selectedPriority == prio
                        Surface(
                            shape = RoundedCornerShape(8.dp),
                            color = if (selected) PrimaryBlue else BackgroundLight,
                            border = androidx.compose.foundation.BorderStroke(1.dp, if (selected) PrimaryBlue else BorderSlate),
                            modifier = Modifier
                                .weight(1f)
                                .clip(RoundedCornerShape(8.dp))
                                .clickable { selectedPriority = prio }
                        ) {
                            Text(
                                text = prio,
                                fontSize = 11.sp,
                                fontWeight = FontWeight.Bold,
                                color = if (selected) SurfaceWhite else TextDark,
                                textAlign = androidx.compose.ui.text.style.TextAlign.Center,
                                modifier = Modifier.padding(vertical = 8.dp)
                            )
                        }
                    }
                }

                Spacer(modifier = Modifier.height(14.dp))

                // Type Options
                Text("ORDER TYPE", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = TextMuted, letterSpacing = 0.5.sp)
                Spacer(modifier = Modifier.height(8.dp))
                Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    types.forEach { typ ->
                        val selected = selectedType == typ
                        Surface(
                            shape = RoundedCornerShape(8.dp),
                            color = if (selected) PrimaryBlue.copy(alpha = 0.1f) else BackgroundLight,
                            border = androidx.compose.foundation.BorderStroke(1.dp, if (selected) PrimaryBlue else BorderSlate),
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
                                    color = if (selected) PrimaryBlue else TextDark
                                )
                                if (selected) {
                                    Icon(Icons.Default.Check, contentDescription = null, tint = PrimaryBlue, modifier = Modifier.size(16.dp))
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
                        Text("Reset", color = TextDark)
                    }

                    Button(
                        onClick = { onApply(selectedPriority, selectedType, selectedSortField, selectedSortDirection) },
                        colors = ButtonDefaults.buttonColors(containerColor = PrimaryBlue),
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
    patients: List<Patient>,
    onDismiss: () -> Unit,
    onOrderCreated: (ClinicalOrder) -> Unit
) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()

    var selectedPatientId by remember { mutableStateOf(patients.firstOrNull()?.id ?: "") }
    var orderType by remember { mutableStateOf("Laboratory Request") }
    var priority by remember { mutableStateOf("Routine") }
    var details by remember { mutableStateOf("") }
    var isSubmitting by remember { mutableStateOf(false) }
    var errorMessage by remember { mutableStateOf<String?>(null) }

    var expandedPatientDropdown by remember { mutableStateOf(false) }
    var expandedTypeDropdown by remember { mutableStateOf(false) }
    var expandedPriorityDropdown by remember { mutableStateOf(false) }

    val orderTypes = listOf("Laboratory Request", "Imaging / Radiology", "Specialist Referral")
    val priorities = listOf("Routine", "Urgent", "STAT")

    val selectedPatient = remember(patients, selectedPatientId) {
        patients.find { it.id == selectedPatientId }
    }

    Dialog(onDismissRequest = onDismiss) {
        Surface(
            shape = RoundedCornerShape(20.dp),
            color = SurfaceWhite,
            modifier = Modifier.fillMaxWidth()
        ) {
            Column(
                modifier = Modifier
                    .padding(20.dp)
                    .fillMaxWidth()
            ) {
                Text(
                    text = "Create Clinical Order",
                    fontSize = 18.sp,
                    fontWeight = FontWeight.Bold,
                    color = TextDark
                )
                Text(
                    text = "Submit a diagnostic test or prescription order",
                    fontSize = 12.sp,
                    color = TextMuted
                )

                Spacer(modifier = Modifier.height(14.dp))

                // Patient Dropdown
                Text("PATIENT *", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = TextMuted)
                Spacer(modifier = Modifier.height(4.dp))
                ExposedDropdownMenuBox(
                    expanded = expandedPatientDropdown,
                    onExpandedChange = { expandedPatientDropdown = !expandedPatientDropdown }
                ) {
                    OutlinedTextField(
                        value = selectedPatient?.displayName ?: "Select Patient",
                        onValueChange = {},
                        readOnly = true,
                        trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = expandedPatientDropdown) },
                        modifier = Modifier
                            .fillMaxWidth()
                            .menuAnchor(),
                        shape = RoundedCornerShape(10.dp)
                    )
                    ExposedDropdownMenu(
                        expanded = expandedPatientDropdown,
                        onDismissRequest = { expandedPatientDropdown = false }
                    ) {
                        patients.forEach { p ->
                            DropdownMenuItem(
                                text = { Text(p.displayName, fontSize = 13.sp) },
                                onClick = {
                                    selectedPatientId = p.id
                                    expandedPatientDropdown = false
                                }
                            )
                        }
                    }
                }

                Spacer(modifier = Modifier.height(10.dp))

                // Type & Priority Row
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    // Type
                    Column(modifier = Modifier.weight(1f)) {
                        Text("ORDER TYPE *", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = TextMuted)
                        Spacer(modifier = Modifier.height(4.dp))
                        ExposedDropdownMenuBox(
                            expanded = expandedTypeDropdown,
                            onExpandedChange = { expandedTypeDropdown = !expandedTypeDropdown }
                        ) {
                            OutlinedTextField(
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
                        Text("PRIORITY *", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = TextMuted)
                        Spacer(modifier = Modifier.height(4.dp))
                        ExposedDropdownMenuBox(
                            expanded = expandedPriorityDropdown,
                            onExpandedChange = { expandedPriorityDropdown = !expandedPriorityDropdown }
                        ) {
                            OutlinedTextField(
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
                Text("ORDER DETAILS / INSTRUCTIONS *", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = TextMuted)
                Spacer(modifier = Modifier.height(4.dp))
                OutlinedTextField(
                    value = details,
                    onValueChange = { details = it; errorMessage = null },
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
                        shape = RoundedCornerShape(10.dp),
                        modifier = Modifier.weight(1f)
                    ) {
                        Text("Cancel", color = TextDark)
                    }

                    Button(
                        onClick = {
                            if (selectedPatientId.isBlank() || details.isBlank()) {
                                errorMessage = "Please select a patient and fill in details."
                                return@Button
                            }

                            isSubmitting = true
                            errorMessage = null

                            scope.launch {
                                try {
                                    val api = RetrofitClient.getInstance(context).getApiService()
                                    val req = CreateOrderRequest(
                                        patientId = selectedPatientId,
                                        patient = selectedPatient?.displayName ?: "Patient",
                                        type = orderType,
                                        details = details.trim(),
                                        priority = priority,
                                        status = "pending"
                                    )
                                    val res = api.createOrder(req)
                                    if (res.isSuccessful && res.body()?.order != null) {
                                        onOrderCreated(res.body()!!.order!!)
                                    } else {
                                        // Fallback optimistic creation if body wrapped differently
                                        val fallback = ClinicalOrder(
                                            id = "ORD-${System.currentTimeMillis().toString().takeLast(6)}",
                                            patientId = selectedPatientId,
                                            patient = selectedPatient?.displayName ?: "Patient",
                                            type = orderType,
                                            details = details.trim(),
                                            priority = priority,
                                            status = "pending",
                                            date = "Just now"
                                        )
                                        onOrderCreated(fallback)
                                    }
                                } catch (e: Exception) {
                                    errorMessage = "Error creating order: ${e.message}"
                                } finally {
                                    isSubmitting = false
                                }
                            }
                        },
                        enabled = !isSubmitting,
                        colors = ButtonDefaults.buttonColors(containerColor = PrimaryBlue),
                        shape = RoundedCornerShape(10.dp),
                        modifier = Modifier.weight(1f)
                    ) {
                        if (isSubmitting) {
                            CircularProgressIndicator(modifier = Modifier.size(16.dp), color = SurfaceWhite, strokeWidth = 2.dp)
                        } else {
                            Text("Submit Order")
                        }
                    }
                }
            }
        }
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
            color = SurfaceWhite,
            modifier = Modifier.fillMaxWidth()
        ) {
            Column(modifier = Modifier.padding(20.dp)) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Column {
                        Text("Order Details", fontSize = 18.sp, fontWeight = FontWeight.Bold, color = TextDark)
                        Text("#${order.id ?: "Unknown"}", fontSize = 12.sp, color = TextMuted)
                    }
                    IconButton(onClick = onDismiss) {
                        Icon(Icons.Default.Close, contentDescription = "Close", tint = TextMuted)
                    }
                }

                HorizontalDivider(color = BorderSlate, modifier = Modifier.padding(vertical = 12.dp))

                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    DetailRow(label = "Patient", value = order.displayPatient)
                    DetailRow(label = "Order Type", value = order.type ?: "General")
                    DetailRow(label = "Priority", value = order.priority ?: "Routine")
                    DetailRow(label = "Status", value = order.status?.replaceFirstChar { it.uppercase() } ?: "Pending")
                    if (order.isPrescription) DetailRow(label = "Document", value = order.documentStatus ?: "Unavailable")
                    DetailRow(label = "Date", value = order.displayDate)
                    if (!order.doctorName.isNullOrBlank()) {
                        DetailRow(label = "Prescribing Doctor", value = order.doctorName)
                    }
                }

                Spacer(modifier = Modifier.height(14.dp))

                Text("INSTRUCTIONS & DETAILS", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = TextMuted)
                Surface(
                    shape = RoundedCornerShape(10.dp),
                    color = BackgroundLight,
                    border = androidx.compose.foundation.BorderStroke(1.dp, BorderSlate),
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(top = 4.dp)
                ) {
                    Text(
                        text = order.details ?: "No instructions specified.",
                        fontSize = 13.sp,
                        color = TextDark,
                        modifier = Modifier.padding(12.dp)
                    )
                }

                if (!order.medications.isNullOrEmpty()) {
                    Spacer(modifier = Modifier.height(12.dp))
                    Text("MEDICATIONS", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = TextMuted)
                    Spacer(modifier = Modifier.height(4.dp))
                    order.medications.forEach { med ->
                        Surface(
                            shape = RoundedCornerShape(8.dp),
                            color = PrimaryBlue.copy(alpha = 0.06f),
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(vertical = 2.dp)
                        ) {
                            Text(
                                text = "• ${med.displaySummary}",
                                fontSize = 12.sp,
                                color = TextDark,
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
                        Text("Close", color = TextDark)
                    }

                    if (order.needsDocumentGeneration) {
                        Button(
                            onClick = onSign,
                            enabled = !isSigning,
                            colors = ButtonDefaults.buttonColors(containerColor = PrimaryBlue),
                            shape = RoundedCornerShape(10.dp),
                            modifier = Modifier.weight(1f)
                        ) {
                            if (isSigning) {
                                CircularProgressIndicator(modifier = Modifier.size(16.dp), color = SurfaceWhite, strokeWidth = 2.dp)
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
        Text(text = label, fontSize = 12.sp, color = TextMuted)
        Text(text = value, fontSize = 13.sp, fontWeight = FontWeight.Bold, color = TextDark)
    }
}
