package com.example.ehrnexus.ui.components

import android.widget.Toast
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import com.example.ehrnexus.data.api.RetrofitClient
import com.example.ehrnexus.data.model.CreatePatientRequest
import com.example.ehrnexus.data.model.Patient
import com.example.ehrnexus.ui.theme.*
import kotlinx.coroutines.launch
import java.time.Instant
import java.time.LocalDate
import java.time.Period
import java.time.ZoneOffset

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun NewPatientDialog(
    onDismiss: () -> Unit,
    onPatientCreated: (Patient) -> Unit
) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()

    // Section 1: Patient Information
    var firstName by remember { mutableStateOf("") }
    var middleName by remember { mutableStateOf("") }
    var lastName by remember { mutableStateOf("") }
    var suffix by remember { mutableStateOf("") }
    var dob by remember { mutableStateOf("") }
    var selectedGender by remember { mutableStateOf("Male") }

    // Section 2: Contact Details
    var phone by remember { mutableStateOf("") }
    var email by remember { mutableStateOf("") }
    var offerPortal by remember { mutableStateOf(false) }

    // Section 3: Address & Guardian (Optional)
    var address by remember { mutableStateOf("") }
    var guardian by remember { mutableStateOf("") }

    // Section 4: Emergency Contact (Optional)
    var emergencyName by remember { mutableStateOf("") }
    var emergencyPhone by remember { mutableStateOf("") }
    var relationship by remember { mutableStateOf("") }

    // Section 5: Insurance Details (Optional)
    var insuranceProvider by remember { mutableStateOf("") }
    var policyNumber by remember { mutableStateOf("") }

    // Section 6: Clinical Allergies (Optional)
    var allergiesText by remember { mutableStateOf("") }

    // UI state
    var showDatePicker by remember { mutableStateOf(false) }
    var isSubmitting by remember { mutableStateOf(false) }
    var errorMessage by remember { mutableStateOf<String?>(null) }
    var registeredPatient by remember { mutableStateOf<Patient?>(null) }

    val genderOptions = listOf(
        "Male" to "male",
        "Female" to "female",
        "Other" to "other",
        "Not recorded" to "unknown"
    )

    val fullNamePreview = listOf(
        firstName.trim(),
        middleName.trim(),
        lastName.trim(),
        suffix.trim()
    ).filter { it.isNotBlank() }.joinToString(" ").ifBlank { "New patient" }

    // Material 3 Date Picker Dialog
    if (showDatePicker) {
        val initialMillis = runCatching {
            LocalDate.parse(dob.trim()).atStartOfDay(ZoneOffset.UTC).toInstant().toEpochMilli()
        }.getOrNull()
        val datePickerState = rememberDatePickerState(initialSelectedDateMillis = initialMillis)

        DatePickerDialog(
            onDismissRequest = { showDatePicker = false },
            confirmButton = {
                TextButton(
                    enabled = datePickerState.selectedDateMillis != null,
                    onClick = {
                        datePickerState.selectedDateMillis?.let { millis ->
                            val selected = Instant.ofEpochMilli(millis)
                                .atZone(ZoneOffset.UTC)
                                .toLocalDate()
                            dob = selected.toString()
                            errorMessage = null
                        }
                        showDatePicker = false
                    }
                ) {
                    Text("Select date")
                }
            },
            dismissButton = {
                TextButton(onClick = { showDatePicker = false }) {
                    Text("Cancel")
                }
            }
        ) {
            DatePicker(state = datePickerState)
        }
    }

    Dialog(
        onDismissRequest = { if (!isSubmitting) onDismiss() },
        properties = DialogProperties(
            usePlatformDefaultWidth = false,
            dismissOnBackPress = !isSubmitting,
            dismissOnClickOutside = !isSubmitting
        )
    ) {
        Surface(
            modifier = Modifier
                .fillMaxWidth(0.95f)
                .fillMaxHeight(0.92f)
                .clip(RoundedCornerShape(20.dp)),
            color = SurfaceWhite,
            shadowElevation = 8.dp
        ) {
            // Post-registration view if portal invitation was requested
            if (registeredPatient != null) {
                Column(
                    modifier = Modifier
                        .fillMaxSize()
                        .padding(20.dp),
                    verticalArrangement = Arrangement.SpaceBetween
                ) {
                    Column(
                        modifier = Modifier.fillMaxWidth(),
                        verticalArrangement = Arrangement.spacedBy(16.dp)
                    ) {
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(10.dp)
                        ) {
                            Box(
                                modifier = Modifier
                                    .size(42.dp)
                                    .clip(RoundedCornerShape(12.dp))
                                    .background(SuccessBg),
                                contentAlignment = Alignment.Center
                            ) {
                                Icon(
                                    imageVector = Icons.Default.CheckCircle,
                                    contentDescription = null,
                                    tint = SuccessGreen,
                                    modifier = Modifier.size(24.dp)
                                )
                            }
                            Column {
                                Text(
                                    text = "Patient registered",
                                    fontSize = 18.sp,
                                    fontWeight = FontWeight.Bold,
                                    color = TextDark
                                )
                                Text(
                                    text = "Record saved to EHR practice",
                                    fontSize = 12.sp,
                                    color = TextMuted
                                )
                            }
                        }

                        HorizontalDivider(color = BorderSlate)

                        Text(
                            text = "The patient record is saved. Send the portal invitation below.",
                            fontSize = 14.sp,
                            fontWeight = FontWeight.SemiBold,
                            color = TextDark
                        )

                        Surface(
                            modifier = Modifier.fillMaxWidth(),
                            color = StatBlueStart,
                            shape = RoundedCornerShape(14.dp),
                            border = androidx.compose.foundation.BorderStroke(1.dp, StatBlueBorder)
                        ) {
                            Column(
                                modifier = Modifier.padding(16.dp),
                                verticalArrangement = Arrangement.spacedBy(8.dp)
                            ) {
                                Text(
                                    text = "Patient portal access",
                                    fontSize = 14.sp,
                                    fontWeight = FontWeight.Bold,
                                    color = TextDark
                                )
                                Text(
                                    text = "Email a private setup link to ${registeredPatient?.email.orEmpty()}. The patient will choose their own password.",
                                    fontSize = 12.sp,
                                    color = SecondarySlate,
                                    lineHeight = 18.sp
                                )
                                Surface(
                                    color = PrimaryLight,
                                    shape = RoundedCornerShape(8.dp)
                                ) {
                                    Text(
                                        text = "Setup ready · ${registeredPatient?.email.orEmpty()}",
                                        fontSize = 12.sp,
                                        fontWeight = FontWeight.Medium,
                                        color = MedicalBlueDark,
                                        modifier = Modifier.padding(horizontal = 10.dp, vertical = 6.dp)
                                    )
                                }
                            }
                        }
                    }

                    Button(
                        onClick = {
                            val patient = registeredPatient!!
                            onPatientCreated(patient)
                            onDismiss()
                        },
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp),
                        colors = ButtonDefaults.buttonColors(containerColor = PrimaryBlue)
                    ) {
                        Text("Done", fontWeight = FontWeight.SemiBold, fontSize = 14.sp)
                    }
                }
                return@Surface
            }

            // Normal Registration Form
            Column(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(top = 18.dp, start = 18.dp, end = 18.dp, bottom = 14.dp)
            ) {
                // Header (aligned with web NewPatientModal)
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(10.dp),
                        modifier = Modifier.weight(1f)
                    ) {
                        Box(
                            modifier = Modifier
                                .size(40.dp)
                                .clip(RoundedCornerShape(10.dp))
                                .background(PrimaryLight),
                            contentAlignment = Alignment.Center
                        ) {
                            Icon(
                                imageVector = Icons.Default.PersonAdd,
                                contentDescription = null,
                                tint = PrimaryBlue,
                                modifier = Modifier.size(22.dp)
                            )
                        }
                        Column {
                            Text(
                                text = "Register new patient",
                                fontSize = 17.sp,
                                fontWeight = FontWeight.Bold,
                                color = TextDark
                            )
                            Text(
                                text = "Start with the patient's details",
                                fontSize = 11.sp,
                                color = TextMuted,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis
                            )
                        }
                    }

                    IconButton(
                        onClick = onDismiss,
                        enabled = !isSubmitting
                    ) {
                        Icon(Icons.Default.Close, contentDescription = "Close", tint = SecondarySlate)
                    }
                }

                HorizontalDivider(
                    modifier = Modifier.padding(top = 12.dp, bottom = 10.dp),
                    color = BorderSlate
                )

                // Scrollable Form Fields
                Column(
                    modifier = Modifier
                        .weight(1f)
                        .verticalScroll(rememberScrollState()),
                    verticalArrangement = Arrangement.spacedBy(14.dp)
                ) {
                    // Subtitle guidance matching web
                    Text(
                        text = "Create a record for appointments and consultations. Only first and last name are required.",
                        fontSize = 12.sp,
                        color = TextMuted,
                        lineHeight = 16.sp
                    )

                    // Error alert banner if any
                    errorMessage?.let { errorText ->
                        Surface(
                            modifier = Modifier.fillMaxWidth(),
                            color = DangerBg,
                            shape = RoundedCornerShape(10.dp),
                            border = androidx.compose.foundation.BorderStroke(1.dp, DangerRed.copy(alpha = 0.4f))
                        ) {
                            Row(
                                modifier = Modifier.padding(12.dp),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(8.dp)
                            ) {
                                Icon(
                                    Icons.Default.ErrorOutline,
                                    contentDescription = null,
                                    tint = DangerRed,
                                    modifier = Modifier.size(18.dp)
                                )
                                Text(
                                    text = errorText,
                                    color = DangerRed,
                                    fontSize = 12.sp,
                                    fontWeight = FontWeight.Medium
                                )
                            }
                        }
                    }

                    // --- SECTION 1: Patient Information ---
                    SectionHeader(
                        icon = Icons.Default.Person,
                        title = "Patient information",
                        subtitle = "Identity and demographics"
                    )

                    // First & Middle Name
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        OutlinedTextField(
                            value = firstName,
                            onValueChange = { firstName = it; errorMessage = null },
                            label = { Text("First name *") },
                            placeholder = { Text("First name") },
                            singleLine = true,
                            modifier = Modifier.weight(1.2f),
                            shape = RoundedCornerShape(10.dp)
                        )
                        OutlinedTextField(
                            value = middleName,
                            onValueChange = { middleName = it },
                            label = { Text("Middle name") },
                            placeholder = { Text("Middle name") },
                            singleLine = true,
                            modifier = Modifier.weight(0.8f),
                            shape = RoundedCornerShape(10.dp)
                        )
                    }

                    // Last Name & Suffix (Matching web grid)
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        OutlinedTextField(
                            value = lastName,
                            onValueChange = { lastName = it; errorMessage = null },
                            label = { Text("Last name *") },
                            placeholder = { Text("Last name") },
                            singleLine = true,
                            modifier = Modifier.weight(1.3f),
                            shape = RoundedCornerShape(10.dp)
                        )
                        OutlinedTextField(
                            value = suffix,
                            onValueChange = { suffix = it },
                            label = { Text("Suffix") },
                            placeholder = { Text("Jr., III") },
                            singleLine = true,
                            modifier = Modifier.weight(0.7f),
                            shape = RoundedCornerShape(10.dp)
                        )
                    }

                    // Date of Birth (Optional, on its own line with calendar icon button)
                    OutlinedTextField(
                        value = dob,
                        onValueChange = { dob = it; errorMessage = null },
                        label = { Text("Date of birth") },
                        placeholder = { Text("YYYY-MM-DD (optional)") },
                        supportingText = {
                            Text("Leave blank if unknown. Age is calculated from this date.", fontSize = 11.sp, color = TextMuted)
                        },
                        trailingIcon = {
                            IconButton(onClick = { showDatePicker = true }) {
                                Icon(
                                    Icons.Default.CalendarToday,
                                    contentDescription = "Choose date of birth",
                                    tint = PrimaryBlue,
                                    modifier = Modifier.size(20.dp)
                                )
                            }
                        },
                        singleLine = true,
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Text),
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(10.dp)
                    )

                    // Gender (on its own line, un-squeezed)
                    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        Text(
                            text = "Gender",
                            fontSize = 12.sp,
                            fontWeight = FontWeight.Medium,
                            color = TextMuted
                        )
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.spacedBy(6.dp)
                        ) {
                            genderOptions.forEach { (label, _) ->
                                val isSelected = selectedGender == label
                                Surface(
                                    modifier = Modifier
                                        .weight(1f)
                                        .clip(RoundedCornerShape(8.dp))
                                        .clickable { selectedGender = label },
                                    color = if (isSelected) PrimaryBlue else PrimaryLight,
                                    shape = RoundedCornerShape(8.dp),
                                    border = if (isSelected) null else androidx.compose.foundation.BorderStroke(1.dp, BorderSlate)
                                ) {
                                    Box(
                                        modifier = Modifier.padding(vertical = 8.dp),
                                        contentAlignment = Alignment.Center
                                    ) {
                                        Text(
                                            text = label,
                                            fontSize = 11.sp,
                                            fontWeight = if (isSelected) FontWeight.Bold else FontWeight.Medium,
                                            color = if (isSelected) SurfaceWhite else PrimaryBlue,
                                            maxLines = 1,
                                            overflow = TextOverflow.Ellipsis
                                        )
                                    }
                                }
                            }
                        }
                    }

                    HorizontalDivider(color = BorderSlate.copy(alpha = 0.6f))

                    // --- SECTION 2: Contact Details ---
                    SectionHeader(
                        icon = Icons.Default.Phone,
                        title = "Contact details",
                        subtitle = "Use reachable contact info, including guardian when appropriate"
                    )

                    OutlinedTextField(
                        value = phone,
                        onValueChange = { phone = it; errorMessage = null },
                        label = { Text("Phone number") },
                        placeholder = { Text("e.g. 0917 123 4567") },
                        supportingText = {
                            Text("Local or international format (7–15 digits).", fontSize = 11.sp, color = TextMuted)
                        },
                        leadingIcon = {
                            Icon(Icons.Default.Phone, contentDescription = null, tint = TextMuted, modifier = Modifier.size(18.dp))
                        },
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Phone),
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(10.dp)
                    )

                    OutlinedTextField(
                        value = email,
                        onValueChange = {
                            email = it
                            errorMessage = null
                            if (it.isBlank()) offerPortal = false
                        },
                        label = { Text("Email address") },
                        placeholder = { Text("e.g. patient@example.com") },
                        leadingIcon = {
                            Icon(Icons.Default.Email, contentDescription = null, tint = TextMuted, modifier = Modifier.size(18.dp))
                        },
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email),
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(10.dp)
                    )

                    // Checkbox matching web: Set up patient portal invitation
                    val isEmailProvided = email.trim().isNotBlank()
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clip(RoundedCornerShape(8.dp))
                            .clickable(enabled = isEmailProvided) { offerPortal = !offerPortal }
                            .padding(vertical = 4.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Checkbox(
                            checked = offerPortal && isEmailProvided,
                            onCheckedChange = { if (isEmailProvided) offerPortal = it },
                            enabled = isEmailProvided
                        )
                        Spacer(modifier = Modifier.width(4.dp))
                        Text(
                            text = "Set up a patient portal invitation after registration. The patient will choose their own password.",
                            fontSize = 12.sp,
                            color = if (isEmailProvided) TextDark else TextMuted,
                            lineHeight = 16.sp
                        )
                    }

                    // --- SECTION 3: Optional Expandable Sections ---

                    // A. Address & Guardian (Icon: LocationOn)
                    OptionalSection(
                        icon = Icons.Default.LocationOn,
                        title = "Address & guardian",
                        filled = address.isNotBlank() || guardian.isNotBlank()
                    ) {
                        OutlinedTextField(
                            value = address,
                            onValueChange = { address = it },
                            label = { Text("Home address") },
                            placeholder = { Text("Street, barangay, city / municipality, province") },
                            minLines = 2,
                            maxLines = 3,
                            modifier = Modifier.fillMaxWidth(),
                            shape = RoundedCornerShape(10.dp)
                        )
                        OutlinedTextField(
                            value = guardian,
                            onValueChange = { guardian = it },
                            label = { Text("Parent / guardian name") },
                            placeholder = { Text("Full name, if applicable") },
                            singleLine = true,
                            modifier = Modifier.fillMaxWidth(),
                            shape = RoundedCornerShape(10.dp)
                        )
                    }

                    // B. Emergency Contact (Icon: Favorite)
                    OptionalSection(
                        icon = Icons.Default.Favorite,
                        title = "Emergency contact",
                        filled = emergencyName.isNotBlank() || emergencyPhone.isNotBlank() || relationship.isNotBlank()
                    ) {
                        Text(
                            text = "If adding a contact, include both their name and phone number.",
                            fontSize = 11.sp,
                            color = TextMuted
                        )
                        OutlinedTextField(
                            value = emergencyName,
                            onValueChange = { emergencyName = it; errorMessage = null },
                            label = { Text("Emergency contact name") },
                            placeholder = { Text("Full name") },
                            singleLine = true,
                            modifier = Modifier.fillMaxWidth(),
                            shape = RoundedCornerShape(10.dp)
                        )
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            OutlinedTextField(
                                value = emergencyPhone,
                                onValueChange = { emergencyPhone = it; errorMessage = null },
                                label = { Text("Emergency phone") },
                                placeholder = { Text("Contact number") },
                                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Phone),
                                singleLine = true,
                                modifier = Modifier.weight(1.2f),
                                shape = RoundedCornerShape(10.dp)
                            )
                            OutlinedTextField(
                                value = relationship,
                                onValueChange = { relationship = it },
                                label = { Text("Relationship") },
                                placeholder = { Text("e.g. Parent") },
                                singleLine = true,
                                modifier = Modifier.weight(0.8f),
                                shape = RoundedCornerShape(10.dp)
                            )
                        }
                    }

                    // C. Insurance Details (Icon: Security / Shield)
                    OptionalSection(
                        icon = Icons.Default.Security,
                        title = "Insurance details",
                        filled = insuranceProvider.isNotBlank() || policyNumber.isNotBlank()
                    ) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            OutlinedTextField(
                                value = insuranceProvider,
                                onValueChange = { insuranceProvider = it },
                                label = { Text("Insurance provider") },
                                placeholder = { Text("Provider / HMO name") },
                                singleLine = true,
                                modifier = Modifier.weight(1f),
                                shape = RoundedCornerShape(10.dp)
                            )
                            OutlinedTextField(
                                value = policyNumber,
                                onValueChange = { policyNumber = it },
                                label = { Text("Policy number") },
                                placeholder = { Text("Member ID") },
                                singleLine = true,
                                modifier = Modifier.weight(1f),
                                shape = RoundedCornerShape(10.dp)
                            )
                        }
                    }

                    // D. Allergies (Icon: MedicalServices)
                    OptionalSection(
                        icon = Icons.Default.MedicalServices,
                        title = "Allergies & clinical alerts",
                        filled = allergiesText.isNotBlank()
                    ) {
                        OutlinedTextField(
                            value = allergiesText,
                            onValueChange = { allergiesText = it },
                            label = { Text("Allergies (comma-separated)") },
                            placeholder = { Text("e.g. Penicillin, Peanuts") },
                            singleLine = true,
                            modifier = Modifier.fillMaxWidth(),
                            shape = RoundedCornerShape(10.dp)
                        )
                    }

                    Spacer(modifier = Modifier.height(8.dp))
                }

                HorizontalDivider(
                    modifier = Modifier.padding(top = 10.dp, bottom = 12.dp),
                    color = BorderSlate
                )

                // Footer (Sticky action bar with live name preview)
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Column(
                        modifier = Modifier
                            .weight(1f)
                            .padding(end = 12.dp)
                    ) {
                        Text(
                            text = "Name on record",
                            fontSize = 11.sp,
                            color = TextMuted
                        )
                        Text(
                            text = fullNamePreview,
                            fontSize = 13.sp,
                            fontWeight = FontWeight.SemiBold,
                            color = TextDark,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis
                        )
                    }

                    Row(
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        TextButton(
                            onClick = onDismiss,
                            enabled = !isSubmitting
                        ) {
                            Text("Cancel", color = SecondarySlate)
                        }

                        Button(
                            onClick = {
                                val trimmedFirst = firstName.trim()
                                val trimmedLast = lastName.trim()
                                val trimmedSuffix = suffix.trim()

                                if (trimmedFirst.isBlank()) {
                                    errorMessage = "First name is required."
                                    return@Button
                                }
                                if (trimmedLast.isBlank()) {
                                    errorMessage = "Last name is required."
                                    return@Button
                                }

                                // Validate DOB if entered
                                val trimmedDob = dob.trim()
                                if (trimmedDob.isNotEmpty()) {
                                    val parsedDate = runCatching { LocalDate.parse(trimmedDob) }.getOrNull()
                                    if (parsedDate == null) {
                                        errorMessage = "Enter a valid date in YYYY-MM-DD format."
                                        return@Button
                                    }
                                    if (parsedDate.isAfter(LocalDate.now())) {
                                        errorMessage = "Date of birth cannot be in the future."
                                        return@Button
                                    }
                                    val age = Period.between(parsedDate, LocalDate.now()).years
                                    if (age > 130) {
                                        errorMessage = "Check the birth year (0–130 years supported)."
                                        return@Button
                                    }
                                }

                                // Validate Email if entered
                                val trimmedEmail = email.trim()
                                if (trimmedEmail.isNotEmpty() && !android.util.Patterns.EMAIL_ADDRESS.matcher(trimmedEmail).matches()) {
                                    errorMessage = "Enter a valid email address, or leave it blank."
                                    return@Button
                                }

                                // Validate Phone if entered
                                val trimmedPhone = phone.trim()
                                if (trimmedPhone.isNotEmpty()) {
                                    val digits = trimmedPhone.filter { it.isDigit() }
                                    if (digits.length !in 7..15) {
                                        errorMessage = "Enter 7–15 digits for contact number."
                                        return@Button
                                    }
                                }

                                // Validate Emergency Contact if any field was touched
                                val trimmedEmergName = emergencyName.trim()
                                val trimmedEmergPhone = emergencyPhone.trim()
                                val trimmedRel = relationship.trim()
                                val hasEmergencyContact = trimmedEmergName.isNotEmpty() || trimmedEmergPhone.isNotEmpty() || trimmedRel.isNotEmpty()

                                if (hasEmergencyContact) {
                                    if (trimmedEmergName.isBlank()) {
                                        errorMessage = "Add the emergency contact's name."
                                        return@Button
                                    }
                                    if (trimmedEmergPhone.isBlank()) {
                                        errorMessage = "Add the emergency contact's phone number."
                                        return@Button
                                    }
                                    val emergDigits = trimmedEmergPhone.filter { it.isDigit() }
                                    if (emergDigits.length !in 7..15) {
                                        errorMessage = "Enter 7–15 digits for emergency contact phone."
                                        return@Button
                                    }
                                }

                                val allergiesList = allergiesText.split(",")
                                    .map { it.trim() }
                                    .filter { it.isNotBlank() }

                                val genderValue = when (selectedGender) {
                                    "Male" -> "male"
                                    "Female" -> "female"
                                    "Other" -> "other"
                                    else -> "unknown"
                                }

                                // Compose full surname with suffix so suffix is never lost
                                val fullLastName = if (trimmedSuffix.isNotBlank()) "$trimmedLast $trimmedSuffix" else trimmedLast

                                // Compose address with guardian and emergency contact details for comprehensive preservation
                                val fullAddress = buildString {
                                    append(address.trim())
                                    if (guardian.trim().isNotBlank()) {
                                        if (isNotEmpty()) append(" | ")
                                        append("Guardian: ${guardian.trim()}")
                                    }
                                    if (hasEmergencyContact) {
                                        if (isNotEmpty()) append(" | ")
                                        append("Emergency: $trimmedEmergName ($trimmedEmergPhone)")
                                        if (trimmedRel.isNotBlank()) append(" - $trimmedRel")
                                    }
                                }.ifBlank { null }

                                isSubmitting = true
                                errorMessage = null

                                scope.launch {
                                    try {
                                        val api = RetrofitClient.getInstance(context).getApiService()
                                        val request = CreatePatientRequest(
                                            firstName = trimmedFirst,
                                            middleName = middleName.trim().ifBlank { null },
                                            lastName = fullLastName,
                                            dob = trimmedDob.ifBlank { null },
                                            gender = genderValue,
                                            contactNumber = trimmedPhone.ifBlank { null },
                                            email = trimmedEmail.ifBlank { null },
                                            address = fullAddress,
                                            insuranceProvider = insuranceProvider.trim().ifBlank { null },
                                            policyNumber = policyNumber.trim().ifBlank { null },
                                            allergies = allergiesList
                                        )

                                        val response = api.createPatient(request)
                                        if (response.isSuccessful && response.body()?.patient != null) {
                                            val created = response.body()!!.patient!!
                                            Toast.makeText(context, "Patient registered successfully!", Toast.LENGTH_SHORT).show()
                                            if (offerPortal && created.email?.isNotBlank() == true) {
                                                registeredPatient = created
                                            } else {
                                                onPatientCreated(created)
                                                onDismiss()
                                            }
                                        } else {
                                            errorMessage = com.example.ehrnexus.data.api.SafeApiException(
                                                response.code(),
                                                response.headers()["X-Request-ID"]
                                            ).message
                                        }
                                    } catch (e: Exception) {
                                        errorMessage = "Network error: Could not reach backend server."
                                    } finally {
                                        isSubmitting = false
                                    }
                                }
                            },
                            shape = RoundedCornerShape(10.dp),
                            colors = ButtonDefaults.buttonColors(containerColor = PrimaryBlue),
                            enabled = !isSubmitting
                        ) {
                            if (isSubmitting) {
                                CircularProgressIndicator(
                                    color = SurfaceWhite,
                                    modifier = Modifier.size(16.dp),
                                    strokeWidth = 2.dp
                                )
                                Spacer(modifier = Modifier.width(6.dp))
                                Text("Registering…", fontSize = 13.sp)
                            } else {
                                Icon(
                                    Icons.Default.PersonAdd,
                                    contentDescription = null,
                                    modifier = Modifier.size(16.dp)
                                )
                                Spacer(modifier = Modifier.width(6.dp))
                                Text("Register patient", fontSize = 13.sp, fontWeight = FontWeight.SemiBold)
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun SectionHeader(
    icon: ImageVector,
    title: String,
    subtitle: String? = null
) {
    Row(
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
        modifier = Modifier.padding(top = 4.dp)
    ) {
        Icon(
            imageVector = icon,
            contentDescription = null,
            tint = PrimaryBlue,
            modifier = Modifier.size(16.dp)
        )
        Text(
            text = title,
            fontSize = 13.sp,
            fontWeight = FontWeight.SemiBold,
            color = TextDark
        )
    }
    if (subtitle != null) {
        Text(
            text = subtitle,
            fontSize = 11.sp,
            color = TextMuted,
            modifier = Modifier.padding(start = 24.dp)
        )
    }
}

@Composable
private fun OptionalSection(
    icon: ImageVector,
    title: String,
    filled: Boolean,
    initiallyExpanded: Boolean = false,
    content: @Composable () -> Unit
) {
    var expanded by remember { mutableStateOf(initiallyExpanded) }

    Surface(
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(12.dp)),
        color = SurfaceWhite,
        shape = RoundedCornerShape(12.dp),
        border = androidx.compose.foundation.BorderStroke(1.dp, BorderSlate)
    ) {
        Column(modifier = Modifier.fillMaxWidth()) {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .clickable { expanded = !expanded }
                    .padding(horizontal = 14.dp, vertical = 12.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(10.dp)
            ) {
                Icon(
                    imageVector = icon,
                    contentDescription = null,
                    tint = PrimaryBlue,
                    modifier = Modifier.size(18.dp)
                )
                Row(
                    modifier = Modifier.weight(1f),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    Text(
                        text = title,
                        fontSize = 13.sp,
                        fontWeight = FontWeight.SemiBold,
                        color = TextDark
                    )
                    Text(
                        text = "Optional",
                        fontSize = 11.sp,
                        color = TextMuted
                    )
                }
                if (filled) {
                    Icon(
                        imageVector = Icons.Default.Check,
                        contentDescription = "Details entered",
                        tint = SuccessGreen,
                        modifier = Modifier.size(16.dp)
                    )
                }
                Icon(
                    imageVector = if (expanded) Icons.Default.KeyboardArrowUp else Icons.Default.KeyboardArrowDown,
                    contentDescription = if (expanded) "Collapse" else "Expand",
                    tint = SecondarySlate,
                    modifier = Modifier.size(20.dp)
                )
            }

            if (expanded) {
                HorizontalDivider(color = BorderSlate.copy(alpha = 0.5f))
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(14.dp),
                    verticalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    content()
                }
            }
        }
    }
}
