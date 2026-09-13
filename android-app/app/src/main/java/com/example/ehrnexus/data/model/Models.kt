package com.example.ehrnexus.data.model

import com.google.gson.annotations.SerializedName

// --- Authentication Models ---
data class FirebaseLoginRequest(
    val email: String,
    val password: String,
    val returnSecureToken: Boolean = true
)

data class FirebaseLoginResponse(
    val idToken: String,
    val email: String,
    val refreshToken: String,
    val expiresIn: String,
    val localId: String
)

data class UserProfile(
    val id: String? = null,
    val uid: String? = null,
    val email: String? = null,
    val name: String? = null,
    val role: String? = "Patient",
    val title: String? = null,
    val department: String? = null,
    val specialty: String? = null,
    val specialization: String? = null,
    val signatureUrl: String? = null
)

// --- Patient Models ---
data class Patient(
    val id: String,
    val name: String? = null,
    @SerializedName("f_name") val firstName: String? = null,
    @SerializedName("m_name") val middleName: String? = null,
    @SerializedName("l_name") val lastName: String? = null,
    val age: Any? = null,
    val gender: String? = null,
    val dob: String? = null,
    val contactNumber: String? = null,
    val address: String? = null,
    val email: String? = null,
    val allergies: List<String>? = emptyList(),
    val activeProblems: List<String>? = emptyList(),
    val bloodType: String? = null,
    val status: String? = "Active",
    val lastVisit: String? = null,
    val vitals: Map<String, Any>? = null
) {
    val displayName: String
        get() = name ?: listOfNotNull(firstName, middleName, lastName).joinToString(" ").ifBlank { "Unknown Patient" }

    val ageDisplay: String
        get() = age?.toString() ?: "N/A"
}

data class CreatePatientRequest(
    @SerializedName("f_name") val firstName: String,
    @SerializedName("m_name") val middleName: String? = null,
    @SerializedName("l_name") val lastName: String,
    val age: Int,
    val gender: String,
    val contactNumber: String? = null,
    val email: String? = null,
    val address: String? = null,
    val status: String = "Active",
    val allergies: List<String> = emptyList()
)

// --- Dashboard & Analytics Models ---
data class DashboardStats(
    val stats: StatsWrapper? = null,
    val recentPatients: List<RecentPatientSummary> = emptyList(),
    @SerializedName("upNext") val upNext: List<UpNextQueueItem> = emptyList(),
    val alerts: List<DashboardAlert> = emptyList(),
    val chartData: List<ChartDataPoint> = emptyList()
)

data class StatsWrapper(
    val appointments: StatItem? = null,
    val consultations: StatItem? = null,
    val labResults: StatItem? = null,
    val activePatients: StatItem? = null
)

data class StatItem(
    val value: String = "0",
    val trend: String = "up",
    val trendValue: String = "+0%"
)

data class RecentPatientSummary(
    val id: String,
    val name: String,
    val initials: String? = null
)

data class UpNextQueueItem(
    val id: String,
    val name: String? = null,
    val age: Any? = null,
    val gender: String? = null,
    val reason: String? = null,
    val time: String? = null
)

data class DashboardAlert(
    val id: String? = null,
    val type: String? = "warning",
    val title: String? = null,
    val patient: String? = null,
    val message: String? = null,
    val time: String? = null
)

data class ChartDataPoint(
    val name: String? = null,
    val patients: Int = 0
)

data class Appointment(
    val id: String? = null,
    val patientId: String? = null,
    val patientName: String? = null,
    val patient: String? = null,
    val doctorId: String? = null,
    val doctorName: String? = null,
    val date: Any? = null,
    val time: String? = null,
    val type: String? = null,
    val status: String? = "pending",
    val notes: String? = null,
    val reason: String? = null
) {
    val displayPatientName: String
        get() = patientName ?: patient ?: "Unknown Patient"

    val displayDate: String
        get() = when (val d = date) {
            is String -> d
            is Map<*, *> -> {
                val seconds = (d["_seconds"] as? Number)?.toLong() ?: 0L
                if (seconds > 0) {
                    val sdf = java.text.SimpleDateFormat("yyyy-MM-dd", java.util.Locale.getDefault())
                    sdf.format(java.util.Date(seconds * 1000))
                } else ""
            }
            else -> d?.toString() ?: ""
        }
}

// --- Consultation & Clinical Orders Models ---

data class SoapNotes(
    val subjective: String? = "",
    val objective: String? = "",
    val assessment: String? = "",
    val plan: String? = ""
) {
    fun cleanSubjective(): String = cleanHtml(subjective)
    fun cleanObjective(): String = cleanHtml(objective)
    fun cleanAssessment(): String = cleanHtml(assessment)
    fun cleanPlan(): String = cleanHtml(plan)

    private fun cleanHtml(text: String?): String {
        if (text.isNullOrBlank()) return ""
        return text.replace(Regex("<br\\s*/?>", RegexOption.IGNORE_CASE), "\n")
            .replace(Regex("</p>", RegexOption.IGNORE_CASE), "\n")
            .replace(Regex("<[^>]*>"), "")
            .trim()
    }
}

data class PatientSummary(
    val name: String? = null,
    val gender: String? = null,
    val age: Any? = null
) {
    val displayAge: String
        get() = when (val a = age) {
            null -> "--"
            is Number -> a.toInt().toString()
            else -> a.toString()
        }
}

data class ConsultationHistoryItem(
    val id: String? = null,
    val patientId: String? = null,
    val doctorId: String? = null,
    val doctorName: String? = null,
    val date: Any? = null,
    val status: String? = null,
    val finalDiagnosis: String? = null,
    val soap: SoapNotes? = null,
    val patient: PatientSummary? = null
) {
    val displayDate: String
        get() = when (val d = date) {
            is String -> d
            is Map<*, *> -> {
                val seconds = (d["_seconds"] as? Number)?.toLong() ?: 0L
                if (seconds > 0) {
                    val sdf = java.text.SimpleDateFormat("MMM dd, yyyy", java.util.Locale.getDefault())
                    sdf.format(java.util.Date(seconds * 1000))
                } else "Unknown Date"
            }
            else -> d?.toString() ?: "Unknown Date"
        }

    val displayPatientName: String
        get() = patient?.name ?: "Unknown Patient"

    val displayStatus: String
        get() = status ?: "Completed"
}

data class OrderMedication(
    val name: String? = null,
    val dosage: String? = null,
    val frequency: String? = null,
    val duration: String? = null,
    val sig: String? = null
) {
    val displaySummary: String
        get() = listOfNotNull(
            name,
            dosage?.takeIf { it.isNotBlank() },
            frequency?.takeIf { it.isNotBlank() }?.let { "($it)" },
            duration?.takeIf { it.isNotBlank() }?.let { "for $it" }
        ).joinToString(" ")
}

data class ClinicalOrder(
    val id: String? = null,
    val patientId: String? = null,
    val patient: String? = null,
    val consultationId: String? = null,
    val type: String? = null,
    val details: String? = null,
    val medications: List<OrderMedication>? = null,
    val priority: String? = "Routine",
    val status: String? = "pending",
    val date: Any? = null,
    val doctorName: String? = null,
    val prescriptionId: String? = null,
    val pdfUrl: String? = null,
    val signatureUrl: String? = null
) {
    val isPrescription: Boolean
        get() = type.equals("Prescription", ignoreCase = true)

    val isLaboratory: Boolean
        get() = type?.contains("Lab", ignoreCase = true) == true

    val allMedications: List<OrderMedication>
        get() {
            if (!medications.isNullOrEmpty()) return medications
            if (!details.isNullOrBlank()) {
                return details.split(Regex("[;\n]"))
                    .map { it.trim() }
                    .filter { it.isNotBlank() }
                    .map { OrderMedication(name = it) }
            }
            return emptyList()
        }
}

data class CreateConsultationRequest(
    val patientId: String,
    val status: String = "Finalized",
    val finalDiagnosis: String = "",
    val soap: SoapNotes = SoapNotes()
)

data class CreateConsultationResponse(
    val status: String? = null,
    val consultation: ConsultationHistoryItem? = null
)

data class CreateOrderRequest(
    val patientId: String,
    val patient: String,
    val consultationId: String? = null,
    val type: String,
    val details: String? = null,
    val medications: List<OrderMedication>? = null,
    val priority: String = "Routine",
    val status: String = "pending"
)

data class GenericResponse(
    val status: String? = null,
    val message: String? = null
)

// Legacy Consultation & Vitals for Workspace Session form
data class Consultation(
    val id: String? = null,
    val patientId: String,
    val doctorId: String? = null,
    val doctorName: String? = null,
    val date: String? = null,
    val subjective: String? = null,
    val objective: String? = null,
    val assessment: String? = null,
    val plan: String? = null,
    val diagnosis: String? = null,
    val vitals: Vitals? = null,
    val prescriptions: List<PrescriptionItem>? = emptyList(),
    val signatureDataUrl: String? = null
)

data class Vitals(
    val bloodPressure: String? = null,
    val heartRate: String? = null,
    val temperature: String? = null,
    val respiratoryRate: String? = null,
    val oxygenSaturation: String? = null,
    val weight: String? = null
)

data class PrescriptionItem(
    val medication: String,
    val dosage: String,
    val frequency: String,
    val duration: String,
    val instructions: String? = null
)

data class AiCorrelationItem(
    val condition: String? = null,
    val probability: Any? = null,
    val icd10Code: String? = null,
    val snomedCode: String? = null,
    val summary: String? = null,
    val recommendedMeds: List<String>? = emptyList(),
    val recommendedLabs: List<String>? = emptyList(),
    val evidenceCitation: String? = null,
    val confidence: String? = null
) {
    val displayProbability: String
        get() = when (val p = probability) {
            null -> ""
            is Number -> "${p.toInt()}%"
            else -> "$p%"
        }
}

data class CdsCard(
    val summary: String? = null,
    val detail: String? = null,
    val indicator: String? = "info",
    val source: CdsSource? = null
)

data class CdsSource(
    val label: String? = null,
    val url: String? = null
)

data class LabOrderItem(
    val name: String,
    val priority: String = "Routine"
)
