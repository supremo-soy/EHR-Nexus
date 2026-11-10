package com.example.ehrnexus.ui

import androidx.compose.runtime.CompositionLocalProvider
import com.example.ehrnexus.data.model.NativeNavigation
import com.example.ehrnexus.ui.components.NativeBottomBar
import com.example.ehrnexus.ui.components.NativeMoreScreen
import com.example.ehrnexus.ui.components.LocalNativeTab
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.foundation.layout.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.Alignment
import com.example.ehrnexus.ui.components.NativeReadFeedback
import androidx.compose.ui.unit.dp
import androidx.compose.material3.Text
import androidx.compose.material3.MaterialTheme
import com.example.ehrnexus.data.api.ApiReadStatus
import com.example.ehrnexus.data.api.SessionLogout
import com.example.ehrnexus.data.api.ApplicationSessionAttention
import com.example.ehrnexus.data.api.WebFeature
import com.example.ehrnexus.ui.components.WebHandoffCard
import androidx.compose.runtime.remember
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.setValue
import kotlinx.coroutines.launch
import kotlinx.coroutines.delay
import kotlinx.coroutines.CancellationException
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.repeatOnLifecycle
import android.os.SystemClock
import android.widget.Toast
import com.example.ehrnexus.data.api.RetrofitClient
import com.example.ehrnexus.data.api.requiredBody
import androidx.compose.ui.platform.LocalContext
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.background
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material3.TextButton
import com.example.ehrnexus.data.api.NativeAppearance
import com.example.ehrnexus.data.api.confirmed
import com.example.ehrnexus.data.api.checkedPage
import com.example.ehrnexus.ui.screens.account.AccountScreen
import com.example.ehrnexus.ui.screens.account.NotificationsScreen
import com.example.ehrnexus.ui.screens.account.ReauthenticationDialog
import androidx.navigation.navArgument
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.ui.screens.doctor.ClinicalOrdersScreen
import com.example.ehrnexus.ui.screens.doctor.ConsultationListScreen
import com.example.ehrnexus.ui.screens.doctor.ConsultationScreen
import com.example.ehrnexus.ui.screens.doctor.DiagnosticsScreen
import com.example.ehrnexus.ui.screens.doctor.DoctorDashboardScreen
import com.example.ehrnexus.ui.screens.doctor.DoctorDashboardCache
import com.example.ehrnexus.ui.screens.doctor.PatientListScreen
import com.example.ehrnexus.ui.screens.doctor.DoctorChartScreen
import com.example.ehrnexus.ui.screens.doctor.SchedulingScreen
import com.example.ehrnexus.ui.screens.doctor.DocumentApprovalsScreen
import com.example.ehrnexus.ui.screens.doctor.StaffManagementScreen
import com.example.ehrnexus.ui.screens.login.LoginScreen
import com.example.ehrnexus.ui.screens.patient.PatientCareScreen
import com.example.ehrnexus.ui.screens.patient.PatientAppointmentsScreen
import com.example.ehrnexus.ui.screens.patient.PatientDashboardScreen
import com.example.ehrnexus.ui.screens.patient.PatientHistoryScreen
import com.example.ehrnexus.ui.screens.patient.PatientMedicationsScreen
import com.example.ehrnexus.ui.theme.EhrNexusTheme
import java.net.URLDecoder
import java.net.URLEncoder
import java.nio.charset.StandardCharsets

@Composable
fun EhrNexusApp() {
    val context = LocalContext.current
    val sessionManager = remember { SessionManager(context) }
    val navController = rememberNavController()
    val entry by navController.currentBackStackEntryAsState()
    val currentRoute=entry?.destination?.route
    var reauthenticate by remember { mutableStateOf(false) }
    val generation = sessionManager.snapshot().generation
    val signedIn = currentRoute != null && currentRoute != "login" && sessionManager.isLoggedIn()
    val notificationPanelOpen by rememberUpdatedState(currentRoute == "notifications")
    var unread by remember(generation, signedIn) { mutableStateOf<Int?>(null) }
    var latestNotification by remember(generation, signedIn) { mutableStateOf<String?>(null) }
    var lastBadgeCheck by remember(generation, signedIn) { mutableStateOf<Long?>(null) }
    val dashboardCache = remember(generation, signedIn) { DoctorDashboardCache() }
    val preferences by NativeAppearance.preferences.collectAsState()

    val scope=rememberCoroutineScope()
    var loggingOut by remember { mutableStateOf(false) }
    val logout = remember { SessionLogout() }
    DisposableEffect(sessionManager) {
        val remove=sessionManager.observeInvalidation { NativeAppearance.reset();ApplicationSessionAttention.reset();reauthenticate=false;ApiReadStatus.reset(sessionManager.snapshot().generation);scope.launch {
            navController.navigate("login") { popUpTo(0) { inclusive=true };launchSingleTop=true }
        } }
        onDispose { remove() }
    }
    // Always start at the Login screen as requested by user
    val startDestination = "login"
    val lifecycle=androidx.compose.ui.platform.LocalLifecycleOwner.current
    LaunchedEffect(lifecycle, generation, signedIn) {
        if (!signedIn || sessionManager.getUserRole() !in listOf("Doctor", "Patient")) return@LaunchedEffect
        lifecycle.lifecycle.repeatOnLifecycle(Lifecycle.State.RESUMED) {
            while (sessionManager.snapshot().generation == generation) {
                val elapsed = lastBadgeCheck?.let { SystemClock.elapsedRealtime() - it } ?: 60_000L
                if (elapsed < 60_000L) delay(60_000L - elapsed)
                if (sessionManager.snapshot().generation != generation) break
                lastBadgeCheck = SystemClock.elapsedRealtime()
                if (notificationPanelOpen) continue
                val anchor = latestNotification
                try {
                    val response = RetrofitClient.getInstance(context).getApiService()
                        .getNotificationPage(pageSize = if (anchor == null) 10 else 50, newerThan = anchor)
                    if (sessionManager.snapshot().generation != generation || notificationPanelOpen || latestNotification != anchor) continue
                    if (anchor != null && response.code() == 400) {
                        latestNotification = null
                        continue
                    }
                    val page = response.requiredBody().checkedPage()
                    if (anchor == null || page.hasMore) unread = page.items.count { !it.read }
                    else if (page.items.isNotEmpty()) {
                        val newItems = page.items.takeWhile { it.id != anchor }
                        unread = ((unread ?: 0) + newItems.count { !it.read }).coerceAtMost(100)
                    }
                    page.items.firstOrNull()?.id?.let { latestNotification = it }
                } catch (cancel: CancellationException) {
                    throw cancel
                } catch (_: Exception) {
                    // Keep the last badge during transient failures.
                }
            }
        }
    }
    DisposableEffect(lifecycle,currentRoute=="login") {
        fun refreshAppearance() {
            if(currentRoute==null || currentRoute=="login" || !sessionManager.isLoggedIn())return
            val generation=sessionManager.snapshot().generation
            scope.launch { runCatching { RetrofitClient.getInstance(context).getApiService().getAccount().requiredBody().checked() }.getOrNull()?.let {
                if(sessionManager.snapshot().generation==generation)NativeAppearance.apply(requireNotNull(it.preferences).checked())
            } }
        }
        refreshAppearance()
        val observer=androidx.lifecycle.LifecycleEventObserver {_,event -> if(event==androidx.lifecycle.Lifecycle.Event.ON_RESUME)refreshAppearance() }
        lifecycle.lifecycle.addObserver(observer)
        onDispose { lifecycle.lifecycle.removeObserver(observer) }
    }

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
            "document_approvals" -> { navController.navigate("document_approvals"){launchSingleTop=true} }
            "staff" -> {
                navController.navigate("staff") {
                    launchSingleTop = true
                }
            }
        }
    }

    fun handleLogout() {
        if(loggingOut)return
        loggingOut=true
        scope.launch {
            try {
                val outcome = logout.run(sessionManager) {
                    val api = RetrofitClient.getInstance(context).getApiService()
                    val current = api.getMobileSessions().requiredBody().checked().firstOrNull { it.current==true }
                    if (current == null) false else {
                        api.revokeMobileSession(current.id).requiredBody().confirmed()
                        true
                    }
                }
                if (outcome?.clearedCurrentAccount == true) {
                    navController.navigate("login") { popUpTo(0) { inclusive=true };launchSingleTop=true }
                    if (!outcome.serverRevoked) Toast.makeText(context,"Signed out locally. Server revocation was not confirmed; review sessions in the web portal.",Toast.LENGTH_LONG).show()
                }
            } finally { loggingOut=false }
        }
    }

    fun handlePatientNavigation(route: String) {
        navController.navigate(route) {
            launchSingleTop = true
        }
    }

    EhrNexusTheme(preferences=if(currentRoute==null || currentRoute=="login")preferences.copy(theme="light")else preferences) {
        val readFailed by ApiReadStatus.failed.collectAsState()
        val sessionAttention by ApplicationSessionAttention.required.collectAsState()
        Box(Modifier.fillMaxSize()) {
        Column(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background)) {
        if(sessionAttention) {
            Text("Your application session needs a new sign-in. Keep this screen open to retain unsaved inputs. The failed action has not been repeated.",color=MaterialTheme.colorScheme.error,modifier=Modifier.padding(12.dp))
            TextButton(onClick={reauthenticate=true}) { Text("Confirm sign-in in this app") }
        }
        // Editors and account forms keep their own guarded Back; tabs are only browsing destinations.
        val role=sessionManager.getUserRole()
        val browsing=currentRoute in NativeNavigation.browsing(role) && sessionManager.isLoggedIn()
        fun primaryNavigate(route:String) {
            val home=NativeNavigation.home(role)?:return
            if(route==currentRoute)return
            navController.navigate(route) {popUpTo(home){inclusive=false};launchSingleTop=true}
        }

        CompositionLocalProvider(LocalNativeTab provides (browsing && NativeNavigation.tabs(role).any {it.route==currentRoute})) {
        NavHost(
            modifier=Modifier.weight(1f).then(if(browsing)Modifier.consumeWindowInsets(WindowInsets.navigationBars.only(WindowInsetsSides.Bottom))else Modifier),
            navController = navController,
            startDestination = startDestination
        ) {
            composable("more") {NativeMoreScreen(role,sessionManager.getUserName(),unread,onNavigate={route->navController.navigate(route){launchSingleTop=true}},onLogout={handleLogout()})}
            composable("account") { AccountScreen(onBack={navController.popBackStack()},onLogout={handleLogout()},onReauthenticate={reauthenticate=true}) }
            composable("notifications") { NotificationsScreen(onBack={navController.popBackStack()},onBadgeSnapshot={count, anchor ->
                unread=count; latestNotification=anchor; lastBadgeCheck=SystemClock.elapsedRealtime()
            },onNavigate={route ->
                val allowed=if(sessionManager.getUserRole()=="Doctor")setOf("scheduling","consultations","orders","diagnostics","staff","document_approvals") else setOf("patient_appointments","patient_medications","patient_history","patient_orders","patient_diagnoses","patient_documents","patient_records")
                if(route in allowed)navController.navigate(route){launchSingleTop=true}
            }) }
            // 1. Login Screen
            composable("login") {
                LoginScreen(
                    onLoginSuccess = { role ->
                        ApplicationSessionAttention.reset()
                        val destination = when(role) { "Patient" -> "patient_dashboard"; "Doctor" -> "doctor_dashboard"; else -> "login" }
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

            composable("patient_medications") {
                PatientMedicationsScreen(onBack = { navController.popBackStack() })
            }

            composable("patient_history") {
                PatientHistoryScreen(onBack = { navController.popBackStack() })
            }

            mapOf("patient_orders" to "Orders","patient_diagnoses" to "Diagnoses","patient_documents" to "Documents","patient_records" to "Requests").forEach {(route,section)->
                composable(route) {PatientCareScreen(section,onBack={navController.popBackStack()})}
            }

            // 2. Doctor Dashboard
            composable("doctor_dashboard") {
                DoctorDashboardScreen(
                    cache = dashboardCache,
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
                    onNavigateToApprovals = {navController.navigate("document_approvals")},
                    onNavigateToStaff = {
                        navController.navigate("staff")
                    },
                    onOpenPatientChart = {patientId->navController.navigate("patient_chart/${android.net.Uri.encode(patientId)}")},
                    onOpenWorklistRecord = {patientId,kind,id->
                        val section=if(kind=="document")"Documents" else "Orders"
                        navController.navigate("patient_chart/${android.net.Uri.encode(patientId)}?section=$section&recordId=${android.net.Uri.encode(id)}")
                    },
                    onStartConsultation = { patientId, patientName, appointmentId ->
                        val encodedName = URLEncoder.encode(patientName, StandardCharsets.UTF_8.toString())
                        navController.navigate("consultation/${android.net.Uri.encode(patientId)}/$encodedName?appointmentId=${android.net.Uri.encode(appointmentId.orEmpty())}")
                    },
                    onLogout = { handleLogout() }
                )
            }

            // 3. Patient List Directory
            composable("patient_list") {
                PatientListScreen(
                    onBack = { navController.popBackStack() },
                    onOpenPatient = {patientId->navController.navigate("patient_chart/${android.net.Uri.encode(patientId)}")}
                )
            }
            composable("patient_chart/{patientId}?section={section}&recordId={recordId}",arguments=listOf(navArgument("patientId"){type=NavType.StringType},navArgument("section"){type=NavType.StringType;defaultValue="Overview"},navArgument("recordId"){type=NavType.StringType;nullable=true;defaultValue=null})) {entry->
                DoctorChartScreen(patientId=entry.arguments?.getString("patientId").orEmpty(),initialSection=entry.arguments?.getString("section")?:"Overview",focusId=entry.arguments?.getString("recordId"),onBack={navController.popBackStack()},onQueue={navController.navigate("consultations"){launchSingleTop=true}},
                    onStartUnscheduled={patientId,patientName,appointmentId->
                        val name=URLEncoder.encode(patientName,StandardCharsets.UTF_8.toString())
                        navController.navigate("consultation/${android.net.Uri.encode(patientId)}/$name?appointmentId=${android.net.Uri.encode(appointmentId.orEmpty())}")
                    })
            }

            // 4. Consultations List (Active Queue & History)
            composable("consultations") {
                ConsultationListScreen(
                    onBack = { navController.popBackStack() },
                    onStartConsultation = { patientId, patientName, appointmentId ->
                        val encodedName = URLEncoder.encode(patientName, StandardCharsets.UTF_8.toString())
                        navController.navigate("consultation/${android.net.Uri.encode(patientId)}/$encodedName?appointmentId=${android.net.Uri.encode(appointmentId.orEmpty())}")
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

            composable("document_approvals") {DocumentApprovalsScreen(onBack={navController.popBackStack()},onReauthenticate={reauthenticate=true})}

            // 8. Staff Management Screen
            composable("staff") {
                StaffManagementScreen(
                    onBack = { navController.popBackStack() },
                    onNavigate = { route -> handleDrawerNavigation(route) },
                    onLogout = { handleLogout() },
                    onReauthenticate = {reauthenticate=true}
                )
            }

            // 7. Consultation Workspace Session
            composable(
                route = "consultation/{patientId}/{patientName}?appointmentId={appointmentId}",
                arguments = listOf(
                    navArgument("patientId") { type = NavType.StringType },
                    navArgument("patientName") { type = NavType.StringType },
                    navArgument("appointmentId") { type = NavType.StringType; nullable = true; defaultValue = null }
                )
            ) { backStackEntry ->
                val patientId = backStackEntry.arguments?.getString("patientId") ?: ""
                val rawName = backStackEntry.arguments?.getString("patientName") ?: "Patient"
                val patientName = URLDecoder.decode(rawName, StandardCharsets.UTF_8.toString())

                ConsultationScreen(
                    appointmentId = backStackEntry.arguments?.getString("appointmentId")?.takeIf { it.isNotBlank() },
                    patientId = patientId,
                    patientName = patientName,
                      onDiagnostics = { navController.navigate("diagnostics") { launchSingleTop=true } },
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
        if(browsing)NativeBottomBar(role,currentRoute,unread,onNavigate={primaryNavigate(it)})
        }
        NativeReadFeedback(readFailed,currentRoute!=null && currentRoute!="login" && sessionManager.isLoggedIn(),
            Modifier.align(Alignment.BottomCenter).navigationBarsPadding().imePadding().padding(12.dp))
        }
        if(reauthenticate)ReauthenticationDialog(onDismiss={reauthenticate=false},onLogout={reauthenticate=false;handleLogout()})
    }
}
