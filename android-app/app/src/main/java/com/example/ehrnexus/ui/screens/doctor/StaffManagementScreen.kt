package com.example.ehrnexus.ui.screens.doctor

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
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
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.ehrnexus.data.api.RetrofitClient
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.CreateSecretaryRequest
import com.example.ehrnexus.data.model.Secretary
import com.example.ehrnexus.data.model.UserProfile
import com.example.ehrnexus.ui.components.DoctorDrawerContent
import com.example.ehrnexus.ui.theme.*
import kotlinx.coroutines.launch

enum class StaffTab {
    CREATE_SECRETARY, AFFILIATED_STAFF
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun StaffManagementScreen(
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

    var selectedTab by remember { mutableStateOf(StaffTab.AFFILIATED_STAFF) }
    var secretaries by remember { mutableStateOf<List<Secretary>>(emptyList()) }
    var userProfile by remember { mutableStateOf<UserProfile?>(null) }
    var isLoading by remember { mutableStateOf(true) }
    var isRefreshing by remember { mutableStateOf(false) }

    // Form fields
    var firstName by remember { mutableStateOf("") }
    var middleInitial by remember { mutableStateOf("") }
    var lastName by remember { mutableStateOf("") }
    var selectedClinic by remember { mutableStateOf("Rodriguez Clinic") }
    var email by remember { mutableStateOf("") }
    var password by remember { mutableStateOf("") }
    var isPasswordVisible by remember { mutableStateOf(false) }
    var isSubmitting by remember { mutableStateOf(false) }

    // Validation touched states
    var firstNameTouched by remember { mutableStateOf(false) }
    var middleInitialTouched by remember { mutableStateOf(false) }
    var lastNameTouched by remember { mutableStateOf(false) }
    var emailTouched by remember { mutableStateOf(false) }
    var passwordTouched by remember { mutableStateOf(false) }

    // Search query for staff list
    var staffSearchQuery by remember { mutableStateOf("") }

    // Validation rules
    val nameRegex = remember { Regex("^[a-zA-Z\\s\\-']+$") }
    val emailRegex = remember { Regex("^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,}$") }

    val firstNameError = when {
        !firstNameTouched -> null
        firstName.trim().isEmpty() -> "First name is required"
        firstName.trim().length < 2 -> "First name must be at least 2 characters"
        !nameRegex.matches(firstName.trim()) -> "First name can only contain letters"
        else -> null
    }

    val middleInitialError = when {
        !middleInitialTouched || middleInitial.isEmpty() -> null
        middleInitial.length > 1 -> "Middle initial must be a single letter"
        !middleInitial.first().isLetter() -> "Middle initial must be a letter"
        else -> null
    }

    val lastNameError = when {
        !lastNameTouched -> null
        lastName.trim().isEmpty() -> "Last name is required"
        lastName.trim().length < 2 -> "Last name must be at least 2 characters"
        !nameRegex.matches(lastName.trim()) -> "Last name can only contain letters"
        else -> null
    }

    val emailError = when {
        !emailTouched -> null
        email.trim().isEmpty() -> "Email address is required"
        !emailRegex.matches(email.trim()) -> "Please enter a valid email (e.g. name@clinic.com)"
        else -> null
    }

    val passwordError = when {
        !passwordTouched -> null
        password.isEmpty() -> "Password is required"
        password.length < 6 -> "Password must be at least 6 characters (Firebase requirement)"
        else -> null
    }

    val isFormValid = remember(firstName, middleInitial, lastName, email, password, selectedClinic) {
        firstName.trim().length >= 2 && nameRegex.matches(firstName.trim()) &&
                (middleInitial.isEmpty() || (middleInitial.length == 1 && middleInitial.first().isLetter())) &&
                lastName.trim().length >= 2 && nameRegex.matches(lastName.trim()) &&
                emailRegex.matches(email.trim()) &&
                password.length >= 6 &&
                selectedClinic.isNotBlank()
    }

    fun loadData() {
        scope.launch {
            try {
                val api = RetrofitClient.getInstance(context).getApiService()
                
                // Fetch profile to get doctor's clinics / affiliations
                try {
                    val profileRes = api.getProfile()
                    if (profileRes.isSuccessful && profileRes.body() != null) {
                        userProfile = profileRes.body()
                        val affiliations = userProfile?.affiliations
                        if (!affiliations.isNullOrEmpty()) {
                            val firstAff = affiliations.firstOrNull()?.name
                            if (!firstAff.isNullOrBlank()) {
                                selectedClinic = firstAff
                            }
                        } else if (!userProfile?.clinic.isNullOrBlank()) {
                            selectedClinic = userProfile!!.clinic!!
                        }
                    }
                } catch (_: Exception) {}

                // Fetch secretaries
                val secRes = api.getSecretaries()
                if (secRes.isSuccessful && secRes.body() != null) {
                    secretaries = secRes.body()?.data ?: emptyList()
                }
            } catch (e: Exception) {
                snackbarHostState.showSnackbar("Network error loading staff members.")
            } finally {
                isLoading = false
                isRefreshing = false
            }
        }
    }

    LaunchedEffect(Unit) {
        loadData()
    }

    fun handleCreateSecretary() {
        // Mark all as touched to display errors if any
        firstNameTouched = true
        middleInitialTouched = true
        lastNameTouched = true
        emailTouched = true
        passwordTouched = true

        if (!isFormValid) {
            scope.launch {
                snackbarHostState.showSnackbar("Please fix validation errors before submitting.")
            }
            return
        }

        scope.launch {
            isSubmitting = true
            try {
                val api = RetrofitClient.getInstance(context).getApiService()
                val req = CreateSecretaryRequest(
                    firstName = firstName.trim(),
                    middleName = middleInitial.trim(),
                    lastName = lastName.trim(),
                    email = email.trim(),
                    password = password.trim(),
                    clinic = selectedClinic.trim()
                )

                val res = api.createSecretary(req)
                if (res.isSuccessful && res.body()?.status == "success") {
                    val created = res.body()?.data
                    if (created != null) {
                        secretaries = listOf(created) + secretaries
                    } else {
                        loadData()
                    }

                    snackbarHostState.showSnackbar("Secretary ${email.trim()} created successfully!")

                    // Reset form
                    firstName = ""
                    middleInitial = ""
                    lastName = ""
                    email = ""
                    password = ""
                    firstNameTouched = false
                    middleInitialTouched = false
                    lastNameTouched = false
                    emailTouched = false
                    passwordTouched = false

                    // Switch to list tab to see created secretary
                    selectedTab = StaffTab.AFFILIATED_STAFF
                } else {
                    val errorMsg = res.body()?.message ?: "Failed to create secretary. Email might already exist."
                    snackbarHostState.showSnackbar(errorMsg)
                }
            } catch (e: Exception) {
                snackbarHostState.showSnackbar("Error creating secretary: ${e.localizedMessage}")
            } finally {
                isSubmitting = false
            }
        }
    }

    val clinicOptions = remember(userProfile) {
        val list = mutableListOf<String>()
        userProfile?.affiliations?.forEach { aff ->
            if (!aff.name.isNullOrBlank() && !list.contains(aff.name)) {
                list.add(aff.name)
            }
        }
        if (!userProfile?.clinic.isNullOrBlank() && !list.contains(userProfile!!.clinic!!)) {
            list.add(userProfile!!.clinic!!)
        }
        if (list.isEmpty()) {
            list.add("Rodriguez Clinic")
            list.add("General Clinic")
        }
        list
    }

    val filteredSecretaries = remember(secretaries, staffSearchQuery) {
        if (staffSearchQuery.isBlank()) secretaries
        else {
            val q = staffSearchQuery.trim().lowercase()
            secretaries.filter { sec ->
                sec.displayName.lowercase().contains(q) ||
                        sec.email?.lowercase()?.contains(q) == true ||
                        sec.clinic?.lowercase()?.contains(q) == true
            }
        }
    }

    ModalNavigationDrawer(
        drawerState = drawerState,
        drawerContent = {
            DoctorDrawerContent(
                currentRoute = "staff",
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
                            Icon(Icons.Default.Menu, contentDescription = "Sidebar Menu", tint = TextDark)
                        }
                    },
                    title = {
                        Column {
                            Text(
                                text = "Staff Management",
                                fontSize = 18.sp,
                                fontWeight = FontWeight.Bold,
                                color = TextDark
                            )
                            Text(
                                text = "Create and manage clinic secretaries",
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
                // Tab Navigation Strip
                Surface(
                    modifier = Modifier.fillMaxWidth(),
                    color = SurfaceWhite,
                    border = BorderStroke(1.dp, BorderSlate)
                ) {
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(horizontal = 16.dp, vertical = 8.dp),
                        horizontalArrangement = Arrangement.spacedBy(10.dp)
                    ) {
                        Surface(
                            onClick = { selectedTab = StaffTab.AFFILIATED_STAFF },
                            shape = RoundedCornerShape(10.dp),
                            color = if (selectedTab == StaffTab.AFFILIATED_STAFF) PrimaryBlue else BackgroundLight,
                            border = BorderStroke(1.dp, if (selectedTab == StaffTab.AFFILIATED_STAFF) PrimaryBlue else BorderSlate),
                            modifier = Modifier.weight(1f)
                        ) {
                            Row(
                                modifier = Modifier.padding(vertical = 10.dp),
                                horizontalArrangement = Arrangement.Center,
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Icon(
                                    Icons.Default.People,
                                    contentDescription = null,
                                    tint = if (selectedTab == StaffTab.AFFILIATED_STAFF) SurfaceWhite else TextMuted,
                                    modifier = Modifier.size(18.dp)
                                )
                                Spacer(modifier = Modifier.width(6.dp))
                                Text(
                                    text = "Secretaries (${secretaries.size})",
                                    fontSize = 13.sp,
                                    fontWeight = FontWeight.Bold,
                                    color = if (selectedTab == StaffTab.AFFILIATED_STAFF) SurfaceWhite else TextDark
                                )
                            }
                        }

                        Surface(
                            onClick = { selectedTab = StaffTab.CREATE_SECRETARY },
                            shape = RoundedCornerShape(10.dp),
                            color = if (selectedTab == StaffTab.CREATE_SECRETARY) PrimaryBlue else BackgroundLight,
                            border = BorderStroke(1.dp, if (selectedTab == StaffTab.CREATE_SECRETARY) PrimaryBlue else BorderSlate),
                            modifier = Modifier.weight(1f)
                        ) {
                            Row(
                                modifier = Modifier.padding(vertical = 10.dp),
                                horizontalArrangement = Arrangement.Center,
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Icon(
                                    Icons.Default.PersonAdd,
                                    contentDescription = null,
                                    tint = if (selectedTab == StaffTab.CREATE_SECRETARY) SurfaceWhite else TextMuted,
                                    modifier = Modifier.size(18.dp)
                                )
                                Spacer(modifier = Modifier.width(6.dp))
                                Text(
                                    text = "Create Account",
                                    fontSize = 13.sp,
                                    fontWeight = FontWeight.Bold,
                                    color = if (selectedTab == StaffTab.CREATE_SECRETARY) SurfaceWhite else TextDark
                                )
                            }
                        }
                    }
                }

                if (isLoading) {
                    Box(modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                        CircularProgressIndicator(color = PrimaryBlue)
                    }
                } else {
                    when (selectedTab) {
                        StaffTab.CREATE_SECRETARY -> {
                            CreateSecretaryFormView(
                                firstName = firstName,
                                onFirstNameChange = {
                                    firstName = it
                                    firstNameTouched = true
                                },
                                firstNameError = firstNameError,
                                middleInitial = middleInitial,
                                onMiddleInitialChange = {
                                    middleInitial = it.take(1)
                                    middleInitialTouched = true
                                },
                                middleInitialError = middleInitialError,
                                lastName = lastName,
                                onLastNameChange = {
                                    lastName = it
                                    lastNameTouched = true
                                },
                                lastNameError = lastNameError,
                                clinicOptions = clinicOptions,
                                selectedClinic = selectedClinic,
                                onClinicChange = { selectedClinic = it },
                                email = email,
                                onEmailChange = {
                                    email = it
                                    emailTouched = true
                                },
                                emailError = emailError,
                                password = password,
                                onPasswordChange = {
                                    password = it
                                    passwordTouched = true
                                },
                                passwordError = passwordError,
                                isPasswordVisible = isPasswordVisible,
                                onTogglePasswordVisibility = { isPasswordVisible = !isPasswordVisible },
                                isFormValid = isFormValid,
                                isSubmitting = isSubmitting,
                                onSubmit = { handleCreateSecretary() }
                            )
                        }
                        StaffTab.AFFILIATED_STAFF -> {
                            AffiliatedStaffListView(
                                secretaries = filteredSecretaries,
                                totalCount = secretaries.size,
                                searchQuery = staffSearchQuery,
                                onSearchQueryChange = { staffSearchQuery = it },
                                onAddNewClick = { selectedTab = StaffTab.CREATE_SECRETARY }
                            )
                        }
                    }
                }
            }
        }
    }
}

// --- Create Secretary Form View ---

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun CreateSecretaryFormView(
    firstName: String,
    onFirstNameChange: (String) -> Unit,
    firstNameError: String?,
    middleInitial: String,
    onMiddleInitialChange: (String) -> Unit,
    middleInitialError: String?,
    lastName: String,
    onLastNameChange: (String) -> Unit,
    lastNameError: String?,
    clinicOptions: List<String>,
    selectedClinic: String,
    onClinicChange: (String) -> Unit,
    email: String,
    onEmailChange: (String) -> Unit,
    emailError: String?,
    password: String,
    onPasswordChange: (String) -> Unit,
    passwordError: String?,
    isPasswordVisible: Boolean,
    onTogglePasswordVisibility: () -> Unit,
    isFormValid: Boolean,
    isSubmitting: Boolean,
    onSubmit: () -> Unit
) {
    var clinicMenuExpanded by remember { mutableStateOf(false) }

    LazyColumn(
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp)
    ) {
        item {
            Surface(
                shape = RoundedCornerShape(16.dp),
                color = SurfaceWhite,
                border = BorderStroke(1.dp, BorderSlate),
                shadowElevation = 1.dp
            ) {
                Column(modifier = Modifier.padding(18.dp)) {
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(10.dp)
                    ) {
                        Box(
                            modifier = Modifier
                                .size(40.dp)
                                .clip(RoundedCornerShape(10.dp))
                                .background(PrimaryBlue.copy(alpha = 0.12f)),
                            contentAlignment = Alignment.Center
                        ) {
                            Icon(Icons.Default.PersonAdd, contentDescription = null, tint = PrimaryBlue, modifier = Modifier.size(22.dp))
                        }
                        Column {
                            Text("Create Secretary Account", fontSize = 16.sp, fontWeight = FontWeight.Bold, color = TextDark)
                            Text("Staff will have permissions to manage appointments for your clinics.", fontSize = 12.sp, color = TextMuted)
                        }
                    }

                    Spacer(modifier = Modifier.height(18.dp))
                    HorizontalDivider(color = BorderSlate.copy(alpha = 0.6f))
                    Spacer(modifier = Modifier.height(18.dp))

                    // First Name & Middle Initial Row
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(10.dp)
                    ) {
                        Column(modifier = Modifier.weight(2f)) {
                            Text("First Name *", fontSize = 12.sp, fontWeight = FontWeight.SemiBold, color = TextDark)
                            Spacer(modifier = Modifier.height(6.dp))
                            OutlinedTextField(
                                value = firstName,
                                onValueChange = onFirstNameChange,
                                placeholder = { Text("e.g. Maria", fontSize = 13.sp) },
                                isError = firstNameError != null,
                                singleLine = true,
                                shape = RoundedCornerShape(10.dp),
                                colors = OutlinedTextFieldDefaults.colors(
                                    focusedContainerColor = SurfaceWhite,
                                    unfocusedContainerColor = SurfaceWhite,
                                    focusedBorderColor = PrimaryBlue,
                                    unfocusedBorderColor = BorderSlate,
                                    errorBorderColor = DangerRed
                                ),
                                modifier = Modifier.fillMaxWidth()
                            )
                            if (firstNameError != null) {
                                Text(
                                    text = firstNameError,
                                    fontSize = 11.sp,
                                    color = DangerRed,
                                    modifier = Modifier.padding(top = 4.dp, start = 4.dp)
                                )
                            }
                        }

                        Column(modifier = Modifier.weight(1f)) {
                            Text("M.I.", fontSize = 12.sp, fontWeight = FontWeight.SemiBold, color = TextDark)
                            Spacer(modifier = Modifier.height(6.dp))
                            OutlinedTextField(
                                value = middleInitial,
                                onValueChange = onMiddleInitialChange,
                                placeholder = { Text("M", fontSize = 13.sp) },
                                isError = middleInitialError != null,
                                singleLine = true,
                                shape = RoundedCornerShape(10.dp),
                                colors = OutlinedTextFieldDefaults.colors(
                                    focusedContainerColor = SurfaceWhite,
                                    unfocusedContainerColor = SurfaceWhite,
                                    focusedBorderColor = PrimaryBlue,
                                    unfocusedBorderColor = BorderSlate,
                                    errorBorderColor = DangerRed
                                ),
                                modifier = Modifier.fillMaxWidth()
                            )
                            if (middleInitialError != null) {
                                Text(
                                    text = middleInitialError,
                                    fontSize = 10.sp,
                                    color = DangerRed,
                                    modifier = Modifier.padding(top = 4.dp, start = 4.dp)
                                )
                            }
                        }
                    }

                    Spacer(modifier = Modifier.height(14.dp))

                    // Last Name
                    Column {
                        Text("Last Name *", fontSize = 12.sp, fontWeight = FontWeight.SemiBold, color = TextDark)
                        Spacer(modifier = Modifier.height(6.dp))
                        OutlinedTextField(
                            value = lastName,
                            onValueChange = onLastNameChange,
                            placeholder = { Text("e.g. Santos", fontSize = 13.sp) },
                            isError = lastNameError != null,
                            singleLine = true,
                            shape = RoundedCornerShape(10.dp),
                            colors = OutlinedTextFieldDefaults.colors(
                                focusedContainerColor = SurfaceWhite,
                                unfocusedContainerColor = SurfaceWhite,
                                focusedBorderColor = PrimaryBlue,
                                unfocusedBorderColor = BorderSlate,
                                errorBorderColor = DangerRed
                            ),
                            modifier = Modifier.fillMaxWidth()
                        )
                        if (lastNameError != null) {
                            Text(
                                text = lastNameError,
                                fontSize = 11.sp,
                                color = DangerRed,
                                modifier = Modifier.padding(top = 4.dp, start = 4.dp)
                            )
                        }
                    }

                    Spacer(modifier = Modifier.height(14.dp))

                    // Clinic Assignment
                    Column {
                        Text("Clinic Assignment *", fontSize = 12.sp, fontWeight = FontWeight.SemiBold, color = TextDark)
                        Spacer(modifier = Modifier.height(6.dp))
                        ExposedDropdownMenuBox(
                            expanded = clinicMenuExpanded,
                            onExpandedChange = { clinicMenuExpanded = !clinicMenuExpanded }
                        ) {
                            OutlinedTextField(
                                value = selectedClinic,
                                onValueChange = {},
                                readOnly = true,
                                trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = clinicMenuExpanded) },
                                leadingIcon = {
                                    Icon(Icons.Default.LocalHospital, contentDescription = null, tint = PrimaryBlue, modifier = Modifier.size(18.dp))
                                },
                                shape = RoundedCornerShape(10.dp),
                                colors = OutlinedTextFieldDefaults.colors(
                                    focusedContainerColor = SurfaceWhite,
                                    unfocusedContainerColor = SurfaceWhite,
                                    focusedBorderColor = PrimaryBlue,
                                    unfocusedBorderColor = BorderSlate
                                ),
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .menuAnchor()
                            )
                            ExposedDropdownMenu(
                                expanded = clinicMenuExpanded,
                                onDismissRequest = { clinicMenuExpanded = false }
                            ) {
                                clinicOptions.forEach { clinic ->
                                    DropdownMenuItem(
                                        text = { Text(clinic, fontSize = 13.sp) },
                                        onClick = {
                                            onClinicChange(clinic)
                                            clinicMenuExpanded = false
                                        }
                                    )
                                }
                            }
                        }
                    }

                    Spacer(modifier = Modifier.height(14.dp))

                    // Email Address
                    Column {
                        Text("Email Address *", fontSize = 12.sp, fontWeight = FontWeight.SemiBold, color = TextDark)
                        Spacer(modifier = Modifier.height(6.dp))
                        OutlinedTextField(
                            value = email,
                            onValueChange = onEmailChange,
                            placeholder = { Text("secretary@clinic.com", fontSize = 13.sp) },
                            leadingIcon = {
                                Icon(Icons.Default.Email, contentDescription = null, tint = TextMuted, modifier = Modifier.size(18.dp))
                            },
                            isError = emailError != null,
                            singleLine = true,
                            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email),
                            shape = RoundedCornerShape(10.dp),
                            colors = OutlinedTextFieldDefaults.colors(
                                focusedContainerColor = SurfaceWhite,
                                unfocusedContainerColor = SurfaceWhite,
                                focusedBorderColor = PrimaryBlue,
                                unfocusedBorderColor = BorderSlate,
                                errorBorderColor = DangerRed
                            ),
                            modifier = Modifier.fillMaxWidth()
                        )
                        if (emailError != null) {
                            Text(
                                text = emailError,
                                fontSize = 11.sp,
                                color = DangerRed,
                                modifier = Modifier.padding(top = 4.dp, start = 4.dp)
                            )
                        }
                    }

                    Spacer(modifier = Modifier.height(14.dp))

                    // Password
                    Column {
                        Text("Password * (minimum 6 characters)", fontSize = 12.sp, fontWeight = FontWeight.SemiBold, color = TextDark)
                        Spacer(modifier = Modifier.height(6.dp))
                        OutlinedTextField(
                            value = password,
                            onValueChange = onPasswordChange,
                            placeholder = { Text("Enter secure password", fontSize = 13.sp) },
                            leadingIcon = {
                                Icon(Icons.Default.Lock, contentDescription = null, tint = TextMuted, modifier = Modifier.size(18.dp))
                            },
                            trailingIcon = {
                                IconButton(onClick = onTogglePasswordVisibility) {
                                    Icon(
                                        if (isPasswordVisible) Icons.Default.Visibility else Icons.Default.VisibilityOff,
                                        contentDescription = "Toggle password visibility",
                                        tint = TextMuted,
                                        modifier = Modifier.size(18.dp)
                                    )
                                }
                            },
                            visualTransformation = if (isPasswordVisible) VisualTransformation.None else PasswordVisualTransformation(),
                            isError = passwordError != null,
                            singleLine = true,
                            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
                            shape = RoundedCornerShape(10.dp),
                            colors = OutlinedTextFieldDefaults.colors(
                                focusedContainerColor = SurfaceWhite,
                                unfocusedContainerColor = SurfaceWhite,
                                focusedBorderColor = PrimaryBlue,
                                unfocusedBorderColor = BorderSlate,
                                errorBorderColor = DangerRed
                            ),
                            modifier = Modifier.fillMaxWidth()
                        )
                        if (passwordError != null) {
                            Text(
                                text = passwordError,
                                fontSize = 11.sp,
                                color = DangerRed,
                                modifier = Modifier.padding(top = 4.dp, start = 4.dp)
                            )
                        }
                    }

                    Spacer(modifier = Modifier.height(22.dp))

                    // Submit Button
                    Button(
                        onClick = onSubmit,
                        enabled = !isSubmitting,
                        shape = RoundedCornerShape(10.dp),
                        colors = ButtonDefaults.buttonColors(
                            containerColor = if (isFormValid) PrimaryBlue else PrimaryBlue.copy(alpha = 0.6f)
                        ),
                        modifier = Modifier
                            .fillMaxWidth()
                            .height(48.dp)
                    ) {
                        if (isSubmitting) {
                            CircularProgressIndicator(
                                modifier = Modifier.size(20.dp),
                                color = SurfaceWhite,
                                strokeWidth = 2.dp
                            )
                            Spacer(modifier = Modifier.width(8.dp))
                            Text("Creating Account...", fontWeight = FontWeight.Bold)
                        } else {
                            Icon(Icons.Default.PersonAdd, contentDescription = null, modifier = Modifier.size(18.dp))
                            Spacer(modifier = Modifier.width(8.dp))
                            Text("Create Secretary Account", fontSize = 14.sp, fontWeight = FontWeight.Bold)
                        }
                    }
                }
            }
        }
    }
}

// --- Affiliated Staff List View ---

@Composable
private fun AffiliatedStaffListView(
    secretaries: List<Secretary>,
    totalCount: Int,
    searchQuery: String,
    onSearchQueryChange: (String) -> Unit,
    onAddNewClick: () -> Unit
) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        // Search & Counter
        OutlinedTextField(
            value = searchQuery,
            onValueChange = onSearchQueryChange,
            placeholder = { Text("Search staff by name, email or clinic...", fontSize = 13.sp) },
            leadingIcon = {
                Icon(Icons.Default.Search, contentDescription = null, tint = TextMuted, modifier = Modifier.size(18.dp))
            },
            trailingIcon = {
                if (searchQuery.isNotEmpty()) {
                    IconButton(onClick = { onSearchQueryChange("") }) {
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
            modifier = Modifier.fillMaxWidth()
        )

        if (secretaries.isEmpty()) {
            Box(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(32.dp),
                contentAlignment = Alignment.Center
            ) {
                Column(
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    Box(
                        modifier = Modifier
                            .size(60.dp)
                            .clip(CircleShape)
                            .background(PrimaryBlue.copy(alpha = 0.1f)),
                        contentAlignment = Alignment.Center
                    ) {
                        Icon(Icons.Default.PeopleOutline, contentDescription = null, tint = PrimaryBlue, modifier = Modifier.size(32.dp))
                    }

                    Text(
                        text = if (totalCount == 0) "No Secretaries Registered" else "No Matching Staff Found",
                        fontSize = 16.sp,
                        fontWeight = FontWeight.Bold,
                        color = TextDark
                    )

                    Text(
                        text = if (totalCount == 0)
                            "You have not registered any clinic secretaries yet. Tap below to create your first secretary."
                        else
                            "Try searching with a different name or email.",
                        fontSize = 13.sp,
                        color = TextMuted,
                        textAlign = TextAlign.Center
                    )

                    if (totalCount == 0) {
                        Spacer(modifier = Modifier.height(4.dp))
                        Button(
                            onClick = onAddNewClick,
                            shape = RoundedCornerShape(8.dp),
                            colors = ButtonDefaults.buttonColors(containerColor = PrimaryBlue)
                        ) {
                            Icon(Icons.Default.Add, contentDescription = null, modifier = Modifier.size(16.dp))
                            Spacer(modifier = Modifier.width(6.dp))
                            Text("Create Secretary Account", fontWeight = FontWeight.Bold)
                        }
                    }
                }
            }
        } else {
            LazyColumn(
                modifier = Modifier.fillMaxSize(),
                verticalArrangement = Arrangement.spacedBy(10.dp)
            ) {
                items(secretaries) { sec ->
                    SecretaryCard(secretary = sec)
                }
            }
        }
    }
}

@Composable
private fun SecretaryCard(secretary: Secretary) {
    Surface(
        shape = RoundedCornerShape(14.dp),
        color = SurfaceWhite,
        border = BorderStroke(1.dp, BorderSlate),
        shadowElevation = 1.dp,
        modifier = Modifier.fillMaxWidth()
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(14.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween
        ) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(12.dp),
                modifier = Modifier.weight(1f)
            ) {
                Box(
                    modifier = Modifier
                        .size(44.dp)
                        .clip(CircleShape)
                        .background(PrimaryBlue.copy(alpha = 0.12f)),
                    contentAlignment = Alignment.Center
                ) {
                    Text(
                        text = secretary.initial,
                        fontSize = 17.sp,
                        fontWeight = FontWeight.Bold,
                        color = PrimaryBlue
                    )
                }

                Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                    Text(
                        text = secretary.displayName,
                        fontSize = 14.sp,
                        fontWeight = FontWeight.Bold,
                        color = TextDark,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                    Text(
                        text = secretary.email ?: "No email",
                        fontSize = 12.sp,
                        color = TextMuted,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(6.dp)
                    ) {
                        Surface(
                            shape = RoundedCornerShape(4.dp),
                            color = BackgroundLight,
                            border = BorderStroke(1.dp, BorderSlate)
                        ) {
                            Text(
                                text = secretary.clinic ?: "General Clinic",
                                fontSize = 10.sp,
                                fontWeight = FontWeight.Medium,
                                color = TextDark,
                                modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp)
                            )
                        }

                        Surface(
                            shape = RoundedCornerShape(4.dp),
                            color = SuccessGreen.copy(alpha = 0.1f)
                        ) {
                            Text(
                                text = if (secretary.isActive != false) "Active" else "Inactive",
                                fontSize = 10.sp,
                                fontWeight = FontWeight.Bold,
                                color = if (secretary.isActive != false) SuccessGreen else DangerRed,
                                modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp)
                            )
                        }
                    }
                }
            }
        }
    }
}
