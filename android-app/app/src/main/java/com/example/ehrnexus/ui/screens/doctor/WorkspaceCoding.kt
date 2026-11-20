package com.example.ehrnexus.ui.screens.doctor

import com.example.ehrnexus.ui.theme.Tone

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.ehrnexus.data.model.WorkspaceDraft
import com.example.ehrnexus.ui.state.WorkspaceEditorState

private val referenceCodes = listOf(
    Triple("I10", "Essential (primary) hypertension", "Cardiovascular"),
    Triple("I20.9", "Angina pectoris, unspecified", "Cardiovascular"),
    Triple("I25.10", "Atherosclerotic heart disease of native coronary artery", "Cardiovascular"),
    Triple("I50.9", "Heart failure, unspecified", "Cardiovascular"),
    Triple("I48.91", "Unspecified atrial fibrillation", "Cardiovascular"),
    Triple("E11.9", "Type 2 diabetes mellitus without complications", "Endocrine & Metabolic"),
    Triple("E11.65", "Type 2 diabetes mellitus with hyperglycemia", "Endocrine & Metabolic"),
    Triple("E10.9", "Type 1 diabetes mellitus without complications", "Endocrine & Metabolic"),
    Triple("E78.5", "Hyperlipidemia, unspecified (Dyslipidemia)", "Endocrine & Metabolic"),
    Triple("E03.9", "Hypothyroidism, unspecified", "Endocrine & Metabolic"),
    Triple("E05.90", "Thyrotoxicosis without mentions of crisis (Hyperthyroidism)", "Endocrine & Metabolic"),
    Triple("E66.9", "Obesity, unspecified", "Endocrine & Metabolic"),
    Triple("E79.0", "Hyperuricemia without signs of inflammatory arthritis", "Endocrine & Metabolic"),
    Triple("M10.9", "Gout, unspecified (Acute Gouty Arthritis)", "Endocrine & Metabolic"),
    Triple("J00", "Acute nasopharyngitis (Common Cold)", "Respiratory"),
    Triple("J02.9", "Acute pharyngitis, unspecified (Sore Throat)", "Respiratory"),
    Triple("J06.9", "Acute upper respiratory infection, unspecified (URI)", "Respiratory"),
    Triple("J18.9", "Pneumonia, unspecified organism (CAP)", "Respiratory"),
    Triple("J20.9", "Acute bronchitis, unspecified", "Respiratory"),
    Triple("J45.909", "Unspecified asthma, uncomplicated (Bronchial Asthma)", "Respiratory"),
    Triple("J44.9", "Chronic obstructive pulmonary disease, unspecified (COPD)", "Respiratory"),
    Triple("J30.9", "Allergic rhinitis, unspecified", "Respiratory"),
    Triple("K21.9", "Gastro-esophageal reflux disease without esophagitis (GERD)", "Gastrointestinal"),
    Triple("K29.70", "Gastritis, unspecified, without bleeding (Acute/Chronic Gastritis)", "Gastrointestinal"),
    Triple("K52.9", "Noninfective gastroenteritis and colitis, unspecified", "Gastrointestinal"),
    Triple("K58.9", "Irritable bowel syndrome without diarrhea (IBS)", "Gastrointestinal"),
    Triple("K80.20", "Calculus of gallbladder without cholecystitis (Cholelithiasis)", "Gastrointestinal"),
    Triple("A09", "Infectious gastroenteritis and colitis, unspecified (Acute Gastroenteritis / AGE)", "Infectious"),
    Triple("A90", "Dengue fever [classical dengue]", "Infectious"),
    Triple("U07.1", "COVID-19, virus identified", "Infectious"),
    Triple("B34.9", "Viral infection, unspecified (Viral Syndrome)", "Infectious"),
    Triple("N39.0", "Urinary tract infection, site not specified (Acute Cystitis / UTI)", "Genitourinary"),
    Triple("N20.0", "Calculus of kidney (Nephrolithiasis / Kidney Stones)", "Genitourinary"),
    Triple("N18.9", "Chronic kidney disease, unspecified (CKD)", "Genitourinary"),
    Triple("M54.50", "Low back pain, unspecified (Lumbago)", "Musculoskeletal"),
    Triple("M25.50", "Pain in unspecified joint (Arthralgia)", "Musculoskeletal"),
    Triple("M19.90", "Unspecified osteoarthritis, unspecified site (Degenerative Joint Disease)", "Musculoskeletal"),
    Triple("G43.909", "Migraine, unspecified, not intractable, without status migrainosus", "Neurological & Mental"),
    Triple("G44.209", "Tension-type headache, unspecified", "Neurological & Mental"),
    Triple("R42", "Dizziness and giddiness (Benign Paroxysmal Positional Vertigo / BPPV)", "Neurological & Mental"),
    Triple("F41.9", "Anxiety disorder, unspecified (Generalized Anxiety)", "Neurological & Mental"),
    Triple("R50.9", "Fever, unspecified (Pyrexia of unknown origin)", "General & Symptoms"),
    Triple("R05", "Cough, unspecified", "General & Symptoms"),
    Triple("R10.9", "Abdominal pain, unspecified", "General & Symptoms")
)

private val categories = listOf(
    "All",
    "Cardiovascular",
    "Endocrine & Metabolic",
    "Respiratory",
    "Gastrointestinal",
    "Infectious",
    "Genitourinary",
    "Musculoskeletal",
    "Neurological & Mental",
    "General & Symptoms"
)

private val WebBlue: Color @androidx.compose.runtime.Composable @androidx.compose.runtime.ReadOnlyComposable get() = Tone.accent
private val WebBlueLight: Color @androidx.compose.runtime.Composable @androidx.compose.runtime.ReadOnlyComposable get() = Tone.infoContainer
private val WebEmerald: Color @androidx.compose.runtime.Composable @androidx.compose.runtime.ReadOnlyComposable get() = Tone.success
private val WebEmeraldLight: Color @androidx.compose.runtime.Composable @androidx.compose.runtime.ReadOnlyComposable get() = Tone.successContainer
private val CardBorder: Color @androidx.compose.runtime.Composable @androidx.compose.runtime.ReadOnlyComposable get() = Tone.line

@Composable
internal fun WorkspaceCoding(model: WorkspaceEditorState) {
    var query by remember { mutableStateOf("") }
    var selectedCategory by remember { mutableStateOf("All") }
    var browseExpanded by remember { mutableStateOf(false) }

    val currentDiagnosis = WorkspaceDraft.value(model.form, "finalDiagnosis")
    val currentAssessment = WorkspaceDraft.value(model.form, "assessment")

    val filteredCodes = remember(query, selectedCategory, browseExpanded) {
        if (!browseExpanded && query.isBlank()) {
            emptyList()
        } else {
            referenceCodes.filter { (code, title, cat) ->
                val matchesCategory = selectedCategory == "All" || cat == selectedCategory
                val matchesQuery = query.isBlank() || "$code $title".contains(query, ignoreCase = true)
                matchesCategory && matchesQuery
            }
        }
    }

    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        border = BorderStroke(1.dp, CardBorder)
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                Surface(
                    shape = RoundedCornerShape(8.dp),
                    color = WebBlueLight
                ) {
                    Icon(
                        Icons.Default.Search,
                        contentDescription = null,
                        tint = WebBlue,
                        modifier = Modifier.padding(6.dp).size(20.dp)
                    )
                }
                Column {
                    Text(
                        text = "ICD-10 Diagnostic Coding",
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.Bold
                    )
                    Text(
                        text = "Search reference codes to add to diagnosis or assessment notes.",
                        style = MaterialTheme.typography.bodySmall,
                        color = Tone.muted
                    )
                }
            }

            // Search input field
            OutlinedTextField(
                value = query,
                onValueChange = { query = it },
                enabled = model.editable,
                modifier = Modifier.fillMaxWidth(),
                placeholder = { Text("Search by code or condition name (e.g. I10, diabetes, asthma)") },
                leadingIcon = {
                    Icon(Icons.Default.Search, contentDescription = null, modifier = Modifier.size(18.dp))
                },
                trailingIcon = {
                    if (query.isNotEmpty()) {
                        IconButton(onClick = { query = "" }, modifier = Modifier.size(24.dp)) {
                            Icon(Icons.Default.Close, contentDescription = "Clear", modifier = Modifier.size(16.dp))
                        }
                    }
                },
                singleLine = true,
                shape = RoundedCornerShape(12.dp)
            )

            // Category filter chips
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .horizontalScroll(rememberScrollState()),
                horizontalArrangement = Arrangement.spacedBy(6.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                categories.forEach { cat ->
                    val isSelected = selectedCategory == cat
                    FilterChip(
                        selected = isSelected,
                        onClick = { selectedCategory = cat },
                        label = { Text(cat, fontSize = 12.sp, fontWeight = if (isSelected) FontWeight.Bold else FontWeight.Normal) },
                        colors = FilterChipDefaults.filterChipColors(
                            selectedContainerColor = WebBlueLight,
                            selectedLabelColor = WebBlue
                        ),
                        border = FilterChipDefaults.filterChipBorder(
                            enabled = true,
                            selected = isSelected,
                            borderColor = if (isSelected) WebBlue else CardBorder
                        )
                    )
                }
            }

            // Toggle Browse Button when query is empty
            if (query.isBlank()) {
                OutlinedButton(
                    onClick = { browseExpanded = !browseExpanded },
                    shape = RoundedCornerShape(10.dp),
                    modifier = Modifier.fillMaxWidth(),
                    border = BorderStroke(1.dp, CardBorder)
                ) {
                    Icon(
                        if (browseExpanded) Icons.Default.ExpandLess else Icons.Default.ExpandMore,
                        contentDescription = null,
                        modifier = Modifier.size(18.dp)
                    )
                    Spacer(Modifier.width(6.dp))
                    Text(
                        text = if (browseExpanded) "Hide reference list" else "Browse all ${referenceCodes.size} ICD-10 reference codes",
                        fontSize = 13.sp,
                        fontWeight = FontWeight.SemiBold
                    )
                }
            }

            // Results count
            if (filteredCodes.isNotEmpty()) {
                Text(
                    text = "${filteredCodes.size} codes found",
                    style = MaterialTheme.typography.labelSmall,
                    color = Tone.muted,
                    fontWeight = FontWeight.Medium
                )
            }

            // Codes List
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                filteredCodes.forEach { (code, title, category) ->
                    val isInDiagnosis = currentDiagnosis.contains(code, ignoreCase = true) || currentDiagnosis.contains(title, ignoreCase = true)
                    val isInAssessment = currentAssessment.contains(code, ignoreCase = true)

                    Surface(
                        shape = RoundedCornerShape(12.dp),
                        color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.35f),
                        border = BorderStroke(1.dp, CardBorder),
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Column(
                            modifier = Modifier.padding(12.dp),
                            verticalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.SpaceBetween
                            ) {
                                Row(
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                                    modifier = Modifier.weight(1f)
                                ) {
                                    Surface(
                                        shape = RoundedCornerShape(6.dp),
                                        color = WebBlueLight,
                                        border = BorderStroke(1.dp, WebBlue.copy(alpha = 0.3f))
                                    ) {
                                        Text(
                                            text = code,
                                            fontSize = 12.sp,
                                            fontWeight = FontWeight.Bold,
                                            color = WebBlue,
                                            modifier = Modifier.padding(horizontal = 8.dp, vertical = 2.dp)
                                        )
                                    }
                                    Text(
                                        text = title,
                                        style = MaterialTheme.typography.bodyMedium,
                                        fontWeight = FontWeight.SemiBold,
                                        color = MaterialTheme.colorScheme.onSurface
                                    )
                                }
                            }

                            Text(
                                text = "Category: $category",
                                style = MaterialTheme.typography.labelSmall,
                                color = Tone.muted
                            )

                            // Actions
                            Row(
                                horizontalArrangement = Arrangement.spacedBy(8.dp),
                                modifier = Modifier.fillMaxWidth()
                            ) {
                                OutlinedButton(
                                    onClick = {
                                        model.text("finalDiagnosis", title)
                                    },
                                    enabled = model.editable,
                                    shape = RoundedCornerShape(8.dp),
                                    contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp),
                                    colors = ButtonDefaults.outlinedButtonColors(
                                        containerColor = if (isInDiagnosis) WebEmeraldLight else Color.Transparent
                                    ),
                                    border = BorderStroke(1.dp, if (isInDiagnosis) WebEmerald else CardBorder)
                                ) {
                                    Icon(
                                        if (isInDiagnosis) Icons.Default.Check else Icons.Default.Add,
                                        contentDescription = null,
                                        tint = if (isInDiagnosis) WebEmerald else WebBlue,
                                        modifier = Modifier.size(14.dp)
                                    )
                                    Spacer(Modifier.width(4.dp))
                                    Text(
                                        text = if (isInDiagnosis) "In Diagnosis" else "+ Add to Diagnosis",
                                        fontSize = 12.sp,
                                        fontWeight = FontWeight.SemiBold,
                                        color = if (isInDiagnosis) WebEmerald else WebBlue
                                    )
                                }

                                OutlinedButton(
                                    onClick = {
                                        val existing = WorkspaceDraft.value(model.form, "assessment")
                                        val line = "$title [ICD-10: $code]"
                                        val updated = if (Regex("<[^>]*>").containsMatchIn(existing)) {
                                            "$existing<p>$line</p>"
                                        } else if (existing.isNotBlank()) {
                                            "$existing\n$line"
                                        } else {
                                            line
                                        }
                                        model.text("assessment", updated)
                                    },
                                    enabled = model.editable,
                                    shape = RoundedCornerShape(8.dp),
                                    contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp),
                                    colors = ButtonDefaults.outlinedButtonColors(
                                        containerColor = if (isInAssessment) WebEmeraldLight else Color.Transparent
                                    ),
                                    border = BorderStroke(1.dp, if (isInAssessment) WebEmerald else CardBorder)
                                ) {
                                    Icon(
                                        if (isInAssessment) Icons.Default.Check else Icons.Default.Add,
                                        contentDescription = null,
                                        tint = if (isInAssessment) WebEmerald else WebBlue,
                                        modifier = Modifier.size(14.dp)
                                    )
                                    Spacer(Modifier.width(4.dp))
                                    Text(
                                        text = if (isInAssessment) "In Assessment" else "+ Add to Assessment",
                                        fontSize = 12.sp,
                                        fontWeight = FontWeight.SemiBold,
                                        color = if (isInAssessment) WebEmerald else WebBlue
                                    )
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
