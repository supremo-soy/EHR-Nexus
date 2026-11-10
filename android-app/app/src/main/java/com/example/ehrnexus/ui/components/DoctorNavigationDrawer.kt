package com.example.ehrnexus.ui.components

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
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
    DoctorNavItem("document_approvals", "Document Approvals", Icons.Default.FactCheck)
)

@Composable
fun DoctorNavColumnContent(
    currentRoute: String,
    doctorName: String,
    doctorSpecialty: String = "Attending Physician",
    canManageStaff: Boolean = true,
    unreadNotifications: Int? = null,
    onNavigate: (String) -> Unit,
    onSettings: () -> Unit = {},
    onLogout: () -> Unit,
    onCloseDrawer: () -> Unit = {},
    modifier: Modifier = Modifier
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

    val visibleNavItems = if (canManageStaff) {
        doctorNavItems
    } else {
        doctorNavItems.filter { it.route != "staff" }
    }

    Column(
        modifier = modifier
            .fillMaxHeight()
            .padding(horizontal = 16.dp, vertical = 20.dp),
        verticalArrangement = Arrangement.SpaceBetween
    ) {
        Column(
            modifier = Modifier
                .weight(1f)
                .verticalScroll(rememberScrollState())
        ) {
            // Branding Header
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 8.dp, vertical = 12.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(10.dp)
            ) {
                EhrNexusLogo(modifier = Modifier.width(220.dp))
            }

            HorizontalDivider(
                color = BorderSlate,
                modifier = Modifier.padding(vertical = 12.dp)
            )

            // Primary Navigation Items
            visibleNavItems.forEach { item ->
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

            HorizontalDivider(
                color = BorderSlate,
                modifier = Modifier.padding(vertical = 12.dp)
            )

            // Settings / Account
            val isSettingsSelected = currentRoute == "account"
            Surface(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(vertical = 2.dp)
                    .clip(RoundedCornerShape(12.dp))
                    .clickable {
                        onSettings()
                        onCloseDrawer()
                    },
                color = if (isSettingsSelected) PrimaryLight else SurfaceWhite
            ) {
                Row(
                    modifier = Modifier.padding(horizontal = 14.dp, vertical = 11.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(14.dp)
                ) {
                    Icon(
                        imageVector = Icons.Default.Settings,
                        contentDescription = "Settings",
                        tint = if (isSettingsSelected) PrimaryBlue else SecondarySlate,
                        modifier = Modifier.size(20.dp)
                    )
                    Text(
                        text = "Settings",
                        fontSize = 14.sp,
                        fontWeight = if (isSettingsSelected) FontWeight.SemiBold else FontWeight.Medium,
                        color = if (isSettingsSelected) PrimaryBlue else SecondarySlate
                    )
                }
            }
        }

        // Bottom Profile & Logout Footer
        Column {
            HorizontalDivider(
                color = BorderSlate,
                modifier = Modifier.padding(vertical = 12.dp)
            )

            // Doctor Profile Preview (Tapping opens Account / Settings)
            Surface(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(12.dp))
                    .clickable {
                        onSettings()
                        onCloseDrawer()
                    },
                color = SurfaceWhite
            ) {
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

/**
 * Mobile-friendly slide-out drawer for narrow screens.
 */
@Composable
fun DoctorDrawerContent(
    currentRoute: String,
    doctorName: String,
    doctorSpecialty: String = "Attending Physician",
    canManageStaff: Boolean = true,
    unreadNotifications: Int? = null,
    onNavigate: (String) -> Unit,
    onSettings: () -> Unit = {},
    onLogout: () -> Unit,
    onCloseDrawer: () -> Unit = {}
) {
    ModalDrawerSheet(
        drawerContainerColor = SurfaceWhite,
        modifier = Modifier.width(300.dp)
    ) {
        DoctorNavColumnContent(
            currentRoute = currentRoute,
            doctorName = doctorName,
            doctorSpecialty = doctorSpecialty,
            canManageStaff = canManageStaff,
            unreadNotifications = unreadNotifications,
            onNavigate = onNavigate,
            onSettings = onSettings,
            onLogout = onLogout,
            onCloseDrawer = onCloseDrawer
        )
    }
}

/**
 * Permanently anchored left sidebar for wider displays (tablets, desktop, landscape).
 */
@Composable
fun DoctorSidebarContent(
    currentRoute: String,
    doctorName: String,
    doctorSpecialty: String = "Attending Physician",
    canManageStaff: Boolean = true,
    unreadNotifications: Int? = null,
    onNavigate: (String) -> Unit,
    onSettings: () -> Unit = {},
    onLogout: () -> Unit,
    modifier: Modifier = Modifier
) {
    Surface(
        modifier = modifier
            .width(280.dp)
            .fillMaxHeight(),
        color = SurfaceWhite,
        border = androidx.compose.foundation.BorderStroke(1.dp, BorderSlate)
    ) {
        DoctorNavColumnContent(
            currentRoute = currentRoute,
            doctorName = doctorName,
            doctorSpecialty = doctorSpecialty,
            canManageStaff = canManageStaff,
            unreadNotifications = unreadNotifications,
            onNavigate = onNavigate,
            onSettings = onSettings,
            onLogout = onLogout,
            onCloseDrawer = {}
        )
    }
}
