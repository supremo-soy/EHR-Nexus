package com.example.ehrnexus.ui.screens.doctor

import com.example.ehrnexus.ui.theme.Tone

import com.example.ehrnexus.data.api.loadLaboratoryResults

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowForward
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
import com.example.ehrnexus.data.api.WebFeature
import com.example.ehrnexus.ui.components.WebHandoffCard
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.LaboratoryResult
import com.example.ehrnexus.data.model.Patient
import com.example.ehrnexus.ui.components.DoctorDrawerContent
import com.example.ehrnexus.ui.theme.*
import kotlinx.coroutines.launch

val standardLabCategories = listOf(
    "Complete Blood Count", "Urinalysis", "Fecalysis", "Blood Chemistry",
    "Lipid Profile", "Liver Function Test", "Kidney Function Test",
    "Electrolytes", "X-Ray", "Ultrasound", "ECG", "CT Scan", "MRI"
)

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun LegacyDiagnosticsScreen(
    @Suppress("UNUSED_PARAMETER") onBack: () -> Unit = {},
    onNavigate: (String) -> Unit,
    onLogout: () -> Unit
) {
    val context = LocalContext.current
    val sessionManager = remember { SessionManager(context) }
    val scope = rememberCoroutineScope()
    val drawerState = rememberDrawerState(initialValue = DrawerValue.Closed)
    val snackbarHostState = remember { SnackbarHostState() }

    val doctorName = remember { sessionManager.getUserName() }

    var labs by remember { mutableStateOf<List<LaboratoryResult>>(emptyList()) }
    var patients by remember { mutableStateOf<List<Patient>>(emptyList()) }
    var isLoading by remember { mutableStateOf(true) }
    var isRefreshing by remember { mutableStateOf(false) }

    // Search and Filters
    var searchQuery by remember { mutableStateOf("") }
    var statusFilter by remember { mutableStateOf("All") }
    var categoryFilter by remember { mutableStateOf("All") }
    var showFilterDialog by remember { mutableStateOf(false) }

    // Dialogs
    var selectedLabForReport by remember { mutableStateOf<LaboratoryResult?>(null) }

    fun loadData() {
        scope.launch {
            try {
                val api = RetrofitClient.getInstance(context).getApiService()
                val labsRes = api.loadLaboratoryResults()
                if (labsRes.isSuccessful && labsRes.body() != null) {
                    labs = labsRes.body()!!
                }
                val patientsRes = api.getPatients()
                if (patientsRes.isSuccessful && patientsRes.body() != null) {
                    patients = patientsRes.body()!!
                }
            } catch (e: Exception) {
                snackbarHostState.showSnackbar("Network error loading diagnostic results.")
            } finally {
                isLoading = false
                isRefreshing = false
            }
        }
    }

    LaunchedEffect(Unit) {
        loadData()
    }

    // Filter logic
    val filteredLabs = remember(labs, searchQuery, statusFilter, categoryFilter) {
        labs.filter { lab ->
            val query = searchQuery.trim().lowercase()
            val matchesSearch = query.isEmpty() ||
                    (lab.patient?.lowercase()?.contains(query) == true) ||
                    (lab.test?.lowercase()?.contains(query) == true)

            val matchesStatus = statusFilter == "All" || lab.status?.equals(statusFilter, ignoreCase = true) == true
            val matchesCategory = categoryFilter == "All" || lab.test?.contains(categoryFilter, ignoreCase = true) == true

            matchesSearch && matchesStatus && matchesCategory
        }
    }

    val totalCount = labs.size
    val readyCount = remember(labs) { labs.count { it.isReady } }
    val processingCount = remember(labs) { labs.count { it.isProcessing } }

    ModalNavigationDrawer(
        drawerState = drawerState,
        drawerContent = {
            DoctorDrawerContent(
                currentRoute = "diagnostics",
                doctorName = doctorName,
                doctorSpecialty = "Attending Physician",
                onNavigate = { route ->
                    scope.launch { drawerState.close() }
                    onNavigate(route)
                },
                onLogout = {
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
                                text = "Diagnostics & Labs",
                                fontSize = 18.sp,
                                fontWeight = FontWeight.Bold,
                                color = TextDark
                            )
                            Text(
                                text = "Results, biomarkers & correlation engine",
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
                // Metric Stats Summary
                Surface(
                    modifier = Modifier.fillMaxWidth(),
                    color = SurfaceWhite,
                    border = androidx.compose.foundation.BorderStroke(1.dp, BorderSlate)
                ) {
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(horizontal = 16.dp, vertical = 10.dp),
                        horizontalArrangement = Arrangement.spacedBy(10.dp)
                    ) {
                        DiagnosticStatPill(
                            title = "Total Results",
                            count = totalCount,
                            color = PrimaryBlue,
                            modifier = Modifier.weight(1f)
                        )
                        DiagnosticStatPill(
                            title = "Ready for Review",
                            count = readyCount,
                            color = SuccessGreen,
                            modifier = Modifier.weight(1f)
                        )
                        DiagnosticStatPill(
                            title = "Processing OCR",
                            count = processingCount,
                            color = Tone.muted,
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
                        placeholder = { Text("Search by patient or test...", fontSize = 13.sp) },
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
                            color = if (statusFilter != "All" || categoryFilter != "All") PrimaryBlue.copy(alpha = 0.1f) else SurfaceWhite,
                            border = androidx.compose.foundation.BorderStroke(
                                1.dp,
                                if (statusFilter != "All" || categoryFilter != "All") PrimaryBlue else BorderSlate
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
                                    tint = if (statusFilter != "All" || categoryFilter != "All") PrimaryBlue else TextDark
                                )
                                if (statusFilter != "All" || categoryFilter != "All") {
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

                // Active Filters Row
                if (statusFilter != "All" || categoryFilter != "All") {
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(horizontal = 16.dp, vertical = 2.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(6.dp)
                    ) {
                        Text("Filters:", fontSize = 11.sp, color = TextMuted, fontWeight = FontWeight.Bold)
                        if (statusFilter != "All") {
                            FilterTag(text = "Status: $statusFilter", onRemove = { statusFilter = "All" })
                        }
                        if (categoryFilter != "All") {
                            FilterTag(text = "Category: $categoryFilter", onRemove = { categoryFilter = "All" })
                        }
                        Spacer(modifier = Modifier.weight(1f))
                        Text(
                            text = "Reset",
                            fontSize = 11.sp,
                            fontWeight = FontWeight.Bold,
                            color = DangerRed,
                            modifier = Modifier.clickable {
                                statusFilter = "All"
                                categoryFilter = "All"
                            }
                        )
                    }
                }

                // Results List
                if (isLoading) {
                    Box(modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                        CircularProgressIndicator(color = PrimaryBlue)
                    }
                } else if (filteredLabs.isEmpty()) {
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
                                Icon(Icons.Default.Science, contentDescription = null, tint = TextMuted, modifier = Modifier.size(32.dp))
                            }
                            Spacer(modifier = Modifier.height(16.dp))
                            Text(
                                text = "No Laboratory Results",
                                fontSize = 17.sp,
                                fontWeight = FontWeight.Bold,
                                color = TextDark
                            )
                            Spacer(modifier = Modifier.height(6.dp))
                            Text(
                                text = if (searchQuery.isNotBlank() || statusFilter != "All" || categoryFilter != "All")
                                    "No diagnostic results matching current filters."
                                else
                                    "No laboratory tests are currently available in the queue.",
                                fontSize = 13.sp,
                                color = TextMuted,
                                textAlign = androidx.compose.ui.text.style.TextAlign.Center
                            )
                            if (searchQuery.isNotBlank() || statusFilter != "All" || categoryFilter != "All") {
                                Spacer(modifier = Modifier.height(12.dp))
                                TextButton(onClick = {
                                    searchQuery = ""
                                    statusFilter = "All"
                                    categoryFilter = "All"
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
                        items(filteredLabs, key = { it.id ?: it.hashCode().toString() }) { lab ->
                            DiagnosticCard(
                                lab = lab,
                                onViewReport = { selectedLabForReport = lab }
                            )
                        }
                    }
                }
            }
        }
    }

    // Filter Dialog
    if (showFilterDialog) {
        FilterLabsDialog(
            currentStatus = statusFilter,
            currentCategory = categoryFilter,
            onApply = { status, cat ->
                statusFilter = status
                categoryFilter = cat
                showFilterDialog = false
            },
            onDismiss = { showFilterDialog = false }
        )
    }


    // Lab Report Details Dialog
    selectedLabForReport?.let { lab ->
        LabReportDetailsDialog(
            lab = lab,
            onDismiss = { selectedLabForReport = null }
        )
    }
}

@Composable
fun DiagnosticStatPill(
    title: String,
    count: Int,
    color: Color,
    modifier: Modifier = Modifier
) {
    Surface(
        shape = RoundedCornerShape(10.dp),
        color = color.copy(alpha = 0.08f),
        border = androidx.compose.foundation.BorderStroke(1.dp, color.copy(alpha = 0.2f)),
        modifier = modifier
    ) {
        Column(
            modifier = Modifier.padding(vertical = 8.dp, horizontal = 10.dp),
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            Text(
                text = count.toString(),
                fontSize = 17.sp,
                fontWeight = FontWeight.ExtraBold,
                color = color
            )
            Text(
                text = title,
                fontSize = 10.sp,
                fontWeight = FontWeight.SemiBold,
                color = TextDark,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis
            )
        }
    }
}

@Composable
fun DiagnosticCard(
    lab: LaboratoryResult,
    onViewReport: () -> Unit
) {
    Surface(
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(16.dp))
            .clickable { onViewReport() },
        shape = RoundedCornerShape(16.dp),
        color = SurfaceWhite,
        shadowElevation = 2.dp,
        border = androidx.compose.foundation.BorderStroke(1.dp, BorderSlate)
    ) {
        Column(modifier = Modifier.padding(16.dp)) {
            // Header Row: ID, Doc Type, Status
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    Icon(
                        imageVector = if (lab.isPdf) Icons.Default.Description else Icons.Default.Image,
                        contentDescription = null,
                        tint = if (lab.isPdf) DangerRed else PrimaryBlue,
                        modifier = Modifier.size(16.dp)
                    )
                    Text(
                        text = "Lab report",
                        fontSize = 12.sp,
                        fontWeight = FontWeight.Bold,
                        color = TextMuted
                    )
                }

                // Status Badge
                Surface(
                    shape = RoundedCornerShape(6.dp),
                    color = when {
                        lab.isReady -> Tone.successContainer
                        lab.isProcessing -> PrimaryBlue.copy(alpha = 0.1f)
                        else -> Tone.sunken
                    }
                ) {
                    Row(
                        modifier = Modifier.padding(horizontal = 8.dp, vertical = 3.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        if (lab.isReady) {
                            Icon(Icons.Default.CheckCircle, contentDescription = null, tint = SuccessGreen, modifier = Modifier.size(12.dp))
                            Spacer(modifier = Modifier.width(4.dp))
                            Text("Ready for Review", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = Tone.success)
                        } else if (lab.isProcessing) {
                            CircularProgressIndicator(modifier = Modifier.size(10.dp), color = PrimaryBlue, strokeWidth = 1.5.dp)
                            Spacer(modifier = Modifier.width(4.dp))
                            Text("Processing OCR", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = PrimaryBlue)
                        } else {
                            Icon(Icons.Default.Warning, contentDescription = null, tint = Tone.muted, modifier = Modifier.size(12.dp))
                            Spacer(modifier = Modifier.width(4.dp))
                            Text("Duplicate", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = Tone.muted)
                        }
                    }
                }
            }

            Spacer(modifier = Modifier.height(10.dp))

            // Test Category Name
            Text(
                text = lab.displayTest,
                fontSize = 16.sp,
                fontWeight = FontWeight.ExtraBold,
                color = TextDark
            )

            // Patient
            Row(
                verticalAlignment = Alignment.CenterVertically,
                modifier = Modifier.padding(top = 2.dp)
            ) {
                Icon(Icons.Default.Person, contentDescription = null, tint = TextMuted, modifier = Modifier.size(14.dp))
                Spacer(modifier = Modifier.width(4.dp))
                Text(
                    text = lab.displayPatient,
                    fontSize = 13.sp,
                    fontWeight = FontWeight.SemiBold,
                    color = TextDark.copy(alpha = 0.85f)
                )
            }

            // Biomarkers Highlight Preview if any
            if (lab.biomarkers.isNotEmpty()) {
                Spacer(modifier = Modifier.height(8.dp))
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    lab.biomarkers.take(3).forEach { marker ->
                        val isAbnormal = marker.isHigh || marker.isLow
                        Surface(
                            shape = RoundedCornerShape(6.dp),
                            color = if (isAbnormal) DangerRed.copy(alpha = 0.08f) else BackgroundLight,
                            border = androidx.compose.foundation.BorderStroke(
                                1.dp,
                                if (isAbnormal) DangerRed.copy(alpha = 0.25f) else BorderSlate
                            )
                        ) {
                            Text(
                                text = "${marker.name}: ${marker.value ?: "--"}",
                                fontSize = 11.sp,
                                fontWeight = if (isAbnormal) FontWeight.Bold else FontWeight.Normal,
                                color = if (isAbnormal) DangerRed else TextDark,
                                modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp)
                            )
                        }
                    }
                }
            }

            HorizontalDivider(color = BorderSlate.copy(alpha = 0.5f), modifier = Modifier.padding(vertical = 10.dp))

            // Bottom Row: Date & Action
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                Text(
                    text = "Date: ${lab.displayDate}",
                    fontSize = 11.sp,
                    color = TextMuted
                )

                Button(
                    onClick = onViewReport,
                    colors = ButtonDefaults.buttonColors(containerColor = PrimaryBlue.copy(alpha = 0.1f)),
                    shape = RoundedCornerShape(8.dp),
                    contentPadding = PaddingValues(horizontal = 14.dp, vertical = 6.dp)
                ) {
                    Text("View Report", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = PrimaryBlue)
                    Spacer(modifier = Modifier.width(4.dp))
                    Icon(Icons.AutoMirrored.Filled.ArrowForward, contentDescription = null, tint = PrimaryBlue, modifier = Modifier.size(14.dp))
                }
            }
        }
    }
}

@Composable
fun FilterLabsDialog(
    currentStatus: String,
    currentCategory: String,
    onApply: (status: String, category: String) -> Unit,
    onDismiss: () -> Unit
) {
    var selectedStatus by remember { mutableStateOf(currentStatus) }
    var selectedCategory by remember { mutableStateOf(currentCategory) }

    val statuses = listOf("All", "ready", "processing", "duplicate")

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
                    Text("Filter Diagnostic Tests", fontSize = 17.sp, fontWeight = FontWeight.Bold, color = TextDark)
                    IconButton(onClick = onDismiss) {
                        Icon(Icons.Default.Close, contentDescription = "Close", tint = TextMuted)
                    }
                }

                Spacer(modifier = Modifier.height(14.dp))

                Text("STATUS", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = TextMuted, letterSpacing = 0.5.sp)
                Spacer(modifier = Modifier.height(8.dp))
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    statuses.forEach { st ->
                        val selected = selectedStatus.equals(st, ignoreCase = true)
                        val displayLabel = when (st) {
                            "ready" -> "Ready"
                            "processing" -> "OCR"
                            "duplicate" -> "Dupe"
                            else -> "All"
                        }
                        Surface(
                            shape = RoundedCornerShape(8.dp),
                            color = if (selected) PrimaryBlue else BackgroundLight,
                            border = androidx.compose.foundation.BorderStroke(1.dp, if (selected) PrimaryBlue else BorderSlate),
                            modifier = Modifier
                                .weight(1f)
                                .clip(RoundedCornerShape(8.dp))
                                .clickable { selectedStatus = st }
                        ) {
                            Text(
                                text = displayLabel,
                                fontSize = 11.sp,
                                fontWeight = FontWeight.Bold,
                                color = if (selected) SurfaceWhite else TextDark,
                                textAlign = androidx.compose.ui.text.style.TextAlign.Center,
                                modifier = Modifier.padding(vertical = 8.dp)
                            )
                        }
                    }
                }

                Spacer(modifier = Modifier.height(18.dp))

                Text("TEST CATEGORY", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = TextMuted, letterSpacing = 0.5.sp)
                Spacer(modifier = Modifier.height(8.dp))
                LazyColumn(
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(160.dp),
                    verticalArrangement = Arrangement.spacedBy(4.dp)
                ) {
                    item {
                        CategorySelectionItem(
                            label = "All Categories",
                            isSelected = selectedCategory == "All",
                            onClick = { selectedCategory = "All" }
                        )
                    }
                    items(standardLabCategories) { cat ->
                        CategorySelectionItem(
                            label = cat,
                            isSelected = selectedCategory == cat,
                            onClick = { selectedCategory = cat }
                        )
                    }
                }

                Spacer(modifier = Modifier.height(20.dp))

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    OutlinedButton(
                        onClick = {
                            selectedStatus = "All"
                            selectedCategory = "All"
                        },
                        shape = RoundedCornerShape(10.dp),
                        modifier = Modifier.weight(1f)
                    ) {
                        Text("Reset", color = TextDark)
                    }

                    Button(
                        onClick = { onApply(selectedStatus, selectedCategory) },
                        colors = ButtonDefaults.buttonColors(containerColor = PrimaryBlue),
                        shape = RoundedCornerShape(10.dp),
                        modifier = Modifier.weight(1f)
                    ) {
                        Text("Apply Filters")
                    }
                }
            }
        }
    }
}

@Composable
fun CategorySelectionItem(
    label: String,
    isSelected: Boolean,
    onClick: () -> Unit
) {
    Surface(
        shape = RoundedCornerShape(8.dp),
        color = if (isSelected) PrimaryBlue.copy(alpha = 0.1f) else BackgroundLight,
        border = androidx.compose.foundation.BorderStroke(1.dp, if (isSelected) PrimaryBlue else BorderSlate),
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(8.dp))
            .clickable { onClick() }
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 12.dp, vertical = 8.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween
        ) {
            Text(
                text = label,
                fontSize = 12.sp,
                fontWeight = if (isSelected) FontWeight.Bold else FontWeight.Normal,
                color = if (isSelected) PrimaryBlue else TextDark
            )
            if (isSelected) {
                Icon(Icons.Default.Check, contentDescription = null, tint = PrimaryBlue, modifier = Modifier.size(14.dp))
            }
        }
    }
}



@Composable
fun LabReportDetailsDialog(
    lab: LaboratoryResult,
    onDismiss: () -> Unit
) {
    Dialog(onDismissRequest = onDismiss) {
        Surface(
            shape = RoundedCornerShape(20.dp),
            color = SurfaceWhite,
            modifier = Modifier
                .fillMaxWidth()
                .fillMaxHeight(0.85f)
        ) {
            Column(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(20.dp)
            ) {
                // Header
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Column {
                        Text(
                            text = lab.displayTest,
                            fontSize = 18.sp,
                            fontWeight = FontWeight.ExtraBold,
                            color = TextDark
                        )
                        Text(
                            text = "Lab report",
                            fontSize = 11.sp,
                            color = TextMuted
                        )
                    }
                    IconButton(onClick = onDismiss) {
                        Icon(Icons.Default.Close, contentDescription = "Close", tint = TextMuted)
                    }
                }

                HorizontalDivider(color = BorderSlate, modifier = Modifier.padding(vertical = 12.dp))

                // Patient Info Card
                Surface(
                    shape = RoundedCornerShape(12.dp),
                    color = BackgroundLight,
                    border = androidx.compose.foundation.BorderStroke(1.dp, BorderSlate),
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                            Text("Patient:", fontSize = 12.sp, color = TextMuted)
                            Text(lab.displayPatient, fontSize = 13.sp, fontWeight = FontWeight.Bold, color = TextDark)
                        }
                        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                            Text("Date Issued:", fontSize = 12.sp, color = TextMuted)
                            Text(lab.displayDate, fontSize = 12.sp, fontWeight = FontWeight.SemiBold, color = TextDark)
                        }
                        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                            Text("Document Format:", fontSize = 12.sp, color = TextMuted)
                            Text(if (lab.isPdf) "Digital PDF" else "Scanned Imaging", fontSize = 12.sp, color = TextDark)
                        }
                    }
                }

                Spacer(modifier = Modifier.height(14.dp))

                LazyColumn(
                    modifier = Modifier
                        .weight(1f)
                        .fillMaxWidth(),
                    verticalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    item {
                        if(lab.state!="verified") Text("Unverified extraction: compare every value with the original. OCR confidence is not clinical accuracy.",color=MaterialTheme.colorScheme.error)
                        WebHandoffCard(WebFeature.DOCTOR_DOCUMENTS,"Verify against the original","Source viewing, corrections and clinical verification are completed in the web portal.")
                    }
                    // Biomarkers Section
                    item {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.SpaceBetween
                        ) {
                            Text(
                                text = "KEY BIOMARKERS",
                                fontSize = 11.sp,
                                fontWeight = FontWeight.Bold,
                                color = TextMuted,
                                letterSpacing = 0.5.sp
                            )
                            Text(
                                text = "${lab.biomarkers.size} parameters",
                                fontSize = 11.sp,
                                color = TextMuted
                            )
                        }
                    }

                    if (lab.biomarkers.isEmpty()) {
                        item {
                            Surface(
                                shape = RoundedCornerShape(10.dp),
                                color = BackgroundLight,
                                modifier = Modifier.fillMaxWidth()
                            ) {
                                Box(modifier = Modifier.padding(20.dp), contentAlignment = Alignment.Center) {
                                    Text(
                                        text = "No numerical biomarkers extracted for this test format.",
                                        fontSize = 12.sp,
                                        color = TextMuted,
                                        textAlign = androidx.compose.ui.text.style.TextAlign.Center
                                    )
                                }
                            }
                        }
                    } else {
                        items(lab.biomarkers) { bm ->
                            val isHigh = bm.isHigh
                            val isLow = bm.isLow
                            val isAbnormal = isHigh || isLow

                            Surface(
                                shape = RoundedCornerShape(10.dp),
                                color = if (isAbnormal) DangerRed.copy(alpha = 0.05f) else SurfaceWhite,
                                border = androidx.compose.foundation.BorderStroke(
                                    1.dp,
                                    if (isAbnormal) DangerRed.copy(alpha = 0.25f) else BorderSlate
                                ),
                                modifier = Modifier.fillMaxWidth()
                            ) {
                                Row(
                                    modifier = Modifier.padding(12.dp),
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.SpaceBetween
                                ) {
                                    Column {
                                        Text(
                                            text = bm.name ?: "Biomarker",
                                            fontSize = 13.sp,
                                            fontWeight = FontWeight.Bold,
                                            color = if (isAbnormal) DangerRed else TextDark
                                        )
                                        Text(
                                            text = "Ref: ${bm.ref ?: "N/A"}",
                                            fontSize = 11.sp,
                                            color = TextMuted
                                        )
                                    }

                                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                        Text(
                                            text = bm.value ?: "--",
                                            fontSize = 14.sp,
                                            fontWeight = FontWeight.ExtraBold,
                                            color = if (isAbnormal) DangerRed else TextDark
                                        )

                                        Surface(
                                            shape = RoundedCornerShape(6.dp),
                                            color = when {
                                                isHigh -> DangerRed.copy(alpha = 0.12f)
                                                isLow -> PrimaryBlue.copy(alpha = 0.12f)
                                                else -> SuccessGreen.copy(alpha = 0.12f)
                                            }
                                        ) {
                                            Text(
                                                text = when {
                                                    isHigh -> "High ↑"
                                                    isLow -> "Low ↓"
                                                    else -> "Normal"
                                                },
                                                fontSize = 11.sp,
                                                fontWeight = FontWeight.Bold,
                                                color = when {
                                                    isHigh -> DangerRed
                                                    isLow -> PrimaryBlue
                                                    else -> SuccessGreen
                                                },
                                                modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp)
                                            )
                                        }
                                    }
                                }
                            }
                        }
                    }

                    // Clinical Engine Impression Section
                    if (!lab.impression.isNullOrBlank()) {
                        item {
                            Spacer(modifier = Modifier.height(6.dp))
                            Surface(
                                shape = RoundedCornerShape(12.dp),
                                color = PrimaryBlue.copy(alpha = 0.08f),
                                border = androidx.compose.foundation.BorderStroke(1.dp, PrimaryBlue.copy(alpha = 0.25f)),
                                modifier = Modifier.fillMaxWidth()
                            ) {
                                Column(modifier = Modifier.padding(14.dp)) {
                                    Row(verticalAlignment = Alignment.CenterVertically) {
                                        Icon(Icons.Default.CheckCircle, contentDescription = null, tint = PrimaryBlue, modifier = Modifier.size(16.dp))
                                        Spacer(modifier = Modifier.width(6.dp))
                                        Text(
                                            text = "Clinical Engine Impression",
                                            fontSize = 13.sp,
                                            fontWeight = FontWeight.Bold,
                                            color = PrimaryBlue
                                        )
                                    }
                                    Spacer(modifier = Modifier.height(6.dp))
                                    Text(
                                        text = lab.impression,
                                        fontSize = 12.sp,
                                        color = TextDark,
                                        lineHeight = 18.sp
                                    )
                                }
                            }
                        }
                    }
                }

                Spacer(modifier = Modifier.height(14.dp))

                Button(
                    onClick = onDismiss,
                    colors = ButtonDefaults.buttonColors(containerColor = TextDark),
                    shape = RoundedCornerShape(10.dp),
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text("Acknowledge & Close", fontWeight = FontWeight.Bold)
                }
            }
        }
    }
}
