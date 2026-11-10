package com.example.ehrnexus.ui.screens.doctor

import com.example.ehrnexus.ui.components.*
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.*
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.ui.Alignment
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalLifecycleOwner
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowForward
import androidx.compose.material.icons.filled.*
import androidx.compose.material.icons.filled.CalendarToday
import androidx.compose.material.icons.filled.ExpandMore
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneOffset
import androidx.lifecycle.*
import androidx.lifecycle.viewmodel.compose.viewModel
import com.example.ehrnexus.data.api.*
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.*
import com.example.ehrnexus.ui.components.NewPatientDialog
import com.example.ehrnexus.ui.state.*
import com.google.gson.JsonObject

@Composable internal inline fun <reified T:ViewModel> doctorModel(store:SessionManager,tag:String,noinline factory:()->T):T = viewModel(
    key="${store.getUserId()}:${store.getBaseUrl()}:${store.snapshot().generation}:$tag",factory=object:ViewModelProvider.Factory {
        @Suppress("UNCHECKED_CAST") override fun <V:ViewModel> create(modelClass:Class<V>):V=factory() as V
    })
@Composable internal fun doctorStore():SessionManager? {
    val context=LocalContext.current;val store=remember {SessionManager(context)}
    return store.takeIf {it.isLoggedIn() && it.getUserId()!=null && it.getUserRole()=="Doctor"}
}
@Composable internal fun DoctorReadLifecycle(key:Any,pause:()->Unit,resume:()->Unit={}) {
    val owner=LocalLifecycleOwner.current
    val currentPause by rememberUpdatedState(pause);val currentResume by rememberUpdatedState(resume)
    DisposableEffect(key,owner) {
        val observer=LifecycleEventObserver {_,event->if(event==Lifecycle.Event.ON_STOP)currentPause() else if(event==Lifecycle.Event.ON_RESUME)currentResume()}
        owner.lifecycle.addObserver(observer);onDispose {owner.lifecycle.removeObserver(observer);currentPause()}
    }
}
@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable internal fun DoctorChoices(label:String,value:String,choices:List<String>,enabled:Boolean=true,change:(String)->Unit) {
    var open by remember {mutableStateOf(false)}
    Text(label,style=MaterialTheme.typography.titleSmall)
    if(choices.size<=4) {
        FlowRow(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(8.dp)) {
            choices.forEach {option->FilterChip(selected=value==option,onClick={change(option)},enabled=enabled,label={Text(option)})}
        }
    } else {
        OutlinedButton(onClick={open=true},enabled=enabled,modifier=Modifier.fillMaxWidth().heightIn(min=48.dp),shape=androidx.compose.foundation.shape.RoundedCornerShape(14.dp)) {
            Text(value,modifier=Modifier.weight(1f));Icon(Icons.Default.ExpandMore,null)
        }
        if(open)ModalBottomSheet(onDismissRequest={open=false}) {
            LazyColumn(Modifier.fillMaxWidth(),contentPadding=PaddingValues(16.dp)) {
                item {Text(label,style=MaterialTheme.typography.titleLarge,modifier=Modifier.padding(bottom=16.dp))}
                items(choices,key={it}){option->ListItem(headlineContent={Text(option)},leadingContent={RadioButton(selected=value==option,onClick={change(option);open=false},enabled=enabled)},modifier=Modifier.fillMaxWidth().clickable(enabled=enabled){change(option);open=false})}
            }
        }
    }
}
@OptIn(ExperimentalMaterial3Api::class)
@Composable internal fun WorkflowField(label:String,value:String,maximum:Int=2000,enabled:Boolean=true,valid:Boolean=true,numeric:Boolean=false,change:(String)->Unit) {
    val dateField=maximum==10 && label.contains("date",ignoreCase=true) && !numeric
    var calendar by remember {mutableStateOf(false)}
    OutlinedTextField(value,onValueChange={if(it.length<=maximum)change(it)},label={Text(label)},enabled=enabled,isError=!valid,
        supportingText={if(!valid)Text("Review $label.")},keyboardOptions=KeyboardOptions(keyboardType=if(numeric)KeyboardType.Number else KeyboardType.Text),modifier=Modifier.fillMaxWidth(),shape=androidx.compose.foundation.shape.RoundedCornerShape(14.dp),
        trailingIcon=if(dateField){{IconButton(onClick={calendar=true},enabled=enabled){Icon(Icons.Default.CalendarToday,"Choose $label")}}}else null)
    if(calendar) {
        val initial=runCatching {LocalDate.parse(value).atStartOfDay(ZoneOffset.UTC).toInstant().toEpochMilli()}.getOrNull()
        val state=rememberDatePickerState(initialSelectedDateMillis=initial)
        DatePickerDialog(onDismissRequest={calendar=false},confirmButton={TextButton(enabled=state.selectedDateMillis!=null,onClick={
            state.selectedDateMillis?.let {change(Instant.ofEpochMilli(it).atZone(ZoneOffset.UTC).toLocalDate().toString())};calendar=false
        }){Text("Choose date")}},dismissButton={TextButton(onClick={calendar=false}){Text("Cancel")}}){DatePicker(state)}
    }
}
@Composable internal fun WorkflowStatus(busy:Boolean,message:String?) {
    if(busy)LinearProgressIndicator(Modifier.fillMaxWidth())
    message?.let {Text(it,color=MaterialTheme.colorScheme.onSurface)}
}
@Composable internal fun RecordFields(record:JsonObject,keys:List<String>) {
    keys.forEach {key->if(record.has(key) && RecordPresentation.visible(key,record.get(key))){
        Column(Modifier.fillMaxWidth().padding(vertical=6.dp),verticalArrangement=Arrangement.spacedBy(4.dp)) {
            Text(key.replace(Regex("([a-z])([A-Z])"),"$1 $2").replaceFirstChar {it.uppercase()},style=MaterialTheme.typography.labelMedium,color=MaterialTheme.colorScheme.onSurfaceVariant)
            Text(recordDisplayText(record.get(key)),style=MaterialTheme.typography.bodyLarge)
        }
    }}
}
@Composable internal fun SavedRecord(row:JsonObject,initialExpanded:Boolean=false,documentKind:String?=null,signedVisit:Boolean=false) {
    var expanded by remember(row.recordId()){mutableStateOf(initialExpanded)}
    var open by remember(row.recordId()){mutableStateOf(false)}
    DoctorCard(Modifier.fillMaxWidth()) {Column(Modifier.padding(16.dp),verticalArrangement=Arrangement.spacedBy(8.dp)) {
        Row(verticalAlignment=androidx.compose.ui.Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)) {CareIcon(Icons.Default.Assignment,tone=2);Text(row.text("name")?:row.text("type")?:row.text("finalDiagnosis")?:"Saved record",style=MaterialTheme.typography.titleMedium,fontWeight=androidx.compose.ui.text.font.FontWeight.Bold,modifier=Modifier.weight(1f))}
        CareStatus(row.text("status")?:"Status unavailable")
        TextButton(onClick={expanded=!expanded}){Text(if(expanded)"Hide record" else "Read saved record")}
        if(expanded) {
            RecordFields(row,listOf("date","encounterDate","finalizedAt","doctorName","finalizedBy","revision","soap","finalDiagnosis","clinicalSnapshot","addenda",
                "details","medications","dosage","frequency","duration","sig","reconciliationReason","reconciledBy","sourceOrderId","consultationId","orderId","resultId",
                "testName","result","values","observations","verificationStatus","documentStatus","processingState","sourceFilename","sourceChecksum"))
            if(row.recordId()!=null && (documentKind!=null || signedVisit))TextButton(onClick={open=true}){Text(if(signedVisit)"Read full visit / append addendum" else if(documentKind=="order")"Open current order and document" else "Open protected original")}
        }
    }}
    if(open)row.recordId()?.let {id->when {signedVisit->SignedVisitDialog(id){open=false};documentKind=="order"->ClinicalOrderDialog(id){open=false};documentKind=="document"->DiagnosticSourceDialog(id){open=false}}}
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun PatientDirectoryFilterDropdown(
    label: String,
    selectedValue: String,
    options: List<Pair<String, String>>,
    onSelect: (String) -> Unit,
    modifier: Modifier = Modifier
) {
    var expanded by remember { mutableStateOf(false) }
    val currentLabel = options.firstOrNull { it.first == selectedValue }?.second ?: selectedValue

    ExposedDropdownMenuBox(
        expanded = expanded,
        onExpandedChange = { expanded = !expanded },
        modifier = modifier
    ) {
        OutlinedTextField(
            value = currentLabel,
            onValueChange = {},
            readOnly = true,
            label = { Text(label) },
            trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = expanded) },
            modifier = Modifier
                .menuAnchor()
                .fillMaxWidth(),
            shape = RoundedCornerShape(12.dp),
            singleLine = true
        )
        ExposedDropdownMenu(
            expanded = expanded,
            onDismissRequest = { expanded = false }
        ) {
            options.forEach { (key, optLabel) ->
                DropdownMenuItem(
                    text = {
                        Text(
                            text = optLabel,
                            fontWeight = if (key == selectedValue) FontWeight.Bold else FontWeight.Normal,
                            fontSize = 14.sp
                        )
                    },
                    onClick = {
                        onSelect(key)
                        expanded = false
                    },
                    contentPadding = ExposedDropdownMenuDefaults.ItemContentPadding
                )
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable fun PatientListScreen(onBack:()->Unit,onOpenPatient:(String)->Unit) {
    val store=doctorStore()?:return;val context=LocalContext.current
    val model=doctorModel(store,"directory"){DoctorDirectoryState(store,RetrofitClient.getInstance(context).getApiService())}
    if(!model.current())return
    val page by model.pager.pages.collectAsState();var add by remember {mutableStateOf(false)}
    val isFiltered = model.search.isNotBlank() || model.status != "All" || model.gender != "All"
    LaunchedEffect(model){model.start()};DoctorReadLifecycle(model,{model.pause()})
    Scaffold(
        topBar = {
            NativeAppBar(
                title = "",
                onBack = onBack,
                onRefresh = { model.apply() },
                actions = {
                    TextButton(onClick = { add = true }) {
                        Icon(Icons.Default.PersonAdd, contentDescription = null, modifier = Modifier.size(16.dp))
                        Spacer(Modifier.width(4.dp))
                        Text("Add patient")
                    }
                }
            )
        }
    ) { padding ->
        LazyColumn(
            modifier = Modifier.fillMaxSize().padding(padding),
            contentPadding = PaddingValues(start = 20.dp, end = 20.dp, top = 8.dp, bottom = 48.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            item {
                Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Text(
                        text = "Patient directory",
                        style = MaterialTheme.typography.headlineMedium,
                        fontWeight = FontWeight.Bold
                    )
                    Text(
                        text = "Find registered patients and open their clinical records.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }

            // Search and Filters Card
            item {
                DoctorPanel {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text("Browse patient records", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                        Text(
                            text = if (model.status == "All") "Current directory" else "${model.status} records",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }

                    // Search Input with Clear Button
                    OutlinedTextField(
                        value = model.search,
                        onValueChange = { model.search = it },
                        label = { Text("Patient name prefix") },
                        placeholder = { Text("Type the beginning of a patient's name...") },
                        leadingIcon = { Icon(Icons.Default.Search, contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant) },
                        trailingIcon = {
                            if (model.search.isNotEmpty()) {
                                IconButton(onClick = { model.search = ""; model.apply() }) {
                                    Icon(Icons.Default.Clear, contentDescription = "Clear search")
                                }
                            }
                        },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp)
                    )

                    // Status Filter Dropdown
                    PatientDirectoryFilterDropdown(
                        label = "Patient status",
                        selectedValue = model.status,
                        options = listOf(
                            "All" to "Current directory",
                            "Active" to "Active",
                            "Critical" to "Critical",
                            "Inactive" to "Inactive"
                        ),
                        onSelect = { model.status = it }
                    )

                    // Gender Filter Dropdown
                    PatientDirectoryFilterDropdown(
                        label = "Patient gender",
                        selectedValue = model.gender,
                        options = listOf(
                            "All" to "All genders",
                            "Male" to "Male",
                            "Female" to "Female",
                            "Other" to "Other"
                        ),
                        onSelect = { model.gender = it }
                    )

                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Button(
                            onClick = { model.apply() },
                            enabled = !page.busy && !model.busy,
                            shape = RoundedCornerShape(10.dp)
                        ) {
                            Text("Apply search")
                        }
                        if (isFiltered) {
                            TextButton(onClick = { model.clearFilters() }) {
                                Text("Clear filters", color = MaterialTheme.colorScheme.primary)
                            }
                        }
                    }

                    Text(
                        text = "Name search includes later pages. Current directory excludes inactive records.",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }

            // Results summary and Status
            item {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text(
                        text = "${page.loadedCount} matching records loaded${if (page.hasMore) " · more available" else ""}",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }

            if (page.busy || model.busy) {
                item { LinearProgressIndicator(modifier = Modifier.fillMaxWidth()) }
            }

            page.error?.let { err ->
                item {
                    OutlinedCard(
                        modifier = Modifier.fillMaxWidth(),
                        colors = CardDefaults.outlinedCardColors(containerColor = MaterialTheme.colorScheme.surface),
                        border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.error.copy(alpha = 0.5f))
                    ) {
                        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Text("Directory unavailable", fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.error)
                            Text(err, style = MaterialTheme.typography.bodySmall)
                            TextButton(onClick = { model.apply() }) { Text("Reload directory") }
                        }
                    }
                }
            }

            if (page.started && page.items.isEmpty() && !page.hasMore && page.error == null && !page.busy) {
                item {
                    DoctorPanel {
                        Column(
                            modifier = Modifier.fillMaxWidth().padding(24.dp),
                            horizontalAlignment = Alignment.CenterHorizontally,
                            verticalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            Icon(Icons.Default.People, contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.size(36.dp))
                            Text(if (isFiltered) "No matching patients" else "No patient records yet", fontWeight = FontWeight.Bold)
                            Text(
                                text = if (isFiltered) "Try the beginning of a full name or adjust the filters." else "Add a patient to begin building your directory.",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                            if (isFiltered) {
                                OutlinedButton(onClick = { model.clearFilters() }, modifier = Modifier.padding(top = 8.dp)) {
                                    Text("Reset directory filters")
                                }
                            }
                        }
                    }
                }
            }

            // Patient cards
            items(page.items, key = { requireNotNull(it.id) }) { patient ->
                PatientDirectoryItemCard(
                    patient = patient,
                    savingStatus = model.savingId == patient.id,
                    onStatusChange = { nextStatus ->
                        model.updateStatus(patient, nextStatus) { success, msg ->
                            if (!success && msg != null) {
                                android.widget.Toast.makeText(context, msg, android.widget.Toast.LENGTH_SHORT).show()
                            }
                        }
                    },
                    onOpenChart = { onOpenPatient(requireNotNull(patient.id)) }
                )
            }

            if (page.hasMore || page.error != null) {
                item {
                    OutlinedButton(
                        onClick = { model.more() },
                        enabled = !page.busy && !model.busy,
                        modifier = Modifier.fillMaxWidth().heightIn(min = 44.dp),
                        shape = RoundedCornerShape(12.dp)
                    ) {
                        Text(if (page.error != null) "Retry page" else "Load more records")
                    }
                }
            }
        }
    }
    if (add) NewPatientDialog(onDismiss = { add = false }, onPatientCreated = { add = false; model.apply() })
}

@Composable
private fun PatientDirectoryItemCard(
    patient: Patient,
    savingStatus: Boolean,
    onStatusChange: (String) -> Unit,
    onOpenChart: () -> Unit
) {
    val initials = patient.displayName
        .split(" ")
        .filter { it.isNotBlank() }
        .take(2)
        .map { it.first() }
        .joinToString("")
        .uppercase()
        .ifBlank { "PT" }

    val activeProblems = patient.activeProblems?.filter { it.isNotBlank() } ?: emptyList()
    val isSaving = savingStatus

    DoctorCard {
        Column(
            modifier = Modifier.fillMaxWidth().padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            // Identity Row
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.Top,
                horizontalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                Box(
                    modifier = Modifier
                        .size(44.dp)
                        .clip(RoundedCornerShape(12.dp))
                        .background(MaterialTheme.colorScheme.primaryContainer),
                    contentAlignment = Alignment.Center
                ) {
                    Text(
                        text = initials,
                        color = MaterialTheme.colorScheme.onPrimaryContainer,
                        fontWeight = FontWeight.Bold,
                        fontSize = 15.sp
                    )
                }
                Column(modifier = Modifier.weight(1f)) {
                    Text(
                        text = patient.displayName,
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.Bold
                    )
                    patient.mrn?.takeIf { it.isNotBlank() }?.let { mrn ->
                        Text("MRN: $mrn", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    if (activeProblems.isNotEmpty()) {
                        Row(
                            modifier = Modifier.padding(top = 4.dp),
                            horizontalArrangement = Arrangement.spacedBy(4.dp)
                        ) {
                            activeProblems.take(2).forEach { problem ->
                                Surface(
                                    shape = RoundedCornerShape(6.dp),
                                    border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
                                    color = MaterialTheme.colorScheme.surface
                                ) {
                                    Text(
                                        text = problem,
                                        fontSize = 10.sp,
                                        maxLines = 1,
                                        modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp)
                                    )
                                }
                            }
                            if (activeProblems.size > 2) {
                                Text(
                                    text = "+${activeProblems.size - 2} more",
                                    fontSize = 10.sp,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                    modifier = Modifier.align(Alignment.CenterVertically)
                                )
                            }
                        }
                    }
                }
            }

            // Demographics & Contact Details
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                Column(modifier = Modifier.weight(1f)) {
                    Text(
                        text = "Demographics",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        fontWeight = FontWeight.SemiBold
                    )
                    Text(
                        text = "${patient.ageDisplay} · ${patient.gender ?: "Not recorded"}",
                        style = MaterialTheme.typography.bodySmall
                    )
                    patient.dob?.takeIf { it.isNotBlank() }?.let {
                        Text("DOB: $it", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
                Column(modifier = Modifier.weight(1f)) {
                    Text(
                        text = "Contact",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        fontWeight = FontWeight.SemiBold
                    )
                    Text(
                        text = patient.contactNumber ?: "No phone",
                        style = MaterialTheme.typography.bodySmall
                    )
                    patient.email?.takeIf { it.isNotBlank() }?.let {
                        Text(it, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 1)
                    }
                }
            }

            patient.lastVisit?.takeIf { it.isNotBlank() }?.let { visit ->
                Text("Last visit: $visit", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }

            HorizontalDivider(
                color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.4f),
                modifier = Modifier.padding(vertical = 2.dp)
            )

            // Status Control and Record Action Row
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(4.dp)
                ) {
                    Text("Status:", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    listOf("Active", "Critical", "Inactive").forEach { statusChoice ->
                        val currentStatus = patient.status ?: "Active"
                        val isSelected = currentStatus.equals(statusChoice, ignoreCase = true)
                        Surface(
                            modifier = Modifier
                                .clip(RoundedCornerShape(6.dp))
                                .clickable(enabled = !isSaving) {
                                    if (!isSelected) onStatusChange(statusChoice)
                                },
                            shape = RoundedCornerShape(6.dp),
                            color = if (isSelected) MaterialTheme.colorScheme.primaryContainer else MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f)
                        ) {
                            Text(
                                text = statusChoice,
                                fontSize = 10.sp,
                                fontWeight = if (isSelected) FontWeight.Bold else FontWeight.Normal,
                                color = if (isSelected) MaterialTheme.colorScheme.onPrimaryContainer else MaterialTheme.colorScheme.onSurfaceVariant,
                                modifier = Modifier.padding(horizontal = 6.dp, vertical = 3.dp)
                            )
                        }
                    }
                    if (isSaving) {
                        Spacer(Modifier.width(4.dp))
                        CircularProgressIndicator(modifier = Modifier.size(12.dp), strokeWidth = 2.dp)
                    }
                }

                FilledTonalButton(
                    onClick = onOpenChart,
                    shape = RoundedCornerShape(10.dp),
                    contentPadding = PaddingValues(horizontal = 10.dp, vertical = 6.dp)
                ) {
                    Icon(Icons.Default.Description, contentDescription = null, modifier = Modifier.size(14.dp))
                    Spacer(Modifier.width(4.dp))
                    Text("Open record", fontSize = 12.sp, fontWeight = FontWeight.Bold)
                }
            }
        }
    }
}

@Composable fun DoctorQueuePanel(
    onStart:(String,String,String?)->Unit,
    onFullQueue:(()->Unit)?=null,
    onOpenPatientChart:((String)->Unit)?=null
) {
    val store=doctorStore()?:return;val context=LocalContext.current
    val preview=onFullQueue!=null
    val model=doctorModel(store,if(preview)"clinical-queue-preview" else "clinical-queue"){
        DoctorQueueState(store,RetrofitClient.getInstance(context).getApiService(),if(preview)5 else 50)
    }
    if(!model.current())return
    val page by model.pager.pages.collectAsState()
    LaunchedEffect(model){model.refreshIfStale()};DoctorReadLifecycle(model,{model.pause()},{model.refreshIfStale()})
    Column(Modifier.fillMaxWidth(),verticalArrangement=Arrangement.spacedBy(8.dp)) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Column {
                Text("Today's appointments", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                Text(
                    text = model.clinicDay?.let { "$it · Confirmed bookings and requests needing confirmation." } ?: "Schedule and saved notes are loading.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
            TextButton(onClick = { model.refresh() }, enabled = !model.busy && !page.busy) {
                Icon(Icons.Default.Refresh, contentDescription = null, modifier = Modifier.size(14.dp))
                Spacer(Modifier.width(4.dp))
                Text("Refresh")
            }
        }

        WorkflowStatus(page.busy || model.busy, page.error ?: model.message)
        val rows = if (onFullQueue != null) page.items.take(5) else page.items
        LazyColumn(Modifier.heightIn(max = 520.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            items(rows, key = { it.key }) { entry ->
                val appointment = entry.appointment
                val draft = entry.draft
                val allowed = appointment?.canStart == true || draft?.canResume == true
                val notice = listOfNotNull(
                    if (appointment?.needsAssignment == true) "Doctor assignment required" else null,
                    if (appointment?.otherDoctor == true) "Assigned to another doctor" else null
                ).joinToString(" · ").takeIf { it.isNotBlank() }

                DoctorQueueCard(
                    name = appointment?.patientName ?: draft?.patientName ?: "Patient",
                    detail = if (appointment != null) "${appointment.time ?: "Time not recorded"} · ${appointment.type ?: "Consultation"} · ${appointment.status ?: "Status unavailable"}"
                    else draft?.blockedReason?.takeIf { it.isNotBlank() } ?: "Your private saved draft",
                    notice = notice,
                    action = if (draft != null) "Resume consultation" else "Start consultation",
                    enabled = allowed && !model.busy && !page.busy && page.error == null
                ) {
                    model.open(entry, onStart)
                }
            }
        }
        if (page.started && page.items.isEmpty() && !page.hasMore) {
            Text("No open appointments on this page.", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        if (onFullQueue != null) {
            TextButton(onClick = onFullQueue) {
                Text("Open full queue and history")
                Spacer(Modifier.width(4.dp))
                Icon(Icons.AutoMirrored.Filled.ArrowForward, contentDescription = null, modifier = Modifier.size(14.dp))
            }
        } else if (page.hasMore || page.error != null) {
            OutlinedButton(onClick = { model.more() }, enabled = !page.busy) {
                Text(if (page.error != null) "Retry page" else "Load more")
            }
        }
    }
}
