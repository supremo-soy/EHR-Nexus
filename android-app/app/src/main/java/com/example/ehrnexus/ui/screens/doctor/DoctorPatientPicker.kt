package com.example.ehrnexus.ui.screens.doctor

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import com.example.ehrnexus.data.api.RetrofitClient
import com.example.ehrnexus.data.model.Patient
import com.example.ehrnexus.ui.state.DoctorDirectoryState

@Composable internal fun DoctorPatientPicker(tag:String,onSelect:(Patient)->Unit,onDismiss:()->Unit) {
    val store=doctorStore()?:return;val context=LocalContext.current
    val model=doctorModel(store,"patient-selector:$tag"){DoctorDirectoryState(store,RetrofitClient.getInstance(context).getApiService())}
    if(!model.current())return
    val page by model.pager.pages.collectAsState()
    LaunchedEffect(model){model.apply()};DoctorReadLifecycle(model,{model.pause()})
    AlertDialog(onDismissRequest=onDismiss,title={Text("Choose a patient")},text={Column(verticalArrangement=Arrangement.spacedBy(10.dp)) {
        WorkflowField("Name starts with",model.search,100,!page.busy){model.search=it}
        OutlinedButton(onClick={model.apply()},enabled=!page.busy){Text("Search patients")}
        WorkflowStatus(page.busy,page.error)
        LazyColumn(Modifier.fillMaxWidth().heightIn(max=300.dp)) {
            items(page.items,key={it.id}){patient->ListItem(
                headlineContent={Text(patient.displayName)},
                supportingContent={Text(listOfNotNull(patient.mrn?.let {"MRN $it"},patient.dob?.let {"DOB $it"},"Age ${patient.ageDisplay}").joinToString(" | "))},
                modifier=Modifier.fillMaxWidth().heightIn(min=64.dp).clickable(enabled=!page.busy) {onSelect(patient);onDismiss()})}
        }
        if(page.started && !page.busy && page.error==null && page.items.isEmpty())Text("No matching patients.")
        if(page.hasMore || page.error!=null)TextButton(onClick={model.more()},enabled=!page.busy){Text(if(page.error!=null)"Retry patients" else "Load more patients")}
    }},confirmButton={TextButton(onClick=onDismiss){Text("Close")}})
}
