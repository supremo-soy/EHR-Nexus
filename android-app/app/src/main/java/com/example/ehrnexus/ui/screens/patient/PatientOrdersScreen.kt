package com.example.ehrnexus.ui.screens.patient

import android.content.Context
import android.content.Intent
import android.net.Uri
import androidx.compose.animation.AnimatedVisibility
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
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.ehrnexus.data.api.RetrofitClient
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.*
import com.example.ehrnexus.ui.components.EhrStatusBadge
import com.example.ehrnexus.ui.components.PrescriptionNotePad
import com.example.ehrnexus.ui.theme.*
import kotlinx.coroutines.launch

private data class ConsultationCardData(
    val id: String,
    val date: String,
    val doctorName: String,
    val finalDiagnosis: String = "",
    val soapPlan: String = "",
    val prescriptions: List<ClinicalOrder> = emptyList(),
    val labRequests: List<ClinicalOrder> = emptyList()
)

fun openExternalUrl(context: Context, url: String?, baseUrl: String) {
    if (url.isNullOrBlank()) return
    try {
        val fullUrl = if (url.startsWith("http://") || url.startsWith("https://")) {
            url
        } else {
            val cleanBase = baseUrl.removeSuffix("/api/v1/").removeSuffix("/api/v1").removeSuffix("/")
            val cleanPath = if (url.startsWith("/")) url else "/$url"
            "$cleanBase$cleanPath"
        }
        val intent = Intent(Intent.ACTION_VIEW, Uri.parse(fullUrl)).apply {
            flags = Intent.FLAG_ACTIVITY_NEW_TASK
        }
        context.startActivity(intent)
    } catch (_: Exception) {}
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun PatientOrdersScreen(onBack: () -> Unit) {
    val context = LocalContext.current
    val session = remember { SessionManager(context) }
    val scope = rememberCoroutineScope()
    val snackbar = remember { SnackbarHostState() }

    var loading by remember { mutableStateOf(true) }
    var searchQuery by remember { mutableStateOf("") }
    var cards by remember { mutableStateOf<List<ConsultationCardData>>(emptyList()) }
    val expandedCards = remember { mutableStateMapOf<String, Boolean>() }

    // Lab Upload Modal state
    var selectedLabForUpload by remember { mutableStateOf<ClinicalOrder?>(null) }
    var labResultFilename by remember { mutableStateOf("") }
    var labResultNotes by remember { mutableStateOf("") }
    var isUploadingLab by remember { mutableStateOf(false) }

    fun loadData() {
        scope.launch {
            loading = true
            try {
                val api = RetrofitClient.getInstance(context).getApiService()
                val uid = session.getUserId().orEmpty()
                val orders = api.getOrders().body().orEmpty()
                val consultations = if (uid.isNotBlank()) api.getConsultations(uid).body().orEmpty() else emptyList()

                // Group consultations and orders into Consultation Cards
                val cardMap = mutableMapOf<String, ConsultationCardData>()

                consultations.forEach { c ->
                    val cId = c.id ?: "cons-${c.date}"
                    cardMap[cId] = ConsultationCardData(
                        id = cId,
                        date = c.displayDate,
                        doctorName = c.doctorName ?: "Attending Physician",
                        finalDiagnosis = c.finalDiagnosis.orEmpty(),
                        soapPlan = c.soap?.cleanPlan().orEmpty()
                    )
                }

                orders.forEach { o ->
                    val targetId = o.consultationId ?: "order-session-${o.displayDate}"
                    val existing = cardMap[targetId] ?: ConsultationCardData(
                        id = targetId,
                        date = o.displayDate,
                        doctorName = o.doctorName ?: "Attending Physician"
                    )

                    if (o.isPrescription) {
                        cardMap[targetId] = existing.copy(prescriptions = existing.prescriptions + o)
                    } else if (o.isLaboratory) {
                        cardMap[targetId] = existing.copy(labRequests = existing.labRequests + o)
                    }
                }

                val finalCards = cardMap.values
                    .filter { it.prescriptions.isNotEmpty() || it.labRequests.isNotEmpty() || it.finalDiagnosis.isNotBlank() }
                    .toList()

                cards = finalCards
                if (finalCards.isNotEmpty() && expandedCards.isEmpty()) {
                    expandedCards[finalCards.first().id] = true
                }
            } catch (_: Exception) {
                snackbar.showSnackbar("Unable to load clinical orders.")
            } finally {
                loading = false
            }
        }
    }

    LaunchedEffect(Unit) { loadData() }

    val filteredCards = cards.filter { card ->
        if (searchQuery.isBlank()) true
        else {
            val q = searchQuery.trim().lowercase()
            card.doctorName.lowercase().contains(q) ||
                    card.finalDiagnosis.lowercase().contains(q) ||
                    card.date.lowercase().contains(q) ||
                    card.prescriptions.any { p -> p.allMedications.any { m -> m.name?.lowercase()?.contains(q) == true } } ||
                    card.labRequests.any { l -> (l.details ?: l.name).orEmpty().lowercase().contains(q) }
        }
    }

    Scaffold(
        snackbarHost = { SnackbarHost(snackbar) },
        topBar = {
            TopAppBar(
                title = {
                    Column {
                        Text("Doctor's Orders & Rx", fontSize = 18.sp, fontWeight = FontWeight.Bold, color = TextDark)
                        Text("Consultations, Prescriptions & Labs", fontSize = 11.sp, color = TextMuted)
                    }
                },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, "Back", tint = TextDark)
                    }
                },
                actions = {
                    IconButton(onClick = ::loadData) {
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
                // Search Field
                item {
                    OutlinedTextField(
                        value = searchQuery,
                        onValueChange = { searchQuery = it },
                        modifier = Modifier.fillMaxWidth(),
                        placeholder = { Text("Search by doctor, medication, or lab test...", fontSize = 13.sp) },
                        leadingIcon = { Icon(Icons.Default.Search, null, tint = SecondarySlate) },
                        trailingIcon = {
                            if (searchQuery.isNotBlank()) {
                                IconButton(onClick = { searchQuery = "" }) {
                                    Icon(Icons.Default.Close, "Clear", tint = SecondarySlate)
                                }
                            }
                        },
                        shape = RoundedCornerShape(14.dp),
                        singleLine = true,
                        colors = OutlinedTextFieldDefaults.colors(
                            focusedContainerColor = SurfaceWhite,
                            unfocusedContainerColor = SurfaceWhite,
                            focusedBorderColor = PrimaryBlue,
                            unfocusedBorderColor = BorderSlate
                        )
                    )
                }

                if (filteredCards.isEmpty()) {
                    item {
                        Surface(
                            modifier = Modifier.fillMaxWidth(),
                            shape = RoundedCornerShape(16.dp),
                            color = SurfaceWhite,
                            border = BorderStroke(1.dp, BorderSlate)
                        ) {
                            Column(
                                modifier = Modifier.padding(32.dp),
                                horizontalAlignment = Alignment.CenterHorizontally
                            ) {
                                Icon(Icons.Default.Description, null, tint = SecondarySlate, modifier = Modifier.size(42.dp))
                                Spacer(Modifier.height(12.dp))
                                Text("No Orders Found", fontSize = 16.sp, fontWeight = FontWeight.Bold, color = TextDark)
                                Spacer(Modifier.height(4.dp))
                                Text(
                                    if (searchQuery.isBlank()) "You have no recorded prescriptions or laboratory requests yet."
                                    else "No records match your search filter.",
                                    fontSize = 13.sp,
                                    color = TextMuted
                                )
                            }
                        }
                    }
                }

                items(filteredCards, key = { it.id }) { card ->
                    val isExpanded = expandedCards[card.id] == true

                    Surface(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(16.dp),
                        color = SurfaceWhite,
                        shadowElevation = 2.dp,
                        border = BorderStroke(1.dp, BorderSlate)
                    ) {
                        Column {
                            // Consultation Card Header (Tap to toggle)
                            Row(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .clickable { expandedCards[card.id] = !isExpanded }
                                    .padding(16.dp),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.SpaceBetween
                            ) {
                                Row(
                                    modifier = Modifier.weight(1f),
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(12.dp)
                                ) {
                                    Box(
                                        modifier = Modifier
                                            .size(44.dp)
                                            .clip(RoundedCornerShape(12.dp))
                                            .background(PrimaryLight),
                                        contentAlignment = Alignment.Center
                                    ) {
                                        Icon(Icons.Default.Favorite, null, tint = PrimaryBlue, modifier = Modifier.size(22.dp))
                                    }

                                    Column {
                                        Text(card.doctorName, fontSize = 15.sp, fontWeight = FontWeight.Bold, color = TextDark)
                                        Text(card.date, fontSize = 12.sp, color = TextMuted)
                                        if (card.finalDiagnosis.isNotBlank()) {
                                            Spacer(Modifier.height(4.dp))
                                            EhrStatusBadge(status = "Finalized", overrideLabel = "Diagnosis: ${card.finalDiagnosis}")
                                        }
                                    }
                                }

                                Row(
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                                ) {
                                    if (card.prescriptions.isNotEmpty()) {
                                        EhrStatusBadge(status = "Routine", overrideLabel = "${card.prescriptions.size} Rx")
                                    }
                                    if (card.labRequests.isNotEmpty()) {
                                        EhrStatusBadge(status = "Processing", overrideLabel = "${card.labRequests.size} Labs")
                                    }
                                    Icon(
                                        imageVector = if (isExpanded) Icons.Default.KeyboardArrowUp else Icons.Default.KeyboardArrowDown,
                                        contentDescription = null,
                                        tint = SecondarySlate
                                    )
                                }
                            }

                            // Expanded Content
                            AnimatedVisibility(visible = isExpanded) {
                                Column(
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .padding(horizontal = 16.dp, vertical = 10.dp),
                                    verticalArrangement = Arrangement.spacedBy(16.dp)
                                ) {
                                    HorizontalDivider(color = BorderSlate)

                                    // Treatment Plan section if available
                                    if (card.soapPlan.isNotBlank()) {
                                        Surface(
                                            shape = RoundedCornerShape(12.dp),
                                            color = BackgroundSlate,
                                            border = BorderStroke(1.dp, BorderSlate),
                                            modifier = Modifier.fillMaxWidth()
                                        ) {
                                            Column(Modifier.padding(14.dp)) {
                                                Text("Doctor's Treatment Plan", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = PrimaryBlue)
                                                Spacer(Modifier.height(4.dp))
                                                Text(card.soapPlan, fontSize = 13.sp, color = TextDark)
                                            }
                                        }
                                    }

                                    // 1. Prescription Note Pad
                                    val primaryRx = card.prescriptions.firstOrNull { !it.pdfUrl.isNullOrBlank() }
                                        ?: card.prescriptions.firstOrNull()

                                    if (primaryRx != null) {
                                        PrescriptionNotePad(
                                            doctorName = primaryRx.doctorName ?: card.doctorName,
                                            date = primaryRx.displayDate,
                                            rxId = primaryRx.prescriptionId ?: primaryRx.id ?: "RX-NOTE",
                                            patientName = session.getUserName(),
                                            patientId = session.getUserId() ?: "PT-NEXUS",
                                            medications = primaryRx.allMedications,
                                            pdfUrl = primaryRx.pdfUrl,
                                            onDownloadPdf = { url ->
                                                openExternalUrl(context, url, session.getBaseUrl())
                                            }
                                        )
                                    } else {
                                        Surface(
                                            shape = RoundedCornerShape(12.dp),
                                            color = BackgroundSlate,
                                            border = BorderStroke(1.dp, BorderSlate),
                                            modifier = Modifier.fillMaxWidth()
                                        ) {
                                            Text(
                                                "No prescription medications issued for this visit.",
                                                fontSize = 12.sp,
                                                color = TextMuted,
                                                modifier = Modifier.padding(14.dp)
                                            )
                                        }
                                    }

                                    // 2. Laboratory Requests
                                    if (card.labRequests.isNotEmpty()) {
                                        Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                                            Row(
                                                modifier = Modifier.fillMaxWidth(),
                                                horizontalArrangement = Arrangement.SpaceBetween,
                                                verticalAlignment = Alignment.CenterVertically
                                            ) {
                                                Text(
                                                    "Laboratory Requests (${card.labRequests.size})",
                                                    fontSize = 14.sp,
                                                    fontWeight = FontWeight.Bold,
                                                    color = TextDark
                                                )
                                                Text("Upload or view reports", fontSize = 11.sp, color = TextMuted)
                                            }

                                            card.labRequests.forEach { lab ->
                                                val hasResult = !lab.resultUrl.isNullOrBlank()

                                                Surface(
                                                    shape = RoundedCornerShape(12.dp),
                                                    color = BackgroundSlate,
                                                    border = BorderStroke(1.dp, BorderSlate),
                                                    modifier = Modifier.fillMaxWidth()
                                                ) {
                                                    Column(Modifier.padding(14.dp)) {
                                                        Row(
                                                            modifier = Modifier.fillMaxWidth(),
                                                            horizontalArrangement = Arrangement.SpaceBetween,
                                                            verticalAlignment = Alignment.Top
                                                        ) {
                                                            Column(modifier = Modifier.weight(1f)) {
                                                                Text(
                                                                    lab.details ?: lab.name ?: "Laboratory Test",
                                                                    fontSize = 14.sp,
                                                                    fontWeight = FontWeight.Bold,
                                                                    color = TextDark
                                                                )
                                                                Spacer(Modifier.height(2.dp))
                                                                Text("Ordered: ${lab.displayDate}", fontSize = 11.sp, color = TextMuted)
                                                                if (!lab.resultNotes.isNullOrBlank()) {
                                                                    Text("Note: ${lab.resultNotes}", fontSize = 11.sp, color = SecondarySlate)
                                                                }
                                                            }

                                                            Column(horizontalAlignment = Alignment.End) {
                                                                EhrStatusBadge(
                                                                    status = if (hasResult) "ready" else "awaiting results",
                                                                    overrideLabel = if (hasResult) "Result Ready" else "Awaiting Results"
                                                                )
                                                                Spacer(Modifier.height(4.dp))
                                                                EhrStatusBadge(status = lab.priority ?: "Routine")
                                                            }
                                                        }

                                                        Spacer(Modifier.height(10.dp))
                                                        HorizontalDivider(color = BorderSlate)
                                                        Spacer(Modifier.height(8.dp))

                                                        Row(
                                                            modifier = Modifier.fillMaxWidth(),
                                                            horizontalArrangement = Arrangement.End,
                                                            verticalAlignment = Alignment.CenterVertically
                                                        ) {
                                                            if (hasResult) {
                                                                Button(
                                                                    onClick = {
                                                                        openExternalUrl(context, lab.resultUrl, session.getBaseUrl())
                                                                    },
                                                                    colors = ButtonDefaults.buttonColors(containerColor = PrimaryBlue),
                                                                    shape = RoundedCornerShape(8.dp),
                                                                    contentPadding = PaddingValues(horizontal = 12.dp, vertical = 6.dp)
                                                                ) {
                                                                    Icon(Icons.Default.Visibility, null, modifier = Modifier.size(14.dp))
                                                                    Spacer(Modifier.width(4.dp))
                                                                    Text("View Result", fontSize = 11.sp, fontWeight = FontWeight.Bold)
                                                                }
                                                            } else {
                                                                OutlinedButton(
                                                                    onClick = {
                                                                        selectedLabForUpload = lab
                                                                        labResultFilename = "${lab.details ?: "lab_result"}.pdf"
                                                                        labResultNotes = ""
                                                                    },
                                                                    shape = RoundedCornerShape(8.dp),
                                                                    border = BorderStroke(1.dp, PrimaryBlue),
                                                                    contentPadding = PaddingValues(horizontal = 12.dp, vertical = 6.dp)
                                                                ) {
                                                                    Icon(Icons.Default.CloudUpload, null, tint = PrimaryBlue, modifier = Modifier.size(14.dp))
                                                                    Spacer(Modifier.width(4.dp))
                                                                    Text("Upload Result", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = PrimaryBlue)
                                                                }
                                                            }
                                                        }
                                                    }
                                                }
                                            }
                                        }
                                    }

                                    Spacer(Modifier.height(8.dp))
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    // Upload Lab Result Dialog
    if (selectedLabForUpload != null) {
        val lab = selectedLabForUpload!!
        AlertDialog(
            onDismissRequest = { if (!isUploadingLab) selectedLabForUpload = null },
            title = {
                Text("Upload Lab Result", fontWeight = FontWeight.Bold, fontSize = 17.sp)
            },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    Text(
                        "Test: ${lab.details ?: lab.name ?: "Laboratory Exam"}",
                        fontSize = 13.sp,
                        fontWeight = FontWeight.SemiBold,
                        color = PrimaryBlue
                    )

                    OutlinedTextField(
                        value = labResultFilename,
                        onValueChange = { labResultFilename = it },
                        label = { Text("Result Document Name") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(10.dp)
                    )

                    OutlinedTextField(
                        value = labResultNotes,
                        onValueChange = { labResultNotes = it },
                        label = { Text("Patient Notes (Optional)") },
                        modifier = Modifier.fillMaxWidth(),
                        maxLines = 3,
                        shape = RoundedCornerShape(10.dp)
                    )
                }
            },
            confirmButton = {
                Button(
                    onClick = {
                        val labId = lab.id ?: return@Button
                        isUploadingLab = true
                        scope.launch {
                            try {
                                val api = RetrofitClient.getInstance(context).getApiService()
                                val payload = mapOf(
                                    "resultUrl" to "/api/v1/upload/$labResultFilename",
                                    "resultFilename" to labResultFilename,
                                    "resultNotes" to labResultNotes,
                                    "status" to "completed"
                                )
                                val res = api.updateOrder(labId, payload)
                                if (res.isSuccessful) {
                                    snackbar.showSnackbar("Lab result attached successfully!")
                                    selectedLabForUpload = null
                                    loadData()
                                } else {
                                    snackbar.showSnackbar("Failed to attach lab result.")
                                }
                            } catch (_: Exception) {
                                snackbar.showSnackbar("Connection error while attaching lab result.")
                            } finally {
                                isUploadingLab = false
                            }
                        }
                    },
                    colors = ButtonDefaults.buttonColors(containerColor = PrimaryBlue),
                    enabled = !isUploadingLab && labResultFilename.isNotBlank()
                ) {
                    if (isUploadingLab) CircularProgressIndicator(color = SurfaceWhite, modifier = Modifier.size(16.dp))
                    else Text("Submit Result")
                }
            },
            dismissButton = {
                TextButton(onClick = { selectedLabForUpload = null }, enabled = !isUploadingLab) {
                    Text("Cancel")
                }
            }
        )
    }
}
