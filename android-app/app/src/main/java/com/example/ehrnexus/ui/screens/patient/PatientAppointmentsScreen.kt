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
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.ehrnexus.data.api.RetrofitClient
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.*
import com.example.ehrnexus.ui.components.EhrStatusBadge
import com.example.ehrnexus.ui.theme.*
import kotlinx.coroutines.launch
import java.text.SimpleDateFormat
import java.util.*

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun PatientAppointmentsScreen(onBack: () -> Unit) {
    val context = LocalContext.current
    val session = remember { SessionManager(context) }
    val scope = rememberCoroutineScope()
    val snackbar = remember { SnackbarHostState() }

    var appointments by remember { mutableStateOf<List<Appointment>>(emptyList()) }
    var doctors by remember { mutableStateOf<List<DoctorItem>>(emptyList()) }
    var loading by remember { mutableStateOf(true) }

    // Request Appointment Modal
    var isNewModalOpen by remember { mutableStateOf(false) }
    var isTermsOpen by remember { mutableStateOf(false) }
    var selectedClinic by remember { mutableStateOf("") }
    var selectedDoctorId by remember { mutableStateOf("") }
    var selectedDoctorName by remember { mutableStateOf("") }
    var preferredDate by remember { mutableStateOf("") }
    var preferredTime by remember { mutableStateOf("") }
    var appointmentReason by remember { mutableStateOf("") }
    var acceptedTerms by remember { mutableStateOf(false) }
    var isSubmitting by remember { mutableStateOf(false) }

    // Reschedule Modal
    var reschedulingApt by remember { mutableStateOf<Appointment?>(null) }
    var rescheduleDate by remember { mutableStateOf("") }
    var rescheduleTime by remember { mutableStateOf("") }
    var isRescheduling by remember { mutableStateOf(false) }

    fun loadData() {
        scope.launch {
            loading = true
            try {
                val api = RetrofitClient.getInstance(context).getApiService()
                val aptRes = api.getAppointments()
                appointments = aptRes.body().orEmpty()

                val docRes = api.getDoctors()
                if (docRes.isSuccessful) {
                    doctors = docRes.body()?.data.orEmpty()
                }
            } catch (_: Exception) {
                snackbar.showSnackbar("Unable to load appointments.")
            } finally {
                loading = false
            }
        }
    }

    LaunchedEffect(Unit) { loadData() }

    val clinics = remember(doctors) {
        doctors.flatMap { d ->
            val affNames = d.affiliations?.mapNotNull { it.name } ?: emptyList()
            if (affNames.isNotEmpty()) affNames else listOf(d.clinic ?: "General Clinic")
        }.distinct()
    }

    val filteredDoctors = remember(selectedClinic, doctors) {
        if (selectedClinic.isBlank()) emptyList()
        else doctors.filter { d ->
            val affNames = d.affiliations?.mapNotNull { it.name } ?: emptyList()
            if (affNames.isNotEmpty()) affNames.contains(selectedClinic)
            else (d.clinic ?: "General Clinic") == selectedClinic
        }
    }

    Scaffold(
        snackbarHost = { SnackbarHost(snackbar) },
        topBar = {
            TopAppBar(
                title = {
                    Column {
                        Text("My Appointments", fontSize = 18.sp, fontWeight = FontWeight.Bold, color = TextDark)
                        Text("Upcoming and past visits", fontSize = 11.sp, color = TextMuted)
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
        containerColor = BackgroundSlate,
        floatingActionButton = {
            FloatingActionButton(
                onClick = {
                    selectedClinic = clinics.firstOrNull() ?: "General Clinic"
                    selectedDoctorId = ""
                    selectedDoctorName = ""
                    preferredDate = SimpleDateFormat("yyyy-MM-dd", Locale.US).format(Date())
                    preferredTime = "09:00 AM"
                    appointmentReason = ""
                    acceptedTerms = false
                    isNewModalOpen = true
                },
                containerColor = PrimaryBlue
            ) {
                Icon(Icons.Default.Add, "Request appointment", tint = SurfaceWhite)
            }
        }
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
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                if (appointments.isEmpty()) {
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
                                Icon(Icons.Default.EventAvailable, null, tint = SecondarySlate, modifier = Modifier.size(38.dp))
                                Spacer(Modifier.height(10.dp))
                                Text("No Appointments Scheduled", fontSize = 15.sp, fontWeight = FontWeight.Bold, color = TextDark)
                                Spacer(Modifier.height(4.dp))
                                Text("Tap the + button to book a consultation.", fontSize = 12.sp, color = TextMuted)
                            }
                        }
                    }
                }

                items(appointments) { apt ->
                    Surface(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(16.dp),
                        color = SurfaceWhite,
                        border = BorderStroke(1.dp, BorderSlate),
                        shadowElevation = 1.dp
                    ) {
                        Column(Modifier.padding(16.dp)) {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.Top
                            ) {
                                Row(
                                    modifier = Modifier.weight(1f),
                                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                                    verticalAlignment = Alignment.CenterVertically
                                ) {
                                    Box(
                                        modifier = Modifier
                                            .size(44.dp)
                                            .clip(RoundedCornerShape(12.dp))
                                            .background(PrimaryLight),
                                        contentAlignment = Alignment.Center
                                    ) {
                                        Icon(Icons.Default.CalendarToday, null, tint = PrimaryBlue, modifier = Modifier.size(20.dp))
                                    }
                                    Column {
                                        Text(apt.displayDoctorName, fontSize = 15.sp, fontWeight = FontWeight.Bold, color = TextDark)
                                        Text(apt.specialty ?: apt.clinic ?: "General Consultation", fontSize = 12.sp, color = TextMuted)
                                        Spacer(Modifier.height(2.dp))
                                        Text("${apt.displayDate} • ${apt.time ?: "Time pending"}", fontSize = 11.sp, color = PrimaryBlue, fontWeight = FontWeight.SemiBold)
                                    }
                                }

                                EhrStatusBadge(status = apt.status)
                            }

                            // If not completed or cancelled, show Reschedule and Cancel buttons with policy check
                            val isActionable = !apt.isCompleted && !apt.isDeclined
                            if (isActionable) {
                                Spacer(Modifier.height(10.dp))
                                HorizontalDivider(color = BorderSlate)
                                Spacer(Modifier.height(6.dp))

                                Row(
                                    modifier = Modifier.fillMaxWidth(),
                                    horizontalArrangement = Arrangement.End,
                                    verticalAlignment = Alignment.CenterVertically
                                ) {
                                    TextButton(
                                        onClick = {
                                            reschedulingApt = apt
                                            rescheduleDate = apt.displayDate
                                            rescheduleTime = apt.time ?: "09:00 AM"
                                        }
                                    ) {
                                        Text("Reschedule", fontSize = 12.sp, fontWeight = FontWeight.SemiBold, color = PrimaryBlue)
                                    }

                                    Spacer(Modifier.width(4.dp))

                                    TextButton(
                                        onClick = {
                                            val aptId = apt.id ?: return@TextButton
                                            scope.launch {
                                                try {
                                                    val api = RetrofitClient.getInstance(context).getApiService()
                                                    val res = api.updateAppointment(aptId, mapOf("status" to "cancelled"))
                                                    if (res.isSuccessful) {
                                                        snackbar.showSnackbar("Appointment cancelled.")
                                                        loadData()
                                                    } else {
                                                        snackbar.showSnackbar("Unable to cancel appointment.")
                                                    }
                                                } catch (_: Exception) {
                                                    snackbar.showSnackbar("Connection error.")
                                                }
                                            }
                                        }
                                    ) {
                                        Text("Cancel", fontSize = 12.sp, fontWeight = FontWeight.SemiBold, color = DangerRed)
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    // Book Appointment Dialog
    if (isNewModalOpen) {
        val timeSlots = listOf("09:00 AM", "10:00 AM", "11:30 AM", "02:00 PM", "04:00 PM")

        AlertDialog(
            onDismissRequest = { if (!isSubmitting) isNewModalOpen = false },
            title = { Text("Request New Appointment", fontWeight = FontWeight.Bold, fontSize = 17.sp) },
            text = {
                Column(
                    modifier = Modifier.fillMaxWidth(),
                    verticalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    // Clinic picker
                    Text("Select Clinic", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = TextDark)
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clip(RoundedCornerShape(8.dp))
                            .background(BackgroundSlate)
                            .padding(horizontal = 12.dp, vertical = 8.dp)
                    ) {
                        Text(selectedClinic.ifBlank { "General Clinic" }, fontSize = 13.sp, color = TextDark)
                    }

                    // Doctor selection
                    Text("Select Doctor", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = TextDark)
                    if (filteredDoctors.isEmpty()) {
                        Text("No affiliated doctors listed.", fontSize = 12.sp, color = TextMuted)
                    } else {
                        Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            filteredDoctors.take(3).forEach { doc ->
                                val isSelected = selectedDoctorId == doc.id
                                Surface(
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .clickable {
                                            selectedDoctorId = doc.id
                                            selectedDoctorName = doc.name
                                        },
                                    shape = RoundedCornerShape(8.dp),
                                    color = if (isSelected) PrimaryLight else BackgroundSlate,
                                    border = BorderStroke(1.dp, if (isSelected) PrimaryBlue else BorderSlate)
                                ) {
                                    Text(
                                        text = doc.name,
                                        fontSize = 12.sp,
                                        fontWeight = if (isSelected) FontWeight.Bold else FontWeight.Normal,
                                        color = if (isSelected) PrimaryBlue else TextDark,
                                        modifier = Modifier.padding(10.dp)
                                    )
                                }
                            }
                        }
                    }

                    // Preferred Date
                    OutlinedTextField(
                        value = preferredDate,
                        onValueChange = { preferredDate = it },
                        label = { Text("Preferred Date (YYYY-MM-DD)") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(8.dp)
                    )

                    // Time Slot Picker
                    Text("Time Slot", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = TextDark)
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(6.dp)
                    ) {
                        timeSlots.take(3).forEach { slot ->
                            val isSelected = preferredTime == slot
                            Surface(
                                modifier = Modifier
                                    .weight(1f)
                                    .clickable { preferredTime = slot },
                                shape = RoundedCornerShape(8.dp),
                                color = if (isSelected) PrimaryBlue else BackgroundSlate,
                                border = BorderStroke(1.dp, if (isSelected) PrimaryBlue else BorderSlate)
                            ) {
                                Text(
                                    slot,
                                    fontSize = 11.sp,
                                    fontWeight = FontWeight.Bold,
                                    color = if (isSelected) SurfaceWhite else TextDark,
                                    textAlign = TextAlign.Center,
                                    modifier = Modifier.padding(vertical = 8.dp)
                                )
                            }
                        }
                    }

                    // Reason
                    OutlinedTextField(
                        value = appointmentReason,
                        onValueChange = { appointmentReason = it },
                        label = { Text("Reason for visit (Optional)") },
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(8.dp)
                    )

                    // Consultation Fee & Terms
                    Surface(
                        shape = RoundedCornerShape(8.dp),
                        color = BackgroundSlate,
                        border = BorderStroke(1.dp, BorderSlate),
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Column(Modifier.padding(10.dp)) {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceBetween
                            ) {
                                Text("Consultation Fee", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = TextDark)
                                Text("₱500.00", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = PrimaryBlue)
                            }
                            Spacer(Modifier.height(6.dp))
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                Checkbox(
                                    checked = acceptedTerms,
                                    onCheckedChange = { acceptedTerms = it }
                                )
                                Text(
                                    "I accept clinic ",
                                    fontSize = 11.sp,
                                    color = TextDark
                                )
                                Text(
                                    "Terms & Policies",
                                    fontSize = 11.sp,
                                    fontWeight = FontWeight.Bold,
                                    color = PrimaryBlue,
                                    modifier = Modifier.clickable { isTermsOpen = true }
                                )
                            }
                        }
                    }
                }
            },
            confirmButton = {
                Button(
                    onClick = {
                        val docId = selectedDoctorId.ifBlank { doctors.firstOrNull()?.id.orEmpty() }
                        val docName = selectedDoctorName.ifBlank { doctors.firstOrNull()?.name ?: "Attending Physician" }

                        isSubmitting = true
                        scope.launch {
                            try {
                                val api = RetrofitClient.getInstance(context).getApiService()
                                val req = CreateAppointmentRequest(
                                    patientId = session.getUserId().orEmpty(),
                                    patientName = session.getUserName(),
                                    doctorId = docId,
                                    doctor = docName,
                                    clinic = selectedClinic,
                                    specialty = "General Consultation",
                                    date = preferredDate,
                                    time = preferredTime,
                                    type = "Online",
                                    status = "pending",
                                    reason = appointmentReason
                                )
                                val res = api.createAppointment(req)
                                if (res.isSuccessful) {
                                    snackbar.showSnackbar("Appointment request submitted!")
                                    isNewModalOpen = false
                                    loadData()
                                } else {
                                    snackbar.showSnackbar("Unable to book appointment.")
                                }
                            } catch (_: Exception) {
                                snackbar.showSnackbar("Connection error.")
                            } finally {
                                isSubmitting = false
                            }
                        }
                    },
                    colors = ButtonDefaults.buttonColors(containerColor = PrimaryBlue),
                    enabled = !isSubmitting && acceptedTerms
                ) {
                    if (isSubmitting) CircularProgressIndicator(color = SurfaceWhite, modifier = Modifier.size(16.dp))
                    else Text("Request Visit")
                }
            },
            dismissButton = {
                TextButton(onClick = { isNewModalOpen = false }, enabled = !isSubmitting) {
                    Text("Cancel")
                }
            }
        )
    }

    // Terms Dialog
    if (isTermsOpen) {
        AlertDialog(
            onDismissRequest = { isTermsOpen = false },
            title = { Text("Terms & Conditions", fontWeight = FontWeight.Bold, fontSize = 17.sp) },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text("• No Show, No Refund: If you miss your scheduled appointment without prior cancellation, your payment will be completely forfeited.", fontSize = 12.sp, color = TextDark)
                    Text("• Cancellation Policy: Cancellations are only allowed up to 3 days before your appointment date.", fontSize = 12.sp, color = TextDark)
                    Text("• Refund Policy: In the event of an allowed cancellation, you will receive a 50% refund. The remaining half covers administrative fees.", fontSize = 12.sp, color = TextDark)
                }
            },
            confirmButton = {
                TextButton(onClick = { isTermsOpen = false }) {
                    Text("I Understand")
                }
            }
        )
    }

    // Reschedule Dialog
    if (reschedulingApt != null) {
        AlertDialog(
            onDismissRequest = { if (!isRescheduling) reschedulingApt = null },
            title = { Text("Reschedule Appointment", fontWeight = FontWeight.Bold, fontSize = 17.sp) },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    Text("Doctor: ${reschedulingApt?.displayDoctorName}", fontSize = 13.sp, fontWeight = FontWeight.SemiBold, color = PrimaryBlue)

                    OutlinedTextField(
                        value = rescheduleDate,
                        onValueChange = { rescheduleDate = it },
                        label = { Text("New Date (YYYY-MM-DD)") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(8.dp)
                    )

                    OutlinedTextField(
                        value = rescheduleTime,
                        onValueChange = { rescheduleTime = it },
                        label = { Text("New Time Slot (e.g. 10:00 AM)") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(8.dp)
                    )
                }
            },
            confirmButton = {
                Button(
                    onClick = {
                        val aptId = reschedulingApt?.id ?: return@Button
                        isRescheduling = true
                        scope.launch {
                            try {
                                val api = RetrofitClient.getInstance(context).getApiService()
                                val payload = mapOf(
                                    "date" to rescheduleDate,
                                    "time" to rescheduleTime,
                                    "status" to "pending"
                                )
                                val res = api.updateAppointment(aptId, payload)
                                if (res.isSuccessful) {
                                    snackbar.showSnackbar("Reschedule submitted! Pending approval.")
                                    reschedulingApt = null
                                    loadData()
                                } else {
                                    snackbar.showSnackbar("Failed to reschedule.")
                                }
                            } catch (_: Exception) {
                                snackbar.showSnackbar("Connection error.")
                            } finally {
                                isRescheduling = false
                            }
                        }
                    },
                    colors = ButtonDefaults.buttonColors(containerColor = PrimaryBlue),
                    enabled = !isRescheduling && rescheduleDate.isNotBlank() && rescheduleTime.isNotBlank()
                ) {
                    if (isRescheduling) CircularProgressIndicator(color = SurfaceWhite, modifier = Modifier.size(16.dp))
                    else Text("Submit")
                }
            },
            dismissButton = {
                TextButton(onClick = { reschedulingApt = null }, enabled = !isRescheduling) {
                    Text("Cancel")
                }
            }
        )
    }
}
