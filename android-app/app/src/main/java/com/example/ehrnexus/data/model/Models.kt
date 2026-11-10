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

data class FirebaseUpdatePasswordRequest(
    val idToken: String,
    val password: String,
    val returnSecureToken: Boolean = true
)

data class FirebaseUpdatePasswordResponse(
    val localId: String? = null,
    val email: String? = null,
    val passwordHash: String? = null,
    val idToken: String? = null,
    val refreshToken: String? = null,
    val expiresIn: String? = null
)

data class DoctorAffiliation(
    val id: Any? = null,
    val name: String? = null,
    val type: String? = null,
    val startTime: String? = null,
    val endTime: String? = null
)

data class UserProfile(
    val id: String? = null,
    val uid: String? = null,
    val email: String? = null,
    val name: String? = null,
    val role: String? = null,
    val title: String? = null,
    val department: String? = null,
    val specialty: String? = null,
    val specialization: String? = null,
    val clinic: String? = null,
    val affiliations: List<DoctorAffiliation>? = emptyList(),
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
    val allergies: List<String>? = null,
    val allergyStatus: String? = "unknown",
    val insuranceProvider: String? = null,
    val policyNumber: String? = null,
    val chronicConditions: List<String>? = null,
    val activeProblems: List<String>? = emptyList(),
    val bloodType: String? = null,
    val status: String? = null,
    val lastVisit: String? = null,
    val vitals: Map<String, Any>? = null,
    val version: String? = null,
    val mrn: String? = null,
    val ageProvenance: String? = null,
    val sexAtBirth: String? = null,
    val isPregnant: Boolean? = null,
    val cardiovascularInputs: Map<String, Any?>? = null,
    val allergyDetails: Any? = null,
    val medicalHistory: Any? = null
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
    val age: Int? = null,
    val dob: String? = null,
    val insuranceProvider: String? = null,
    val policyNumber: String? = null,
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
    val chartData: List<ChartDataPoint> = emptyList(),
    val clinicDate: String? = null,
    val timezone: String? = null,
    val scope: String? = null
)

data class StatsWrapper(
    val appointments: StatItem? = null,
    val consultations: StatItem? = null,
    val labResults: StatItem? = null,
    val activePatients: StatItem? = null
)

data class StatItem(
    val value: String = "0",
    val trend: String? = null,
    val trendValue: String? = null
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
    val time: String? = null,
    val patientId: String? = null, val resourceId: String? = null, val resourceKind: String? = null
)

data class ChartDataPoint(
    val name: String? = null,
    val patients: Int = 0
)

data class Appointment(
    val id: String? = null,
    val revision: Int? = null,
    val patientId: String? = null,
    val patientName: String? = null,
    val patient: String? = null,
    val doctorId: String? = null,
    val doctorName: String? = null,
    val date: Any? = null,
    val time: String? = null,
    val type: String? = null,
    val status: String? = null,
    val notes: String? = null,
    val reason: String? = null,
    val bookingStatus: String? = null,
    val paymentVersion: Int? = null,
    val paymentStatus: String? = null,
    val quoteId: String? = null,
    val feeQuote: Map<String, Any?>? = null,
    val paymentDueAt: String? = null,
    val paymentDueMinor: Long? = null,
    val reservationExpiresAt: String? = null,
    val checkoutAttemptId: String? = null,
    val durationMinutes: Int? = null, val clinicName: String? = null, val timezone: String? = null,
    val paidCreditMinor: Long? = null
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

    val isPending: Boolean
        get() = status?.equals("pending", ignoreCase = true) == true

    val isConfirmed: Boolean
        get() = status?.equals("confirmed", ignoreCase = true) == true || status?.equals("approved", ignoreCase = true) == true

    val isCompleted: Boolean
        get() = status?.equals("completed", ignoreCase = true) == true

    val isDeclined: Boolean
        get() = status?.equals("declined", ignoreCase = true) == true || status?.equals("cancelled", ignoreCase = true) == true

    val isTelehealth: Boolean
        get() = type?.contains("telehealth", ignoreCase = true) == true || type?.contains("online", ignoreCase = true) == true
}

data class CreateAppointmentRequest(
    val patientId: String,
    val patientName: String,
    val patientEmail: String? = null,
    val doctorId: String? = null,
    val doctor: String? = null,
    val date: String,
    val time: String,
    val type: String = "Online",
    val status: String = "pending",
    val reason: String? = null
)

data class NotificationItem(
    val id: String? = null,
    val title: String? = null,
    val message: String? = null,
    val read: Boolean = false,
    val type: String? = null,
    val href: String? = null, val kind: String? = null, val documentId: String? = null,
    val requestId: String? = null, val appointmentId: String? = null, val timestamp: String? = null
)

data class Medication(
    val id: String? = null,
    val name: String? = null,
    val dosage: String? = null,
    val frequency: String? = null,
    val startDate: String? = null,
    val refillDate: String? = null,
    val prescribedBy: String? = null,
    val status: String? = null
)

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

data class SignedAddendum(
    val id: String? = null,
    val text: String? = null,
    val authorId: String? = null,
    val authorName: String? = null,
    val signedAt: Any? = null,
    val created_at: Any? = null
) {
    val displayText: String
        get() = "Signed amendment - ${authorName?.takeIf { it.isNotBlank() } ?: authorId?.takeIf { it.isNotBlank() }?.let { "Author ID: $it" } ?: "Author not recorded"} - ${ConsultationHistoryItem(date = signedAt ?: created_at).displayDate}\n${text.orEmpty()}"
}

data class ConsultationHistoryItem(
    val id: String? = null,
    val patientId: String? = null,
    val doctorId: String? = null,
    val doctorName: String? = null,
    val date: Any? = null,
    val revision: Int = 0,
    val finalizedBy: String? = null,
    val status: String? = null,
    val finalDiagnosis: String? = null,
    val soap: SoapNotes? = null,
    val patient: PatientSummary? = null,
    val addenda: List<SignedAddendum>? = null,
    val clinicalSnapshot: Map<String, Any?>? = null,
    val encounterDate: Any? = null,
    val finalizedAt: Any? = null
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

    val amendmentSummary: String
        get() = addenda.orEmpty().joinToString("\n\n") { it.displayText }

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
    val sig: String? = null,
    val quantity: Double? = null,
    val genericName: String? = null,
    val ingredients: List<String>? = null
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
    val documentStatus: String? = null,
    val signatureUrl: String? = null,
    @SerializedName(value = "created_at", alternate = ["createdAt", "timestamp", "encounterDate"]) val createdAt: Any? = null,
    val revision: Int? = null,
    val resultId: String? = null,
    val resultUrl: String? = null,
    val prescriptionSnapshot: Map<String, Any?>? = null
) {
    val isPrescription: Boolean
        get() = type.equals("Prescription", ignoreCase = true)

    val isLaboratory: Boolean
        get() = type?.contains("Lab", ignoreCase = true) == true

    val needsDocumentGeneration: Boolean
        get() = isPrescription && documentStatus?.trim()?.lowercase() in setOf("pending", "queued", "failed")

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
    val displayDate: String
        get() = when (val d = date) {
            is String -> d
            is Map<*, *> -> {
                val seconds = (d["_seconds"] as? Number)?.toLong() ?: 0L
                if (seconds > 0) {
                    val sdf = java.text.SimpleDateFormat("MMM dd, yyyy", java.util.Locale.getDefault())
                    sdf.format(java.util.Date(seconds * 1000))
                } else "N/A"
            }
            else -> d?.toString() ?: "N/A"
        }

    val displayPatient: String
        get() = patient ?: "Unknown Patient"
}

data class CreateConsultationRequest(
    val patientId: String,
    val status: String = "Draft",
    val finalDiagnosis: String = "",
    val soap: SoapNotes = SoapNotes()
)

data class CreatePatientResponse(val status: String?, val patient: Patient?, val invitationStatus: String? = null)
data class CompleteEncounterRequest(
    val idempotencyKey: String,
    val appointmentId: String? = null,
    val patientId: String,
    val soap: SoapNotes,
    val finalDiagnosis: String,
    val medications: List<OrderMedication> = emptyList(),
    val labs: List<LabOrderItem> = emptyList(),
    val followUp: FollowUpBooking? = null,
    val patientUpdate: Map<String, Any?> = emptyMap(),
    val medicationReview: Map<String, Any?>? = null
)
data class FollowUpBooking(val date: String, val time: String)
data class CompleteEncounterResponse(val status: String?, val completion: EncounterCompletion?)
data class EncounterCompletion(val consultationId: String?, val status: String?, val documentStatus: String?)
data class ClinicalDraftResponse(val draft: ClinicalDraft?, val revision: Int = 0)
data class ClinicalDraft(val formData: DraftContent?)
data class DraftContent(val completionCommand: CompleteEncounterRequest?)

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
    val status: String = "pending",
    val idempotencyKey: String? = null
)

data class CreateOrderResponse(
    val status: String? = null,
    val message: String? = null,
    val order: ClinicalOrder? = null
)

data class GenericResponse(
    val status: String? = null,
    val message: String? = null,
    val revision: Int? = null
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
    val rankingScore: Double? = null,
    val icd10Code: String? = null,
    val snomedCode: String? = null,
    val summary: String? = null,
    val recommendedMeds: List<String>? = emptyList(),
    val recommendedLabs: List<String>? = emptyList(),
    val evidenceCitation: String? = null,
    val provenance: Map<String, Any?>? = null,
    val news2Risk: Map<String, Any?>? = null,
    val qsofaRisk: Map<String, Any?>? = null,
    val ascvdRisk: Map<String, Any?>? = null,
    val confidence: String? = null
) {
    val displayProbability: String
        get() = rankingScore?.let { "Ranking score $it; not a probability" } ?: "Ranking unavailable"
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

// --- Laboratory & Diagnostics Models ---
data class Biomarker(
    val name: String? = null,
    val value: String? = null,
    val status: String? = null,
    val unit: String? = null,
    val referenceRange: Any? = null,
    val ref: String? = null
) {
    val isHigh: Boolean
        get() = status.equals("High", ignoreCase = true)

    val isLow: Boolean
        get() = status.equals("Low", ignoreCase = true)
}

data class LaboratoryResult(
    val id: String? = null,
    val patient: String? = null,
    val patientId: String? = null,
    val test: String? = null,
    val type: String? = "pdf",
    val state: String? = "unreviewed-legacy",
    val status: String? = null,
    val date: Any? = null,
    val fileUrl: String? = null,
    val impression: String? = null,
    val orderId: String? = null,
    val consultationId: String? = null,
    val specimen: String? = null,
    val collectedAt: String? = null,
    val reportedAt: String? = null,
    val reviewedBy: String? = null,
    val uploadedBy: String? = null,
    val revision: Int = 0,
    val ocrProvenance: Map<String, Any?>? = null,
    val biomarkers: List<Biomarker> = emptyList(),
    val processingState: String? = null,
    val processingGeneration: Int? = null,
    val sourceChecksum: String? = null,
    val sourceFilename: String? = null,
    val replacesId: String? = null
) {
    val displayDate: String
        get() = when (val d = date) {
            is String -> d
            is Map<*, *> -> {
                val seconds = (d["_seconds"] as? Number)?.toLong() ?: 0L
                if (seconds > 0) {
                    val sdf = java.text.SimpleDateFormat("MMM dd, yyyy", java.util.Locale.getDefault())
                    sdf.format(java.util.Date(seconds * 1000))
                } else "N/A"
            }
            else -> d?.toString() ?: "N/A"
        }

    val displayPatient: String
        get() = patient ?: "Unknown Patient"

    val displayTest: String
        get() = test ?: "General Lab Test"

    val isReady: Boolean
        get() = state.equals("verified", ignoreCase = true)

    val isProcessing: Boolean
        get() = status.equals("processing", ignoreCase = true)

    val isDuplicate: Boolean
        get() = status.equals("duplicate", ignoreCase = true)

    val isPdf: Boolean
        get() = type.equals("pdf", ignoreCase = true)
}

data class CreateLabRequest(
    val patient: String,
    val patientId: String? = null,
    val test: String,
    val type: String = "pdf",
    val fileUrl: String? = null,
    val biomarkers: List<Biomarker> = emptyList(),
    val notes: String? = null,
    val specimen: String? = null,
    val collectedAt: String? = null,
    val reportedAt: String? = null,
    val ocrProvenance: Map<String, Any?>? = null
)

data class CreateLabResponse(
    val status: String? = null,
    val message: String? = null,
    val lab: LaboratoryResult? = null
)

// --- Staff & Secretary Models ---

data class Secretary(
    val id: String? = null,
    val uid: String? = null,
    val email: String? = null,
    val name: String? = null,
    @SerializedName("f_name") val firstName: String? = null,
    @SerializedName("m_name") val middleName: String? = null,
    @SerializedName("l_name") val lastName: String? = null,
    val clinic: String? = null,
    val role: String? = "Secretary",
    val isActive: Boolean? = true
) {
    val displayName: String
        get() {
            if (!name.isNullOrBlank()) return name
            val parts = listOfNotNull(firstName, middleName, lastName).filter { it.isNotBlank() }
            return if (parts.isNotEmpty()) parts.joinToString(" ") else "Secretary"
        }

    val initial: String
        get() {
            val fn = firstName?.trim()
            if (!fn.isNullOrEmpty()) return fn.first().uppercase()
            val n = name?.trim()
            if (!n.isNullOrEmpty()) return n.first().uppercase()
            return "S"
        }
}

data class CreateSecretaryRequest(
    @SerializedName("f_name") val firstName: String,
    @SerializedName("m_name") val middleName: String = "",
    @SerializedName("l_name") val lastName: String,
    val email: String,
    val clinic: String,
    val idempotencyKey: String
)

data class SecretaryApiResponse<T>(
    val status: String? = null,
    val message: String? = null,
    val data: T? = null
)



data class GeneratedDocument(val status: String? = null, val url: String? = null)
data class DocumentGenerationResponse(val status: String? = null, val document: GeneratedDocument? = null)
