package com.example.ehrnexus.ui.components

import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Assignment
import androidx.compose.material.icons.automirrored.filled.Logout
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.ehrnexus.ui.theme.*

private data class PatientNavItem(val route: String, val label: String, val icon: ImageVector)

private val patientNavItems = listOf(
    PatientNavItem("patient_dashboard", "Dashboard", Icons.Default.Dashboard),
    PatientNavItem("patient_appointments", "Appointments", Icons.Default.CalendarToday),
    PatientNavItem("patient_diagnoses", "Clinical Diagnosis", Icons.Default.MedicalServices),
    PatientNavItem("patient_medications", "Medications", Icons.Default.Medication),
    PatientNavItem("patient_orders", "Doctor's Orders", Icons.AutoMirrored.Filled.Assignment),
    PatientNavItem("patient_history", "Visit History", Icons.Default.History),
    PatientNavItem("patient_records", "Records & Certificates", Icons.Default.FolderShared)
)

@Composable
fun PatientNavigationDrawer(
    currentRoute: String,
    patientName: String,
    onNavigate: (String) -> Unit,
    onSettings: () -> Unit = {},
    onLogout: () -> Unit,
    onCloseDrawer: () -> Unit
) {
    val cleanName = patientName.takeIf { it.isNotBlank() && it != "Patient" } ?: "Patient"
    val initials = cleanName.split(" ").filter { it.isNotBlank() }.take(2)
        .map { it.first() }.joinToString("").uppercase().ifBlank { "PT" }

    ModalDrawerSheet(
        drawerContainerColor = SurfaceWhite,
        modifier = Modifier.width(300.dp)
    ) {
        Column(
            modifier = Modifier.fillMaxHeight().padding(horizontal = 16.dp, vertical = 20.dp),
            verticalArrangement = Arrangement.SpaceBetween
        ) {
            Column(Modifier.weight(1f).verticalScroll(rememberScrollState())) {
                Row(
                    modifier = Modifier.fillMaxWidth().padding(horizontal = 8.dp, vertical = 12.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    EhrNexusLogo(modifier = Modifier.width(200.dp))
                }
                HorizontalDivider(color = BorderSlate, modifier = Modifier.padding(vertical = 12.dp))
                patientNavItems.forEach { item ->
                    val selected = currentRoute == item.route || (currentRoute == "patient_documents" && item.route == "patient_records")
                    Surface(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(vertical = 2.dp)
                            .clip(RoundedCornerShape(12.dp))
                            .clickable { onNavigate(item.route); onCloseDrawer() },
                        color = if (selected) PrimaryLight else SurfaceWhite
                    ) {
                        Row(
                            modifier = Modifier.padding(horizontal = 14.dp, vertical = 11.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(14.dp)
                        ) {
                            Icon(
                                item.icon,
                                contentDescription = item.label,
                                tint = if (selected) PrimaryBlue else SecondarySlate,
                                modifier = Modifier.size(20.dp)
                            )
                            Text(
                                item.label,
                                fontSize = 14.sp,
                                fontWeight = if (selected) FontWeight.SemiBold else FontWeight.Medium,
                                color = if (selected) PrimaryBlue else SecondarySlate
                            )
                        }
                    }
                }
            }
            Column {
                HorizontalDivider(color = BorderSlate, modifier = Modifier.padding(vertical = 12.dp))
                Row(
                    modifier = Modifier.fillMaxWidth().padding(horizontal = 8.dp, vertical = 6.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    Box(
                        modifier = Modifier.size(40.dp).clip(CircleShape).background(PrimaryLight),
                        contentAlignment = Alignment.Center
                    ) {
                        Text(initials, color = PrimaryBlue, fontWeight = FontWeight.Bold, fontSize = 14.sp)
                    }
                    Column(Modifier.weight(1f)) {
                        Text(cleanName, fontSize = 14.sp, fontWeight = FontWeight.Bold, color = TextDark)
                        Text("Patient portal", fontSize = 11.sp, color = TextMuted)
                    }
                }
                Spacer(Modifier.height(8.dp))
                Surface(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(bottom = 6.dp)
                        .clip(RoundedCornerShape(12.dp))
                        .clickable { onSettings(); onCloseDrawer() },
                    color = SurfaceWhite
                ) {
                    Row(
                        modifier = Modifier.padding(horizontal = 14.dp, vertical = 11.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(12.dp)
                    ) {
                        Icon(Icons.Default.Settings, contentDescription = "Settings", tint = SecondarySlate, modifier = Modifier.size(20.dp))
                        Text("Settings", fontSize = 14.sp, fontWeight = FontWeight.Medium, color = TextDark)
                    }
                }
                Surface(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(12.dp))
                        .clickable { onLogout(); onCloseDrawer() },
                    color = DangerBg
                ) {
                    Row(
                        modifier = Modifier.padding(horizontal = 14.dp, vertical = 11.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(12.dp)
                    ) {
                        Icon(Icons.AutoMirrored.Filled.Logout, contentDescription = "Logout", tint = DangerRed, modifier = Modifier.size(18.dp))
                        Text("Logout", fontSize = 14.sp, fontWeight = FontWeight.SemiBold, color = DangerRed)
                    }
                }
            }
        }
    }
}
