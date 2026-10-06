package com.example.ehrnexus.ui.screens.patient

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.ehrnexus.data.api.RetrofitClient
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.CreateRecordRequest
import com.example.ehrnexus.data.model.RecordRequest
import com.example.ehrnexus.ui.components.EhrStatusBadge
import com.example.ehrnexus.ui.theme.*
import kotlinx.coroutines.launch
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun PatientRecordsScreen(onBack: () -> Unit) {
    val context = LocalContext.current
    val session = remember { SessionManager(context) }
    val scope = rememberCoroutineScope()
    val snackbar = remember { SnackbarHostState() }

    var requests by remember { mutableStateOf<List<RecordRequest>>(emptyList()) }
    var loading by remember { mutableStateOf(true) }

    // Request Dialog State
    var isRequestModalOpen by remember { mutableStateOf(false) }
    var selectedDocType by remember { mutableStateOf("") }
    var requestReason by remember { mutableStateOf("") }
    var isSubmitting by remember { mutableStateOf(false) }

    // Details Dialog State
    var viewingRequest by remember { mutableStateOf<RecordRequest?>(null) }

    fun loadRequests() {
        scope.launch {
            loading = true
            try {
                val api = RetrofitClient.getInstance(context).getApiService()
                val response = api.getRequests()
                if (response.isSuccessful) {
                    requests = response.body().orEmpty()
                } else {
                    snackbar.showSnackbar("Could not load document requests.")
                }
            } catch (_: Exception) {
                snackbar.showSnackbar("Network error loading requests.")
            } finally {
                loading = false
            }
        }
    }

    LaunchedEffect(Unit) { loadRequests() }

    Scaffold(
        snackbarHost = { SnackbarHost(snackbar) },
        topBar = {
            TopAppBar(
                title = {
                    Column {
                        Text("Records & Certificates", fontSize = 18.sp, fontWeight = FontWeight.Bold, color = TextDark)
                        Text("Request and track official medical documents", fontSize = 11.sp, color = TextMuted)
                    }
                },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, "Back", tint = TextDark)
                    }
                },
                actions = {
                    IconButton(onClick = ::loadRequests) {
                        Icon(Icons.Default.Refresh, "Refresh", tint = PrimaryBlue)
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(containerColor = SurfaceWhite)
            )
        },
        containerColor = BackgroundSlate
    ) { padding ->
        if (loading) {
            Box(Modifier.fillMaxSize().padding(padding), contentAlignment = Alignment.Center) {
                CircularProgressIndicator(color = PrimaryBlue)
            }
        } else {
            LazyColumn(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(padding),
                contentPadding = PaddingValues(16.dp),
                verticalArrangement = Arrangement.spacedBy(16.dp)
            ) {
                // Category Action Cards
                item {
                    Text("Request Documents", fontSize = 15.sp, fontWeight = FontWeight.Bold, color = TextDark)
                }

                item {
                    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                        DocCategoryCard(
                            title = "Medical Certificate",
                            subtitle = "Request formal medical excuses or fit-to-work certs.",
                            icon = Icons.Default.Verified,
                            onClick = {
                                selectedDocType = "Medical Certificate"
                                requestReason = ""
                                isRequestModalOpen = true
                            }
                        )
                        DocCategoryCard(
                            title = "Laboratory Reports",
                            subtitle = "Request certified complete copies of recent clinical panels.",
                            icon = Icons.Default.Description,
                            onClick = {
                                selectedDocType = "Lab Report"
                                requestReason = ""
                                isRequestModalOpen = true
                            }
                        )
                        DocCategoryCard(
                            title = "Referral Letters",
                            subtitle = "Request outbound formal referrals to external specialists.",
                            icon = Icons.Default.Send,
                            onClick = {
                                selectedDocType = "Referral Letter"
                                requestReason = ""
                                isRequestModalOpen = true
                            }
                        )
                    }
                }

                // History Section
                item {
                    Spacer(Modifier.height(6.dp))
                    Text("Document Request History", fontSize = 15.sp, fontWeight = FontWeight.Bold, color = TextDark)
                }

                if (requests.isEmpty()) {
                    item {
                        Surface(
                            modifier = Modifier.fillMaxWidth(),
                            shape = RoundedCornerShape(14.dp),
                            color = SurfaceWhite,
                            border = BorderStroke(1.dp, BorderSlate)
                        ) {
                            Column(
                                modifier = Modifier.padding(28.dp),
                                horizontalAlignment = Alignment.CenterHorizontally
                            ) {
                                Icon(Icons.Default.FolderOpen, null, tint = SecondarySlate, modifier = Modifier.size(36.dp))
                                Spacer(Modifier.height(8.dp))
                                Text("No Requests Submitted", fontSize = 14.sp, fontWeight = FontWeight.Bold, color = TextDark)
                                Text("Tap any card above to request official certificates.", fontSize = 12.sp, color = TextMuted)
                            }
                        }
                    }
                }

                items(requests) { req ->
                    Surface(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(14.dp),
                        color = SurfaceWhite,
                        border = BorderStroke(1.dp, BorderSlate),
                        shadowElevation = 1.dp
                    ) {
                        Column(Modifier.padding(14.dp)) {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.SpaceBetween
                            ) {
                                Row(
                                    modifier = Modifier.weight(1f),
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(10.dp)
                                ) {
                                    Box(
                                        modifier = Modifier
                                            .size(40.dp)
                                            .clip(RoundedCornerShape(10.dp))
                                            .background(PrimaryLight),
                                        contentAlignment = Alignment.Center
                                    ) {
                                        Icon(Icons.Default.Description, null, tint = PrimaryBlue, modifier = Modifier.size(20.dp))
                                    }

                                    Column {
                                        Text(req.type ?: "Document Request", fontSize = 14.sp, fontWeight = FontWeight.Bold, color = TextDark)
                                        Text("Submitted: ${req.date ?: "Recent"}", fontSize = 11.sp, color = TextMuted)
                                    }
                                }

                                EhrStatusBadge(status = req.status ?: "Pending Review")
                            }

                            Spacer(Modifier.height(10.dp))
                            HorizontalDivider(color = BorderSlate)
                            Spacer(Modifier.height(8.dp))

                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.End,
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                TextButton(
                                    onClick = { viewingRequest = req },
                                    contentPadding = PaddingValues(horizontal = 8.dp, vertical = 4.dp)
                                ) {
                                    Icon(Icons.Default.Visibility, null, tint = PrimaryBlue, modifier = Modifier.size(15.dp))
                                    Spacer(Modifier.width(4.dp))
                                    Text("View Details", fontSize = 12.sp, color = PrimaryBlue, fontWeight = FontWeight.SemiBold)
                                }

                                val isReleased = req.status?.equals("Released", ignoreCase = true) == true ||
                                        req.status?.equals("Approved", ignoreCase = true) == true

                                if (isReleased && !req.fileUrl.isNullOrBlank()) {
                                    Spacer(Modifier.width(6.dp))
                                    Button(
                                        onClick = {
                                            openExternalUrl(context, req.fileUrl, session.getBaseUrl())
                                        },
                                        colors = ButtonDefaults.buttonColors(containerColor = PrimaryBlue),
                                        shape = RoundedCornerShape(8.dp),
                                        contentPadding = PaddingValues(horizontal = 12.dp, vertical = 6.dp)
                                    ) {
                                        Icon(Icons.Default.Download, null, modifier = Modifier.size(14.dp))
                                        Spacer(Modifier.width(4.dp))
                                        Text("Download", fontSize = 11.sp, fontWeight = FontWeight.Bold)
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    // Submit Document Request Dialog
    if (isRequestModalOpen) {
        AlertDialog(
            onDismissRequest = { if (!isSubmitting) isRequestModalOpen = false },
            title = {
                Text("Request $selectedDocType", fontWeight = FontWeight.Bold, fontSize = 17.sp)
            },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    Text(
                        "Please describe your reason for requesting this document (e.g., fit-to-work, employer requirement, personal medical record).",
                        fontSize = 12.sp,
                        color = TextMuted
                    )

                    OutlinedTextField(
                        value = requestReason,
                        onValueChange = { requestReason = it },
                        placeholder = { Text("Reason for request...", fontSize = 13.sp) },
                        modifier = Modifier.fillMaxWidth(),
                        minLines = 3,
                        maxLines = 5,
                        shape = RoundedCornerShape(10.dp)
                    )
                }
            },
            confirmButton = {
                Button(
                    onClick = {
                        if (requestReason.isBlank()) {
                            scope.launch { snackbar.showSnackbar("Please provide a reason for the request.") }
                            return@Button
                        }

                        isSubmitting = true
                        scope.launch {
                            try {
                                val api = RetrofitClient.getInstance(context).getApiService()
                                val sdf = SimpleDateFormat("MMMM dd, yyyy", Locale.US)
                                val currentDate = sdf.format(Date())

                                val reqPayload = CreateRecordRequest(
                                    patient = session.getUserName(),
                                    patientId = session.getUserId().orEmpty(),
                                    type = selectedDocType,
                                    reason = requestReason.trim(),
                                    date = currentDate,
                                    status = "Pending Review"
                                )

                                val res = api.createRequest(reqPayload)
                                if (res.isSuccessful) {
                                    snackbar.showSnackbar("Request for $selectedDocType submitted!")
                                    isRequestModalOpen = false
                                    loadRequests()
                                } else {
                                    snackbar.showSnackbar("Failed to submit request.")
                                }
                            } catch (_: Exception) {
                                snackbar.showSnackbar("Connection error submitting request.")
                            } finally {
                                isSubmitting = false
                            }
                        }
                    },
                    colors = ButtonDefaults.buttonColors(containerColor = PrimaryBlue),
                    enabled = !isSubmitting && requestReason.isNotBlank()
                ) {
                    if (isSubmitting) CircularProgressIndicator(color = SurfaceWhite, modifier = Modifier.size(16.dp))
                    else Text("Submit Request")
                }
            },
            dismissButton = {
                TextButton(onClick = { isRequestModalOpen = false }, enabled = !isSubmitting) {
                    Text("Cancel")
                }
            }
        )
    }

    // View Details Modal
    if (viewingRequest != null) {
        val req = viewingRequest!!
        AlertDialog(
            onDismissRequest = { viewingRequest = null },
            title = {
                Text("Request Details", fontWeight = FontWeight.Bold, fontSize = 17.sp)
            },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    Surface(
                        shape = RoundedCornerShape(10.dp),
                        color = BackgroundSlate,
                        border = BorderStroke(1.dp, BorderSlate),
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                Text("Document:", fontSize = 12.sp, color = TextMuted)
                                Text(req.type ?: "N/A", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = TextDark)
                            }
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                Text("Submitted Date:", fontSize = 12.sp, color = TextMuted)
                                Text(req.date ?: "N/A", fontSize = 12.sp, color = TextDark)
                            }
                            if (!req.releasedAt.isNullOrBlank()) {
                                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                    Text("Released Date:", fontSize = 12.sp, color = TextMuted)
                                    Text(req.releasedAt, fontSize = 12.sp, fontWeight = FontWeight.SemiBold, color = SuccessGreen)
                                }
                            }
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                Text("Status:", fontSize = 12.sp, color = TextMuted)
                                EhrStatusBadge(status = req.status ?: "Pending Review")
                            }
                        }
                    }

                    Text("Your Reason for Request", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = TextDark)
                    Surface(
                        shape = RoundedCornerShape(8.dp),
                        color = BackgroundSlate,
                        border = BorderStroke(1.dp, BorderSlate),
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Text(
                            text = if (req.reason.isNullOrBlank()) "No specific reason provided." else "\"${req.reason}\"",
                            fontSize = 12.sp,
                            color = TextDark,
                            modifier = Modifier.padding(10.dp)
                        )
                    }

                    if (!req.fileUrl.isNullOrBlank()) {
                        Spacer(Modifier.height(4.dp))
                        Text("Released Document File", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = TextDark)
                        Button(
                            onClick = {
                                openExternalUrl(context, req.fileUrl, session.getBaseUrl())
                            },
                            colors = ButtonDefaults.buttonColors(containerColor = PrimaryBlue),
                            shape = RoundedCornerShape(8.dp),
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Icon(Icons.Default.Download, null, modifier = Modifier.size(16.dp))
                            Spacer(Modifier.width(6.dp))
                            Text("Download ${req.fileName ?: "Document.pdf"}", fontSize = 12.sp)
                        }
                    }
                }
            },
            confirmButton = {
                TextButton(onClick = { viewingRequest = null }) {
                    Text("Close")
                }
            }
        )
    }
}

@Composable
private fun DocCategoryCard(
    title: String,
    subtitle: String,
    icon: ImageVector,
    onClick: () -> Unit
) {
    Surface(
        modifier = Modifier
            .fillMaxWidth()
            .clickable { onClick() },
        shape = RoundedCornerShape(14.dp),
        color = SurfaceWhite,
        border = BorderStroke(1.dp, BorderSlate),
        shadowElevation = 1.dp
    ) {
        Row(
            modifier = Modifier.padding(14.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(14.dp)
        ) {
            Box(
                modifier = Modifier
                    .size(44.dp)
                    .clip(RoundedCornerShape(12.dp))
                    .background(PrimaryLight),
                contentAlignment = Alignment.Center
            ) {
                Icon(icon, null, tint = PrimaryBlue, modifier = Modifier.size(22.dp))
            }

            Column(modifier = Modifier.weight(1f)) {
                Text(title, fontSize = 14.sp, fontWeight = FontWeight.Bold, color = TextDark)
                Spacer(Modifier.height(2.dp))
                Text(subtitle, fontSize = 11.sp, color = TextMuted)
            }

            Icon(Icons.Default.ChevronRight, null, tint = SecondarySlate, modifier = Modifier.size(20.dp))
        }
    }
}
