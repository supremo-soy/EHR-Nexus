package com.example.ehrnexus.ui.screens.patient

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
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
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.ehrnexus.data.api.RetrofitClient
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.Medication
import com.example.ehrnexus.ui.components.EhrStatusBadge
import com.example.ehrnexus.ui.theme.*

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun PatientMedicationsScreen(onBack: () -> Unit) {
    val context = LocalContext.current
    val session = remember { SessionManager(context) }
    var medications by remember { mutableStateOf<List<Medication>>(emptyList()) }
    var loading by remember { mutableStateOf(true) }

    fun load() {
        loading = true
        try {
            session.getUserId()?.let {
                // Async fetch
            }
        } finally {
            // Handled in LaunchedEffect
        }
    }

    LaunchedEffect(Unit) {
        try {
            session.getUserId()?.let {
                medications = RetrofitClient.getInstance(context).getApiService().getMedications(it).body().orEmpty()
            }
        } catch (_: Exception) {
        } finally {
            loading = false
        }
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = {
                    Column {
                        Text("Medications Tracker", fontSize = 18.sp, fontWeight = FontWeight.Bold, color = TextDark)
                        Text("Review active prescriptions & refills", fontSize = 11.sp, color = TextMuted)
                    }
                },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, "Back", tint = TextDark)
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
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                if (medications.isEmpty()) {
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
                                Icon(Icons.Default.Medication, null, tint = SecondarySlate, modifier = Modifier.size(38.dp))
                                Spacer(Modifier.height(10.dp))
                                Text("No Prescribed Medications", fontSize = 15.sp, fontWeight = FontWeight.Bold, color = TextDark)
                                Spacer(Modifier.height(4.dp))
                                Text("Your active prescriptions will appear here once finalized by your doctor.", fontSize = 12.sp, color = TextMuted)
                            }
                        }
                    }
                }

                items(medications) { med ->
                    Surface(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(16.dp),
                        color = SurfaceWhite,
                        border = BorderStroke(1.dp, BorderSlate),
                        shadowElevation = 1.dp
                    ) {
                        Column {
                            // Header row
                            Row(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .background(BackgroundSlate)
                                    .padding(horizontal = 16.dp, vertical = 12.dp),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Row(
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(10.dp)
                                ) {
                                    Box(
                                        modifier = Modifier
                                            .size(36.dp)
                                            .clip(RoundedCornerShape(10.dp))
                                            .background(PrimaryLight),
                                        contentAlignment = Alignment.Center
                                    ) {
                                        Icon(Icons.Default.Medication, null, tint = PrimaryBlue, modifier = Modifier.size(18.dp))
                                    }
                                    Column {
                                        Text(med.name ?: "Medication", fontSize = 14.sp, fontWeight = FontWeight.Bold, color = TextDark)
                                        Text("Prescribed: ${med.startDate ?: "Recent"}", fontSize = 11.sp, color = TextMuted)
                                    }
                                }

                                EhrStatusBadge(status = med.status ?: "Active")
                            }

                            HorizontalDivider(color = BorderSlate)

                            // Details Grid
                            Column(
                                modifier = Modifier.padding(16.dp),
                                verticalArrangement = Arrangement.spacedBy(10.dp)
                            ) {
                                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                    Column(Modifier.weight(1f)) {
                                        Text("DOSAGE", fontSize = 10.sp, fontWeight = FontWeight.Bold, color = TextMuted)
                                        Text(med.dosage ?: "Not specified", fontSize = 13.sp, fontWeight = FontWeight.SemiBold, color = TextDark)
                                    }
                                    Column(Modifier.weight(1f)) {
                                        Text("FREQUENCY", fontSize = 10.sp, fontWeight = FontWeight.Bold, color = TextMuted)
                                        Text(med.frequency ?: "Not specified", fontSize = 13.sp, fontWeight = FontWeight.SemiBold, color = TextDark)
                                    }
                                }

                                HorizontalDivider(color = BorderSlate)

                                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                    Column(Modifier.weight(1f)) {
                                        Text("REFILL DATE", fontSize = 10.sp, fontWeight = FontWeight.Bold, color = TextMuted)
                                        Text(med.refillDate ?: "None", fontSize = 12.sp, color = TextDark)
                                    }
                                    Column(Modifier.weight(1f)) {
                                        Text("PRESCRIBED BY", fontSize = 10.sp, fontWeight = FontWeight.Bold, color = TextMuted)
                                        Text("Dr. ${med.prescribedBy ?: "Care Team"}", fontSize = 12.sp, color = TextDark)
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
