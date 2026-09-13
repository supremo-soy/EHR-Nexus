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
import com.example.ehrnexus.ui.screens.doctor.ConsultationListScreen
import com.example.ehrnexus.ui.screens.doctor.ConsultationScreen
import com.example.ehrnexus.ui.screens.doctor.DoctorDashboardScreen
import com.example.ehrnexus.ui.screens.doctor.PatientListScreen
import com.example.ehrnexus.ui.screens.login.LoginScreen
import com.example.ehrnexus.ui.theme.EhrNexusTheme
import java.net.URLDecoder
import java.net.URLEncoder
import java.nio.charset.StandardCharsets

@Composable
fun EhrNexusApp() {
    val context = LocalContext.current
    val sessionManager = remember { SessionManager(context) }
    val navController = rememberNavController()

    val startDestination = if (sessionManager.isLoggedIn()) "doctor_dashboard" else "login"

    EhrNexusTheme {
        NavHost(
            navController = navController,
            startDestination = startDestination
        ) {
            // 1. Login Screen
            composable("login") {
                LoginScreen(
                    onLoginSuccess = { role ->
                        navController.navigate("doctor_dashboard") {
                            popUpTo("login") { inclusive = true }
                        }
                    }
                )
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
                    onStartConsultation = { patientId, patientName ->
                        val encodedName = URLEncoder.encode(patientName, StandardCharsets.UTF_8.toString())
                        navController.navigate("consultation/$patientId/$encodedName")
                    },
                    onLogout = {
                        navController.navigate("login") {
                            popUpTo("doctor_dashboard") { inclusive = true }
                        }
                    }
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

            // 5. Consultation Workspace Session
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
