package com.example.ehrnexus.ui.screens.doctor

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

@Composable
fun DoctorDashboardScreen(
    onNavigateToPatients:()->Unit,onNavigateToConsultations:()->Unit,onNavigateToOrders:()->Unit,
    onNavigateToDiagnostics:()->Unit,onNavigateToScheduling:()->Unit,onNavigateToStaff:()->Unit,
    onNavigateToApprovals:()->Unit,onStartConsultation:(String,String,String?)->Unit,
    onOpenPatientChart:(String)->Unit,onOpenWorklistRecord:(String,String,String)->Unit,onLogout:()->Unit
) {
    val context=LocalContext.current
    val store=remember {SessionManager(context)}
    val scope=rememberCoroutineScope()
    var stats by remember {mutableStateOf<DashboardStats?>(null)}
    var busy by remember {mutableStateOf(false)}
    var error by remember {mutableStateOf<String?>(null)}
    fun load() {
        if(busy)return
        busy=true
        val owner=store.getUserId()
        val server=store.serverSnapshot()
        fun current()=store.isLoggedIn() && store.getUserId()==owner && store.serverSnapshot()==server
        scope.launch {
            try {
                val result=RetrofitClient.getInstance(context).getApiService().getDashboardStats().requiredBody()
                if(current()){stats=result;error=null}
            }catch(cancel:CancellationException){throw cancel}
            catch(failure:Exception){if(current())error=safeFailureMessage(failure,"Your overview could not load. Refresh to try again.")}
            finally {busy=false}
        }
    }
    LaunchedEffect(Unit){load()}
    DoctorReadLifecycle(store,{}, {load()})
    Scaffold(topBar={NativeAppBar("Today",onRefresh={load()})},
        floatingActionButton={ExtendedFloatingActionButton(onClick=onNavigateToPatients,icon={Icon(Icons.Default.Add,null)},text={Text("New visit")})}) {padding->
        LazyColumn(Modifier.fillMaxSize().padding(padding),contentPadding=PaddingValues(start=16.dp,end=16.dp,bottom=96.dp),verticalArrangement=Arrangement.spacedBy(12.dp)) {
            item {
                Text("Hello, ${store.getUserName()}",style=MaterialTheme.typography.headlineSmall)
                Text(stats?.clinicDate?.let {"$it | ${stats?.timezone?:"Asia/Manila"}"}?:"Your clinical workspace",style=MaterialTheme.typography.bodyMedium,color=MaterialTheme.colorScheme.onSurfaceVariant)
            }
            if(busy)item {LinearProgressIndicator(Modifier.fillMaxWidth())}
            error?.let {message->item {OutlinedCard(Modifier.fillMaxWidth()){Column(Modifier.padding(16.dp)){Text(message,color=MaterialTheme.colorScheme.error);TextButton(onClick={load()}){Text("Retry")}}}}}
            stats?.let {data->
                item {Card(Modifier.fillMaxWidth(),colors=CardDefaults.cardColors(containerColor=MaterialTheme.colorScheme.primaryContainer)) {
                    Column(Modifier.padding(20.dp),verticalArrangement=Arrangement.spacedBy(8.dp)) {
                        Text("At a glance",style=MaterialTheme.typography.titleMedium)
                        Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(12.dp)) {
                            NativeMetric("Appointments",data.stats?.appointments?.value,onNavigateToScheduling,Modifier.weight(1f))
                            NativeMetric("Draft visits",data.stats?.consultations?.value,onNavigateToConsultations,Modifier.weight(1f))
                        }
                        Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(12.dp)) {
                            NativeMetric("To review",data.stats?.labResults?.value,onNavigateToDiagnostics,Modifier.weight(1f))
                            NativeMetric("Active patients",data.stats?.activePatients?.value,onNavigateToPatients,Modifier.weight(1f))
                        }
                        data.scope?.let {Text(it,style=MaterialTheme.typography.labelMedium)}
                    }
                }}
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

@Composable private fun NativeMetric(label:String,value:String?,onClick:()->Unit,modifier:Modifier) {
    FilledTonalButton(onClick=onClick,modifier=modifier.heightIn(min=88.dp),shape=MaterialTheme.shapes.medium,contentPadding=PaddingValues(12.dp)) {
        Column(Modifier.fillMaxWidth(),verticalArrangement=Arrangement.spacedBy(4.dp)) {
            Text(value?:"--",style=MaterialTheme.typography.headlineMedium)
            Text(label,style=MaterialTheme.typography.labelLarge)
        }
    }
}
