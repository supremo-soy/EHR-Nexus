package com.example.ehrnexus.ui.components

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Download
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.ehrnexus.data.model.OrderMedication
import com.example.ehrnexus.ui.theme.*

@Composable
fun PrescriptionNotePad(
    doctorName: String = "Dr. Healthcare Provider",
    specialty: String = "Internal Medicine",
    prcNo: String = "N/A",
    ptrNo: String = "N/A",
    licNo: String = "N/A",
    date: String = "Recent",
    rxId: String = "RX-12345",
    patientName: String = "Patient Name",
    patientId: String = "N/A",
    patientAge: String = "--",
    patientGender: String = "--",
    medications: List<OrderMedication> = emptyList(),
    pdfUrl: String? = null,
    showDownloadButton: Boolean = true,
    onDownloadPdf: ((String) -> Unit)? = null,
    modifier: Modifier = Modifier
) {
    Surface(
        modifier = modifier.fillMaxWidth(),
        shape = RoundedCornerShape(16.dp),
        color = SurfaceWhite,
        shadowElevation = 3.dp,
        border = BorderStroke(1.dp, BorderSlate)
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(20.dp)
        ) {
            // Optional Top Download Bar
            if (showDownloadButton && !pdfUrl.isNullOrBlank() && onDownloadPdf != null) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.End
                ) {
                    Button(
                        onClick = { onDownloadPdf(pdfUrl) },
                        colors = ButtonDefaults.buttonColors(containerColor = PrimaryBlue),
                        shape = RoundedCornerShape(10.dp),
                        contentPadding = PaddingValues(horizontal = 14.dp, vertical = 8.dp)
                    ) {
                        Icon(Icons.Default.Download, contentDescription = null, modifier = Modifier.size(16.dp))
                        Spacer(Modifier.width(6.dp))
                        Text("Download Rx PDF", fontSize = 12.sp, fontWeight = FontWeight.Bold)
                    }
                }
                Spacer(Modifier.height(14.dp))
            }

            // Hospital Letterhead
            Column(
                modifier = Modifier.fillMaxWidth(),
                horizontalAlignment = Alignment.CenterHorizontally
            ) {
                Text(
                    text = "EHR Nexus Hospital",
                    fontSize = 20.sp,
                    fontWeight = FontWeight.ExtraBold,
                    color = TextDark,
                    letterSpacing = (-0.5).sp
                )
                Spacer(Modifier.height(2.dp))
                Text(
                    text = "123 Medical Center Blvd • Contact: (555) 123-4567",
                    fontSize = 11.sp,
                    color = TextMuted,
                    textAlign = TextAlign.Center
                )
            }

            Spacer(Modifier.height(16.dp))

            // Doctor & Rx Metadata Grid
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                Column(modifier = Modifier.weight(1f)) {
                    Text("Doctor: $doctorName", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = TextDark)
                    Text("Specialty: $specialty", fontSize = 11.sp, color = TextMuted)
                    if (prcNo != "N/A") Text("PRC No: $prcNo", fontSize = 11.sp, color = TextMuted)
                }
                Column(modifier = Modifier.weight(1f), horizontalAlignment = Alignment.End) {
                    Text("Date: $date", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = TextDark)
                    Text("Prescription ID:", fontSize = 11.sp, color = TextMuted)
                    Text(rxId, fontSize = 11.sp, fontWeight = FontWeight.Bold, color = PrimaryBlue)
                }
            }

            Spacer(Modifier.height(12.dp))
            HorizontalDivider(color = TextDark, thickness = 2.dp)
            Spacer(Modifier.height(12.dp))

            // Patient Metadata Grid
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                Column(modifier = Modifier.weight(1f)) {
                    Text("Patient: $patientName", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = TextDark)
                    Text("Age: $patientAge", fontSize = 11.sp, color = TextMuted)
                }
                Column(modifier = Modifier.weight(1f), horizontalAlignment = Alignment.End) {
                    Text("Patient ID: $patientId", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = TextDark)
                    Text("Sex: $patientGender", fontSize = 11.sp, color = TextMuted)
                }
            }

            Spacer(Modifier.height(16.dp))

            // ℞ Watermark / Symbol
            Text(
                text = "℞",
                fontSize = 38.sp,
                fontWeight = FontWeight.Bold,
                fontStyle = FontStyle.Italic,
                fontFamily = FontFamily.Serif,
                color = TextDark
            )

            Spacer(Modifier.height(8.dp))

            // Medication list
            if (medications.isEmpty()) {
                Surface(
                    shape = RoundedCornerShape(10.dp),
                    color = BackgroundSlate,
                    border = BorderStroke(1.dp, BorderSlate),
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text(
                        text = "No medications prescribed for this consultation.",
                        fontSize = 12.sp,
                        color = TextMuted,
                        fontStyle = FontStyle.Italic,
                        modifier = Modifier.padding(14.dp),
                        textAlign = TextAlign.Center
                    )
                }
            } else {
                Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    medications.forEachIndexed { index, med ->
                        Surface(
                            shape = RoundedCornerShape(10.dp),
                            color = BackgroundSlate,
                            border = BorderStroke(1.dp, BorderSlate),
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Column(Modifier.padding(12.dp)) {
                                Row(
                                    modifier = Modifier.fillMaxWidth(),
                                    horizontalArrangement = Arrangement.SpaceBetween
                                ) {
                                    Text(
                                        text = "${index + 1}. ${med.name ?: "Medication"}",
                                        fontSize = 14.sp,
                                        fontWeight = FontWeight.Bold,
                                        color = TextDark
                                    )
                                    med.dosage?.takeIf { it.isNotBlank() }?.let {
                                        Text(
                                            text = it,
                                            fontSize = 12.sp,
                                            fontWeight = FontWeight.SemiBold,
                                            color = PrimaryBlue
                                        )
                                    }
                                }

                                val sig = med.sig?.takeIf { it.isNotBlank() }
                                    ?: listOfNotNull(med.frequency, med.duration?.let { "for $it" })
                                        .joinToString(" ").takeIf { it.isNotBlank() }

                                if (sig != null) {
                                    Spacer(Modifier.height(4.dp))
                                    Text(
                                        text = "Sig: $sig",
                                        fontSize = 12.sp,
                                        color = TextMuted
                                    )
                                }
                            }
                        }
                    }
                }
            }

            Spacer(Modifier.height(28.dp))

            // Doctor Signature Line (Bottom Right)
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.End
            ) {
                Column(
                    horizontalAlignment = Alignment.CenterHorizontally,
                    modifier = Modifier.width(180.dp)
                ) {
                    Box(
                        modifier = Modifier
                            .fillMaxWidth()
                            .height(2.dp)
                            .background(TextDark)
                    )
                    Spacer(Modifier.height(4.dp))
                    Text(
                        text = doctorName,
                        fontSize = 13.sp,
                        fontWeight = FontWeight.Bold,
                        color = TextDark,
                        textAlign = TextAlign.Center
                    )
                    Text(
                        text = "Attending Physician",
                        fontSize = 11.sp,
                        color = TextMuted,
                        textAlign = TextAlign.Center
                    )
                }
            }
        }
    }
}
