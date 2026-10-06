package com.example.ehrnexus.ui.components

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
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
    PatientNavItem("patient_diagnosis", "Clinical Diagnosis", Icons.Default.Favorite),
    PatientNavItem("patient_medications", "Medications", Icons.Default.Medication),
    PatientNavItem("patient_orders", "Doctor's Orders", Icons.Default.Assignment),
    PatientNavItem("patient_history", "Visit History", Icons.Default.History),
    PatientNavItem("patient_records", "Records & Certificates", Icons.Default.Description)
)

@Composable
fun PatientNavigationDrawer(
    currentRoute: String,
    patientName: String,
    onNavigate: (String) -> Unit,
    onLogout: () -> Unit,
    onCloseDrawer: () -> Unit
) {
    val initials = patientName.split(" ").filter { it.isNotBlank() }.take(2)
        .map { it.first() }.joinToString("").uppercase().ifBlank { "PT" }

    ModalDrawerSheet(drawerContainerColor = SurfaceWhite, modifier = Modifier.width(300.dp)) {
        Column(
            modifier = Modifier.fillMaxHeight().padding(horizontal = 16.dp, vertical = 20.dp),
            verticalArrangement = Arrangement.SpaceBetween
        ) {
            Column {
                Row(
                    modifier = Modifier.fillMaxWidth().padding(horizontal = 8.dp, vertical = 12.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    Box(modifier = Modifier.size(36.dp).clip(RoundedCornerShape(10.dp)).background(PrimaryBlue), contentAlignment = Alignment.Center) {
                        Icon(Icons.Default.Favorite, "EHR Nexus", tint = SurfaceWhite, modifier = Modifier.size(20.dp))
                    }
                    Text("EHR ", fontSize = 20.sp, fontWeight = FontWeight.Bold, color = TextDark)
                    Text("Nexus", fontSize = 20.sp, fontWeight = FontWeight.Bold, color = PrimaryBlue)
                }
                HorizontalDivider(color = BorderSlate, modifier = Modifier.padding(vertical = 12.dp))
                patientNavItems.forEach { item ->
                    val selected = currentRoute == item.route
                    Surface(
                        modifier = Modifier.fillMaxWidth().padding(vertical = 2.dp).clip(RoundedCornerShape(12.dp))
                            .clickable { onNavigate(item.route); onCloseDrawer() },
                        color = if (selected) PrimaryLight else SurfaceWhite
                    ) {
                        Row(modifier = Modifier.padding(horizontal = 14.dp, vertical = 11.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(14.dp)) {
                            Icon(item.icon, item.label, tint = if (selected) PrimaryBlue else SecondarySlate, modifier = Modifier.size(20.dp))
                            Text(item.label, fontSize = 14.sp, fontWeight = if (selected) FontWeight.SemiBold else FontWeight.Medium, color = if (selected) PrimaryBlue else SecondarySlate)
                        }
                    }
                }
            }
            Column {
                HorizontalDivider(color = BorderSlate, modifier = Modifier.padding(vertical = 12.dp))
                Row(modifier = Modifier.fillMaxWidth().padding(horizontal = 8.dp, vertical = 6.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    Box(modifier = Modifier.size(40.dp).clip(CircleShape).background(PrimaryLight), contentAlignment = Alignment.Center) {
                        Text(initials, color = PrimaryBlue, fontWeight = FontWeight.Bold, fontSize = 14.sp)
                    }
                    Column {
                        Text(patientName, fontSize = 14.sp, fontWeight = FontWeight.Bold, color = TextDark)
                        Text("Patient portal", fontSize = 11.sp, color = TextMuted)
                    }
                }
                Surface(modifier = Modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp)).clickable { onLogout(); onCloseDrawer() }, color = DangerBg) {
                    Row(modifier = Modifier.padding(horizontal = 14.dp, vertical = 10.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                        Icon(Icons.AutoMirrored.Filled.Logout, "Logout", tint = DangerRed, modifier = Modifier.size(18.dp))
                        Text("Logout", fontSize = 14.sp, fontWeight = FontWeight.SemiBold, color = DangerRed)
                    }
                }
            }
        }
    }
}