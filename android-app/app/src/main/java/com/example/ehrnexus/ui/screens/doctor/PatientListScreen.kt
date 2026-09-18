package com.example.ehrnexus.ui.screens.doctor

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.ehrnexus.data.api.RetrofitClient
import com.example.ehrnexus.data.model.Patient
import com.example.ehrnexus.ui.components.NewPatientDialog
import com.example.ehrnexus.ui.theme.*
import kotlinx.coroutines.launch

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun PatientListScreen(
    onBack: () -> Unit,
    onStartConsultation: (patientId: String, patientName: String) -> Unit
) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()

    var allPatients by remember { mutableStateOf<List<Patient>>(emptyList()) }
    var searchQuery by remember { mutableStateOf("") }
    var statusFilter by remember { mutableStateOf("All") }
    var genderFilter by remember { mutableStateOf("All") }
    var showFilterBar by remember { mutableStateOf(false) }
    var showNewPatientDialog by remember { mutableStateOf(false) }

    var isLoading by remember { mutableStateOf(true) }
    var errorMessage by remember { mutableStateOf<String?>(null) }

    fun loadAllPatients() {
        isLoading = true
        errorMessage = null
        scope.launch {
            try {
                val api = RetrofitClient.getInstance(context).getApiService()
                val response = api.getPatients()
                if (response.isSuccessful && response.body() != null) {
                    allPatients = response.body()!!
                } else {
                    errorMessage = "Failed to fetch patient records."
                }
            } catch (e: Exception) {
                errorMessage = "Network error: Could not reach backend server."
            } finally {
                isLoading = false
            }
        }
    }

    LaunchedEffect(Unit) {
        loadAllPatients()
    }

    // Instant real-time filtering in-memory
    val filteredPatients = remember(allPatients, searchQuery, statusFilter, genderFilter) {
        allPatients.filter { p ->
            val query = searchQuery.trim().lowercase()
            val matchesSearch = query.isBlank() ||
                    p.displayName.lowercase().contains(query) ||
                    p.id.lowercase().contains(query) ||
                    (p.contactNumber?.lowercase()?.contains(query) == true) ||
                    (p.allergies?.any { it.lowercase().contains(query) } == true) ||
                    (p.activeProblems?.any { it.lowercase().contains(query) } == true)

            val matchesStatus = statusFilter == "All" || p.status?.equals(statusFilter, ignoreCase = true) == true
            val matchesGender = genderFilter == "All" || p.gender?.equals(genderFilter, ignoreCase = true) == true

            matchesSearch && matchesStatus && matchesGender
        }
    }

    val hasActiveFilters = statusFilter != "All" || genderFilter != "All"

    if (showNewPatientDialog) {
        NewPatientDialog(
            onDismiss = { showNewPatientDialog = false },
            onPatientCreated = { newPatient ->
                allPatients = listOf(newPatient) + allPatients
            }
        )
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = {
                    Column {
                        Text(
                            text = "Patient Directory",
                            fontSize = 18.sp,
                            fontWeight = FontWeight.Bold,
                            color = TextDark
                        )
                        Text(
                            text = "${allPatients.size} registered patients",
                            fontSize = 11.sp,
                            color = TextMuted
                        )
                    }
                },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back", tint = TextDark)
                    }
                },
                actions = {
                    IconButton(onClick = { loadAllPatients() }) {
                        Icon(Icons.Default.Refresh, contentDescription = "Refresh", tint = SecondarySlate)
                    }
                    Button(
                        onClick = { showNewPatientDialog = true },
                        shape = RoundedCornerShape(10.dp),
                        colors = ButtonDefaults.buttonColors(containerColor = PrimaryBlue),
                        contentPadding = PaddingValues(horizontal = 10.dp, vertical = 6.dp),
                        modifier = Modifier.padding(end = 8.dp)
                    ) {
                        Icon(Icons.Default.PersonAdd, contentDescription = null, modifier = Modifier.size(16.dp))
                        Spacer(modifier = Modifier.width(4.dp))
                        Text("Add", fontSize = 13.sp, fontWeight = FontWeight.Bold)
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(containerColor = SurfaceWhite)
            )
        },
        floatingActionButton = {
            FloatingActionButton(
                onClick = { showNewPatientDialog = true },
                containerColor = PrimaryBlue,
                contentColor = SurfaceWhite,
                shape = CircleShape
            ) {
                Icon(Icons.Default.PersonAdd, contentDescription = "Add Patient")
            }
        },
        containerColor = BackgroundSlate
    ) { paddingValues ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(paddingValues)
                .padding(horizontal = 16.dp)
        ) {
            Spacer(modifier = Modifier.height(10.dp))

            // Search Bar & Filter Toggle Row
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                OutlinedTextField(
                    value = searchQuery,
                    onValueChange = { searchQuery = it },
                    placeholder = { Text("Search by name, ID, phone, allergy...", fontSize = 13.sp) },
                    leadingIcon = {
                        Icon(Icons.Default.Search, contentDescription = null, tint = SecondarySlate, modifier = Modifier.size(20.dp))
                    },
                    trailingIcon = {
                        if (searchQuery.isNotEmpty()) {
                            IconButton(onClick = { searchQuery = "" }) {
                                Icon(Icons.Default.Clear, contentDescription = "Clear", tint = SecondarySlate)
                            }
                        }
                    },
                    singleLine = true,
                    modifier = Modifier.weight(1f),
                    shape = RoundedCornerShape(12.dp),
                    colors = OutlinedTextFieldDefaults.colors(
                        focusedContainerColor = SurfaceWhite,
                        unfocusedContainerColor = SurfaceWhite,
                        focusedBorderColor = PrimaryBlue,
                        unfocusedBorderColor = BorderSlate
                    )
                )

                // Filter Toggle Button
                Surface(
                    modifier = Modifier
                        .size(50.dp)
                        .clip(RoundedCornerShape(12.dp))
                        .clickable { showFilterBar = !showFilterBar },
                    shape = RoundedCornerShape(12.dp),
                    color = if (showFilterBar || hasActiveFilters) PrimaryLight else SurfaceWhite,
                    border = androidx.compose.foundation.BorderStroke(
                        1.dp,
                        if (hasActiveFilters) PrimaryBlue else BorderSlate
                    )
                ) {
                    Box(contentAlignment = Alignment.Center) {
                        Icon(
                            imageVector = Icons.Default.FilterList,
                            contentDescription = "Filter",
                            tint = if (hasActiveFilters) PrimaryBlue else TextDark,
                            modifier = Modifier.size(22.dp)
                        )
                        if (hasActiveFilters) {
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

            // Expandable Filter Bar
            AnimatedVisibility(visible = showFilterBar) {
                Surface(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(top = 10.dp),
                    shape = RoundedCornerShape(14.dp),
                    color = SurfaceWhite,
                    border = androidx.compose.foundation.BorderStroke(1.dp, BorderSlate)
                ) {
                    Column(modifier = Modifier.padding(14.dp)) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Text("Filter Records", fontSize = 13.sp, fontWeight = FontWeight.Bold, color = TextDark)
                            if (hasActiveFilters) {
                                TextButton(onClick = {
                                    statusFilter = "All"
                                    genderFilter = "All"
                                }) {
                                    Text("Reset Filters", fontSize = 11.sp, color = PrimaryBlue)
                                }
                            }
                        }

                        Spacer(modifier = Modifier.height(8.dp))

                        // Status Filter Chips
                        Text("Status", fontSize = 11.sp, color = TextMuted, fontWeight = FontWeight.SemiBold)
                        Spacer(modifier = Modifier.height(4.dp))
                        Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                            listOf("All", "Active", "Inactive").forEach { status ->
                                val isSelected = statusFilter == status
                                Surface(
                                    modifier = Modifier
                                        .clip(RoundedCornerShape(8.dp))
                                        .clickable { statusFilter = status },
                                    color = if (isSelected) PrimaryBlue else PrimaryLight,
                                    shape = RoundedCornerShape(8.dp)
                                ) {
                                    Text(
                                        text = status,
                                        fontSize = 11.sp,
                                        fontWeight = if (isSelected) FontWeight.Bold else FontWeight.Medium,
                                        color = if (isSelected) SurfaceWhite else PrimaryBlue,
                                        modifier = Modifier.padding(horizontal = 10.dp, vertical = 5.dp)
                                    )
                                }
                            }
                        }

                        Spacer(modifier = Modifier.height(10.dp))

                        // Gender Filter Chips
                        Text("Gender", fontSize = 11.sp, color = TextMuted, fontWeight = FontWeight.SemiBold)
                        Spacer(modifier = Modifier.height(4.dp))
                        Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                            listOf("All", "Male", "Female", "Other").forEach { gender ->
                                val isSelected = genderFilter == gender
                                Surface(
                                    modifier = Modifier
                                        .clip(RoundedCornerShape(8.dp))
                                        .clickable { genderFilter = gender },
                                    color = if (isSelected) PrimaryBlue else PrimaryLight,
                                    shape = RoundedCornerShape(8.dp)
                                ) {
                                    Text(
                                        text = gender,
                                        fontSize = 11.sp,
                                        fontWeight = if (isSelected) FontWeight.Bold else FontWeight.Medium,
                                        color = if (isSelected) SurfaceWhite else PrimaryBlue,
                                        modifier = Modifier.padding(horizontal = 10.dp, vertical = 5.dp)
                                    )
                                }
                            }
                        }
                    }
                }
            }

            Spacer(modifier = Modifier.height(12.dp))

            // Results Counter
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                Text(
                    text = "Showing ${filteredPatients.size} of ${allPatients.size} patients",
                    fontSize = 12.sp,
                    color = TextMuted,
                    fontWeight = FontWeight.Medium
                )
            }

            Spacer(modifier = Modifier.height(8.dp))

            if (isLoading) {
                Box(modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                    CircularProgressIndicator(color = PrimaryBlue)
                }
            } else if (errorMessage != null) {
                Box(modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                    Column(horizontalAlignment = Alignment.CenterHorizontally) {
                        Text(errorMessage ?: "", color = DangerRed, fontSize = 14.sp)
                        Spacer(modifier = Modifier.height(8.dp))
                        Button(onClick = { loadAllPatients() }) {
                            Text("Retry")
                        }
                    }
                }
            } else if (filteredPatients.isEmpty()) {
                Box(modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                    Column(horizontalAlignment = Alignment.CenterHorizontally) {
                        Icon(Icons.Default.SearchOff, contentDescription = null, tint = SecondarySlate, modifier = Modifier.size(48.dp))
                        Spacer(modifier = Modifier.height(8.dp))
                        Text("No patients matching your filters.", color = TextMuted, fontSize = 14.sp)
                        if (searchQuery.isNotEmpty() || hasActiveFilters) {
                            TextButton(onClick = {
                                searchQuery = ""
                                statusFilter = "All"
                                genderFilter = "All"
                            }) {
                                Text("Clear Search & Filters", color = PrimaryBlue)
                            }
                        }
                    }
                }
            } else {
                LazyColumn(
                    modifier = Modifier.fillMaxSize(),
                    verticalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    items(filteredPatients) { patient ->
                        EnhancedPatientCard(
                            patient = patient,
                            onStartConsultation = {
                                onStartConsultation(patient.id, patient.displayName)
                            }
                        )
                    }
                    item { Spacer(modifier = Modifier.height(80.dp)) } // Padding for FAB
                }
            }
        }
    }
}

@Composable
fun EnhancedPatientCard(
    patient: Patient,
    onStartConsultation: () -> Unit
) {
    Surface(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(14.dp),
        color = SurfaceWhite,
        border = androidx.compose.foundation.BorderStroke(1.dp, BorderSlate)
    ) {
        Column(modifier = Modifier.padding(14.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically
            ) {
                // Initials Circle
                val initials = patient.displayName
                    .split(" ")
                    .filter { it.isNotBlank() }
                    .take(2)
                    .map { it.first() }
                    .joinToString("")
                    .uppercase()
                    .ifBlank { "PT" }

                Box(
                    modifier = Modifier
                        .size(44.dp)
                        .clip(CircleShape)
                        .background(PrimaryLight),
                    contentAlignment = Alignment.Center
                ) {
                    Text(
                        text = initials,
                        color = PrimaryBlue,
                        fontWeight = FontWeight.Bold,
                        fontSize = 15.sp
                    )
                }

                Spacer(modifier = Modifier.width(12.dp))

                Column(modifier = Modifier.weight(1f)) {
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(6.dp)
                    ) {
                        Text(
                            text = patient.displayName,
                            fontSize = 15.sp,
                            fontWeight = FontWeight.Bold,
                            color = TextDark
                        )
                        // Status Badge
                        val isActive = patient.status.equals("Active", ignoreCase = true)
                        Surface(
                            shape = RoundedCornerShape(4.dp),
                            color = if (isActive) SuccessBg else SecondarySlate.copy(alpha = 0.1f)
                        ) {
                            Text(
                                text = patient.status ?: "Active",
                                fontSize = 10.sp,
                                fontWeight = FontWeight.Bold,
                                color = if (isActive) SuccessGreen else SecondarySlate,
                                modifier = Modifier.padding(horizontal = 5.dp, vertical = 2.dp)
                            )
                        }
                    }

                    Spacer(modifier = Modifier.height(2.dp))

                    Text(
                        text = "ID: ${patient.id.take(8)} • Age: ${patient.ageDisplay} • ${patient.gender ?: "N/A"}",
                        fontSize = 12.sp,
                        color = TextMuted
                    )

                    if (!patient.contactNumber.isNullOrBlank()) {
                        Text(
                            text = "📞 ${patient.contactNumber}",
                            fontSize = 11.sp,
                            color = TextMuted
                        )
                    }
                }

                Button(
                    onClick = onStartConsultation,
                    shape = RoundedCornerShape(10.dp),
                    colors = ButtonDefaults.buttonColors(containerColor = PrimaryBlue),
                    contentPadding = PaddingValues(horizontal = 12.dp, vertical = 6.dp)
                ) {
                    Text("Consult", fontSize = 12.sp, fontWeight = FontWeight.Bold)
                }
            }

            // Allergies or Active Problems tag
            if (!patient.allergies.isNullOrEmpty()) {
                Spacer(modifier = Modifier.height(8.dp))
                Surface(
                    shape = RoundedCornerShape(6.dp),
                    color = DangerBg
                ) {
                    Text(
                        text = "Allergies: ${patient.allergies.joinToString(", ")}",
                        color = DangerRed,
                        fontSize = 11.sp,
                        fontWeight = FontWeight.Medium,
                        modifier = Modifier.padding(horizontal = 8.dp, vertical = 3.dp)
                    )
                }
            }
        }
    }
}
