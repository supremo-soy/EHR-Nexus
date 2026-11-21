package com.example.ehrnexus.ui.screens.doctor

import com.example.ehrnexus.ui.theme.Tone

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.ehrnexus.data.model.DoctorDetails
import com.example.ehrnexus.data.model.WorkspaceDraft
import com.example.ehrnexus.data.model.recordDisplayText
import com.example.ehrnexus.ui.components.EhrNexusLogo
import com.google.gson.JsonArray
import com.google.gson.JsonObject

/**
 * Modern, web-parity visual components for Doctor Consultation Workspace.
 * Strict styling mirrors the web portal design: clean healthcare cards,
 * vitals indicators, dot-phrase macro chips, prescription badges, and timeline items.
 */

// Colors aligned with frontend web design
private val WebBlue: Color @androidx.compose.runtime.Composable @androidx.compose.runtime.ReadOnlyComposable get() = Tone.accent
private val WebBlueLight: Color @androidx.compose.runtime.Composable @androidx.compose.runtime.ReadOnlyComposable get() = Tone.infoContainer
private val WebBlueBorder: Color @androidx.compose.runtime.Composable @androidx.compose.runtime.ReadOnlyComposable get() = Tone.infoBorder
private val WebEmerald: Color @androidx.compose.runtime.Composable @androidx.compose.runtime.ReadOnlyComposable get() = Tone.success
private val WebEmeraldLight: Color @androidx.compose.runtime.Composable @androidx.compose.runtime.ReadOnlyComposable get() = Tone.successContainer
private val WebAmber: Color @androidx.compose.runtime.Composable @androidx.compose.runtime.ReadOnlyComposable get() = Tone.muted
private val WebAmberLight: Color @androidx.compose.runtime.Composable @androidx.compose.runtime.ReadOnlyComposable get() = Tone.sunken
private val WebRose: Color @androidx.compose.runtime.Composable @androidx.compose.runtime.ReadOnlyComposable get() = Tone.problem
private val WebRoseLight: Color @androidx.compose.runtime.Composable @androidx.compose.runtime.ReadOnlyComposable get() = Tone.problemContainer
private val SlateText: Color @androidx.compose.runtime.Composable @androidx.compose.runtime.ReadOnlyComposable get() = Tone.ink
private val SlateMuted: Color @androidx.compose.runtime.Composable @androidx.compose.runtime.ReadOnlyComposable get() = Tone.muted
private val CardBorderColor: Color @androidx.compose.runtime.Composable @androidx.compose.runtime.ReadOnlyComposable get() = Tone.line

data class StepInfo(
    val key: String,
    val title: String,
    val subtitle: String,
    val icon: ImageVector,
    val stepIndex: Int
)

val consultationStepsList = listOf(
    StepInfo("Overview", "Overview", "Patient history", Icons.Default.Person, 0),
    StepInfo("Notes", "Notes", "Clinical S&O", Icons.Default.EditNote, 1),
    StepInfo("AI support", "AI Support", "Diagnostic aid", Icons.Default.Psychology, 2),
    StepInfo("Assessment", "Assessment", "Assessment & Plan", Icons.Default.Assignment, 3),
    StepInfo("Rx & labs", "Rx & Labs", "Orders & tests", Icons.Default.Medication, 4),
    StepInfo("Summary", "Summary", "Review consultation", Icons.Default.FactCheck, 5),
    StepInfo("Follow-up", "Follow-up", "Sign & finalize", Icons.Default.EventAvailable, 6)
)

/**
 * 7-step horizontal progress tab bar matching Web WorkspaceNavigation.
 */
@Composable
fun ConsultationStepTabs(
    currentStepKey: String,
    completedSteps: Set<String> = emptySet(),
    onStepClick: (String) -> Unit
) {
    val scrollState = rememberScrollState()
    Surface(
        modifier = Modifier.fillMaxWidth(),
        color = MaterialTheme.colorScheme.surface,
        shadowElevation = 1.dp
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .horizontalScroll(scrollState)
                .padding(horizontal = 12.dp, vertical = 8.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            consultationStepsList.forEach { step ->
                val isCurrent = step.key == currentStepKey
                val isCompleted = completedSteps.contains(step.key)
                
                Surface(
                    shape = RoundedCornerShape(12.dp),
                    color = when {
                        isCurrent -> WebBlue
                        isCompleted -> WebEmeraldLight
                        else -> MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f)
                    },
                    border = BorderStroke(
                        1.dp,
                        when {
                            isCurrent -> WebBlue
                            isCompleted -> WebEmerald.copy(alpha = 0.4f)
                            else -> CardBorderColor
                        }
                    ),
                    modifier = Modifier.clickable { onStepClick(step.key) }
                ) {
                    Row(
                        modifier = Modifier.padding(horizontal = 12.dp, vertical = 8.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(6.dp)
                    ) {
                        Box(
                            modifier = Modifier
                                .size(20.dp)
                                .clip(CircleShape)
                                .background(
                                    when {
                                        isCurrent -> Color.White
                                        isCompleted -> WebEmerald
                                        else -> SlateMuted.copy(alpha = 0.2f)
                                    }
                                ),
                            contentAlignment = Alignment.Center
                        ) {
                            if (isCompleted && !isCurrent) {
                                Icon(
                                    Icons.Default.Check,
                                    contentDescription = "Completed",
                                    tint = Color.White,
                                    modifier = Modifier.size(13.dp)
                                )
                            } else {
                                Text(
                                    text = "${step.stepIndex + 1}",
                                    fontSize = 11.sp,
                                    fontWeight = FontWeight.Bold,
                                    color = if (isCurrent) WebBlue else SlateMuted
                                )
                            }
                        }
                        Text(
                            text = step.title,
                            style = MaterialTheme.typography.labelMedium,
                            fontWeight = if (isCurrent) FontWeight.Bold else FontWeight.Medium,
                            color = when {
                                isCurrent -> Color.White
                                isCompleted -> WebEmerald
                                else -> MaterialTheme.colorScheme.onSurface
                            }
                        )
                    }
                }
            }
        }
    }
}

/**
 * Top patient banner displaying demographics, allergies warning, and draft status.
 */
@Composable
fun ConsultationPatientBanner(
    patient: JsonObject?,
    patientName: String,
    appointmentId: String?,
    savedAt: String?,
    isDirty: Boolean,
    isBusy: Boolean,
    onSaveDraft: () -> Unit
) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        border = BorderStroke(1.dp, CardBorderColor)
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(10.dp),
                    modifier = Modifier.weight(1f)
                ) {
                    Box(
                        modifier = Modifier
                            .size(42.dp)
                            .clip(CircleShape)
                            .background(WebBlueLight),
                        contentAlignment = Alignment.Center
                    ) {
                        Icon(
                            Icons.Default.Person,
                            contentDescription = null,
                            tint = WebBlue,
                            modifier = Modifier.size(24.dp)
                        )
                    }
                    Column {
                        Text(
                            text = patientName,
                            style = MaterialTheme.typography.titleMedium,
                            fontWeight = FontWeight.Bold,
                            color = MaterialTheme.colorScheme.onSurface,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis
                        )
                        Row(
                            horizontalArrangement = Arrangement.spacedBy(8.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            patient?.let { p ->
                                val age = recordDisplayText(p.get("age"))
                                val dob = recordDisplayText(p.get("dob"))
                                if (age.isNotBlank()) {
                                    Text(
                                        text = "$age yrs",
                                        style = MaterialTheme.typography.bodySmall,
                                        color = SlateMuted
                                    )
                                }
                                if (dob.isNotBlank()) {
                                    Text(
                                        text = "DOB: $dob",
                                        style = MaterialTheme.typography.bodySmall,
                                        color = SlateMuted
                                    )
                                }
                            }
                        }
                    }
                }

                // Save draft button
                OutlinedButton(
                    onClick = onSaveDraft,
                    enabled = !isBusy,
                    shape = RoundedCornerShape(10.dp),
                    contentPadding = PaddingValues(horizontal = 12.dp, vertical = 6.dp),
                    colors = ButtonDefaults.outlinedButtonColors(
                        containerColor = if (isDirty) WebBlueLight else MaterialTheme.colorScheme.surface
                    ),
                    border = BorderStroke(1.dp, if (isDirty) WebBlue else CardBorderColor)
                ) {
                    Icon(
                        Icons.Default.Save,
                        contentDescription = null,
                        modifier = Modifier.size(15.dp),
                        tint = if (isDirty) WebBlue else SlateMuted
                    )
                    Spacer(Modifier.width(6.dp))
                    Text(
                        text = if (isBusy) "Saving…" else if (isDirty) "Save Draft" else if (!savedAt.isNullOrBlank()) "Saved $savedAt" else "Saved",
                        fontSize = 12.sp,
                        fontWeight = FontWeight.SemiBold,
                        color = if (isDirty) WebBlue else SlateMuted
                    )
                }
            }

            HorizontalDivider(color = CardBorderColor.copy(alpha = 0.6f))

            // Badges row: Encounter type, Allergies, Draft status
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                // Encounter Type Chip
                Surface(
                    shape = RoundedCornerShape(6.dp),
                    color = if (appointmentId != null) WebBlueLight else MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f),
                    border = BorderStroke(1.dp, if (appointmentId != null) WebBlueBorder else CardBorderColor)
                ) {
                    Text(
                        text = if (appointmentId != null) "Scheduled Encounter" else "Walk-in Encounter",
                        style = MaterialTheme.typography.labelSmall,
                        fontWeight = FontWeight.Medium,
                        color = if (appointmentId != null) WebBlue else SlateMuted,
                        modifier = Modifier.padding(horizontal = 8.dp, vertical = 3.dp)
                    )
                }

                // Allergies Chip
                val allergyText = patient?.let { recordDisplayText(it.get("allergies")) }.orEmpty()
                if (allergyText.isNotBlank() && !allergyText.equals("none-known", ignoreCase = true) && !allergyText.equals("none", ignoreCase = true)) {
                    Surface(
                        shape = RoundedCornerShape(6.dp),
                        color = WebRoseLight,
                        border = BorderStroke(1.dp, WebRose.copy(alpha = 0.3f))
                    ) {
                        Row(
                            modifier = Modifier.padding(horizontal = 8.dp, vertical = 3.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(4.dp)
                        ) {
                            Icon(
                                Icons.Default.Warning,
                                contentDescription = null,
                                tint = WebRose,
                                modifier = Modifier.size(12.dp)
                            )
                            Text(
                                text = "Allergies: $allergyText",
                                style = MaterialTheme.typography.labelSmall,
                                fontWeight = FontWeight.Bold,
                                color = WebRose,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis
                            )
                        }
                    }
                } else {
                    Surface(
                        shape = RoundedCornerShape(6.dp),
                        color = WebEmeraldLight,
                        border = BorderStroke(1.dp, WebEmerald.copy(alpha = 0.3f))
                    ) {
                        Text(
                            text = "No known allergies",
                            style = MaterialTheme.typography.labelSmall,
                            fontWeight = FontWeight.Medium,
                            color = WebEmerald,
                            modifier = Modifier.padding(horizontal = 8.dp, vertical = 3.dp)
                        )
                    }
                }
            }
        }
    }
}

/**
 * Responsive 2-column Vitals Grid matching the web consultation page,
 * including auto-calculated BMI badge with health category.
 */
@Composable
fun VitalsMeasurementGrid(
    bp: String,
    onBpChange: (String) -> Unit,
    hr: String,
    onHrChange: (String) -> Unit,
    temp: String,
    onTempChange: (String) -> Unit,
    tempUnit: String,
    onTempUnitChange: (String) -> Unit,
    weight: String,
    onWeightChange: (String) -> Unit,
    height: String,
    onHeightChange: (String) -> Unit,
    enabled: Boolean
) {
    // Dynamic BMI calculation
    val w = weight.toDoubleOrNull()
    val h = height.toDoubleOrNull()
    val bmi = if (w != null && h != null && h > 0 && w > 0) {
        val hMeters = h / 100.0
        w / (hMeters * hMeters)
    } else null

    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        border = BorderStroke(1.dp, CardBorderColor)
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Text(
                        text = "Vitals & Measurements",
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.Bold
                    )
                }
                
                // BMI Badge
                bmi?.let { value ->
                    val (bmiLabel, bmiColor, bmiBg) = when {
                        value < 18.5 -> Triple("Underweight", WebAmber, WebAmberLight)
                        value < 25.0 -> Triple("Normal", WebEmerald, WebEmeraldLight)
                        value < 30.0 -> Triple("Overweight", WebAmber, WebAmberLight)
                        else -> Triple("Obese", WebRose, WebRoseLight)
                    }
                    Surface(
                        shape = RoundedCornerShape(8.dp),
                        color = bmiBg,
                        border = BorderStroke(1.dp, bmiColor.copy(alpha = 0.4f))
                    ) {
                        Text(
                            text = "BMI: ${"%.1f".format(value)} · $bmiLabel",
                            style = MaterialTheme.typography.labelSmall,
                            fontWeight = FontWeight.Bold,
                            color = bmiColor,
                            modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp)
                        )
                    }
                }
            }

            // Vertically aligned, compact vital measurement inputs
            Column(
                modifier = Modifier.fillMaxWidth(),
                verticalArrangement = Arrangement.spacedBy(10.dp)
            ) {
                // 1. Blood Pressure (mmHg)
                OutlinedTextField(
                    value = bp,
                    onValueChange = onBpChange,
                    enabled = enabled,
                    label = { Text("BP (mmHg)", fontSize = 12.sp) },
                    placeholder = { Text("120/80", fontSize = 13.sp) },
                    singleLine = true,
                    textStyle = MaterialTheme.typography.bodyMedium.copy(fontSize = 14.sp),
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Text),
                    leadingIcon = {
                        Icon(
                            Icons.Default.Favorite,
                            contentDescription = null,
                            tint = Tone.problem,
                            modifier = Modifier.size(16.dp)
                        )
                    },
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(10.dp)
                )

                // 2. Heart Rate (bpm)
                OutlinedTextField(
                    value = hr,
                    onValueChange = onHrChange,
                    enabled = enabled,
                    label = { Text("Heart Rate (bpm)", fontSize = 12.sp) },
                    placeholder = { Text("72", fontSize = 13.sp) },
                    singleLine = true,
                    textStyle = MaterialTheme.typography.bodyMedium.copy(fontSize = 14.sp),
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                    leadingIcon = {
                        Icon(
                            Icons.Default.FavoriteBorder,
                            contentDescription = null,
                            tint = Tone.problem,
                            modifier = Modifier.size(16.dp)
                        )
                    },
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(10.dp)
                )

                // 3. Temperature with Unit Toggle
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(10.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    OutlinedTextField(
                        value = temp,
                        onValueChange = onTempChange,
                        enabled = enabled,
                        label = { Text("Temperature", fontSize = 12.sp) },
                        placeholder = { Text(if (tempUnit == "F") "98.6" else "36.8", fontSize = 13.sp) },
                        singleLine = true,
                        textStyle = MaterialTheme.typography.bodyMedium.copy(fontSize = 14.sp),
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                        leadingIcon = {
                            Icon(
                                Icons.Default.Thermostat,
                                contentDescription = null,
                                tint = Tone.muted,
                                modifier = Modifier.size(16.dp)
                            )
                        },
                        modifier = Modifier.weight(1f),
                        shape = RoundedCornerShape(10.dp)
                    )

                    // Temperature unit toggle (°C / °F)
                    Surface(
                        shape = RoundedCornerShape(10.dp),
                        border = BorderStroke(1.dp, CardBorderColor),
                        color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.4f)
                    ) {
                        Row(
                            modifier = Modifier.padding(2.dp),
                            horizontalArrangement = Arrangement.spacedBy(2.dp)
                        ) {
                            listOf("C" to "°C", "F" to "°F").forEach { (unit, label) ->
                                val isSelected = tempUnit == unit
                                Surface(
                                    shape = RoundedCornerShape(8.dp),
                                    color = if (isSelected) WebBlue else Color.Transparent,
                                    modifier = Modifier.clickable(enabled = enabled) { onTempUnitChange(unit) }
                                ) {
                                    Text(
                                        text = label,
                                        fontSize = 12.sp,
                                        fontWeight = if (isSelected) FontWeight.Bold else FontWeight.Medium,
                                        color = if (isSelected) Color.White else SlateMuted,
                                        modifier = Modifier.padding(horizontal = 10.dp, vertical = 6.dp)
                                    )
                                }
                            }
                        }
                    }
                }

                // 4. Weight (kg)
                OutlinedTextField(
                    value = weight,
                    onValueChange = onWeightChange,
                    enabled = enabled,
                    label = { Text("Weight (kg)", fontSize = 12.sp) },
                    placeholder = { Text("70.0", fontSize = 13.sp) },
                    singleLine = true,
                    textStyle = MaterialTheme.typography.bodyMedium.copy(fontSize = 14.sp),
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                    leadingIcon = {
                        Icon(
                            Icons.Default.Scale,
                            contentDescription = null,
                            tint = Tone.accent,
                            modifier = Modifier.size(16.dp)
                        )
                    },
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(10.dp)
                )

                // 5. Height (cm)
                OutlinedTextField(
                    value = height,
                    onValueChange = onHeightChange,
                    enabled = enabled,
                    label = { Text("Height (cm)", fontSize = 12.sp) },
                    placeholder = { Text("170.0", fontSize = 13.sp) },
                    singleLine = true,
                    textStyle = MaterialTheme.typography.bodyMedium.copy(fontSize = 14.sp),
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                    leadingIcon = {
                        Icon(
                            Icons.Default.Straighten,
                            contentDescription = null,
                            tint = Tone.review,
                            modifier = Modifier.size(16.dp)
                        )
                    },
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(10.dp)
                )
            }
        }
    }
}

/**
 * Dot-phrase macro chips row above clinical notes textareas.
 */
@Composable
fun MacroChipsRow(
    macros: List<String>,
    enabled: Boolean,
    onMacroClick: (String) -> Unit
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .horizontalScroll(rememberScrollState()),
        horizontalArrangement = Arrangement.spacedBy(6.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Text(
            text = "Macros:",
            style = MaterialTheme.typography.labelSmall,
            color = SlateMuted,
            fontWeight = FontWeight.SemiBold
        )
        macros.forEach { macro ->
            Surface(
                shape = RoundedCornerShape(8.dp),
                color = WebBlueLight,
                border = BorderStroke(1.dp, WebBlueBorder),
                modifier = Modifier.clickable(enabled = enabled) { onMacroClick(macro) }
            ) {
                Text(
                    text = macro,
                    style = MaterialTheme.typography.labelSmall,
                    fontWeight = FontWeight.Bold,
                    color = WebBlue,
                    modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp)
                )
            }
        }
    }
}

/**
 * Clinical Note Section Card with letter badge [S], [O], [A], [P], or Final Diagnosis.
 */
@Composable
fun NoteSectionCard(
    badgeLetter: String,
    badgeColor: Color,
    title: String,
    subtitle: String,
    isFinalDiagnosis: Boolean = false,
    content: @Composable ColumnScope.() -> Unit
) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        border = BorderStroke(
            if (isFinalDiagnosis) 2.dp else 1.dp,
            if (isFinalDiagnosis) WebEmerald else CardBorderColor
        )
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                Column(modifier = Modifier.weight(1f)) {
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        Surface(
                            shape = RoundedCornerShape(6.dp),
                            color = badgeColor.copy(alpha = 0.12f),
                            border = BorderStroke(1.dp, badgeColor.copy(alpha = 0.3f))
                        ) {
                            Text(
                                text = badgeLetter,
                                fontSize = 12.sp,
                                fontWeight = FontWeight.Bold,
                                color = badgeColor,
                                modifier = Modifier.padding(horizontal = 8.dp, vertical = 2.dp)
                            )
                        }
                        Text(
                            text = title,
                            style = MaterialTheme.typography.titleMedium,
                            fontWeight = FontWeight.Bold,
                            color = MaterialTheme.colorScheme.onSurface
                        )
                    }
                    if (subtitle.isNotBlank()) {
                        Text(
                            text = subtitle,
                            style = MaterialTheme.typography.bodySmall,
                            color = SlateMuted,
                            modifier = Modifier.padding(top = 2.dp)
                        )
                    }
                }
            }

            content()
        }
    }
}

/**
 * Styled Prescription Card matching web WorkspaceOrders.
 */
@Composable
fun PrescriptionItemCard(
    medName: String,
    dosage: String,
    frequency: String,
    duration: String,
    quantity: String?,
    sig: String?,
    enabled: Boolean,
    onEdit: () -> Unit,
    onDelete: () -> Unit
) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(12.dp),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        border = BorderStroke(1.dp, CardBorderColor)
    ) {
        Column(
            modifier = Modifier.padding(14.dp),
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
                    Box(
                        modifier = Modifier
                            .size(32.dp)
                            .clip(RoundedCornerShape(8.dp))
                            .background(WebBlueLight),
                        contentAlignment = Alignment.Center
                    ) {
                        Icon(
                            Icons.Default.Medication,
                            contentDescription = null,
                            tint = WebBlue,
                            modifier = Modifier.size(18.dp)
                        )
                    }
                    Text(
                        text = medName,
                        style = MaterialTheme.typography.titleSmall,
                        fontWeight = FontWeight.Bold,
                        color = MaterialTheme.colorScheme.onSurface
                    )
                }

                Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                    IconButton(
                        onClick = onEdit,
                        enabled = enabled,
                        modifier = Modifier.size(32.dp)
                    ) {
                        Icon(
                            Icons.Default.Edit,
                            contentDescription = "Edit",
                            tint = WebBlue,
                            modifier = Modifier.size(18.dp)
                        )
                    }
                    IconButton(
                        onClick = onDelete,
                        enabled = enabled,
                        modifier = Modifier.size(32.dp)
                    ) {
                        Icon(
                            Icons.Default.Delete,
                            contentDescription = "Remove",
                            tint = WebRose,
                            modifier = Modifier.size(18.dp)
                        )
                    }
                }
            }

            // Badges row: Dosage, Frequency, Duration, Quantity
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .horizontalScroll(rememberScrollState()),
                horizontalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                if (dosage.isNotBlank()) {
                    OrderSpecBadge(dosage)
                }
                if (frequency.isNotBlank()) {
                    OrderSpecBadge(frequency)
                }
                if (duration.isNotBlank()) {
                    OrderSpecBadge(duration)
                }
                if (!quantity.isNullOrBlank()) {
                    OrderSpecBadge("Qty: $quantity")
                }
            }

            if (!sig.isNullOrBlank()) {
                Text(
                    text = "Sig: $sig",
                    style = MaterialTheme.typography.bodySmall,
                    color = SlateMuted
                )
            }
        }
    }
}

@Composable
private fun OrderSpecBadge(text: String) {
    Surface(
        shape = RoundedCornerShape(6.dp),
        color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f),
        border = BorderStroke(1.dp, CardBorderColor)
    ) {
        Text(
            text = text,
            fontSize = 11.sp,
            fontWeight = FontWeight.Medium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.padding(horizontal = 8.dp, vertical = 3.dp)
        )
    }
}

/**
 * Styled Laboratory Order Card matching web WorkspaceOrders.
 */
@Composable
fun LabOrderItemCard(
    testName: String,
    priority: String,
    enabled: Boolean,
    onEdit: () -> Unit,
    onDelete: () -> Unit
) {
    val isStat = priority.equals("Stat", ignoreCase = true)
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(12.dp),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        border = BorderStroke(1.dp, CardBorderColor)
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(14.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween
        ) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(10.dp),
                modifier = Modifier.weight(1f)
            ) {
                Box(
                    modifier = Modifier
                        .size(36.dp)
                        .clip(RoundedCornerShape(8.dp))
                        .background(if (isStat) WebRoseLight else WebBlueLight),
                    contentAlignment = Alignment.Center
                ) {
                    Icon(
                        Icons.Default.Science,
                        contentDescription = null,
                        tint = if (isStat) WebRose else WebBlue,
                        modifier = Modifier.size(20.dp)
                    )
                }
                Column {
                    Text(
                        text = testName,
                        style = MaterialTheme.typography.titleSmall,
                        fontWeight = FontWeight.Bold,
                        color = MaterialTheme.colorScheme.onSurface
                    )
                    Surface(
                        shape = RoundedCornerShape(6.dp),
                        color = if (isStat) WebRoseLight else WebBlueLight,
                        border = BorderStroke(1.dp, if (isStat) WebRose.copy(alpha = 0.3f) else WebBlueBorder),
                        modifier = Modifier.padding(top = 4.dp)
                    ) {
                        Text(
                            text = if (isStat) "STAT PRIORITY" else "ROUTINE",
                            fontSize = 10.sp,
                            fontWeight = FontWeight.Bold,
                            color = if (isStat) WebRose else WebBlue,
                            modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp)
                        )
                    }
                }
            }

            Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                IconButton(onClick = onEdit, enabled = enabled, modifier = Modifier.size(32.dp)) {
                    Icon(Icons.Default.Edit, "Edit", tint = WebBlue, modifier = Modifier.size(18.dp))
                }
                IconButton(onClick = onDelete, enabled = enabled, modifier = Modifier.size(32.dp)) {
                    Icon(Icons.Default.Delete, "Remove", tint = WebRose, modifier = Modifier.size(18.dp))
                }
            }
        }
    }
}

/**
 * Allergy / drug interaction warning banner matching web.
 */
@Composable
fun ConflictAlertBanner(
    title: String,
    description: String? = null,
    isCritical: Boolean = false
) {
    Surface(
        shape = RoundedCornerShape(12.dp),
        color = if (isCritical) WebRoseLight else WebAmberLight,
        border = BorderStroke(1.dp, if (isCritical) WebRose.copy(alpha = 0.4f) else WebAmber.copy(alpha = 0.4f)),
        modifier = Modifier.fillMaxWidth()
    ) {
        Column(
            modifier = Modifier.padding(12.dp),
            verticalArrangement = Arrangement.spacedBy(4.dp)
        ) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                Icon(
                    Icons.Default.Warning,
                    contentDescription = null,
                    tint = if (isCritical) WebRose else WebAmber,
                    modifier = Modifier.size(18.dp)
                )
                Text(
                    text = title,
                    style = MaterialTheme.typography.titleSmall,
                    fontWeight = FontWeight.Bold,
                    color = if (isCritical) WebRose else WebAmber,
                    modifier = Modifier.weight(1f)
                )
                Surface(
                    shape = RoundedCornerShape(4.dp),
                    color = if (isCritical) WebRose else WebAmber
                ) {
                    Text(
                        text = if (isCritical) "CRITICAL" else "WARNING",
                        fontSize = 10.sp,
                        fontWeight = FontWeight.Bold,
                        color = Color.White,
                        modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp)
                    )
                }
            }
            if (!description.isNullOrBlank()) {
                Text(
                    text = description,
                    style = MaterialTheme.typography.bodySmall,
                    color = if (isCritical) Tone.problem else Tone.ink
                )
            }
        }
    }
}

/**
 * Review card for Step 6 (Summary) with jump to edit button.
 */
@Composable
fun SummarySectionCard(
    title: String,
    icon: ImageVector? = null,
    onEdit: () -> Unit,
    content: @Composable ColumnScope.() -> Unit
) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        border = BorderStroke(1.dp, CardBorderColor)
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    if (icon != null) {
                        Icon(
                            icon,
                            contentDescription = null,
                            tint = WebBlue,
                            modifier = Modifier.size(20.dp)
                        )
                    }
                    Text(
                        text = title,
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.Bold
                    )
                }
                TextButton(
                    onClick = onEdit,
                    shape = RoundedCornerShape(8.dp),
                    colors = ButtonDefaults.textButtonColors(contentColor = WebBlue)
                ) {
                    Icon(Icons.Default.Edit, contentDescription = null, modifier = Modifier.size(14.dp))
                    Spacer(Modifier.width(4.dp))
                    Text("Edit", fontSize = 12.sp, fontWeight = FontWeight.Bold)
                }
            }
            HorizontalDivider(color = CardBorderColor.copy(alpha = 0.5f))
            content()
        }
    }
}

/**
 * Sticky Bottom Navigation Footer bar.
 */
@Composable
fun ConsultationNavigationFooter(
    onBack: (() -> Unit)?,
    backLabel: String = "Back",
    onSaveDraft: (() -> Unit)? = null,
    onContinue: (() -> Unit)?,
    continueLabel: String = "Continue",
    continueEnabled: Boolean = true,
    isFinalStep: Boolean = false,
    isBusy: Boolean = false
) {
    Surface(
        modifier = Modifier
            .fillMaxWidth()
            .navigationBarsPadding(),
        color = MaterialTheme.colorScheme.surface,
        shadowElevation = 8.dp,
        border = BorderStroke(1.dp, CardBorderColor)
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 16.dp, vertical = 14.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween
        ) {
            if (onBack != null) {
                OutlinedButton(
                    onClick = onBack,
                    enabled = !isBusy,
                    shape = RoundedCornerShape(12.dp),
                    colors = ButtonDefaults.outlinedButtonColors(
                        contentColor = MaterialTheme.colorScheme.onSurface
                    ),
                    border = BorderStroke(1.dp, CardBorderColor),
                    contentPadding = PaddingValues(horizontal = 16.dp, vertical = 10.dp)
                ) {
                    Icon(Icons.Default.ArrowBack, contentDescription = null, modifier = Modifier.size(16.dp))
                    Spacer(Modifier.width(6.dp))
                    Text(backLabel, fontSize = 13.sp, fontWeight = FontWeight.SemiBold)
                }
            } else {
                Spacer(Modifier.width(1.dp))
            }

            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                if (onSaveDraft != null) {
                    OutlinedButton(
                        onClick = onSaveDraft,
                        enabled = !isBusy,
                        shape = RoundedCornerShape(12.dp),
                        border = BorderStroke(1.dp, CardBorderColor),
                        contentPadding = PaddingValues(horizontal = 14.dp, vertical = 10.dp)
                    ) {
                        Icon(Icons.Default.Save, contentDescription = null, modifier = Modifier.size(16.dp))
                        Spacer(Modifier.width(4.dp))
                        Text("Save", fontSize = 13.sp, fontWeight = FontWeight.SemiBold)
                    }
                }

                if (onContinue != null) {
                    Button(
                        onClick = onContinue,
                        enabled = continueEnabled && !isBusy,
                        shape = RoundedCornerShape(12.dp),
                        colors = ButtonDefaults.buttonColors(
                            containerColor = if (isFinalStep) WebEmerald else WebBlue
                        ),
                        contentPadding = PaddingValues(horizontal = 18.dp, vertical = 10.dp)
                    ) {
                        if (isBusy && isFinalStep) {
                            CircularProgressIndicator(
                                modifier = Modifier.size(16.dp),
                                color = Color.White,
                                strokeWidth = 2.dp
                            )
                            Spacer(Modifier.width(8.dp))
                            Text(
                                "Finalizing...",
                                fontSize = 13.sp,
                                fontWeight = FontWeight.Bold,
                                color = Color.White
                            )
                        } else {
                            Text(
                                continueLabel,
                                fontSize = 13.sp,
                                fontWeight = FontWeight.Bold,
                                color = Color.White
                            )
                            Spacer(Modifier.width(6.dp))
                            Icon(
                                if (isFinalStep) Icons.Default.CheckCircle else Icons.Default.ArrowForward,
                                contentDescription = null,
                                tint = Color.White,
                                modifier = Modifier.size(16.dp)
                            )
                        }
                    }
                }
            }
        }
    }
}

// -------------------------------------------------------------------------
// Backward-compatibility surfaces:
// -------------------------------------------------------------------------

@Composable
internal fun ConsultationPanel(
    title: String? = null,
    icon: ImageVector = Icons.Default.Assignment,
    content: @Composable ColumnScope.() -> Unit
) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        border = BorderStroke(1.dp, CardBorderColor)
    ) {
        if (title != null) {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(16.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(10.dp)
            ) {
                Surface(
                    shape = RoundedCornerShape(10.dp),
                    color = WebBlueLight
                ) {
                    Icon(
                        icon,
                        contentDescription = null,
                        modifier = Modifier.padding(8.dp).size(20.dp),
                        tint = WebBlue
                    )
                }
                Text(
                    text = title,
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.Bold,
                    modifier = Modifier.weight(1f)
                )
            }
            HorizontalDivider(color = CardBorderColor.copy(alpha = 0.5f))
        }
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
            content = content
        )
    }
}

/**
 * Strips HTML formatting tags (<p>, <br>, <div>, etc.) and decodes entities
 * so clinical notes and drafts render cleanly as formatted plain text in UI summaries.
 */
fun cleanClinicalText(value: String): String {
    if (value.isBlank()) return value
    if (!value.contains('<') && !value.contains('&')) return value
    return runCatching {
        val converted = value
            .replace(Regex("</(?:p|div|li|h[1-6]|tr)>|<br\\s*/?>", RegexOption.IGNORE_CASE), "\n")
        android.text.Html.fromHtml(converted, android.text.Html.FROM_HTML_MODE_LEGACY)
            .toString()
            .replace("\u00a0", " ")
            .replace(Regex("(?m)^[ \t]*\n"), "")
            .replace(Regex("\n{3,}"), "\n\n")
            .trim()
    }.getOrElse {
        value.replace(Regex("<[^>]*>"), "").trim()
    }
}

@Composable
internal fun ConsultationFact(label: String, value: String) {
    val displayValue = remember(value) { cleanClinicalText(value) }
    Surface(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(10.dp),
        color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.35f),
        border = BorderStroke(1.dp, CardBorderColor.copy(alpha = 0.4f))
    ) {
        Column(
            modifier = Modifier.padding(12.dp),
            verticalArrangement = Arrangement.spacedBy(4.dp)
        ) {
            Text(
                text = label,
                style = MaterialTheme.typography.labelSmall,
                color = SlateMuted,
                fontWeight = FontWeight.Medium
            )
            Text(
                text = displayValue,
                style = MaterialTheme.typography.bodyMedium,
                fontWeight = FontWeight.SemiBold,
                color = MaterialTheme.colorScheme.onSurface
            )
        }
    }
}

@Composable
internal fun ConsultationIntro(step: String, index: Int) {
    val description = when (step) {
        "Overview" -> "Review signed visits and recorded history, then continue this consultation."
        "Notes" -> "Record patient subjective complaints, measurements, and objective findings."
        "AI support" -> "Review finding-based suggestions alongside your clinical judgment."
        "Assessment" -> "Provide your final assessment, management plan, and official diagnosis."
        "Rx & labs" -> "Prepare prescriptions and laboratory requests for clinical review."
        "Summary" -> "Review all consultation inputs and resolve any highlighted items."
        else -> "Arrange the next visit, review prescriptions, and sign the consultation."
    }
    Column(
        modifier = Modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text(
                text = "STEP ${index + 1} OF 7 · ${step.uppercase()}",
                style = MaterialTheme.typography.labelSmall,
                color = WebBlue,
                fontWeight = FontWeight.Bold,
                letterSpacing = 1.sp
            )
            Text(
                text = "${((index + 1) * 100) / 7}% complete",
                style = MaterialTheme.typography.labelSmall,
                color = SlateMuted
            )
        }
        Text(
            text = description,
            style = MaterialTheme.typography.bodyMedium,
            color = SlateMuted
        )
        LinearProgressIndicator(
            progress = { (index + 1) / 7f },
            modifier = Modifier
                .fillMaxWidth()
                .height(4.dp)
                .clip(RoundedCornerShape(2.dp)),
            color = WebBlue,
            trackColor = CardBorderColor
        )
    }
}
