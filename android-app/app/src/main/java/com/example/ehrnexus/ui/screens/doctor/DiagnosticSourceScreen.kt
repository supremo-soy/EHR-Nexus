package com.example.ehrnexus.ui.screens.doctor

import androidx.activity.compose.BackHandler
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
import androidx.compose.material.icons.automirrored.filled.ArrowBack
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
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import com.example.ehrnexus.data.api.*
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.*
import com.example.ehrnexus.ui.components.*
import com.example.ehrnexus.ui.state.*
import com.google.gson.*
import kotlin.math.ceil
import kotlin.math.max
import kotlin.math.min

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DiagnosticsScreen(
    onBack: () -> Unit,
    onNavigate: (String) -> Unit,
    onLogout: () -> Unit
) {
    val store = doctorStore() ?: return
    val context = LocalContext.current
    val model = doctorModel(store, "diagnostic-directory") {
        DiagnosticDirectoryState(store, RetrofitClient.getInstance(context).getApiService())
    }
    if (!model.current()) return

    val page by model.pager.pages.collectAsState()
    var selectedId by remember { mutableStateOf<String?>(null) }
    var documentToView by remember { mutableStateOf<String?>(null) }
    var analyze by remember { mutableStateOf(false) }
    var pickFilter by remember { mutableStateOf(false) }
    var filterPatientName by remember { mutableStateOf<String?>(null) }

    // Worklists: "awaitingDoctor", "needsVerification", "reviewed", "awaitingReplacement", "all"
    var activeWorklist by remember { mutableStateOf("awaitingDoctor") }

    // Search and Filters
    var searchQuery by remember { mutableStateOf("") }
    var statusFilter by remember { mutableStateOf("All") }
    var categoryFilter by remember { mutableStateOf("All") }
    var sortOrder by remember { mutableStateOf("date") }
    var pageNumber by remember { mutableStateOf(0) }
    var pageSize by remember { mutableStateOf(10) }
    var showFilterDialog by remember { mutableStateOf(false) }

    // Lab Report Reader / Parser states
    var addReportExpanded by remember { mutableStateOf(false) }
    var reportPatientId by remember { mutableStateOf("") }
    var reportPatientSearch by remember { mutableStateOf("") }
    var parserDialogOpen by remember { mutableStateOf(false) }
    var allLoadedPatients by remember { mutableStateOf<List<Patient>>(emptyList()) }
    var patientChoices by remember { mutableStateOf<List<Patient>>(emptyList()) }
    var patientChoicesLoading by remember { mutableStateOf(false) }

    LaunchedEffect(reportPatientSearch) {
        val query = reportPatientSearch.trim()
        if (query.isNotEmpty()) {
            kotlinx.coroutines.delay(250)
        }
        patientChoicesLoading = true
        runCatching {
            val api = RetrofitClient.getInstance(context).getApiService()
            val res = api.getPatients(search = query.takeIf { it.isNotBlank() })
            if (res.isSuccessful) {
                val fetched = res.body().orEmpty()
                if (query.isBlank()) {
                    allLoadedPatients = fetched
                    patientChoices = fetched
                } else {
                    val localMatches = allLoadedPatients.filter {
                        it.displayName.contains(query, ignoreCase = true) ||
                        (it.mrn?.contains(query, ignoreCase = true) == true)
                    }
                    patientChoices = (fetched + localMatches).distinctBy { it.id }
                }
            }
        }
        patientChoicesLoading = false
    }

    val filteredPatientChoices = remember(patientChoices, allLoadedPatients, reportPatientSearch) {
        val query = reportPatientSearch.trim()
        if (query.isBlank()) {
            if (patientChoices.isNotEmpty()) patientChoices else allLoadedPatients
        } else {
            val source = if (patientChoices.isNotEmpty()) patientChoices else allLoadedPatients
            source.filter {
                it.displayName.contains(query, ignoreCase = true) ||
                (it.mrn?.contains(query, ignoreCase = true) == true)
            }
        }
    }

    val selectedReportPatient = remember(allLoadedPatients, patientChoices, reportPatientId) {
        patientChoices.firstOrNull { it.id == reportPatientId }
            ?: allLoadedPatients.firstOrNull { it.id == reportPatientId }
    }

    // Auto-update selection when searching if current selection does not match
    LaunchedEffect(filteredPatientChoices, reportPatientSearch) {
        val query = reportPatientSearch.trim()
        if (query.isNotBlank() && filteredPatientChoices.isNotEmpty()) {
            val currentMatches = filteredPatientChoices.any { it.id == reportPatientId }
            if (!currentMatches) {
                reportPatientId = filteredPatientChoices.first().id
            }
        }
    }

    LaunchedEffect(model) { model.start() }
    DoctorReadLifecycle(model, { model.pause() })

    val rawItems = page.items
    val presentedReports = remember(rawItems) {
        rawItems.mapNotNull { row ->
            runCatching { DiagnosticPresentation.presentReport(row) }.getOrNull()
        }
    }

    val resetFilters = {
        searchQuery = ""
        statusFilter = "All"
        categoryFilter = "All"
        sortOrder = "date"
        pageNumber = 0
    }

    val isFiltered = statusFilter != "All" || categoryFilter != "All" || sortOrder != "date" || model.patientFilter.isNotBlank()

    // Filter and sort reports in memory over loaded pages
    val matchingReports = remember(presentedReports, activeWorklist, searchQuery, statusFilter, categoryFilter, sortOrder) {
        DiagnosticPresentation.filterAndSortReports(
            reports = presentedReports,
            worklist = activeWorklist,
            statusFilter = statusFilter,
            testFilter = categoryFilter,
            query = searchQuery,
            sortOrder = sortOrder
        )
    }

    val maxPage = max(0, ceil(matchingReports.size.toDouble() / pageSize).toInt() - 1)
    val currentPage = min(pageNumber, maxPage)
    val startIndex = currentPage * pageSize
    val endIndex = min(startIndex + pageSize, matchingReports.size)
    val pagedReports = remember(matchingReports, startIndex, endIndex) {
        if (matchingReports.isEmpty()) emptyList() else matchingReports.subList(startIndex, endIndex)
    }

    // Worklist counts within loaded records
    val countAwaitingDoctor = remember(presentedReports) { presentedReports.count { it.work.awaitingDoctor } }
    val countNeedsVerification = remember(presentedReports) { presentedReports.count { it.work.needsVerification } }
    val countReviewed = remember(presentedReports) { presentedReports.count { it.work.reviewed } }
    val countAwaitingReplacement = remember(presentedReports) { presentedReports.count { it.work.awaitingReplacement } }
    val countAll = presentedReports.size

    Scaffold(
        topBar = {
            TopAppBar(
                title = {
                    Column {
                        Text(
                            text = "Diagnostics & Results",
                            fontSize = 18.sp,
                            fontWeight = FontWeight.Bold,
                            color = MaterialTheme.colorScheme.onSurface
                        )
                        Text(
                            text = "Review patient documents & verify results",
                            fontSize = 11.sp,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(
                            imageVector = Icons.AutoMirrored.Filled.ArrowBack,
                            contentDescription = "Back",
                            tint = MaterialTheme.colorScheme.onSurface
                        )
                    }
                },
                actions = {
                    IconButton(
                        onClick = { model.apply() },
                        enabled = !page.busy
                    ) {
                        Icon(
                            imageVector = Icons.Default.Refresh,
                            contentDescription = "Refresh report queue",
                            tint = MaterialTheme.colorScheme.onSurface
                        )
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(
                    containerColor = MaterialTheme.colorScheme.surface
                )
            )
        }
    ) { padding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
        ) {
            // "Add or read a lab report" Expandable Card
            Surface(
                shape = RoundedCornerShape(16.dp),
                color = MaterialTheme.colorScheme.surface,
                border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.6f)),
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 16.dp, vertical = 8.dp)
            ) {
                Column(modifier = Modifier.padding(14.dp)) {
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clickable { addReportExpanded = !addReportExpanded },
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.SpaceBetween
                    ) {
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            Icon(
                                Icons.Default.DocumentScanner,
                                contentDescription = null,
                                tint = MaterialTheme.colorScheme.primary,
                                modifier = Modifier.size(18.dp)
                            )
                            Text(
                                "Add or read a lab report",
                                fontSize = 14.sp,
                                fontWeight = FontWeight.SemiBold,
                                color = MaterialTheme.colorScheme.onSurface
                            )
                        }
                        Icon(
                            if (addReportExpanded) Icons.Default.KeyboardArrowUp else Icons.Default.KeyboardArrowDown,
                            contentDescription = if (addReportExpanded) "Collapse" else "Expand",
                            tint = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.size(18.dp)
                        )
                    }

                    AnimatedVisibility(visible = addReportExpanded) {
                        Column(
                            modifier = Modifier.padding(top = 12.dp),
                            verticalArrangement = Arrangement.spacedBy(10.dp)
                        ) {
                            // Subheading row with Read lab document button
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.SpaceBetween
                            ) {
                                Column(modifier = Modifier.weight(1f)) {
                                    Row(
                                        verticalAlignment = Alignment.CenterVertically,
                                        horizontalArrangement = Arrangement.spacedBy(6.dp)
                                    ) {
                                        Icon(
                                            Icons.Default.Upload,
                                            contentDescription = null,
                                            tint = MaterialTheme.colorScheme.primary,
                                            modifier = Modifier.size(16.dp)
                                        )
                                        Text(
                                            "Add a report",
                                            fontSize = 13.sp,
                                            fontWeight = FontWeight.SemiBold,
                                            color = MaterialTheme.colorScheme.onSurface
                                        )
                                    }
                                    Text(
                                        "Choose the patient, then read a document and review the extracted values.",
                                        fontSize = 11.sp,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant
                                    )
                                }
                                Button(
                                    onClick = { parserDialogOpen = true },
                                    enabled = selectedReportPatient != null,
                                    colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.primary),
                                    shape = RoundedCornerShape(10.dp),
                                    contentPadding = PaddingValues(horizontal = 12.dp, vertical = 6.dp)
                                ) {
                                    Icon(
                                        Icons.Default.DocumentScanner,
                                        contentDescription = null,
                                        modifier = Modifier.size(15.dp)
                                    )
                                    Spacer(Modifier.width(6.dp))
                                    Text("Read lab document", fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
                                }
                            }

                            // Form Inputs: Find patient by name
                            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                Text(
                                    "Find patient by name",
                                    fontSize = 11.sp,
                                    fontWeight = FontWeight.Medium,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                                OutlinedTextField(
                                    value = reportPatientSearch,
                                    onValueChange = { reportPatientSearch = it },
                                    placeholder = { Text("Type the beginning of a patient's name...", fontSize = 11.sp) },
                                    leadingIcon = {
                                        Icon(
                                            Icons.Default.Search,
                                            contentDescription = null,
                                            tint = MaterialTheme.colorScheme.onSurfaceVariant,
                                            modifier = Modifier.size(16.dp)
                                        )
                                    },
                                    trailingIcon = {
                                        if (patientChoicesLoading) {
                                            CircularProgressIndicator(modifier = Modifier.size(14.dp), strokeWidth = 2.dp)
                                        } else if (reportPatientSearch.isNotBlank()) {
                                            IconButton(
                                                onClick = { reportPatientSearch = "" },
                                                modifier = Modifier.size(16.dp)
                                            ) {
                                                Icon(Icons.Default.Close, contentDescription = "Clear", modifier = Modifier.size(14.dp))
                                            }
                                        }
                                    },
                                    singleLine = true,
                                    shape = RoundedCornerShape(8.dp),
                                    modifier = Modifier.fillMaxWidth()
                                )

                                // Live search suggestions
                                if (reportPatientSearch.isNotBlank()) {
                                    if (filteredPatientChoices.isNotEmpty()) {
                                        androidx.compose.foundation.lazy.LazyRow(
                                            horizontalArrangement = Arrangement.spacedBy(6.dp),
                                            modifier = Modifier
                                                .fillMaxWidth()
                                                .padding(vertical = 2.dp)
                                        ) {
                                            items(filteredPatientChoices.take(6)) { p ->
                                                val isSelected = p.id == reportPatientId
                                                Surface(
                                                    shape = RoundedCornerShape(12.dp),
                                                    color = if (isSelected) MaterialTheme.colorScheme.primaryContainer else MaterialTheme.colorScheme.surfaceVariant,
                                                    border = androidx.compose.foundation.BorderStroke(1.dp, if (isSelected) MaterialTheme.colorScheme.primary else Color.Transparent),
                                                    modifier = Modifier.clickable {
                                                        reportPatientId = p.id
                                                    }
                                                ) {
                                                    Text(
                                                        p.displayName,
                                                        fontSize = 11.sp,
                                                        fontWeight = if (isSelected) FontWeight.Bold else FontWeight.Normal,
                                                        color = if (isSelected) MaterialTheme.colorScheme.onPrimaryContainer else MaterialTheme.colorScheme.onSurfaceVariant,
                                                        modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp)
                                                    )
                                                }
                                            }
                                        }
                                    } else if (!patientChoicesLoading) {
                                        Text(
                                            "No patients match this name.",
                                            fontSize = 11.sp,
                                            color = MaterialTheme.colorScheme.onSurfaceVariant
                                        )
                                    }
                                }
                            }

                            // Patient for this report scrollable dropdown
                            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                Text(
                                    "Patient for this report",
                                    fontSize = 11.sp,
                                    fontWeight = FontWeight.Medium,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                                var patientDropdownExpanded by remember { mutableStateOf(false) }
                                ExposedDropdownMenuBox(
                                    expanded = patientDropdownExpanded,
                                    onExpandedChange = { patientDropdownExpanded = it },
                                    modifier = Modifier.fillMaxWidth()
                                ) {
                                    OutlinedTextField(
                                        value = selectedReportPatient?.displayName ?: "Choose a patient",
                                        onValueChange = {},
                                        readOnly = true,
                                        trailingIcon = {
                                            ExposedDropdownMenuDefaults.TrailingIcon(expanded = patientDropdownExpanded)
                                        },
                                        shape = RoundedCornerShape(8.dp),
                                        modifier = Modifier
                                            .menuAnchor()
                                            .fillMaxWidth()
                                    )
                                    ExposedDropdownMenu(
                                        expanded = patientDropdownExpanded,
                                        onDismissRequest = { patientDropdownExpanded = false },
                                        modifier = Modifier
                                            .fillMaxWidth()
                                            .heightIn(max = 240.dp)
                                    ) {
                                        DropdownMenuItem(
                                            text = { Text("Choose a patient", fontSize = 12.sp) },
                                            onClick = {
                                                reportPatientId = ""
                                                patientDropdownExpanded = false
                                            }
                                        )
                                        filteredPatientChoices.forEach { p ->
                                            DropdownMenuItem(
                                                text = {
                                                    Text(
                                                        p.displayName + (p.mrn?.let { " / MRN: $it" } ?: ""),
                                                        fontSize = 12.sp
                                                    )
                                                },
                                                onClick = {
                                                    reportPatientId = p.id
                                                    patientDropdownExpanded = false
                                                }
                                            )
                                        }
                                    }
                                }
                            }

                            // Subtext: "Report recipient: <Name>"
                            Text(
                                text = if (selectedReportPatient != null) "Report recipient: ${selectedReportPatient.displayName}"
                                else "Select a patient to enable document reading.",
                                fontSize = 11.sp,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                    }
                }
            }
            // Worklists Tabs Row
            Surface(
                color = MaterialTheme.colorScheme.surface,
                tonalElevation = 1.dp,
                modifier = Modifier.fillMaxWidth()
            ) {
                Column {
                    ScrollableTabRow(
                        selectedTabIndex = when (activeWorklist) {
                            "awaitingDoctor" -> 0
                            "needsVerification" -> 1
                            "reviewed" -> 2
                            "awaitingReplacement" -> 3
                            "all" -> 4
                            else -> 0
                        },
                        edgePadding = 12.dp,
                        divider = {}
                    ) {
                        val tabs = listOf(
                            Triple("awaitingDoctor", "Awaiting doctor", countAwaitingDoctor),
                            Triple("needsVerification", "Result verification", countNeedsVerification),
                            Triple("reviewed", "Reviewed", countReviewed),
                            Triple("awaitingReplacement", "Awaiting replacement", countAwaitingReplacement),
                            Triple("all", "All documents", countAll)
                        )
                        tabs.forEachIndexed { index, (key, label, count) ->
                            val isSelected = activeWorklist == key
                            Tab(
                                selected = isSelected,
                                onClick = {
                                    activeWorklist = key
                                    pageNumber = 0
                                },
                                text = {
                                    Row(
                                        verticalAlignment = Alignment.CenterVertically,
                                        horizontalArrangement = Arrangement.spacedBy(6.dp)
                                    ) {
                                        Text(
                                            text = label,
                                            fontWeight = if (isSelected) FontWeight.Bold else FontWeight.Medium,
                                            fontSize = 12.sp
                                        )
                                        Surface(
                                            shape = RoundedCornerShape(10.dp),
                                            color = if (isSelected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.surfaceVariant
                                        ) {
                                            Text(
                                                text = if (page.started) "$count" else "—",
                                                fontSize = 10.sp,
                                                fontWeight = FontWeight.Bold,
                                                color = if (isSelected) MaterialTheme.colorScheme.onPrimary else MaterialTheme.colorScheme.onSurfaceVariant,
                                                modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp)
                                            )
                                        }
                                    }
                                }
                            )
                        }
                    }
                    Text(
                        text = "Counts cover loaded documents. You can open the original while reading or intake is pending.",
                        fontSize = 10.sp,
                        color = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.8f),
                        modifier = Modifier.padding(horizontal = 16.dp, vertical = 4.dp)
                    )
                }
            }

            // Search Bar & Filter Controls Row
            Surface(
                color = MaterialTheme.colorScheme.surface,
                modifier = Modifier.fillMaxWidth()
            ) {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = 16.dp, vertical = 8.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    // Search text field
                    OutlinedTextField(
                        value = searchQuery,
                        onValueChange = {
                            searchQuery = it
                            pageNumber = 0
                        },
                        placeholder = { Text("Search patient, report, test, or observation...", fontSize = 12.sp) },
                        leadingIcon = { Icon(Icons.Default.Search, contentDescription = null, modifier = Modifier.size(18.dp)) },
                        trailingIcon = {
                            if (searchQuery.isNotBlank()) {
                                IconButton(onClick = { searchQuery = ""; pageNumber = 0 }) {
                                    Icon(Icons.Default.Close, contentDescription = "Clear search", modifier = Modifier.size(16.dp))
                                }
                            }
                        },
                        singleLine = true,
                        shape = RoundedCornerShape(12.dp),
                        modifier = Modifier.weight(1f)
                    )

                    // Filter Button with active badge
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
                            .clickable { showFilterDialog = true }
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
            }

            // Active Filters Row
            if (isFiltered || searchQuery.isNotBlank()) {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = 16.dp, vertical = 2.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    Text("Filters:", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant, fontWeight = FontWeight.Bold)
                    if (model.patientFilter.isNotBlank()) {
                        ActiveFilterTag(
                            text = "Patient: ${filterPatientName ?: "Selected"}",
                            onRemove = {
                                model.patientFilter = ""
                                filterPatientName = null
                                model.apply()
                            }
                        )
                    }
                    if (statusFilter != "All") {
                        ActiveFilterTag(text = "Status: $statusFilter", onRemove = { statusFilter = "All"; pageNumber = 0 })
                    }
                    if (categoryFilter != "All") {
                        ActiveFilterTag(text = "Test: $categoryFilter", onRemove = { categoryFilter = "All"; pageNumber = 0 })
                    }
                    if (sortOrder != "date") {
                        ActiveFilterTag(text = "Sort: $sortOrder", onRemove = { sortOrder = "date"; pageNumber = 0 })
                    }
                    Spacer(modifier = Modifier.weight(1f))
                    TextButton(
                        onClick = {
                            resetFilters()
                            if (model.patientFilter.isNotBlank()) {
                                model.patientFilter = ""
                                filterPatientName = null
                                model.apply()
                            }
                        },
                        contentPadding = PaddingValues(horizontal = 6.dp, vertical = 2.dp)
                    ) {
                        Text("Reset", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.error)
                    }
                }
            }

            // Progress / Status Bar
            WorkflowStatus(page.busy, page.error)

            // Content Area: List, Loading, or Empty States
            if (page.busy && !page.started && presentedReports.isEmpty()) {
                Box(
                    modifier = Modifier.fillMaxSize(),
                    contentAlignment = Alignment.Center
                ) {
                    Column(
                        horizontalAlignment = Alignment.CenterHorizontally,
                        verticalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        CircularProgressIndicator(color = MaterialTheme.colorScheme.primary)
                        Text(
                            text = "Loading diagnostic reports...",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                }
            } else if (page.started && matchingReports.isEmpty()) {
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
                            text = if (presentedReports.isNotEmpty()) "No reports match this view" else "No diagnostic reports yet",
                            fontSize = 17.sp,
                            fontWeight = FontWeight.Bold,
                            color = MaterialTheme.colorScheme.onSurface
                        )
                        Spacer(modifier = Modifier.height(6.dp))
                        Text(
                            text = if (presentedReports.isNotEmpty()) "This worklist is clear. Choose All documents or clear your filters." else "No diagnostic documents returned for the loaded scope.",
                            fontSize = 13.sp,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            textAlign = TextAlign.Center
                        )
                        if (presentedReports.isNotEmpty()) {
                            Spacer(modifier = Modifier.height(14.dp))
                            Button(
                                onClick = {
                                    activeWorklist = "all"
                                    resetFilters()
                                },
                                shape = RoundedCornerShape(10.dp)
                            ) {
                                Text("Show all documents")
                            }
                        }
                    }
                }
            } else {
                LazyColumn(
                    modifier = Modifier
                        .weight(1f)
                        .fillMaxWidth(),
                    contentPadding = PaddingValues(horizontal = 16.dp, vertical = 8.dp),
                    verticalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    items(pagedReports, key = { it.id }) { report ->
                        DiagnosticReportCard(
                            report = report,
                            isVerification = activeWorklist == "needsVerification",
                            onReview = {
                                selectedId = report.id
                            },
                            onChart = {
                                report.patientId?.takeIf { it.isNotBlank() }?.let { pid ->
                                    onNavigate("patient_chart/${android.net.Uri.encode(pid)}")
                                }
                            }
                        )
                    }

                    // Continuation button if more cursor pages exist on server
                    if (page.hasMore || page.error != null) {
                        item {
                            Surface(
                                shape = RoundedCornerShape(12.dp),
                                color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f),
                                modifier = Modifier.fillMaxWidth()
                            ) {
                                Column(
                                    modifier = Modifier.padding(14.dp),
                                    horizontalAlignment = Alignment.CenterHorizontally,
                                    verticalArrangement = Arrangement.spacedBy(6.dp)
                                ) {
                                    Text(
                                        text = "${page.loadedCount} records loaded from server${if (page.hasMore) "; more available" else ""}.",
                                        fontSize = 12.sp,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant
                                    )
                                    OutlinedButton(
                                        onClick = { model.more() },
                                        enabled = !page.busy,
                                        shape = RoundedCornerShape(8.dp)
                                    ) {
                                        if (page.busy) {
                                            CircularProgressIndicator(modifier = Modifier.size(14.dp), strokeWidth = 2.dp)
                                            Spacer(modifier = Modifier.width(6.dp))
                                            Text("Loading next page...", fontSize = 12.sp)
                                        } else {
                                            Icon(Icons.Default.Download, contentDescription = null, modifier = Modifier.size(14.dp))
                                            Spacer(modifier = Modifier.width(6.dp))
                                            Text(if (page.error != null) "Retry loading page" else "Load more records from server", fontSize = 12.sp)
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                // In-memory Pagination Footer
                Surface(
                    color = MaterialTheme.colorScheme.surface,
                    tonalElevation = 2.dp,
                    border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.5f)),
                    modifier = Modifier
                        .fillMaxWidth()
                        .navigationBarsPadding()
                ) {
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(horizontal = 16.dp, vertical = 8.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.SpaceBetween
                    ) {
                        Text(
                            text = if (matchingReports.isNotEmpty()) {
                                "Showing ${startIndex + 1}–$endIndex of ${matchingReports.size} loaded"
                            } else "0 reports",
                            fontSize = 11.sp,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                        Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                            OutlinedButton(
                                onClick = { if (currentPage > 0) pageNumber = currentPage - 1 },
                                enabled = currentPage > 0,
                                contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp),
                                shape = RoundedCornerShape(8.dp)
                            ) {
                                Text("Previous", fontSize = 11.sp)
                            }
                            OutlinedButton(
                                onClick = { if (currentPage < maxPage) pageNumber = currentPage + 1 },
                                enabled = currentPage < maxPage,
                                contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp),
                                shape = RoundedCornerShape(8.dp)
                            ) {
                                Text("Next", fontSize = 11.sp)
                            }
                        }
                    }
                }
            }
        }
    }

    // Report Review Dialog
    selectedId?.let { id ->
        DiagnosticSourceDialog(id = id) {
            selectedId = null
            model.apply()
        }
    }

    // Smart Lab Parser Dialog
    if (parserDialogOpen) {
        SmartLabParserDialog(
            isOpen = parserDialogOpen,
            onClose = { parserDialogOpen = false },
            patients = if (allLoadedPatients.isNotEmpty()) allLoadedPatients else patientChoices,
            initialPatientId = reportPatientId,
            onSaved = {
                model.apply()
            }
        )
    }

    // Protected Document Reader Dialog
    documentToView?.let { docId ->
        ProtectedDocumentDialog(
            kind = "document",
            id = docId,
            onViewed = { /* View recorded */ },
            onDismiss = { documentToView = null }
        )
    }

    // Patient Filter Picker
    if (pickFilter) {
        DoctorPatientPicker(
            tag = "diagnostic-filter",
            onSelect = { patient ->
                model.patientFilter = patient.id
                filterPatientName = listOfNotNull(patient.displayName, patient.mrn?.let { "MRN $it" }).joinToString(" | ")
                pickFilter = false
                model.apply()
            },
            onDismiss = { pickFilter = false }
        )
    }

    // Filter Dialog
    if (showFilterDialog) {
        DiagnosticFilterDialog(
            currentStatus = statusFilter,
            currentCategory = categoryFilter,
            currentSort = sortOrder,
            currentPageSize = pageSize,
            currentPatientFilter = filterPatientName,
            onPickPatient = {
                showFilterDialog = false
                pickFilter = true
            },
            onClearPatient = {
                model.patientFilter = ""
                filterPatientName = null
                model.apply()
            },
            onApply = { status, cat, sort, size ->
                statusFilter = status
                categoryFilter = cat
                sortOrder = sort
                pageSize = size
                pageNumber = 0
                showFilterDialog = false
            },
            onDismiss = { showFilterDialog = false }
        )
    }

    // Standalone Patient Evidence Analysis Dialog
    if (analyze) {
        DiagnosticPatientAnalysisDialog {
            analyze = false
        }
    }
}

@Composable
fun DiagnosticReportCard(
    report: PresentedDiagnosticReport,
    isVerification: Boolean = false,
    onReview: () -> Unit,
    onChart: () -> Unit
) {
    Surface(
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(16.dp))
            .clickable { onReview() },
        shape = RoundedCornerShape(16.dp),
        color = MaterialTheme.colorScheme.surface,
        border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.5f)),
        shadowElevation = 0.5.dp
    ) {
        Column(modifier = Modifier.padding(16.dp)) {
            // Top Row: Patient Name & Format Icon
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                Column(modifier = Modifier.weight(1f)) {
                    Text(
                        text = report.patient,
                        fontSize = 15.sp,
                        fontWeight = FontWeight.Bold,
                        color = MaterialTheme.colorScheme.onSurface
                    )
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(4.dp),
                        modifier = Modifier.padding(top = 2.dp)
                    ) {
                        Icon(
                            imageVector = if (report.isPdf) Icons.Default.PictureAsPdf else Icons.Default.Image,
                            contentDescription = null,
                            tint = if (report.isPdf) Color(0xFFE11D48) else Color(0xFF2563EB),
                            modifier = Modifier.size(13.dp)
                        )
                        Text(
                            text = report.report,
                            fontSize = 12.sp,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis
                        )
                    }
                }
                Spacer(modifier = Modifier.width(8.dp))
                // Review Status Badge
                DiagnosticReviewBadge(label = report.work.reviewLabel, state = report.state)
            }

            Spacer(modifier = Modifier.height(8.dp))

            // Second Row: Test Type & Date
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                Surface(
                    shape = RoundedCornerShape(6.dp),
                    color = MaterialTheme.colorScheme.primary.copy(alpha = 0.08f)
                ) {
                    Text(
                        text = report.test,
                        fontSize = 11.sp,
                        fontWeight = FontWeight.SemiBold,
                        color = MaterialTheme.colorScheme.primary,
                        modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp)
                    )
                }
                Text(
                    text = report.displayDay,
                    fontSize = 11.sp,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }

            Spacer(modifier = Modifier.height(6.dp))

            // Processing and Source Metadata
            Text(
                text = "${report.work.category} · ${report.work.source} · ${report.work.intakeLabel}",
                fontSize = 11.sp,
                color = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.8f)
            )

            // Warning Alerts if any
            if (report.multiplePatients) {
                Spacer(modifier = Modifier.height(4.dp))
                Text(
                    text = "Multiple patient labels detected in source",
                    fontSize = 11.sp,
                    fontWeight = FontWeight.Bold,
                    color = Color(0xFFB91C1C)
                )
            } else if (!report.assigned) {
                Spacer(modifier = Modifier.height(4.dp))
                Text(
                    text = "Assign a patient before review",
                    fontSize = 11.sp,
                    color = Color(0xFFB45309)
                )
            } else if (!report.replacedBy.isNullOrBlank()) {
                Spacer(modifier = Modifier.height(4.dp))
                Text(
                    text = "Original retained; newer document available",
                    fontSize = 11.sp,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            } else if (report.work.needsVerification) {
                Spacer(modifier = Modifier.height(4.dp))
                Text(
                    text = "${report.observations.size} extracted results · Unverified",
                    fontSize = 11.sp,
                    color = Color(0xFFB45309)
                )
            }

            // Observations Summary / Preview
            if (report.observations.isNotEmpty()) {
                Spacer(modifier = Modifier.height(6.dp))
                Surface(
                    shape = RoundedCornerShape(8.dp),
                    color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.35f),
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Column(modifier = Modifier.padding(8.dp), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                        report.observations.take(2).forEach { obs ->
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceBetween
                            ) {
                                Text(
                                    text = obs.name,
                                    fontSize = 11.sp,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                    maxLines = 1,
                                    overflow = TextOverflow.Ellipsis,
                                    modifier = Modifier.weight(1f)
                                )
                                Text(
                                    text = "${obs.value} ${obs.unit.orEmpty()}",
                                    fontSize = 11.sp,
                                    fontWeight = FontWeight.Bold,
                                    color = if (obs.isAbnormal) Color(0xFFB91C1C) else MaterialTheme.colorScheme.onSurface
                                )
                            }
                        }
                        if (report.observations.size > 2) {
                            Text(
                                text = "+${report.observations.size - 2} more · ${if (report.state == "verified") "Verified observations" else "Values not clinically verified"}",
                                fontSize = 10.sp,
                                color = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.7f)
                            )
                        } else {
                            Text(
                                text = if (report.state == "verified") "Verified observations" else "Values not clinically verified",
                                fontSize = 10.sp,
                                color = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.7f)
                            )
                        }
                    }
                }
            }

            HorizontalDivider(
                color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.4f),
                modifier = Modifier.padding(vertical = 10.dp)
            )

            // Action Buttons Row
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.End
            ) {
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    Button(
                        onClick = onReview,
                        contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp),
                        shape = RoundedCornerShape(8.dp),
                        colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.primary)
                    ) {
                        Text(
                            text = if (!report.assigned) "Assign patient" else if (report.state == "verified") "View report" else if (isVerification) "Review results" else "Open document",
                            fontSize = 11.sp,
                            fontWeight = FontWeight.Bold
                        )
                    }

                    if (report.assigned) {
                        OutlinedButton(
                            onClick = onChart,
                            contentPadding = PaddingValues(horizontal = 8.dp, vertical = 4.dp),
                            shape = RoundedCornerShape(8.dp)
                        ) {
                            Icon(Icons.Default.Person, contentDescription = null, modifier = Modifier.size(13.dp))
                            Spacer(modifier = Modifier.width(4.dp))
                            Text("Chart", fontSize = 11.sp)
                        }
                    }
                }
            }
        }
    }
}

@Composable
fun DiagnosticReviewBadge(label: String, state: String) {
    val (bgColor, fgColor) = when {
        state == "verified" || label.contains("Reviewed", ignoreCase = true) -> Color(0xFFD1FAE5) to Color(0xFF065F46)
        label.contains("Replacement", ignoreCase = true) || label.contains("Replaced", ignoreCase = true) -> Color(0xFFFFE4E6) to Color(0xFF9F1239)
        else -> Color(0xFFFEF3C7) to Color(0xFF92400E)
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
            Icon(
                imageVector = if (state == "verified") Icons.Default.Shield else Icons.AutoMirrored.Filled.Assignment,
                contentDescription = null,
                tint = fgColor,
                modifier = Modifier.size(11.dp)
            )
            Spacer(modifier = Modifier.width(4.dp))
            Text(
                text = label,
                fontSize = 10.sp,
                fontWeight = FontWeight.Bold,
                color = fgColor
            )
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun DiagnosticSourceDialog(
    id: String,
    onDismiss: () -> Unit
) {
    val store = doctorStore() ?: return
    val context = LocalContext.current
    val model = doctorModel(store, "diagnostic-source:$id") {
        DiagnosticSourceState(store, RetrofitClient.getInstance(context).getApiService(), id)
    }
    if (!model.current()) return

    var pickAssignment by remember { mutableStateOf(false) }
    var assignmentName by remember { mutableStateOf<String?>(null) }
    var confirmAction by remember { mutableStateOf<String?>(null) }
    var originalViewerOpen by remember { mutableStateOf(false) }
    var showResultsSection by remember { mutableStateOf(true) }

    LaunchedEffect(model) { model.start() }

    fun tryLeave() {
        if (model.dirty) confirmAction = "leave" else onDismiss()
    }
    BackHandler { tryLeave() }

    val row = model.row
    val report = row?.let { runCatching { DiagnosticPresentation.presentReport(it) }.getOrNull() }

    Dialog(
        onDismissRequest = { if (!model.busy) tryLeave() },
        properties = DialogProperties(usePlatformDefaultWidth = false)
    ) {
        Surface(
            modifier = Modifier
                .fillMaxSize()
                .padding(12.dp),
            shape = RoundedCornerShape(20.dp),
            color = MaterialTheme.colorScheme.surface
        ) {
            Column(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(16.dp)
            ) {
                // Header Row
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Column(modifier = Modifier.weight(1f)) {
                        Text(
                            text = if (model.laboratory) "Lab report · ${row?.text("test") ?: "Result"}" else "Review document",
                            fontSize = 18.sp,
                            fontWeight = FontWeight.Bold,
                            color = MaterialTheme.colorScheme.onSurface
                        )
                        report?.let {
                            Text(
                                text = "${it.patient} · ${it.report}",
                                fontSize = 12.sp,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis
                            )
                        }
                    }
                    IconButton(onClick = { tryLeave() }, enabled = !model.busy) {
                        Icon(Icons.Default.Close, contentDescription = "Close", tint = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }

                // Workflow status message
                WorkflowStatus(model.busy, model.message)

                LazyColumn(
                    modifier = Modifier
                        .weight(1f)
                        .fillMaxWidth(),
                    verticalArrangement = Arrangement.spacedBy(14.dp),
                    contentPadding = PaddingValues(vertical = 8.dp)
                ) {
                    // Conflict / Changed Alert
                    if (model.changed || model.reviewRequired) {
                        item {
                            Surface(
                                shape = RoundedCornerShape(12.dp),
                                color = Color(0xFFFEF3C7),
                                border = androidx.compose.foundation.BorderStroke(1.dp, Color(0xFFF59E0B)),
                                modifier = Modifier.fillMaxWidth()
                            ) {
                                Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                                    Text(
                                        text = "Server source or revision changed. Your draft edits are retained for comparison. Review latest saved observations before confirming again.",
                                        fontSize = 12.sp,
                                        color = Color(0xFF92400E),
                                        fontWeight = FontWeight.SemiBold
                                    )
                                    OutlinedButton(
                                        onClick = { confirmAction = "replace" },
                                        enabled = !model.busy,
                                        shape = RoundedCornerShape(8.dp)
                                    ) {
                                        Text("Replace open edits with latest saved observations", fontSize = 11.sp, color = Color(0xFF92400E))
                                    }
                                }
                            }
                        }
                    }

                    // Top Action Buttons: Open Original & Reload
                    item {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            if (!row?.text("fileUrl").isNullOrBlank()) {
                                Button(
                                    onClick = { originalViewerOpen = true },
                                    enabled = !model.busy,
                                    colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.primary),
                                    shape = RoundedCornerShape(10.dp),
                                    modifier = Modifier.weight(1f)
                                ) {
                                    Icon(Icons.Default.Description, contentDescription = null, modifier = Modifier.size(15.dp))
                                    Spacer(modifier = Modifier.width(6.dp))
                                    Text("Open original report", fontSize = 12.sp, fontWeight = FontWeight.Bold)
                                }
                            }
                            OutlinedButton(
                                onClick = { model.reload() },
                                enabled = !model.busy,
                                shape = RoundedCornerShape(10.dp),
                                modifier = if (!row?.text("fileUrl").isNullOrBlank()) Modifier.weight(1f) else Modifier.fillMaxWidth()
                            ) {
                                Icon(Icons.Default.Refresh, contentDescription = null, modifier = Modifier.size(15.dp))
                                Spacer(modifier = Modifier.width(6.dp))
                                Text("Reload latest report", fontSize = 12.sp)
                            }
                        }
                    }

                    // Warnings: Multiple Patients, Legacy, Reading
                    if (model.multiplePatients) {
                        item {
                            Surface(
                                shape = RoundedCornerShape(10.dp),
                                color = Color(0xFFFFE4E6),
                                border = androidx.compose.foundation.BorderStroke(1.dp, Color(0xFFF43F5E)),
                                modifier = Modifier.fillMaxWidth()
                            ) {
                                Row(modifier = Modifier.padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
                                    Icon(Icons.Default.Warning, contentDescription = null, tint = Color(0xFF9F1239), modifier = Modifier.size(18.dp))
                                    Spacer(modifier = Modifier.width(8.dp))
                                    Text(
                                        text = "Multiple patient labels were detected. Request separate patient documents before verification. The original remains available.",
                                        fontSize = 12.sp,
                                        color = Color(0xFF9F1239),
                                        lineHeight = 16.sp
                                    )
                                }
                            }
                        }
                    }

                    if (model.legacy) {
                        item {
                            Surface(
                                shape = RoundedCornerShape(10.dp),
                                color = Color(0xFFFEF3C7),
                                border = androidx.compose.foundation.BorderStroke(1.dp, Color(0xFFF59E0B)),
                                modifier = Modifier.fillMaxWidth()
                            ) {
                                Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                    Text("Older report format", fontWeight = FontWeight.Bold, fontSize = 13.sp, color = Color(0xFF92400E))
                                    Text(
                                        text = "Its observations cannot be verified here. Re-import the original document through Smart OCR to create a patient-assigned canonical report.",
                                        fontSize = 12.sp,
                                        color = Color(0xFF92400E)
                                    )
                                }
                            }
                        }
                    }

                    if (model.reading) {
                        item {
                            Surface(
                                shape = RoundedCornerShape(10.dp),
                                color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f),
                                modifier = Modifier.fillMaxWidth()
                            ) {
                                Row(modifier = Modifier.padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
                                    CircularProgressIndicator(modifier = Modifier.size(14.dp), strokeWidth = 2.dp)
                                    Spacer(modifier = Modifier.width(8.dp))
                                    Text(
                                        text = "Automatic reading is in progress. You can review the original now; reload this report when reading finishes.",
                                        fontSize = 12.sp,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant
                                    )
                                }
                            }
                        }
                    }

                    // Patient Assignment Section (if unassigned)
                    if (row?.text("patientId").isNullOrBlank()) {
                        item {
                            Surface(
                                shape = RoundedCornerShape(12.dp),
                                color = MaterialTheme.colorScheme.surface,
                                border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
                                modifier = Modifier.fillMaxWidth()
                            ) {
                                Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                                    Text("ASSIGN REPORT TO PATIENT *", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                    Text(
                                        text = assignmentName ?: if (model.patientId.isBlank()) "Choose a patient" else "Selected ID: ${model.patientId}",
                                        fontSize = 13.sp,
                                        fontWeight = FontWeight.SemiBold
                                    )
                                    Text(
                                        text = "Confirm the patient's identity against the original report before assigning it.",
                                        fontSize = 11.sp,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant
                                    )
                                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                        OutlinedButton(
                                            onClick = { pickAssignment = true },
                                            enabled = model.editable,
                                            shape = RoundedCornerShape(8.dp)
                                        ) {
                                            Text("Find patient", fontSize = 12.sp)
                                        }
                                        if (model.patientId.isNotBlank()) {
                                            TextButton(
                                                onClick = { model.checkPatient() },
                                                enabled = model.editable && !model.busy
                                            ) {
                                                Text("Check identity", fontSize = 12.sp)
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }

                    // Document Processing & Security Metadata
                    item {
                        Surface(
                            shape = RoundedCornerShape(12.dp),
                            color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.35f),
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                Text(
                                    text = row?.let { DiagnosticPresentation.documentProcessingLabel(it) } ?: "Original available",
                                    fontWeight = FontWeight.SemiBold,
                                    fontSize = 12.sp
                                )
                                Text(
                                    text = "The original remains available. Extracted values require clinical verification.",
                                    fontSize = 11.sp,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                                model.scan?.let { sc ->
                                    val scanClean = sc.text("scanState") == "clean"
                                    Text(
                                        text = "Security scan: ${sc.text("scanState") ?: "checked"}",
                                        fontSize = 11.sp,
                                        color = if (scanClean) Color(0xFF065F46) else Color(0xFFB91C1C),
                                        fontWeight = FontWeight.Bold
                                    )
                                }
                            }
                        }
                    }

                    // Document Review Actions Section
                    if (!model.legacy && !row?.text("fileUrl").isNullOrBlank() && row?.text("state") != "verified" && row?.text("replacedBy").isNullOrBlank()) {
                        item {
                            Surface(
                                shape = RoundedCornerShape(12.dp),
                                color = MaterialTheme.colorScheme.surface,
                                border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
                                modifier = Modifier.fillMaxWidth()
                            ) {
                                Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                    Text("DOCUMENT REVIEW", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                    Text(
                                        text = "Reviewing the original does not verify extracted values or add them to clinical calculations.",
                                        fontSize = 11.sp,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant
                                    )

                                    if (row?.text("documentReviewState") != "replacement-requested") {
                                        Row(verticalAlignment = Alignment.CenterVertically) {
                                            Checkbox(
                                                checked = model.sourceCompared,
                                                onCheckedChange = { model.sourceCompared = it },
                                                enabled = model.editable && model.clean && (row?.text("fileUrl").isNullOrBlank() || model.originalOpened)
                                            )
                                            Spacer(modifier = Modifier.width(6.dp))
                                            Text(
                                                text = "I reviewed the original document and confirmed the patient.",
                                                fontSize = 12.sp,
                                                color = MaterialTheme.colorScheme.onSurface
                                            )
                                        }

                                        Button(
                                            onClick = { confirmAction = "document" },
                                            enabled = model.editable && model.clean && !model.dirty && model.sourceCompared && model.originalOpened && row?.text("documentReviewState") != "reviewed",
                                            shape = RoundedCornerShape(10.dp),
                                            modifier = Modifier.fillMaxWidth()
                                        ) {
                                            Text(if (row?.text("documentReviewState") == "reviewed") "Document marked reviewed" else "Mark original document reviewed only")
                                        }

                                        HorizontalDivider(modifier = Modifier.padding(vertical = 4.dp))

                                        // Request Replacement
                                        Text("REQUEST REPLACEMENT DOCUMENT", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                        OutlinedTextField(
                                            value = model.reason,
                                            onValueChange = { if (it.length <= 2000) model.reason = it },
                                            placeholder = { Text("Reason shown to the patient (e.g. blurred image, wrong patient, clipped page)", fontSize = 12.sp) },
                                            enabled = model.editable,
                                            modifier = Modifier.fillMaxWidth(),
                                            shape = RoundedCornerShape(10.dp)
                                        )
                                        OutlinedButton(
                                            onClick = { confirmAction = "replacement" },
                                            enabled = model.editable && !model.dirty && model.reason.trim().isNotEmpty() && !row?.text("patientId").isNullOrBlank(),
                                            colors = ButtonDefaults.outlinedButtonColors(contentColor = Color(0xFFB91C1C)),
                                            shape = RoundedCornerShape(10.dp),
                                            modifier = Modifier.fillMaxWidth()
                                        ) {
                                            Text("Request replacement document")
                                        }
                                    } else {
                                        Text(
                                            text = "Replacement requested: ${row.text("replacementReason") ?: "No reason recorded"}",
                                            fontSize = 12.sp,
                                            color = Color(0xFF9F1239),
                                            fontWeight = FontWeight.SemiBold
                                        )
                                    }
                                }
                            }
                        }
                    }

                    // Structured Observations Section
                    if (model.laboratory) {
                        item {
                            Surface(
                                shape = RoundedCornerShape(12.dp),
                                color = MaterialTheme.colorScheme.surface,
                                border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
                                modifier = Modifier.fillMaxWidth()
                            ) {
                                Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                                    Row(
                                        modifier = Modifier.fillMaxWidth(),
                                        horizontalArrangement = Arrangement.SpaceBetween,
                                        verticalAlignment = Alignment.CenterVertically
                                    ) {
                                        Column {
                                            Text(
                                                text = "STRUCTURED OBSERVATIONS (${model.rows.size()})",
                                                fontSize = 11.sp,
                                                fontWeight = FontWeight.Bold,
                                                color = MaterialTheme.colorScheme.onSurfaceVariant
                                            )
                                            Text(
                                                text = "Enter exactly what the original states, including units & intervals.",
                                                fontSize = 11.sp,
                                                color = MaterialTheme.colorScheme.onSurfaceVariant
                                            )
                                        }
                                        if (model.editable && model.rows.size() < 300) {
                                            OutlinedButton(
                                                onClick = { model.add() },
                                                contentPadding = PaddingValues(horizontal = 8.dp, vertical = 4.dp),
                                                shape = RoundedCornerShape(8.dp)
                                            ) {
                                                Icon(Icons.Default.Add, contentDescription = null, modifier = Modifier.size(13.dp))
                                                Spacer(modifier = Modifier.width(4.dp))
                                                Text("Add observation", fontSize = 11.sp)
                                            }
                                        }
                                    }

                                    // Validation Issues Banner
                                    val issues = DiagnosticWorkflow.issues(model.rows)
                                    if (issues.isNotEmpty()) {
                                        Surface(
                                            shape = RoundedCornerShape(8.dp),
                                            color = MaterialTheme.colorScheme.errorContainer.copy(alpha = 0.5f),
                                            modifier = Modifier.fillMaxWidth()
                                        ) {
                                            Column(modifier = Modifier.padding(10.dp), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                                                issues.forEach { issue ->
                                                    Text(text = "• $issue", fontSize = 11.sp, color = MaterialTheme.colorScheme.error)
                                                }
                                            }
                                        }
                                    }

                                    if (model.rows.size() == 0) {
                                        Text(
                                            text = "No structured observations recorded. Add measured results from the original, or review the attached report as a document.",
                                            fontSize = 12.sp,
                                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                                            textAlign = TextAlign.Center,
                                            modifier = Modifier.padding(vertical = 12.dp)
                                        )
                                    }
                                }
                            }
                        }

                        // Observations Items
                        items(model.rows.size()) { index ->
                            val obsElem = model.rows[index]
                            if (obsElem.isJsonObject) {
                                val obs = obsElem.asJsonObject
                                ObservationCard(
                                    index = index,
                                    observation = obs,
                                    editable = model.editable,
                                    onEdit = { key, value ->
                                        model.edit(index, key, value)
                                        if (key == "unit") model.edit(index, "units", null)
                                        if (key == "referenceRange") model.edit(index, "ref", null)
                                    },
                                    onRemove = { model.remove(index) }
                                )
                            }
                        }

                        // Clinical Review Notes
                        item {
                            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                Text("CLINICAL REVIEW NOTES", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                OutlinedTextField(
                                    value = model.notes,
                                    onValueChange = { if (it.length <= 20000) model.updateNotes(it) },
                                    placeholder = { Text("Record source discrepancies or relevant clinical review notes (up to 20,000 characters).", fontSize = 12.sp) },
                                    enabled = model.editable,
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .height(100.dp),
                                    shape = RoundedCornerShape(10.dp)
                                )
                            }
                        }

                        // Verification Confirmation & Action Buttons
                        if (model.editable && row?.text("state") != "verified") {
                            item {
                                Surface(
                                    shape = RoundedCornerShape(14.dp),
                                    color = MaterialTheme.colorScheme.surface,
                                    border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.primary.copy(alpha = 0.3f)),
                                    modifier = Modifier.fillMaxWidth()
                                ) {
                                    Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                                        Text("CLINICAL VERIFICATION", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.primary)
                                        Row(verticalAlignment = Alignment.Top) {
                                            Checkbox(
                                                checked = model.sourceCompared,
                                                onCheckedChange = { model.sourceCompared = it },
                                                enabled = model.editable && model.clean && (row?.text("fileUrl").isNullOrBlank() || model.originalOpened)
                                            )
                                            Spacer(modifier = Modifier.width(6.dp))
                                            Column {
                                                Text(
                                                    text = "I confirmed the patient and report date, and compared values, units, flags and reference intervals with the source.",
                                                    fontSize = 12.sp,
                                                    fontWeight = FontWeight.SemiBold,
                                                    color = MaterialTheme.colorScheme.onSurface
                                                )
                                                Text(
                                                    text = "Verification makes this report available to clinical calculations and diagnostic trends.",
                                                    fontSize = 11.sp,
                                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                                )
                                            }
                                        }

                                        val canVerify = model.editable && model.clean && !model.reading && !model.multiplePatients && model.sourceCompared && DiagnosticWorkflow.issues(model.rows).isEmpty() && model.patientId.isNotBlank()

                                        Button(
                                            onClick = { confirmAction = "verify" },
                                            enabled = canVerify,
                                            colors = ButtonDefaults.buttonColors(containerColor = Color(0xFF059669)),
                                            shape = RoundedCornerShape(10.dp),
                                            modifier = Modifier.fillMaxWidth()
                                        ) {
                                            Icon(Icons.Default.CheckCircle, contentDescription = null, modifier = Modifier.size(16.dp))
                                            Spacer(modifier = Modifier.width(6.dp))
                                            Text("Review and verify clinical observations", fontWeight = FontWeight.Bold)
                                        }

                                        OutlinedButton(
                                            onClick = { confirmAction = "save" },
                                            enabled = model.editable && model.clean && !model.reading && DiagnosticWorkflow.issues(model.rows).isEmpty(),
                                            shape = RoundedCornerShape(10.dp),
                                            modifier = Modifier.fillMaxWidth()
                                        ) {
                                            Text("Save corrections as unverified extraction")
                                        }

                                        Text(
                                            text = "Unverified corrections remain excluded from calculations until verified.",
                                            fontSize = 10.sp,
                                            color = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.8f)
                                        )
                                    }
                                }
                            }
                        }

                        // Retry Reading Option (if retryable)
                        if (model.editable && model.clean && !model.dirty && row?.text("processingState") in listOf("failed", "not-started", "partially-extracted")) {
                            item {
                                OutlinedButton(
                                    onClick = { confirmAction = "retry" },
                                    shape = RoundedCornerShape(10.dp),
                                    modifier = Modifier.fillMaxWidth()
                                ) {
                                    Icon(Icons.Default.Refresh, contentDescription = null, modifier = Modifier.size(14.dp))
                                    Spacer(modifier = Modifier.width(6.dp))
                                    Text("Retry reading existing original")
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    // Protected Original Document Viewer
    if (originalViewerOpen) {
        ProtectedDocumentDialog(
            kind = "document",
            id = id,
            onViewed = { model.markOpened() },
            onDismiss = { originalViewerOpen = false }
        )
    }

    // Patient Assignment Picker
    if (pickAssignment) {
        DoctorPatientPicker(
            tag = "source-assignment:$id",
            onSelect = { patient ->
                model.assignInput(patient.id)
                assignmentName = listOfNotNull(patient.displayName, patient.mrn?.let { "MRN $it" }).joinToString(" | ")
                pickAssignment = false
            },
            onDismiss = { pickAssignment = false }
        )
    }

    // Confirmation Alerts
    confirmAction?.let { action ->
        AlertDialog(
            onDismissRequest = { confirmAction = null },
            title = {
                Text(
                    text = when (action) {
                        "verify" -> "Verify these source observations?"
                        "save" -> "Save unverified corrections?"
                        "replace" -> "Replace open edits with saved observations?"
                        "leave" -> "Leave without saving open source edits?"
                        "retry" -> "Queue reading of this same source?"
                        "replacement" -> "Request a replacement document?"
                        else -> "Mark original document reviewed?"
                    }
                )
            },
            text = {
                Text(
                    text = when (action) {
                        "verify" -> "This makes the reviewed observations authoritative and available to clinical calculations. The server checks revision, patient identity, and original source."
                        "save" -> "Manual corrections will be saved as unverified extraction. They remain excluded from clinical calculations until verification."
                        "replace" -> "Your open draft edits will be discarded and replaced with the latest saved observations from the server."
                        "leave" -> "You have unsaved changes. Closing now will discard your open draft edits."
                        "retry" -> "Reading of this original source will be re-queued. Existing unverified output remains until overwritten."
                        "replacement" -> "A replacement document will be requested from the patient. This will block verification from the current stale record."
                        else -> "Marking the original document reviewed confirms document receipt, but does NOT verify extracted observations."
                    }
                )
            },
            confirmButton = {
                TextButton(
                    onClick = {
                        val currentAct = action
                        confirmAction = null
                        when (currentAct) {
                            "verify" -> model.review(verify = true)
                            "save" -> model.review(verify = false)
                            "replace" -> model.useLatest()
                            "leave" -> onDismiss()
                            "retry" -> model.retryReading()
                            "replacement" -> model.document("replacement-requested")
                            else -> model.document("reviewed")
                        }
                    },
                    enabled = !model.busy
                ) {
                    Text(if (action == "leave") "Discard & Leave" else "Confirm", fontWeight = FontWeight.Bold)
                }
            },
            dismissButton = {
                TextButton(onClick = { confirmAction = null }) {
                    Text("Cancel")
                }
            }
        )
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ObservationCard(
    index: Int,
    observation: JsonObject,
    editable: Boolean,
    onEdit: (String, JsonElement?) -> Unit,
    onRemove: () -> Unit
) {
    var expandedFlagDropdown by remember { mutableStateOf(false) }
    var showSourceDetails by remember { mutableStateOf(false) }

    val name = observation.text("name").orEmpty()
    val value = observation.text("value").orEmpty()
    val unit = observation.text("unit") ?: observation.text("units").orEmpty()
    val range = observation.text("referenceRange") ?: observation.text("ref").orEmpty()
    val status = observation.text("status")?.trim() ?: "uninterpreted"
    val sourceText = observation.text("sourceText")

    val flags = listOf("uninterpreted", "high", "low", "normal", "abnormal")

    Surface(
        shape = RoundedCornerShape(12.dp),
        color = MaterialTheme.colorScheme.background,
        border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.6f)),
        modifier = Modifier.fillMaxWidth()
    ) {
        Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            // Header Row: Observation Number & Delete Button
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                Text(
                    text = "Observation ${index + 1}",
                    fontSize = 12.sp,
                    fontWeight = FontWeight.Bold,
                    color = MaterialTheme.colorScheme.primary
                )
                if (editable) {
                    IconButton(onClick = onRemove, modifier = Modifier.size(28.dp)) {
                        Icon(
                            Icons.Default.Delete,
                            contentDescription = "Remove observation ${index + 1}",
                            tint = MaterialTheme.colorScheme.error,
                            modifier = Modifier.size(16.dp)
                        )
                    }
                }
            }

            // Test Name & Result
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                OutlinedTextField(
                    value = name,
                    onValueChange = { onEdit("name", if (it.isBlank()) null else JsonPrimitive(it)) },
                    label = { Text("Test name *", fontSize = 10.sp) },
                    enabled = editable,
                    shape = RoundedCornerShape(8.dp),
                    singleLine = true,
                    modifier = Modifier.weight(1f)
                )
                OutlinedTextField(
                    value = value,
                    onValueChange = { onEdit("value", if (it.isBlank()) null else JsonPrimitive(it)) },
                    label = { Text("Result *", fontSize = 10.sp) },
                    enabled = editable,
                    shape = RoundedCornerShape(8.dp),
                    singleLine = true,
                    modifier = Modifier.weight(1f)
                )
            }

            // Unit & Reference Range
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                OutlinedTextField(
                    value = unit,
                    onValueChange = { onEdit("unit", if (it.isBlank()) JsonNull.INSTANCE else JsonPrimitive(it)) },
                    label = { Text("Unit as printed", fontSize = 10.sp) },
                    placeholder = { Text("Not stated", fontSize = 11.sp) },
                    enabled = editable,
                    shape = RoundedCornerShape(8.dp),
                    singleLine = true,
                    modifier = Modifier.weight(1f)
                )
                OutlinedTextField(
                    value = range,
                    onValueChange = { onEdit("referenceRange", if (it.isBlank()) JsonNull.INSTANCE else JsonPrimitive(it)) },
                    label = { Text("Source interval", fontSize = 10.sp) },
                    placeholder = { Text("Not stated", fontSize = 11.sp) },
                    enabled = editable,
                    shape = RoundedCornerShape(8.dp),
                    singleLine = true,
                    modifier = Modifier.weight(1f)
                )
            }

            // Source Flag Dropdown
            ExposedDropdownMenuBox(
                expanded = expandedFlagDropdown,
                onExpandedChange = { if (editable) expandedFlagDropdown = !expandedFlagDropdown }
            ) {
                OutlinedTextField(
                    value = if (status == "uninterpreted") "Not stated" else status,
                    onValueChange = {},
                    readOnly = true,
                    label = { Text("Source flag", fontSize = 10.sp) },
                    trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = expandedFlagDropdown) },
                    enabled = editable,
                    shape = RoundedCornerShape(8.dp),
                    modifier = Modifier
                        .fillMaxWidth()
                        .menuAnchor()
                )
                ExposedDropdownMenu(
                    expanded = expandedFlagDropdown,
                    onDismissRequest = { expandedFlagDropdown = false }
                ) {
                    flags.forEach { fl ->
                        DropdownMenuItem(
                            text = { Text(if (fl == "uninterpreted") "Not stated" else fl, fontSize = 12.sp) },
                            onClick = {
                                onEdit("status", JsonPrimitive(fl))
                                expandedFlagDropdown = false
                            }
                        )
                    }
                    if (!flags.contains(status.lowercase())) {
                        DropdownMenuItem(
                            text = { Text("Source label: $status", fontSize = 12.sp) },
                            onClick = {
                                onEdit("status", JsonPrimitive(status))
                                expandedFlagDropdown = false
                            }
                        )
                    }
                }
            }

            // Original Source Excerpt
            if (!sourceText.isNullOrBlank()) {
                TextButton(
                    onClick = { showSourceDetails = !showSourceDetails },
                    contentPadding = PaddingValues(0.dp)
                ) {
                    Text(
                        text = if (showSourceDetails) "Hide source excerpt" else "Show original source text",
                        fontSize = 11.sp,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
                AnimatedVisibility(visible = showSourceDetails) {
                    Surface(
                        shape = RoundedCornerShape(6.dp),
                        color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f),
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Text(
                            text = sourceText,
                            fontSize = 11.sp,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.padding(8.dp)
                        )
                    }
                }
            }
        }
    }
}

@Composable
fun DiagnosticFilterDialog(
    currentStatus: String,
    currentCategory: String,
    currentSort: String,
    currentPageSize: Int,
    currentPatientFilter: String?,
    onPickPatient: () -> Unit,
    onClearPatient: () -> Unit,
    onApply: (status: String, category: String, sort: String, pageSize: Int) -> Unit,
    onDismiss: () -> Unit
) {
    var selectedStatus by remember { mutableStateOf(currentStatus) }
    var selectedCategory by remember { mutableStateOf(currentCategory) }
    var selectedSort by remember { mutableStateOf(currentSort) }
    var selectedPageSize by remember { mutableStateOf(currentPageSize) }

    val statusOptions = listOf(
        "All" to "All reports",
        "pending" to "Pending review",
        "submitted" to "Awaiting review",
        "extracted" to "Needs verification",
        "verified" to "Verified",
        "unreviewed-legacy" to "Older reports",
        "unassigned" to "Unassigned"
    )

    val sortOptions = listOf(
        "date" to "Newest recorded dates",
        "patient" to "Patient A–Z",
        "test" to "Test A–Z"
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
                    Text("Filter & Sort Reports", fontSize = 18.sp, fontWeight = FontWeight.Bold)
                    IconButton(onClick = onDismiss) {
                        Icon(Icons.Default.Close, contentDescription = "Close")
                    }
                }

                // Patient Filter Section
                Text("PATIENT SCOPE", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Surface(
                    shape = RoundedCornerShape(10.dp),
                    color = MaterialTheme.colorScheme.background,
                    border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Row(
                        modifier = Modifier.padding(10.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.SpaceBetween
                    ) {
                        Text(
                            text = currentPatientFilter ?: "All authorized patients",
                            fontSize = 12.sp,
                            fontWeight = if (currentPatientFilter != null) FontWeight.Bold else FontWeight.Normal,
                            modifier = Modifier.weight(1f)
                        )
                        Row {
                            if (currentPatientFilter != null) {
                                TextButton(onClick = onClearPatient) {
                                    Text("Clear", fontSize = 11.sp, color = MaterialTheme.colorScheme.error)
                                }
                            }
                            OutlinedButton(
                                onClick = onPickPatient,
                                contentPadding = PaddingValues(horizontal = 8.dp, vertical = 2.dp),
                                shape = RoundedCornerShape(6.dp)
                            ) {
                                Text("Choose", fontSize = 11.sp)
                            }
                        }
                    }
                }

                // Sort Section
                Text("SORT REPORTS", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurfaceVariant)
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

                // Status Section
                Text("REVIEW STATUS", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    statusOptions.forEach { (key, label) ->
                        val selected = selectedStatus == key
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
                                .clickable { selectedStatus = key }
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

                // Category Section
                Text("TEST CATEGORY", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    val catOptions = listOf("All") + DiagnosticPresentation.standardCategories
                    catOptions.take(6).forEach { cat ->
                        val selected = selectedCategory == cat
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
                                .clickable { selectedCategory = cat }
                        ) {
                            Row(
                                modifier = Modifier.padding(horizontal = 12.dp, vertical = 8.dp),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.SpaceBetween
                            ) {
                                Text(cat, fontSize = 12.sp, fontWeight = if (selected) FontWeight.Bold else FontWeight.Normal)
                                if (selected) {
                                    Icon(Icons.Default.Check, contentDescription = null, tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(16.dp))
                                }
                            }
                        }
                    }
                }

                // Reports per page
                Text("REPORTS PER PAGE", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurfaceVariant)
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
                                color = if (selected) MaterialTheme.colorScheme.onPrimary else MaterialTheme.colorScheme.onSurface,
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
                            selectedStatus = "All"
                            selectedCategory = "All"
                            selectedSort = "date"
                            selectedPageSize = 10
                        },
                        shape = RoundedCornerShape(10.dp),
                        modifier = Modifier.weight(1f)
                    ) {
                        Text("Reset filters", color = MaterialTheme.colorScheme.onSurface)
                    }

                    Button(
                        onClick = { onApply(selectedStatus, selectedCategory, selectedSort, selectedPageSize) },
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
