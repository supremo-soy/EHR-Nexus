package com.example.ehrnexus.ui.screens.doctor

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.*
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.ehrnexus.data.api.RetrofitClient
import com.example.ehrnexus.data.model.FeedbackPresentation
import com.example.ehrnexus.data.model.recordId
import com.example.ehrnexus.data.model.text
import com.example.ehrnexus.ui.components.DoctorCard
import com.example.ehrnexus.ui.components.NativeAppBar
import com.example.ehrnexus.ui.state.FeedbackReviewState
import com.google.gson.JsonObject

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun FeedbackReviewScreen(
    onBack: () -> Unit = {},
    onOpenPatientChart: (String) -> Unit = {},
    onReauthenticate: () -> Unit = {}
) {
    val store = doctorStore() ?: return
    val context = LocalContext.current
    val model = doctorModel(store, "feedback-review") {
        FeedbackReviewState(store, RetrofitClient.getInstance(context).getApiService())
    }
    if (!model.current()) return

    LaunchedEffect(model) { model.load() }
    DoctorReadLifecycle(model, { model.pause() }, { model.load() })

    val snackbarHostState = remember { SnackbarHostState() }
    LaunchedEffect(model.successToast) {
        val toast = model.successToast
        if (toast != null) {
            snackbarHostState.showSnackbar(toast)
            model.successToast = null
        }
    }

    val counts = model.counts()
    val filtered = model.filteredList()

    Scaffold(
        topBar = {
            NativeAppBar(
                title = "AI feedback review",
                onBack = onBack,
                actions = {
                    IconButton(
                        onClick = { model.load() },
                        enabled = !model.busy
                    ) {
                        Icon(Icons.Default.Refresh, contentDescription = "Refresh feedback")
                    }
                }
            )
        },
        snackbarHost = { SnackbarHost(snackbarHostState) }
    ) { padding ->
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding),
            contentPadding = PaddingValues(16.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            // Header Card
            item {
                DoctorCard(Modifier.fillMaxWidth()) {
                    Column(
                        Modifier.padding(16.dp),
                        verticalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(10.dp)
                        ) {
                            Box(
                                modifier = Modifier
                                    .size(40.dp)
                                    .clip(RoundedCornerShape(10.dp))
                                    .background(Color(0xFFEDE9FE)),
                                contentAlignment = Alignment.Center
                            ) {
                                Icon(
                                    Icons.Default.RateReview,
                                    contentDescription = null,
                                    tint = Color(0xFF7C3AED),
                                    modifier = Modifier.size(22.dp)
                                )
                            }
                            Column(Modifier.weight(1f)) {
                                Text(
                                    "CLINICAL QUALITY",
                                    fontSize = 11.sp,
                                    fontWeight = FontWeight.Bold,
                                    color = MaterialTheme.colorScheme.primary,
                                    letterSpacing = 1.sp
                                )
                                Text(
                                    "AI feedback review",
                                    style = MaterialTheme.typography.titleMedium,
                                    fontWeight = FontWeight.Bold
                                )
                            }
                        }
                        Text(
                            "Review finding suggestions and document clinical outcomes.",
                            fontSize = 12.sp,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                        WorkflowStatus(model.busy, model.message)
                    }
                }
            }

            // 4 Summary Metric Cards (2x2 grid matching web layout)
            item {
                Column(
                    modifier = Modifier.fillMaxWidth(),
                    verticalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(10.dp)
                    ) {
                        FeedbackMetricCard(
                            label = "Feedback records",
                            count = counts["all"] ?: 0,
                            icon = Icons.Default.FactCheck,
                            iconColor = Color(0xFF2563EB),
                            iconBgColor = Color(0xFFEFF6FF),
                            onClick = { model.tab = "all" },
                            modifier = Modifier.weight(1f)
                        )
                        FeedbackMetricCard(
                            label = "Awaiting review",
                            count = counts["pending"] ?: 0,
                            icon = Icons.Default.Schedule,
                            iconColor = Color(0xFFD97706),
                            iconBgColor = Color(0xFFFEF3C7),
                            onClick = { model.tab = "pending" },
                            modifier = Modifier.weight(1f)
                        )
                    }
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(10.dp)
                    ) {
                        FeedbackMetricCard(
                            label = "Reviewed outcomes",
                            count = counts["reviewed"] ?: 0,
                            icon = Icons.Default.CheckCircle,
                            iconColor = Color(0xFF059669),
                            iconBgColor = Color(0xFFECFDF5),
                            onClick = { model.tab = "reviewed" },
                            modifier = Modifier.weight(1f)
                        )
                        FeedbackMetricCard(
                            label = "Legacy records",
                            count = counts["legacy"] ?: 0,
                            icon = Icons.Default.Description,
                            iconColor = Color(0xFF64748B),
                            iconBgColor = Color(0xFFF1F5F9),
                            onClick = { model.tab = "legacy" },
                            modifier = Modifier.weight(1f)
                        )
                    }
                }
            }

            // Tabs / Filter Chips
            item {
                DoctorCard(Modifier.fillMaxWidth()) {
                    Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .horizontalScroll(rememberScrollState()),
                            horizontalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            val tabs = listOf(
                                "all" to "All feedback",
                                "pending" to "Awaiting review",
                                "reviewed" to "Reviewed",
                                "legacy" to "Legacy records"
                            )
                            tabs.forEach { (key, label) ->
                                val count = counts[key] ?: 0
                                FilterChip(
                                    selected = model.tab == key,
                                    onClick = { model.tab = key },
                                    label = { Text("$label ($count)", fontSize = 12.sp) }
                                )
                            }
                        }

                        // Search Field
                        OutlinedTextField(
                            value = model.search,
                            onValueChange = { model.search = it },
                            placeholder = { Text("Search patient or finding...", fontSize = 13.sp) },
                            leadingIcon = { Icon(Icons.Default.Search, contentDescription = null, modifier = Modifier.size(18.dp)) },
                            trailingIcon = {
                                if (model.search.isNotEmpty()) {
                                    IconButton(onClick = { model.search = "" }) {
                                        Icon(Icons.Default.Clear, contentDescription = "Clear search", modifier = Modifier.size(16.dp))
                                    }
                                }
                            },
                            singleLine = true,
                            modifier = Modifier.fillMaxWidth()
                        )

                        // Action Filter Chips
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .horizontalScroll(rememberScrollState()),
                            horizontalArrangement = Arrangement.spacedBy(6.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Text("Action:", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            listOf(
                                "all" to "All actions",
                                "accepted" to "Accepted",
                                "modified" to "Modified",
                                "rejected" to "Rejected"
                            ).forEach { (key, label) ->
                                FilterChip(
                                    selected = model.actionFilter == key,
                                    onClick = { model.actionFilter = key },
                                    label = { Text(label, fontSize = 11.sp) }
                                )
                            }
                        }
                    }
                }
            }

            // List of Feedback Records
            if (!model.ready && model.busy) {
                item {
                    Box(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(32.dp),
                        contentAlignment = Alignment.Center
                    ) {
                        CircularProgressIndicator(modifier = Modifier.size(32.dp))
                    }
                }
            } else if (model.ready && model.feedbackList.isEmpty()) {
                item {
                    DoctorCard(Modifier.fillMaxWidth()) {
                        Column(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(32.dp),
                            horizontalAlignment = Alignment.CenterHorizontally,
                            verticalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            Icon(Icons.Default.FactCheck, contentDescription = null, modifier = Modifier.size(36.dp), tint = MaterialTheme.colorScheme.primary)
                            Text("No feedback yet", fontWeight = FontWeight.Bold, fontSize = 16.sp)
                            Text("No feedback has been recorded in this scope. Feedback from consultations will appear here.", fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                }
            } else if (model.ready && filtered.isEmpty()) {
                item {
                    DoctorCard(Modifier.fillMaxWidth()) {
                        Column(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(24.dp),
                            horizontalAlignment = Alignment.CenterHorizontally,
                            verticalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            Icon(Icons.Default.SearchOff, contentDescription = null, modifier = Modifier.size(32.dp), tint = MaterialTheme.colorScheme.onSurfaceVariant)
                            Text("No matches found", fontWeight = FontWeight.Bold, fontSize = 15.sp)
                            Text("Try another patient, finding, or filter.", fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            TextButton(onClick = { model.clearFilters() }) {
                                Text("Clear filters")
                            }
                        }
                    }
                }
            } else {
                items(filtered, key = { it.recordId() ?: it.toString() }) { row ->
                    FeedbackItemCard(
                        row = row,
                        onReview = { model.openReview(row) },
                        onOpenPatientChart = onOpenPatientChart
                    )
                }
            }

            // Bottom Policy Note
            item {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = 4.dp, vertical = 8.dp),
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalAlignment = Alignment.Top
                ) {
                    Icon(
                        Icons.Default.Shield,
                        contentDescription = null,
                        modifier = Modifier.size(16.dp),
                        tint = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    Text(
                        "Reviewed outcomes are retained for evaluation. Recording a review does not change the AI model or approve a clinical release.",
                        fontSize = 11.sp,
                        lineHeight = 15.sp,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }
        }
    }

    // Review Outcome Modal Dialog
    if (model.selectedFeedback != null) {
        val selected = model.selectedFeedback!!
        val condition = selected.text("condition") ?: "Finding not recorded"
        val patient = FeedbackPresentation.patientLabel(selected)

        AlertDialog(
            onDismissRequest = { model.dismissReview() },
            title = {
                Text("Review clinical outcome", fontWeight = FontWeight.Bold, fontSize = 18.sp)
            },
            text = {
                Column(
                    modifier = Modifier.fillMaxWidth(),
                    verticalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    // Item context card
                    Column(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clip(RoundedCornerShape(8.dp))
                            .background(MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.4f))
                            .padding(10.dp),
                        verticalArrangement = Arrangement.spacedBy(4.dp)
                    ) {
                        Text(condition, fontWeight = FontWeight.Bold, fontSize = 13.sp)
                        Text(patient, fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        val notes = selected.text("notes")
                        if (!notes.isNullOrBlank()) {
                            Text("Notes: $notes", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }

                    Text(
                        "Check the patient chart, then record the outcome and evidence supporting your review.",
                        fontSize = 11.sp,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )

                    OutlinedTextField(
                        value = model.outcome,
                        onValueChange = { model.outcome = it },
                        label = { Text("Reviewed clinical outcome") },
                        placeholder = { Text("Describe the documented outcome") },
                        enabled = !model.reviewBusy,
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth()
                    )

                    OutlinedTextField(
                        value = model.reason,
                        onValueChange = { model.reason = it },
                        label = { Text("Evidence and review rationale") },
                        placeholder = { Text("Include the findings or follow-up evidence you reviewed...") },
                        supportingText = {
                            if (model.reason.isNotEmpty() && model.reason.trim().length < 10) {
                                Text("At least 10 characters required (${model.reason.trim().length}/10).", color = MaterialTheme.colorScheme.error, fontSize = 11.sp)
                            } else {
                                Text("At least 10 characters.", fontSize = 11.sp)
                            }
                        },
                        isError = model.reason.isNotEmpty() && model.reason.trim().length < 10,
                        enabled = !model.reviewBusy,
                        minLines = 3,
                        maxLines = 5,
                        modifier = Modifier.fillMaxWidth()
                    )

                    model.reviewError?.let { err ->
                        Text(err, color = MaterialTheme.colorScheme.error, fontSize = 12.sp)
                    }

                    if (model.reviewBusy) {
                        LinearProgressIndicator(Modifier.fillMaxWidth())
                    }
                }
            },
            confirmButton = {
                Button(
                    onClick = { model.submitReview() },
                    enabled = !model.reviewBusy && model.outcome.trim().isNotEmpty() && model.reason.trim().length >= 10
                ) {
                    Text(if (model.reviewBusy) "Saving..." else "Save reviewed outcome")
                }
            },
            dismissButton = {
                TextButton(
                    onClick = { model.dismissReview() },
                    enabled = !model.reviewBusy
                ) {
                    Text("Cancel")
                }
            }
        )
    }
}

@Composable
private fun FeedbackMetricCard(
    label: String,
    count: Int,
    icon: ImageVector,
    iconColor: Color,
    iconBgColor: Color,
    onClick: () -> Unit,
    modifier: Modifier = Modifier
) {
    DoctorCard(
        modifier = modifier
            .clip(RoundedCornerShape(16.dp))
            .clickable { onClick() }
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(14.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            Box(
                modifier = Modifier
                    .size(38.dp)
                    .clip(RoundedCornerShape(10.dp))
                    .background(iconBgColor),
                contentAlignment = Alignment.Center
            ) {
                Icon(
                    imageVector = icon,
                    contentDescription = null,
                    tint = iconColor,
                    modifier = Modifier.size(20.dp)
                )
            }
            Column(
                modifier = Modifier.weight(1f),
                verticalArrangement = Arrangement.spacedBy(2.dp)
            ) {
                Text(
                    text = label,
                    fontSize = 11.sp,
                    fontWeight = FontWeight.Medium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    maxLines = 1
                )
                Text(
                    text = count.toString(),
                    fontSize = 20.sp,
                    fontWeight = FontWeight.Bold,
                    color = MaterialTheme.colorScheme.onSurface
                )
            }
        }
    }
}

@Composable
private fun FeedbackItemCard(
    row: JsonObject,
    onReview: () -> Unit,
    onOpenPatientChart: (String) -> Unit
) {
    var expanded by rememberSaveable(row.recordId()) { mutableStateOf(false) }

    val status = FeedbackPresentation.status(row)
    val action = row.text("action").orEmpty().lowercase()
    val condition = row.text("condition") ?: "Finding not recorded"
    val patient = FeedbackPresentation.patientLabel(row)
    val patientId = row.text("patientId")
    val outcome = row.text("outcome")
    val notes = row.text("notes")
    val reviewReason = row.text("reviewReason")
    val dateTime = FeedbackPresentation.feedbackDate(row.text("timestamp"))

    DoctorCard(Modifier.fillMaxWidth()) {
        Column(
            modifier = Modifier.padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            // Action & Date & Status
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    ActionBadge(action)
                    if (dateTime.first.isNotEmpty()) {
                        Text("•", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        Text("${dateTime.first}${if (dateTime.second.isNotEmpty()) " · " + dateTime.second else ""}", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
                StatusBadge(status)
            }

            // Condition Title
            Text(
                text = condition,
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.Bold
            )

            // Patient info
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                Icon(
                    Icons.Default.Person,
                    contentDescription = null,
                    modifier = Modifier.size(15.dp),
                    tint = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Text(patient, fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }

            // Documented outcome (when reviewed)
            if (status == "reviewed" && !outcome.isNullOrBlank()) {
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(8.dp))
                        .background(Color(0xFFECFDF5))
                        .padding(10.dp),
                    verticalArrangement = Arrangement.spacedBy(2.dp)
                ) {
                    Text("Documented outcome", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = Color(0xFF065F46))
                    Text(outcome, fontSize = 12.sp, color = Color(0xFF064E3B))
                }
            }

            // Notes preview
            if (!notes.isNullOrBlank()) {
                Text(
                    text = notes,
                    fontSize = 12.sp,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    maxLines = if (expanded) Int.MAX_VALUE else 2
                )
            }

            // Action row
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                if (!patientId.isNullOrBlank()) {
                    TextButton(
                        onClick = { onOpenPatientChart(patientId) },
                        contentPadding = PaddingValues(horizontal = 4.dp, vertical = 2.dp)
                    ) {
                        Text("Open chart", fontSize = 12.sp)
                        Spacer(Modifier.width(4.dp))
                        Icon(Icons.AutoMirrored.Filled.ArrowForward, contentDescription = null, modifier = Modifier.size(14.dp))
                    }
                } else {
                    Spacer(Modifier.width(1.dp))
                }

                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    if (status == "pending") {
                        Button(
                            onClick = onReview,
                            contentPadding = PaddingValues(horizontal = 12.dp, vertical = 6.dp)
                        ) {
                            Icon(Icons.Default.Edit, contentDescription = null, modifier = Modifier.size(14.dp))
                            Spacer(Modifier.width(4.dp))
                            Text("Review outcome", fontSize = 12.sp)
                        }
                    }

                    TextButton(
                        onClick = { expanded = !expanded },
                        contentPadding = PaddingValues(horizontal = 4.dp, vertical = 2.dp)
                    ) {
                        Text(if (expanded) "Hide details" else "Details", fontSize = 12.sp)
                        Spacer(Modifier.width(2.dp))
                        Icon(
                            if (expanded) Icons.Default.ExpandLess else Icons.Default.ExpandMore,
                            contentDescription = null,
                            modifier = Modifier.size(14.dp)
                        )
                    }
                }
            }

            // Expanded details section
            if (expanded) {
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(8.dp))
                        .background(MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.3f))
                        .padding(10.dp),
                    verticalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    if (status == "legacy") {
                        Text(
                            "This record is not linked to its original analysis. Reconcile it with the source record before using it for evaluation.",
                            fontSize = 11.sp,
                            color = MaterialTheme.colorScheme.error
                        )
                    }

                    if (!reviewReason.isNullOrBlank()) {
                        Text("Review rationale:", fontSize = 11.sp, fontWeight = FontWeight.Bold)
                        Text(reviewReason, fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }

                    val predictionLinked = row.get("predictionLinked")?.takeIf { !it.isJsonNull }?.asBoolean ?: false
                    Text("Analysis source: ${if (predictionLinked) "Linked to original analysis" else "Not linked"}", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

                    val meta = row.getAsJsonObject("metadata")
                    val engine = meta?.text("coreVersion") ?: meta?.text("engineVersion") ?: row.text("engineVersion") ?: "Not recorded"
                    Text("Clinical engine: $engine", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

                    val reviewedAt = row.text("reviewedAt")
                    if (!reviewedAt.isNullOrBlank()) {
                        val reviewDate = FeedbackPresentation.feedbackDate(reviewedAt)
                        Text("Review recorded: ${reviewDate.first} ${reviewDate.second}", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
            }
        }
    }
}

@Composable
private fun ActionBadge(action: String) {
    val (label, color, icon) = when (action) {
        "accepted" -> Triple("Accepted", Color(0xFF059669), Icons.Default.Check)
        "rejected" -> Triple("Rejected", Color(0xFFE11D48), Icons.Default.Close)
        "modified" -> Triple("Modified", Color(0xFF2563EB), Icons.Default.Edit)
        else -> Triple("Action recorded", Color(0xFF64748B), Icons.Default.Info)
    }

    Row(
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(4.dp)
    ) {
        Icon(icon, contentDescription = null, tint = color, modifier = Modifier.size(13.dp))
        Text(label, fontSize = 11.sp, fontWeight = FontWeight.SemiBold, color = color)
    }
}

@Composable
private fun StatusBadge(status: String) {
    val (label, textColor, bgColor) = when (status) {
        "pending" -> Triple("Awaiting review", Color(0xFF92400E), Color(0xFFFEF3C7))
        "reviewed" -> Triple("Reviewed", Color(0xFF065F46), Color(0xFFECFDF5))
        "legacy" -> Triple("Needs reconciliation", Color(0xFF475569), Color(0xFFF1F5F9))
        else -> Triple("Review unavailable", Color(0xFF475569), Color(0xFFF1F5F9))
    }

    Box(
        modifier = Modifier
            .clip(RoundedCornerShape(6.dp))
            .background(bgColor)
            .padding(horizontal = 8.dp, vertical = 3.dp)
    ) {
        Text(label, fontSize = 10.sp, fontWeight = FontWeight.Bold, color = textColor)
    }
}

