package com.example.ehrnexus.ui

import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.platform.LocalContext
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.ui.screens.doctor.ClinicalOrdersScreen
import com.example.ehrnexus.ui.screens.doctor.ConsultationListScreen
import com.example.ehrnexus.ui.screens.doctor.ConsultationScreen
import com.example.ehrnexus.ui.screens.doctor.DiagnosticsScreen
import com.example.ehrnexus.ui.screens.doctor.DoctorDashboardScreen
import com.example.ehrnexus.ui.screens.doctor.PatientListScreen
import com.example.ehrnexus.ui.screens.doctor.SchedulingScreen
import com.example.ehrnexus.ui.screens.doctor.StaffManagementScreen
import com.example.ehrnexus.ui.screens.login.LoginScreen
import com.example.ehrnexus.ui.screens.patient.PatientAppointmentsScreen
import com.example.ehrnexus.ui.screens.patient.PatientDashboardScreen
import com.example.ehrnexus.ui.screens.patient.PatientDiagnosisScreen
import com.example.ehrnexus.ui.screens.patient.PatientHistoryScreen
import com.example.ehrnexus.ui.screens.patient.PatientMedicationsScreen
import com.example.ehrnexus.ui.screens.patient.PatientOrdersScreen
import com.example.ehrnexus.ui.screens.patient.PatientRecordsScreen
import com.example.ehrnexus.ui.theme.EhrNexusTheme
import java.net.URLDecoder
import java.net.URLEncoder
import java.nio.charset.StandardCharsets

@Composable
fun EhrNexusApp() {
    val context = LocalContext.current
    val sessionManager = remember { SessionManager(context) }
    val navController = rememberNavController()

    // Always start at the Login screen as requested by user
    val startDestination = "login"

    fun handleDrawerNavigation(route: String) {
        when (route) {
            "doctor_dashboard" -> {
                navController.navigate("doctor_dashboard") {
                    popUpTo("doctor_dashboard") { inclusive = false }
                    launchSingleTop = true
                }
            }
            "patient_list" -> {
                navController.navigate("patient_list") {
                    launchSingleTop = true
                }
            }
            "consultations" -> {
                navController.navigate("consultations") {
                    launchSingleTop = true
                }
            }
            "orders" -> {
                navController.navigate("orders") {
                    launchSingleTop = true
                }
            }
            "diagnostics" -> {
                navController.navigate("diagnostics") {
                    launchSingleTop = true
                }
            }
            "scheduling" -> {
                navController.navigate("scheduling") {
                    launchSingleTop = true
                }
            }
            "staff" -> {
                navController.navigate("staff") {
                    launchSingleTop = true
                }
            }
        }
    }

    fun handleLogout() {
        sessionManager.clearSession()
        navController.navigate("login") {
            popUpTo(0) { inclusive = true }
        }
    }

    fun handlePatientNavigation(route: String) {
        navController.navigate(route) {
            launchSingleTop = true
        }
    }

    EhrNexusTheme {
        NavHost(
            navController = navController,
            startDestination = startDestination
        ) {
            // 1. Login Screen
            composable("login") {
                LoginScreen(
                    onLoginSuccess = { role ->
                        val destination = if (role.equals("Patient", ignoreCase = true)) "patient_dashboard" else "doctor_dashboard"
                        navController.navigate(destination) {
                            popUpTo("login") { inclusive = true }
                        }
                    }
                )
            }

            // Patient Portal
            composable("patient_dashboard") {
                PatientDashboardScreen(
                    onNavigate = { route -> handlePatientNavigation(route) },
                    onLogout = { handleLogout() }
                )
            }

            composable("patient_appointments") {
                PatientAppointmentsScreen(onBack = { navController.popBackStack() })
            }

            composable("patient_diagnosis") {
                PatientDiagnosisScreen(onBack = { navController.popBackStack() })
            }

            composable("patient_medications") {
                PatientMedicationsScreen(onBack = { navController.popBackStack() })
            }

            composable("patient_orders") {
                PatientOrdersScreen(onBack = { navController.popBackStack() })
            }

            composable("patient_history") {
                PatientHistoryScreen(onBack = { navController.popBackStack() })
            }

            composable("patient_records") {
                PatientRecordsScreen(onBack = { navController.popBackStack() })
            }

            // 2. Doctor Dashboard
            composable("doctor_dashboard") {
                DoctorDashboardScreen(
                    onNavigateToPatients = {
                        navController.navigate("patient_list")
                    },
                    onNavigateToConsultations = {
                        navController.navigate("consultations")
                    },
                    onNavigateToOrders = {
                        navController.navigate("orders")
                    },
                    onNavigateToDiagnostics = {
                        navController.navigate("diagnostics")
                    },
                    onNavigateToScheduling = {
                        navController.navigate("scheduling")
                    },
                    onNavigateToStaff = {
                        navController.navigate("staff")
                    },
                    onStartConsultation = { patientId, patientName ->
                        val encodedName = URLEncoder.encode(patientName, StandardCharsets.UTF_8.toString())
                        navController.navigate("consultation/$patientId/$encodedName")
                    },
                    onLogout = { handleLogout() }
                )
            }

            // 3. Patient List Directory
            composable("patient_list") {
                PatientListScreen(
                    onBack = { navController.popBackStack() },
                    onStartConsultation = { patientId, patientName ->
                        val encodedName = URLEncoder.encode(patientName, StandardCharsets.UTF_8.toString())
                        navController.navigate("consultation/$patientId/$encodedName")
                    }
                )
            }

            // 4. Consultations List (Active Queue & History)
            composable("consultations") {
                ConsultationListScreen(
                    onBack = { navController.popBackStack() },
                    onStartConsultation = { patientId, patientName ->
                        val encodedName = URLEncoder.encode(patientName, StandardCharsets.UTF_8.toString())
                        navController.navigate("consultation/$patientId/$encodedName")
                    }
                )
            }

            // 5. Clinical Orders Screen
            composable("orders") {
                ClinicalOrdersScreen(
                    onBack = { navController.popBackStack() },
                    onNavigate = { route -> handleDrawerNavigation(route) },
                    onLogout = { handleLogout() }
                )
            }

            // 6. Diagnostics & Laboratory Screen
            composable("diagnostics") {
                DiagnosticsScreen(
                    onBack = { navController.popBackStack() },
                    onNavigate = { route -> handleDrawerNavigation(route) },
                    onLogout = { handleLogout() }
                )
            }

            // 7. Scheduling & Appointments Screen
            composable("scheduling") {
                SchedulingScreen(
                    onBack = { navController.popBackStack() },
                    onNavigate = { route -> handleDrawerNavigation(route) },
                    onLogout = { handleLogout() }
                )
            }

            // 8. Staff Management Screen
            composable("staff") {
                StaffManagementScreen(
                    onBack = { navController.popBackStack() },
                    onNavigate = { route -> handleDrawerNavigation(route) },
                    onLogout = { handleLogout() }
                )
            }

            // 7. Consultation Workspace Session
            composable(
                route = "consultation/{patientId}/{patientName}",
                arguments = listOf(
                    navArgument("patientId") { type = NavType.StringType },
                    navArgument("patientName") { type = NavType.StringType }
                )
            ) { backStackEntry ->
                val patientId = backStackEntry.arguments?.getString("patientId") ?: ""
                val rawName = backStackEntry.arguments?.getString("patientName") ?: "Patient"
                val patientName = URLDecoder.decode(rawName, StandardCharsets.UTF_8.toString())

                ConsultationScreen(
                    patientId = patientId,
                    patientName = patientName,
                    onBack = { navController.popBackStack() },
                    onConsultationComplete = {
                        if (!navController.popBackStack("consultations", inclusive = false)) {
                            navController.popBackStack("doctor_dashboard", inclusive = false)
                        }
                    }
                )
            }
        }
    }
}
