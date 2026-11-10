package com.example.ehrnexus.ui.screens.doctor

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Email
import androidx.compose.material.icons.filled.People
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.ehrnexus.data.api.RetrofitClient
import com.example.ehrnexus.data.model.AccountInput
import com.example.ehrnexus.data.model.ClinicManagement
import com.example.ehrnexus.data.model.recordId
import com.example.ehrnexus.data.model.text
import com.example.ehrnexus.ui.components.NativeAppBar
import com.example.ehrnexus.ui.state.ClinicStaffState
import com.google.gson.JsonObject

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun StaffManagementScreen(
    onBack: () -> Unit = {},
    @Suppress("UNUSED_PARAMETER") onNavigate: (String) -> Unit = {},
    @Suppress("UNUSED_PARAMETER") onLogout: () -> Unit = {},
    @Suppress("UNUSED_PARAMETER") onReauthenticate: () -> Unit = {}
) {
    val store = doctorStore() ?: return
    val context = LocalContext.current
    val model = doctorModel(store, "clinic-staff") {
        ClinicStaffState(store, RetrofitClient.getInstance(context).getApiService())
    }
    if (!model.current()) return
    LaunchedEffect(model) { model.load() }
    DoctorReadLifecycle(model, { model.pause() }, { model.load() })

    var confirmation by remember { mutableStateOf<Pair<String, JsonObject?>?>(null) }
    var clinicDropdownExpanded by remember { mutableStateOf(false) }

    Scaffold(
        topBar = { NativeAppBar("Staff management", onBack = onBack) }
    ) { padding ->
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding),
            contentPadding = PaddingValues(20.dp),
            verticalArrangement = Arrangement.spacedBy(20.dp)
        ) {
            // Header: matches web SecretaryInvitations header exactly
            item {
                Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text(
                        text = "CLINIC CO-ADMIN",
                        style = MaterialTheme.typography.labelMedium.copy(
                            color = Color(0xFF2563EB),
                            fontWeight = FontWeight.Bold,
                            letterSpacing = 1.2.sp
                        )
                    )
                    Text(
                        text = "Staff management",
                        style = MaterialTheme.typography.headlineMedium.copy(
                            fontWeight = FontWeight.Bold,
                            color = MaterialTheme.colorScheme.onSurface
                        )
                    )
                    Text(
                        text = "Manage staff for your own clinic and send, resend or cancel your secretary invitations. Each secretary privately sets their own password.",
                        style = MaterialTheme.typography.bodyMedium.copy(
                            color = Color(0xFF64748B),
                            lineHeight = 20.sp
                        )
                    )
                }
            }

            // Server email not configured notice (web parity)
            if (!model.emailConfigured && model.ready) {
                item {
                    Surface(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp),
                        color = Color(0xFFFFFBEB),
                        border = BorderStroke(1.dp, Color(0xFFFDE68A))
                    ) {
                        Text(
                            text = "You already have permission to manage your clinic staff. Invitation email needs administrator configuration: secure email delivery must be configured on the server before invitations can be sent. Existing secretary accounts remain available.",
                            style = MaterialTheme.typography.bodySmall.copy(
                                color = Color(0xFF92400E),
                                lineHeight = 18.sp
                            ),
                            modifier = Modifier.padding(16.dp)
                        )
                    }
                }
            }

            // Message / Error Banner
            model.message?.let { msg ->
                item {
                    val isRejected = model.rejected || msg.contains("error", ignoreCase = true)
                    Surface(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp),
                        color = if (isRejected) Color(0xFFFEF2F2) else Color(0xFFECFDF5),
                        border = BorderStroke(1.dp, if (isRejected) Color(0xFFFECACA) else Color(0xFFA7F3D0))
                    ) {
                        Text(
                            text = msg,
                            style = MaterialTheme.typography.bodySmall.copy(
                                color = if (isRejected) Color(0xFF991B1B) else Color(0xFF065F46),
                                lineHeight = 18.sp
                            ),
                            modifier = Modifier.padding(14.dp)
                        )
                    }
                }
            }

            // Offline Retained Pending Command (if present)
            model.pending?.let { command ->
                item {
                    Surface(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp),
                        color = Color(0xFFF8FAFC),
                        border = BorderStroke(1.dp, Color(0xFFCBD5E1))
                    ) {
                        Column(
                            modifier = Modifier.padding(16.dp),
                            verticalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            Text(
                                "Retained ${command.text("kind")} command pending",
                                style = MaterialTheme.typography.titleSmall.copy(fontWeight = FontWeight.Bold)
                            )
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.spacedBy(8.dp)
                            ) {
                                OutlinedButton(
                                    onClick = { model.check() },
                                    enabled = !model.busy,
                                    modifier = Modifier.weight(1f)
                                ) {
                                    Text("Check status", fontSize = 12.sp)
                                }
                                Button(
                                    onClick = { confirmation = "retry" to null },
                                    enabled = model.ready && !model.busy,
                                    modifier = Modifier.weight(1f)
                                ) {
                                    Text("Retry", fontSize = 12.sp)
                                }
                            }
                            if (command.text("kind") != "create" && model.observed != null) {
                                TextButton(
                                    onClick = { confirmation = "acknowledge" to null },
                                    enabled = !model.busy
                                ) {
                                    Text("Acknowledge changed server state", fontSize = 12.sp)
                                }
                            }
                            if (model.rejected && command.text("kind") == "create") {
                                TextButton(
                                    onClick = { confirmation = "release" to null },
                                    enabled = !model.busy
                                ) {
                                    Text("Release known rejection", fontSize = 12.sp)
                                }
                            }
                        }
                    }
                }
            }

            // Loading bar
            if (model.busy) {
                item {
                    LinearProgressIndicator(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clip(RoundedCornerShape(4.dp))
                    )
                }
            }

            // Card 1: Invite a secretary
            item {
                Surface(
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(16.dp),
                    color = MaterialTheme.colorScheme.surface,
                    border = BorderStroke(1.dp, Color(0xFFE2E8F0)),
                    shadowElevation = 0.5.dp
                ) {
                    Column(
                        modifier = Modifier.padding(20.dp),
                        verticalArrangement = Arrangement.spacedBy(16.dp)
                    ) {
                        // Title row with Mail Icon
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            Icon(
                                imageVector = Icons.Default.Email,
                                contentDescription = null,
                                tint = MaterialTheme.colorScheme.onSurface,
                                modifier = Modifier.size(20.dp)
                            )
                            Text(
                                text = "Invite a secretary",
                                style = MaterialTheme.typography.titleMedium.copy(
                                    fontWeight = FontWeight.Bold,
                                    fontSize = 18.sp
                                )
                            )
                        }

                        // First name
                        OutlinedTextField(
                            value = model.first,
                            onValueChange = { if (it.length <= 150) model.first = it },
                            label = { Text("First name") },
                            singleLine = true,
                            enabled = model.editable,
                            isError = model.first.isNotBlank() && !AccountInput.text(model.first, 150, true),
                            shape = RoundedCornerShape(12.dp),
                            modifier = Modifier.fillMaxWidth()
                        )

                        // Middle name (optional)
                        OutlinedTextField(
                            value = model.middle,
                            onValueChange = { if (it.length <= 150) model.middle = it },
                            label = { Text("Middle name (optional)") },
                            singleLine = true,
                            enabled = model.editable,
                            shape = RoundedCornerShape(12.dp),
                            modifier = Modifier.fillMaxWidth()
                        )

                        // Last name
                        OutlinedTextField(
                            value = model.last,
                            onValueChange = { if (it.length <= 150) model.last = it },
                            label = { Text("Last name") },
                            singleLine = true,
                            enabled = model.editable,
                            isError = model.last.isNotBlank() && !AccountInput.text(model.last, 150, true),
                            shape = RoundedCornerShape(12.dp),
                            modifier = Modifier.fillMaxWidth()
                        )

                        // Invitation email address
                        OutlinedTextField(
                            value = model.email,
                            onValueChange = { if (it.length <= 254) model.email = it },
                            label = { Text("Invitation email address") },
                            singleLine = true,
                            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email),
                            enabled = model.editable,
                            isError = model.email.isNotBlank() && !AccountInput.email(model.email),
                            shape = RoundedCornerShape(12.dp),
                            modifier = Modifier.fillMaxWidth()
                        )

                        // Clinic dropdown menu (interactive selector)
                        val effectiveClinic = model.clinic.ifBlank { model.clinics.firstOrNull() ?: "General Clinic" }
                        ExposedDropdownMenuBox(
                            expanded = clinicDropdownExpanded,
                            onExpandedChange = { if (model.editable) clinicDropdownExpanded = it },
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            OutlinedTextField(
                                value = effectiveClinic,
                                onValueChange = {},
                                readOnly = true,
                                label = { Text("Clinic") },
                                trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = clinicDropdownExpanded) },
                                shape = RoundedCornerShape(12.dp),
                                enabled = model.editable,
                                modifier = Modifier
                                    .menuAnchor()
                                    .fillMaxWidth()
                            )
                            val options = if (model.clinics.isNotEmpty()) model.clinics else listOf(effectiveClinic)
                            ExposedDropdownMenu(
                                expanded = clinicDropdownExpanded,
                                onDismissRequest = { clinicDropdownExpanded = false }
                            ) {
                                options.forEach { option ->
                                    DropdownMenuItem(
                                        text = { Text(option) },
                                        onClick = {
                                            model.clinic = option
                                            clinicDropdownExpanded = false
                                        }
                                    )
                                }
                            }
                        }

                        // Helper caption text
                        Text(
                            text = "Invitations expire after 48 hours; password links may expire sooner. Access stays blocked until the recipient completes activation.",
                            style = MaterialTheme.typography.bodySmall.copy(
                                color = Color(0xFF64748B),
                                fontSize = 12.sp,
                                lineHeight = 16.sp
                            )
                        )

                        // Submit Button: "Send invitation"
                        val isFormComplete = AccountInput.text(model.first, 150, true) &&
                                AccountInput.text(model.last, 150, true) &&
                                AccountInput.email(model.email) &&
                                (model.clinic in model.clinics || model.clinics.isEmpty())

                        Button(
                            onClick = { model.invite() },
                            enabled = model.editable && model.emailConfigured && isFormComplete,
                            shape = RoundedCornerShape(12.dp),
                            colors = ButtonDefaults.buttonColors(
                                containerColor = Color(0xFF2563EB),
                                contentColor = Color.White,
                                disabledContainerColor = Color(0xFF94A3B8),
                                disabledContentColor = Color.White
                            ),
                            modifier = Modifier
                                .fillMaxWidth()
                                .heightIn(min = 48.dp)
                        ) {
                            Text(
                                text = if (model.busy) "Preparing invitation..." else "Send invitation",
                                fontWeight = FontWeight.SemiBold,
                                fontSize = 15.sp
                            )
                        }
                    }
                }
            }

            // Card 2: Invitations
            item {
                Surface(
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(16.dp),
                    color = MaterialTheme.colorScheme.surface,
                    border = BorderStroke(1.dp, Color(0xFFE2E8F0)),
                    shadowElevation = 0.5.dp
                ) {
                    Column(
                        modifier = Modifier.padding(20.dp),
                        verticalArrangement = Arrangement.spacedBy(16.dp)
                    ) {
                        // Header with Title and Refresh button
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Text(
                                text = "Invitations",
                                style = MaterialTheme.typography.titleMedium.copy(
                                    fontWeight = FontWeight.Bold,
                                    fontSize = 18.sp
                                )
                            )
                            OutlinedButton(
                                onClick = { model.load() },
                                enabled = !model.busy,
                                shape = RoundedCornerShape(12.dp),
                                contentPadding = PaddingValues(horizontal = 12.dp, vertical = 6.dp)
                            ) {
                                Icon(
                                    imageVector = Icons.Default.Refresh,
                                    contentDescription = "Refresh",
                                    modifier = Modifier.size(16.dp)
                                )
                                Spacer(Modifier.width(6.dp))
                                Text(
                                    text = "Refresh invitations",
                                    fontSize = 13.sp,
                                    fontWeight = FontWeight.SemiBold
                                )
                            }
                        }

                        if (model.ready && model.invitations.isEmpty()) {
                            Text(
                                text = "No secretary invitations yet.",
                                style = MaterialTheme.typography.bodyMedium.copy(color = Color(0xFF64748B)),
                                modifier = Modifier.padding(vertical = 8.dp)
                            )
                        } else {
                            Column(verticalArrangement = Arrangement.spacedBy(16.dp)) {
                                model.invitations.forEachIndexed { index, row ->
                                    if (index > 0) {
                                        HorizontalDivider(color = Color(0xFFF1F5F9))
                                    }
                                    InvitationRowItem(
                                        row = row,
                                        busy = model.busy,
                                        configured = model.emailConfigured,
                                        onResend = { confirmation = "resend" to row },
                                        onRevoke = { confirmation = "revoke" to row }
                                    )
                                }
                            }
                        }
                    }
                }
            }

            // Card 3: Clinic secretaries
            item {
                Surface(
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(16.dp),
                    color = MaterialTheme.colorScheme.surface,
                    border = BorderStroke(1.dp, Color(0xFFE2E8F0)),
                    shadowElevation = 0.5.dp
                ) {
                    Column(
                        modifier = Modifier.padding(20.dp),
                        verticalArrangement = Arrangement.spacedBy(16.dp)
                    ) {
                        // Header with Users Icon
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            Icon(
                                imageVector = Icons.Default.People,
                                contentDescription = null,
                                tint = MaterialTheme.colorScheme.onSurface,
                                modifier = Modifier.size(20.dp)
                            )
                            Text(
                                text = "Clinic secretaries",
                                style = MaterialTheme.typography.titleMedium.copy(
                                    fontWeight = FontWeight.Bold,
                                    fontSize = 18.sp
                                )
                            )
                        }

                        if (model.ready && model.staff.isEmpty()) {
                            Text(
                                text = "No clinic secretaries yet.",
                                style = MaterialTheme.typography.bodyMedium.copy(color = Color(0xFF64748B)),
                                modifier = Modifier.padding(vertical = 8.dp)
                            )
                        } else {
                            Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                                model.staff.forEachIndexed { index, row ->
                                    if (index > 0) {
                                        HorizontalDivider(color = Color(0xFFF1F5F9))
                                    }
                                    ClinicSecretaryRowItem(row = row)
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    // Confirmation dialogs
    confirmation?.let { (action, row) ->
        AlertDialog(
            onDismissRequest = { confirmation = null },
            title = {
                Text(
                    when (action) {
                        "revoke" -> "Cancel this invitation?"
                        "resend" -> "Resend this invitation?"
                        "retry" -> "Retry invitation command?"
                        "acknowledge" -> "Acknowledge changed state?"
                        "release" -> "Release rejected command?"
                        else -> "Review invitation action"
                    }
                )
            },
            text = {
                Text(
                    when (action) {
                        "revoke" -> "Cancel this invitation? Its setup link will no longer activate access. Cancellation blocks invitation activation."
                        "resend" -> "Resending rotates setup credentials and extends expiry. Do not resend again after an uncertain response."
                        "retry" -> "Retry the exact retained command. Resend/cancel may require recent password confirmation. No action is replayed automatically."
                        "acknowledge" -> "Clear the retained action only after a fresh read confirms a changed revision. Email delivery is not inferred."
                        "release" -> "Release only a known rejected create command whose exact invitation remains absent."
                        else -> "Review and confirm this staff management action."
                    }
                )
            },
            confirmButton = {
                TextButton(
                    onClick = {
                        confirmation = null
                        when (action) {
                            "retry" -> model.retry()
                            "acknowledge" -> model.acknowledgeChanged()
                            "release" -> model.releaseRejected()
                            else -> if (row != null) model.action(row, action)
                        }
                    }
                ) {
                    Text("Confirm")
                }
            },
            dismissButton = {
                TextButton(onClick = { confirmation = null }) {
                    Text("Go back")
                }
            }
        )
    }
}

@Composable
private fun InvitationRowItem(
    row: JsonObject,
    busy: Boolean,
    configured: Boolean,
    onResend: () -> Unit,
    onRevoke: () -> Unit
) {
    val name = row.text("name") ?: "Secretary"
    val email = row.text("email") ?: ""
    val clinic = row.text("clinic") ?: ""
    val state = row.text("state") ?: ""
    val delivery = row.text("deliveryState")

    val stateLabel = when (state) {
        "preparing" -> "Account setup pending"
        "pending" -> "Awaiting password setup"
        "expired" -> "Invitation expired"
        "revoked" -> "Invitation cancelled"
        "active" -> "Account activated"
        "blocked" -> "Existing account needs review"
        "needs-review" -> "Preparation needs review"
        else -> "Needs review"
    }
    val isActiveState = state == "active"

    val deliveryText = when (delivery) {
        "sent" -> "sent"
        "unconfirmed" -> "delivery unconfirmed"
        "sending" -> "processing"
        "existing-account" -> "existing account was preserved"
        else -> "not sent"
    }

    val canResend = ClinicManagement.flag(row, "canResend")
    val canRevoke = ClinicManagement.flag(row, "canRevoke")

    Column(
        modifier = Modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        // Name, Email, Clinic
        Text(
            text = name,
            style = MaterialTheme.typography.bodyLarge.copy(
                fontWeight = FontWeight.Bold,
                color = MaterialTheme.colorScheme.onSurface
            )
        )
        if (email.isNotBlank()) {
            Text(
                text = email,
                style = MaterialTheme.typography.bodyMedium.copy(
                    color = Color(0xFF64748B)
                )
            )
        }
        if (clinic.isNotBlank()) {
            Text(
                text = clinic,
                style = MaterialTheme.typography.bodySmall.copy(
                    color = Color(0xFF64748B),
                    fontSize = 12.sp
                )
            )
        }

        // Status badge pill
        Surface(
            shape = RoundedCornerShape(999.dp),
            color = if (isActiveState) Color(0xFFDCFCE7) else Color(0xFFFEF3C7)
        ) {
            Text(
                text = stateLabel,
                color = if (isActiveState) Color(0xFF065F46) else Color(0xFF92400E),
                fontSize = 12.sp,
                fontWeight = FontWeight.SemiBold,
                modifier = Modifier.padding(horizontal = 10.dp, vertical = 3.dp)
            )
        }

        // Email delivery outcome
        Text(
            text = "Email: $deliveryText",
            style = MaterialTheme.typography.bodySmall.copy(
                color = Color(0xFF64748B),
                fontSize = 12.sp
            )
        )

        // Action buttons
        if (canResend || canRevoke) {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(top = 4.dp),
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                if (canResend) {
                    Button(
                        onClick = onResend,
                        enabled = !busy && configured,
                        shape = RoundedCornerShape(10.dp),
                        colors = ButtonDefaults.buttonColors(
                            containerColor = Color(0xFFEFF6FF),
                            contentColor = Color(0xFF1D4ED8)
                        ),
                        contentPadding = PaddingValues(horizontal = 14.dp, vertical = 8.dp)
                    ) {
                        Text(
                            text = "Resend invitation",
                            fontSize = 13.sp,
                            fontWeight = FontWeight.SemiBold
                        )
                    }
                }
                if (canRevoke) {
                    OutlinedButton(
                        onClick = onRevoke,
                        enabled = !busy,
                        shape = RoundedCornerShape(10.dp),
                        colors = ButtonDefaults.outlinedButtonColors(
                            contentColor = Color(0xFFDC2626)
                        ),
                        border = BorderStroke(1.dp, Color(0xFFFECACA)),
                        contentPadding = PaddingValues(horizontal = 14.dp, vertical = 8.dp)
                    ) {
                        Text(
                            text = "Cancel invitation",
                            fontSize = 13.sp,
                            fontWeight = FontWeight.SemiBold
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun ClinicSecretaryRowItem(row: JsonObject) {
    val name = row.text("name") ?: "Secretary"
    val email = row.text("email") ?: ""
    val isPending = ClinicManagement.flag(row, "invitationPending")
    val isActive = if (row.has("isActive")) row.get("isActive").asBoolean else true
    val clinic = row.text("clinic") ?: ""

    val statusPrefix = when {
        isPending -> "Setup pending"
        !isActive -> "Inactive"
        else -> "Active"
    }
    val rightText = if (clinic.isNotBlank()) "$statusPrefix · $clinic" else statusPrefix

    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(vertical = 4.dp),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically
    ) {
        Column(
            modifier = Modifier.weight(1f, fill = false),
            verticalArrangement = Arrangement.spacedBy(2.dp)
        ) {
            Text(
                text = name,
                style = MaterialTheme.typography.bodyMedium.copy(
                    fontWeight = FontWeight.Bold,
                    color = MaterialTheme.colorScheme.onSurface
                )
            )
            if (email.isNotBlank()) {
                Text(
                    text = email,
                    style = MaterialTheme.typography.bodySmall.copy(
                        color = Color(0xFF64748B)
                    )
                )
            }
        }
        Spacer(Modifier.width(12.dp))
        Text(
            text = rightText,
            style = MaterialTheme.typography.bodySmall.copy(
                color = Color(0xFF64748B),
                fontSize = 13.sp
            ),
            textAlign = TextAlign.End
        )
    }
}
