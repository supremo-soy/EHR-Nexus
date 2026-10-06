package com.example.ehrnexus.ui.screens.patient

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.CalendarToday
import androidx.compose.material.icons.filled.Favorite
import androidx.compose.material.icons.filled.Refresh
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
import com.example.ehrnexus.data.model.ConsultationHistoryItem
import com.example.ehrnexus.ui.components.EhrStatusBadge
import com.example.ehrnexus.ui.theme.*
import kotlinx.coroutines.launch

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun PatientDiagnosisScreen(onBack: () -> Unit) {
    val context = LocalContext.current
    val session = remember { SessionManager(context) }
    val scope = rememberCoroutineScope()
    var diagnoses by remember { mutableStateOf<List<ConsultationHistoryItem>>(emptyList()) }
    var loading by remember { mutableStateOf(true) }

    fun loadDiagnoses() {
        scope.launch {
            loading = true
            try {
                val uid = session.getUserId().orEmpty()
                if (uid.isNotBlank()) {
                    val api = RetrofitClient.getInstance(context).getApiService()
                    val res = api.getConsultations(uid).body().orEmpty()
                    // Filter to completed/finalized consultations with finalDiagnosis
                    diagnoses = res.filter { !it.finalDiagnosis.isNullOrBlank() }
                }
            } catch (_: Exception) {
            } finally {
                loading = false
            }
        }
    }

    LaunchedEffect(Unit) { loadDiagnoses() }

    Scaffold(
        topBar = {
            TopAppBar(
                title = {
                    Column {
                        Text("Clinical Diagnoses", fontSize = 18.sp, fontWeight = FontWeight.Bold, color = TextDark)
                        Text("Review finalized diagnoses & care instructions", fontSize = 11.sp, color = TextMuted)
                    }
                },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, "Back", tint = TextDark)
                    }
                },
                actions = {
                    IconButton(onClick = ::loadDiagnoses) {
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
                verticalArrangement = Arrangement.spacedBy(14.dp)
            ) {
                if (diagnoses.isEmpty()) {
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
                                Icon(Icons.Default.Favorite, null, tint = SecondarySlate, modifier = Modifier.size(40.dp))
                                Spacer(Modifier.height(10.dp))
                                Text("No Diagnoses Found", fontSize = 16.sp, fontWeight = FontWeight.Bold, color = TextDark)
                                Spacer(Modifier.height(4.dp))
                                Text(
                                    "You don't have any finalized clinical diagnoses recorded yet.",
                                    fontSize = 13.sp,
                                    color = TextMuted
                                )
                            }
                        }
                    }
                }

                items(diagnoses) { cons ->
                    Surface(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(16.dp),
                        color = SurfaceWhite,
                        shadowElevation = 2.dp,
                        border = BorderStroke(1.dp, BorderSlate)
                    ) {
                        Column {
                            // Header bar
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
                                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                                ) {
                                    Icon(Icons.Default.CalendarToday, null, tint = PrimaryBlue, modifier = Modifier.size(15.dp))
                                    Text(cons.displayDate, fontSize = 13.sp, fontWeight = FontWeight.Bold, color = TextDark)
                                }
                                EhrStatusBadge(status = cons.displayStatus)
                            }

                            HorizontalDivider(color = BorderSlate)

                            Column(
                                modifier = Modifier.padding(16.dp),
                                verticalArrangement = Arrangement.spacedBy(12.dp)
                            ) {
                                // Final Diagnosis Banner (Emerald matching web)
                                Text("Final Diagnosis", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = TextMuted)
                                Surface(
                                    shape = RoundedCornerShape(12.dp),
                                    color = Color(0xFFECFDF5), // emerald-50
                                    border = BorderStroke(1.dp, Color(0xFFA7F3D0)), // emerald-200
                                    modifier = Modifier.fillMaxWidth()
                                ) {
                                    Text(
                                        text = cons.finalDiagnosis.orEmpty(),
                                        fontSize = 15.sp,
                                        fontWeight = FontWeight.Bold,
                                        color = Color(0xFF065F46), // emerald-900
                                        modifier = Modifier.padding(14.dp)
                                    )
                                }

                                // Treatment Plan if present
                                val plan = cons.soap?.cleanPlan().orEmpty()
                                if (plan.isNotBlank()) {
                                    Text("Treatment Plan & Instructions", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = TextMuted)
                                    Surface(
                                        shape = RoundedCornerShape(12.dp),
                                        color = BackgroundSlate,
                                        border = BorderStroke(1.dp, BorderSlate),
                                        modifier = Modifier.fillMaxWidth()
                                    ) {
                                        Text(
                                            text = plan,
                                            fontSize = 13.sp,
                                            color = TextDark,
                                            modifier = Modifier.padding(14.dp)
                                        )
                                    }
                                }

                                if (!cons.doctorName.isNullOrBlank()) {
                                    Text(
                                        text = "Attending: Dr. ${cons.doctorName}",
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
