package com.example.ehrnexus.ui.screens.doctor

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import com.example.ehrnexus.data.api.*
import com.example.ehrnexus.data.model.*
import com.example.ehrnexus.ui.state.*

@OptIn(ExperimentalMaterial3Api::class)
@Composable fun ConsultationListScreen(onBack:()->Unit,onStartConsultation:(String,String,String?)->Unit) {
    val store=doctorStore()?:return;val context=LocalContext.current
    val history=doctorModel(store,"history"){DoctorHistoryState(store,RetrofitClient.getInstance(context).getApiService())}
    if(!history.current())return
    var tab by rememberSaveable {mutableStateOf("Queue")}
    val page by history.pager.pages.collectAsState()
    LaunchedEffect(tab){if(tab=="History")history.start()};DoctorReadLifecycle(history,{history.pause()})
    Scaffold(topBar={TopAppBar(title={Text("Consultations")},navigationIcon={TextButton(onClick=onBack){Text("Back")}})}) {padding->
        LazyColumn(Modifier.fillMaxSize().padding(padding).padding(16.dp),verticalArrangement=Arrangement.spacedBy(12.dp)) {
            item {DoctorChoices("Workspace",tab,listOf("Queue","History")){tab=it}}
            if(tab=="Queue")item {DoctorQueuePanel(onStartConsultation)}
            else {
                item {
                    WorkflowField("From date (YYYY-MM-DD, optional)",history.start,10,valid=history.validRange()){history.start=it}
                    WorkflowField("To date (YYYY-MM-DD, optional)",history.end,10,valid=history.validRange()){history.end=it}
                    Button(onClick={history.apply()},enabled=history.validRange()){Text("Apply dates / refresh")}
                    Text("${page.loadedCount} visits loaded");WorkflowStatus(page.busy || history.busy,page.error?:history.message)
                    if(page.started && page.items.isEmpty() && !page.hasMore)Text("No visits returned for this date range.")
                }
                items(page.items,key={requireNotNull(it.recordId())}) {row->
                    SavedRecord(row)
                    TextButton(onClick={history.open(requireNotNull(row.recordId()))},enabled=!history.busy){Text("Read full saved visit")}
                }
                if(page.hasMore || page.error!=null)item {OutlinedButton(onClick={history.more()},enabled=!page.busy){Text(if(page.error!=null)"Retry page" else "Load more")}}
            }
        }
    }
    history.detail?.getAsJsonObject("consultation")?.recordId()?.let {id->SignedVisitDialog(id){history.dismiss()}}
}
