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
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.ehrnexus.data.api.RetrofitClient
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.ConsultationHistoryItem
import com.example.ehrnexus.ui.components.EhrStatusBadge
import com.example.ehrnexus.ui.theme.*

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun PatientHistoryScreen(onBack: () -> Unit) {
    val context = LocalContext.current
    val session = remember { SessionManager(context) }
    var visits by remember { mutableStateOf<List<ConsultationHistoryItem>>(emptyList()) }
    var loading by remember { mutableStateOf(true) }

    LaunchedEffect(Unit) {
        try {
            session.getUserId()?.let {
                visits = RetrofitClient.getInstance(context).getApiService().getConsultations(it).body().orEmpty()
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
                        Text("Visit History", fontSize = 18.sp, fontWeight = FontWeight.Bold, color = TextDark)
                        Text("Your consultations & care timeline", fontSize = 11.sp, color = TextMuted)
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
                verticalArrangement = Arrangement.spacedBy(14.dp)
            ) {
                if (visits.isEmpty()) {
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
                                Icon(Icons.Default.History, null, tint = SecondarySlate, modifier = Modifier.size(38.dp))
                                Spacer(Modifier.height(10.dp))
                                Text("No Visits Found", fontSize = 15.sp, fontWeight = FontWeight.Bold, color = TextDark)
                                Spacer(Modifier.height(4.dp))
                                Text("Recorded consultations will appear here following your clinic sessions.", fontSize = 12.sp, color = TextMuted)
                            }
                        }
                    }
                }

                items(visits) { visit ->
                    Surface(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(16.dp),
                        color = SurfaceWhite,
                        border = BorderStroke(1.dp, BorderSlate),
                        shadowElevation = 1.dp
                    ) {
                        Column {
                            // Header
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
                                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                                ) {
                                    Icon(Icons.Default.CalendarToday, null, tint = PrimaryBlue, modifier = Modifier.size(15.dp))
                                    Text(visit.displayDate, fontSize = 13.sp, fontWeight = FontWeight.Bold, color = TextDark)
                                }
                                EhrStatusBadge(status = visit.displayStatus)
                            }

                            HorizontalDivider(color = BorderSlate)

                            Column(
                                modifier = Modifier.padding(16.dp),
                                verticalArrangement = Arrangement.spacedBy(10.dp)
                            ) {
                                Text(
                                    "Consultation Summary",
                                    fontSize = 14.sp,
                                    fontWeight = FontWeight.Bold,
                                    color = TextDark
                                )

                                if (!visit.finalDiagnosis.isNullOrBlank()) {
                                    Surface(
                                        shape = RoundedCornerShape(10.dp),
                                        color = Color(0xFFECFDF5),
                                        border = BorderStroke(1.dp, Color(0xFFA7F3D0)),
                                        modifier = Modifier.fillMaxWidth()
                                    ) {
                                        Column(Modifier.padding(10.dp)) {
                                            Text("Final Diagnosis", fontSize = 10.sp, fontWeight = FontWeight.Bold, color = Color(0xFF065F46))
                                            Text(visit.finalDiagnosis, fontSize = 13.sp, fontWeight = FontWeight.Bold, color = Color(0xFF065F46))
                                        }
                                    }
                                }

                                val instructions = visit.soap?.cleanPlan().orEmpty()
                                if (instructions.isNotBlank()) {
                                    Surface(
                                        shape = RoundedCornerShape(10.dp),
                                        color = BackgroundSlate,
                                        border = BorderStroke(1.dp, BorderSlate),
                                        modifier = Modifier.fillMaxWidth()
                                    ) {
                                        Column(Modifier.padding(10.dp)) {
                                            Text("Doctor's Instructions", fontSize = 10.sp, fontWeight = FontWeight.Bold, color = PrimaryBlue)
                                            Spacer(Modifier.height(2.dp))
                                            Text(instructions, fontSize = 12.sp, color = TextDark)
                                        }
                                    }
                                }

                                if (!visit.doctorName.isNullOrBlank()) {
                                    Text(
                                        "Attending: Dr. ${visit.doctorName}",
                                        fontSize = 12.sp,
                                        fontWeight = FontWeight.SemiBold,
                                        color = TextMuted
                                    )
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
