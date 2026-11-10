package com.example.ehrnexus.ui.screens.doctor

import android.os.SystemClock
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import com.example.ehrnexus.data.api.*
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.*
import com.example.ehrnexus.ui.components.*
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.launch

class DoctorDashboardCache {
    internal var stats: DashboardStats? = null
    internal var refreshedAt: Long? = null
}

@Composable
fun DoctorDashboardScreen(
    onNavigateToPatients:()->Unit,onNavigateToConsultations:()->Unit,onNavigateToOrders:()->Unit,
    onNavigateToDiagnostics:()->Unit,onNavigateToScheduling:()->Unit,onNavigateToStaff:()->Unit,
    onNavigateToApprovals:()->Unit,onStartConsultation:(String,String,String?)->Unit,
    onOpenPatientChart:(String)->Unit,onOpenWorklistRecord:(String,String,String)->Unit,onLogout:()->Unit,
    cache:DoctorDashboardCache? = null
) {
    val context=LocalContext.current
    val store=remember {SessionManager(context)}
    val scope=rememberCoroutineScope()
    val fallbackCache = remember(store.snapshot().generation) { DoctorDashboardCache() }
    val dashboardCache = cache ?: fallbackCache
    var stats by remember(dashboardCache) {mutableStateOf(dashboardCache.stats)}
    var busy by remember {mutableStateOf(false)}
    var error by remember {mutableStateOf<String?>(null)}
    fun load(force:Boolean = false) {
        if (busy || (!force && dashboardCache.refreshedAt?.let { SystemClock.elapsedRealtime() - it < 60_000L } == true)) return
        busy=true
        val owner=store.getUserId()
        val server=store.serverSnapshot()
        val generation=store.snapshot().generation
        fun current()=store.isLoggedIn() && store.getUserId()==owner && store.serverSnapshot()==server && store.snapshot().generation==generation
        scope.launch {
            try {
                val result=RetrofitClient.getInstance(context).getApiService().getDashboardStats().requiredBody()
                if(current()){
                    dashboardCache.stats=result
                    dashboardCache.refreshedAt=SystemClock.elapsedRealtime()
                    stats=result;error=null
                }
            }catch(cancel:CancellationException){throw cancel}
            catch(failure:Exception){if(current())error=safeFailureMessage(failure,"Your overview could not load. Refresh to try again.")}
            finally {busy=false}
        }
    }
    LaunchedEffect(Unit){load()}
    DoctorReadLifecycle(store,{}, {load()})
    Scaffold(topBar={NativeAppBar("Today",onRefresh={load(force=true)})},
        floatingActionButton={ExtendedFloatingActionButton(onClick=onNavigateToPatients,icon={Icon(Icons.Default.Add,null)},text={Text("New visit")})}) {padding->
        LazyColumn(Modifier.fillMaxSize().padding(padding),contentPadding=PaddingValues(start=20.dp,end=20.dp,bottom=96.dp),verticalArrangement=Arrangement.spacedBy(16.dp)) {
            item {CareWelcome(store.getUserName(),"YOUR CLINICAL WORKSPACE",stats?.clinicDate?.let {"$it | ${stats?.timezone?:"Asia/Manila"}"}?:"Thoughtful care starts here.")}
            item {DoctorHomeHero(onNavigateToScheduling)}
            if(busy)item {LinearProgressIndicator(Modifier.fillMaxWidth())}
            error?.let {message->item {OutlinedCard(Modifier.fillMaxWidth()){Column(Modifier.padding(16.dp)){Text(message,color=MaterialTheme.colorScheme.error);TextButton(onClick={load()}){Text("Retry")}}}}}
            stats?.let {data->
                item {NativeSectionTitle("Clinic at a glance")}
                item {Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(12.dp)) {
                    DoctorMetric("Appointments",data.stats?.appointments?.value,Icons.Default.CalendarToday,0,onNavigateToScheduling,Modifier.weight(1f))
                    DoctorMetric("Draft visits",data.stats?.consultations?.value,Icons.Default.EditNote,1,onNavigateToConsultations,Modifier.weight(1f))
                }}
                item {Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(12.dp)) {
                    DoctorMetric("To review",data.stats?.labResults?.value,Icons.Default.Science,2,onNavigateToDiagnostics,Modifier.weight(1f))
                    DoctorMetric("Active patients",data.stats?.activePatients?.value,Icons.Default.People,0,onNavigateToPatients,Modifier.weight(1f))
                }}
                data.scope?.let {item {Text(it,style=MaterialTheme.typography.bodySmall,color=MaterialTheme.colorScheme.onSurfaceVariant)}}
                item {NativeSectionTitle("Your queue","All visits",onNavigateToConsultations)}
                item {DoctorQueuePanel(onStart=onStartConsultation,onFullQueue=onNavigateToConsultations)}
                if(data.alerts.isNotEmpty())item {NativeSectionTitle("Needs your review","Approvals",onNavigateToApprovals)}
                items(data.alerts.take(4)) {alert->
                    val critical=alert.type=="critical"
                    Card(Modifier.fillMaxWidth(),colors=CardDefaults.cardColors(containerColor=if(critical)MaterialTheme.colorScheme.errorContainer else MaterialTheme.colorScheme.surfaceVariant)) {
                        Column(Modifier.padding(16.dp),verticalArrangement=Arrangement.spacedBy(8.dp)) {
                            Row(horizontalArrangement=Arrangement.spacedBy(12.dp),verticalAlignment=Alignment.CenterVertically){Icon(if(critical)Icons.Default.Warning else Icons.Default.Info,null);Text(alert.title?:"Review item",style=MaterialTheme.typography.titleMedium)}
                            Text(listOfNotNull(alert.patient,alert.message).joinToString(" | "))
                            alert.time?.let {Text(it,style=MaterialTheme.typography.labelMedium)}
                            val patient=alert.patientId;val record=alert.resourceId;val kind=alert.resourceKind
                            if(!patient.isNullOrBlank() && !record.isNullOrBlank() && kind in listOf("document","order"))TextButton(onClick={onOpenWorklistRecord(patient,requireNotNull(kind),record)}){Text("Review record")}
                        }
                    }
                }
                if(data.recentPatients.isNotEmpty()) {
                    item {NativeSectionTitle("Recently viewed","Patients",onNavigateToPatients)}
                    items(data.recentPatients,key={"recent:"+it.id}){patient->NativeMenuRow(patient.name,icon=Icons.Default.Person,onClick={onOpenPatientChart(patient.id)})}
                }
            }
        }
    }
}
