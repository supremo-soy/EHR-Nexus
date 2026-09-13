package com.example.ehrnexus.ui.components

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

data class DoctorNavItem(
    val route: String,
    val label: String,
    val icon: ImageVector
)

val doctorNavItems = listOf(
    DoctorNavItem("doctor_dashboard", "Dashboard", Icons.Default.Dashboard),
    DoctorNavItem("patient_list", "Patients", Icons.Default.People),
    DoctorNavItem("consultations", "Consultations", Icons.Default.Description),
    DoctorNavItem("orders", "Clinical Orders", Icons.AutoMirrored.Filled.Assignment),
    DoctorNavItem("diagnostics", "Diagnostics", Icons.Default.Science),
    DoctorNavItem("scheduling", "Scheduling", Icons.Default.CalendarToday),
    DoctorNavItem("staff", "Staff Management", Icons.Default.PersonAdd)
)

@Composable
fun DoctorDrawerContent(
    currentRoute: String,
    doctorName: String,
    doctorSpecialty: String = "Attending Physician",
    onNavigate: (String) -> Unit,
    onLogout: () -> Unit,
    onCloseDrawer: () -> Unit
) {
    val initials = doctorName
        .replace("Dr. ", "")
        .split(" ")
        .filter { it.isNotBlank() }
        .take(2)
        .map { it.first() }
        .joinToString("")
        .uppercase()
        .ifBlank { "DR" }

    ModalDrawerSheet(
        drawerContainerColor = SurfaceWhite,
        modifier = Modifier.width(300.dp)
    ) {
        Column(
            modifier = Modifier
                .fillMaxHeight()
                .padding(horizontal = 16.dp, vertical = 20.dp),
            verticalArrangement = Arrangement.SpaceBetween
        ) {
            Column {
                // Branding Header
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = 8.dp, vertical = 12.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    Box(
                        modifier = Modifier
                            .size(36.dp)
                            .clip(RoundedCornerShape(10.dp))
                            .background(PrimaryBlue),
                        contentAlignment = Alignment.Center
                    ) {
                        Icon(
                            imageVector = Icons.Default.Favorite, // Pulse/Activity representation
                            contentDescription = "EHR Nexus",
                            tint = SurfaceWhite,
                            modifier = Modifier.size(20.dp)
                        )
                    }

                    Row {
                        Text(
                            text = "EHR ",
                            fontSize = 20.sp,
                            fontWeight = FontWeight.Bold,
                            color = TextDark,
                            letterSpacing = (-0.5).sp
                        )
                        Text(
                            text = "Nexus",
                            fontSize = 20.sp,
                            fontWeight = FontWeight.Bold,
                            color = PrimaryBlue,
                            letterSpacing = (-0.5).sp
                        )
                    }
                }

                HorizontalDivider(
                    color = BorderSlate,
                    modifier = Modifier.padding(vertical = 12.dp)
                )

                // Navigation Items
                doctorNavItems.forEach { item ->
                    val isSelected = currentRoute == item.route

                    Surface(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(vertical = 2.dp)
                            .clip(RoundedCornerShape(12.dp))
                            .clickable {
                                onNavigate(item.route)
                                onCloseDrawer()
                            },
                        color = if (isSelected) PrimaryLight else SurfaceWhite
                    ) {
                        Row(
                            modifier = Modifier.padding(horizontal = 14.dp, vertical = 11.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(14.dp)
                        ) {
                            Icon(
                                imageVector = item.icon,
                                contentDescription = item.label,
                                tint = if (isSelected) PrimaryBlue else SecondarySlate,
                                modifier = Modifier.size(20.dp)
                            )
                            Text(
                                text = item.label,
                                fontSize = 14.sp,
                                fontWeight = if (isSelected) FontWeight.SemiBold else FontWeight.Medium,
                                color = if (isSelected) PrimaryBlue else SecondarySlate
                            )
                        }
                    }
                }
            }

            // Bottom Profile & Logout Footer
            Column {
                HorizontalDivider(
                    color = BorderSlate,
                    modifier = Modifier.padding(vertical = 12.dp)
                )

                // Doctor Profile Preview
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = 8.dp, vertical = 6.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    Box(
                        modifier = Modifier
                            .size(40.dp)
                            .clip(CircleShape)
                            .background(PrimaryLight),
                        contentAlignment = Alignment.Center
                    ) {
                        Text(
                            text = initials,
                            color = PrimaryBlue,
                            fontWeight = FontWeight.Bold,
                            fontSize = 14.sp
                        )
                    }

                    Column(modifier = Modifier.weight(1f)) {
                        Text(
                            text = if (doctorName.startsWith("Dr.")) doctorName else "Dr. $doctorName",
                            fontSize = 14.sp,
                            fontWeight = FontWeight.Bold,
                            color = TextDark
                        )
                        Text(
                            text = doctorSpecialty,
                            fontSize = 11.sp,
                            color = TextMuted,
                            fontWeight = FontWeight.Medium
                        )
                    }
                }

                Spacer(modifier = Modifier.height(6.dp))

                // Logout Button
                Surface(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(12.dp))
                        .clickable {
                            onLogout()
                            onCloseDrawer()
                        },
                    color = DangerBg
                ) {
                    Row(
                        modifier = Modifier.padding(horizontal = 14.dp, vertical = 10.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(12.dp)
                    ) {
                        Icon(
                            imageVector = Icons.AutoMirrored.Filled.Logout,
                            contentDescription = "Logout",
                            tint = DangerRed,
                            modifier = Modifier.size(18.dp)
                        )
                        Text(
                            text = "Logout",
                            fontSize = 14.sp,
                            fontWeight = FontWeight.SemiBold,
                            color = DangerRed
                        )
                    }
                }
            }
        }
    }
}
