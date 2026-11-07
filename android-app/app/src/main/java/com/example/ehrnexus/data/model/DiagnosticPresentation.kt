package com.example.ehrnexus.data.model

import com.google.gson.JsonArray
import com.google.gson.JsonElement
import com.google.gson.JsonObject
import com.google.gson.JsonPrimitive
import java.time.Instant
import java.time.LocalDate
import java.time.OffsetDateTime
import java.time.ZoneId
import java.time.ZonedDateTime
import java.time.format.DateTimeFormatter
import java.util.Locale

data class PresentedDiagnosticObservation(
    val name: String,
    val value: String,
    val unit: String?,
    val referenceRange: String?,
    val status: String,
    val sourceText: String?,
    val page: Int?,
    val line: Int?,
    val method: String?,
    val raw: JsonObject? = null
) {
    val isHigh: Boolean get() = status.equals("high", ignoreCase = true)
    val isLow: Boolean get() = status.equals("low", ignoreCase = true)
    val isAbnormal: Boolean get() = isHigh || isLow || status.equals("abnormal", ignoreCase = true)
}

data class PresentedDoctorReportWork(
    val awaitingDoctor: Boolean,
    val reviewed: Boolean,
    val awaitingReplacement: Boolean,
    val needsVerification: Boolean,
    val reviewLabel: String,
    val processingLabel: String,
    val category: String,
    val intakeLabel: String,
    val source: String
)

data class PresentedDiagnosticReport(
    val id: String,
    val patient: String,
    val patientId: String?,
    val assigned: Boolean,
    val report: String,
    val test: String,
    val day: String,
    val state: String,
    val statusLabel: String,
    val work: PresentedDoctorReportWork,
    val isPdf: Boolean,
    val hasOriginal: Boolean,
    val fileUrl: String?,
    val filename: String?,
    val processingState: String,
    val processingMessage: String?,
    val documentReviewState: String?,
    val replacementReason: String?,
    val replacedBy: String?,
    val multiplePatients: Boolean,
    val revision: Int,
    val observations: List<PresentedDiagnosticObservation>,
    val notes: String?,
    val submissionNotes: String?,
    val legacy: Boolean,
    val laboratory: Boolean,
    val raw: JsonObject
) {
    val displayDay: String get() = DiagnosticPresentation.displayDate(day)

    val searchTokens: String by lazy {
        listOf(
            patient,
            report,
            test,
            statusLabel,
            work.reviewLabel,
            work.processingLabel,
            work.category,
            work.source,
            day,
            displayDay,
            observations.joinToString(" ") { "${it.name} ${it.value} ${it.unit.orEmpty()} ${it.referenceRange.orEmpty()}" }
        ).joinToString(" ").lowercase()
    }
}

object DiagnosticPresentation {

    private val MANILA_ZONE: ZoneId = ZoneId.of("Asia/Manila")

    private val MONTH_NAMES = listOf(
        "january", "february", "march", "april", "may", "june",
        "july", "august", "september", "october", "november", "december"
    )

    private val MONTH_ABBR = listOf(
        "jan", "feb", "mar", "apr", "may", "jun",
        "jul", "aug", "sep", "oct", "nov", "dec"
    )

    fun recordDay(element: JsonElement?): String {
        if (element == null || element.isJsonNull) return ""
        if (element.isJsonObject) {
            val obj = element.asJsonObject
            val sec = (obj.get("_seconds") ?: obj.get("seconds"))?.takeIf { it.isJsonPrimitive && it.asJsonPrimitive.isNumber }?.asLong
            if (sec != null && sec > 0) {
                return runCatching {
                    Instant.ofEpochSecond(sec).atZone(MANILA_ZONE).toLocalDate().toString()
                }.getOrDefault("")
            }
            return ""
        }
        if (!element.isJsonPrimitive) return ""
        val prim = element.asJsonPrimitive
        if (prim.isNumber) {
            val sec = prim.asLong
            if (sec > 0) {
                return runCatching {
                    Instant.ofEpochSecond(sec).atZone(MANILA_ZONE).toLocalDate().toString()
                }.getOrDefault("")
            }
            return ""
        }
        val raw = prim.asString.trim()
        if (raw.isBlank() || raw.equals("Date not recorded", ignoreCase = true)) return ""

        return runCatching {
            val isoDatePrefix = Regex("^(\\d{4})-(\\d{2})-(\\d{2})").find(raw)
            if (isoDatePrefix != null) {
                val dateStr = isoDatePrefix.value
                if (raw.contains("T") || raw.contains(" ") && (raw.contains("+") || raw.contains("-") || raw.endsWith("Z", ignoreCase = true))) {
                    val cleanOffset = raw.replace(' ', 'T').replace(Regex("([+-][0-9]{2})([0-9]{2})$"), "$1:$2")
                    runCatching {
                        OffsetDateTime.parse(cleanOffset).atZoneSameInstant(MANILA_ZONE).toLocalDate().toString()
                    }.getOrNull() ?: runCatching {
                        Instant.parse(cleanOffset).atZone(MANILA_ZONE).toLocalDate().toString()
                    }.getOrNull() ?: dateStr
                } else {
                    dateStr
                }
            } else if (Regex("^[A-Za-z]{3},", RegexOption.IGNORE_CASE).containsMatchIn(raw)) {
                ZonedDateTime.parse(raw, DateTimeFormatter.RFC_1123_DATE_TIME).withZoneSameInstant(MANILA_ZONE).toLocalDate().toString()
            } else {
                val legacyMatch = Regex("^([A-Za-z]+)\\s+(\\d{1,2}),?\\s+(\\d{4})").find(raw)
                if (legacyMatch != null) {
                    val mRaw = legacyMatch.groupValues[1].lowercase(Locale.ENGLISH)
                    var mIdx = MONTH_NAMES.indexOf(mRaw)
                    if (mIdx < 0) mIdx = MONTH_ABBR.indexOf(mRaw)
                    if (mIdx < 0) mIdx = MONTH_NAMES.indexOfFirst { it.startsWith(mRaw) }
                    if (mIdx >= 0) {
                        val y = legacyMatch.groupValues[3]
                        val m = (mIdx + 1).toString().padStart(2, '0')
                        val d = legacyMatch.groupValues[2].padStart(2, '0')
                        val candidate = "$y-$m-$d"
                        if (runCatching { LocalDate.parse(candidate).toString() == candidate }.getOrDefault(false)) candidate else ""
                    } else ""
                } else {
                    val slashMatch = Regex("^(\\d{1,2})/(\\d{1,2})/(\\d{4})").find(raw)
                    if (slashMatch != null) {
                        val y = slashMatch.groupValues[3]
                        val m = slashMatch.groupValues[1].padStart(2, '0')
                        val d = slashMatch.groupValues[2].padStart(2, '0')
                        val candidate = "$y-$m-$d"
                        if (runCatching { LocalDate.parse(candidate).toString() == candidate }.getOrDefault(false)) candidate else ""
                    } else ""
                }
            }
        }.getOrDefault("")
    }

    fun displayDate(key: String): String {
        if (key.isBlank() || key.equals("Date not recorded", ignoreCase = true)) return "Date not recorded"
        return runCatching {
            val date = LocalDate.parse(key)
            date.format(DateTimeFormatter.ofPattern("MMM d, yyyy", Locale.ENGLISH))
        }.getOrElse {
            val parsed = recordDay(JsonPrimitive(key))
            if (parsed.isNotBlank()) {
                runCatching {
                    LocalDate.parse(parsed).format(DateTimeFormatter.ofPattern("MMM d, yyyy", Locale.ENGLISH))
                }.getOrDefault(key)
            } else {
                key
            }
        }
    }

    val standardCategories = listOf(
        "Complete Blood Count", "Urinalysis", "Fecalysis", "Blood Chemistry",
        "Lipid Profile", "Liver Function Test", "Kidney Function Test",
        "Electrolytes", "X-Ray", "Ultrasound", "ECG", "CT Scan", "MRI"
    )

    fun categoryLabel(category: String?): String {
        return when (category?.lowercase()) {
            "laboratory" -> "Laboratory report"
            "imaging" -> "Imaging report"
            "other" -> "Medical document"
            else -> category?.takeIf { it.isNotBlank() } ?: "Laboratory report"
        }
    }

    fun documentReviewLabel(row: JsonObject): String {
        if (!row.text("replacedBy").isNullOrBlank()) return "Replaced"
        val state = row.text("documentReviewState")
            ?: if (row.text("state") == "verified") "reviewed" else "awaiting-review"
        return when (state) {
            "replacement-requested" -> "Replacement requested"
            "reviewed" -> "Reviewed by doctor"
            else -> "Awaiting doctor review"
        }
    }

    fun documentProcessingLabel(row: JsonObject): String {
        val state = row.text("processingState")
        return when (state) {
            "not-applicable" -> "Original document available"
            "not-started" -> "Original available; extraction not started"
            "queued" -> "Waiting for document reading"
            "reading" -> "Reading document"
            "extracted" -> "Document reading complete"
            "partially-extracted" -> "Some fields need checking"
            "failed" -> "Document reading failed; original remains available"
            "skipped" -> "Document reading stopped; original remains available"
            else -> if (row.has("ocrProvenance")) "Document reading complete" else "Original available"
        }
    }

    fun stateLabel(state: String?): String {
        return when (state?.lowercase()) {
            "verified" -> "Verified"
            "extracted" -> "Needs verification"
            "submitted" -> "Awaiting review"
            "unreviewed-legacy" -> "Older report"
            else -> "Review pending"
        }
    }

    fun labReportName(row: JsonObject): String {
        val ocrName = row.get("ocrProvenance")?.takeIf { it.isJsonObject }?.asJsonObject?.text("sourceFilename")
        if (!ocrName.isNullOrBlank()) return ocrName
        val filename = row.text("filename")
        if (!filename.isNullOrBlank()) {
            return filename.replace(Regex("^[a-f0-9]{32}_", RegexOption.IGNORE_CASE), "")
        }
        return "Lab report"
    }

    fun rangeText(value: JsonElement?): String {
        if (value == null || value.isJsonNull) return ""
        if (value.isJsonObject) {
            return value.asJsonObject.entrySet().joinToString(" · ") { "${it.key}: ${it.value.asString}" }
        }
        if (value.isJsonArray) {
            return value.asJsonArray.joinToString(" – ") { it.asString }
        }
        return value.asString
    }

    fun doctorReportWork(row: JsonObject): PresentedDoctorReportWork {
        val original = !row.text("filename").isNullOrBlank() || !row.text("fileUrl").isNullOrBlank()
        val replaced = !row.text("replacedBy").isNullOrBlank()
        val replacement = row.text("documentReviewState") == "replacement-requested"
        val reviewed = row.text("documentReviewState") == "reviewed" || row.text("state") == "verified"
        val isLegacy = row.text("sourceCollection") == "laboratories" || row.recordId()?.startsWith("legacy:") == true
        val isLabCategory = row.text("documentCategory").isNullOrBlank() || row.text("documentCategory") == "laboratory"
        val reading = row.text("processingState") in listOf("queued", "reading")
        val hasBiomarkers = row.get("biomarkers")?.takeIf { it.isJsonArray }?.asJsonArray?.let { it.size() > 0 } == true

        val awaitingDoctor = !replaced && !replacement && !reviewed
        val reviewedWorklist = !replaced && reviewed
        val awaitingReplacement = !replaced && replacement
        val needsVerification = !replaced && !replacement && !isLegacy && isLabCategory && !reading && row.text("state") != "verified" && hasBiomarkers

        val reviewLabel = if (original) documentReviewLabel(row) else if (reviewed) "Reviewed by doctor" else "Awaiting doctor review"
        val processingLabel = documentProcessingLabel(row)
        val category = categoryLabel(row.text("documentCategory"))
        val intakeLabel = if (row.text("intakeState") == "checked") "Intake checked" else "Intake not yet checked"
        val source = when (row.text("uploaderRole")) {
            "Patient" -> "Patient upload"
            "Secretary" -> "Secretary upload"
            null, "" -> "Upload source not recorded"
            else -> "Clinic upload"
        }

        return PresentedDoctorReportWork(
            awaitingDoctor = awaitingDoctor,
            reviewed = reviewedWorklist,
            awaitingReplacement = awaitingReplacement,
            needsVerification = needsVerification,
            reviewLabel = reviewLabel,
            processingLabel = processingLabel,
            category = category,
            intakeLabel = intakeLabel,
            source = source
        )
    }

    fun presentObservation(item: JsonElement?): PresentedDiagnosticObservation? {
        if (item == null || !item.isJsonObject) return null
        val obj = item.asJsonObject
        val name = obj.text("name")?.trim() ?: "Observation name not recorded"
        val rawVal = obj.get("value")
        val value = when {
            rawVal == null || rawVal.isJsonNull -> "Result not recorded"
            rawVal.isJsonPrimitive && rawVal.asJsonPrimitive.isNumber -> rawVal.asString
            else -> obj.text("value")?.trim() ?: "Result not recorded"
        }
        val unit = obj.text("unit")?.trim() ?: obj.text("units")?.trim()
        val range = rangeText(obj.get("referenceRange") ?: obj.get("ref"))
        val status = obj.text("status")?.trim() ?: "uninterpreted"
        val sourceText = obj.text("sourceText")
        val sourceObj = obj.get("source")?.takeIf { it.isJsonObject }?.asJsonObject
        val page = sourceObj?.get("page")?.takeIf { it.isJsonPrimitive && it.asJsonPrimitive.isNumber }?.asInt
        val line = sourceObj?.get("line")?.takeIf { it.isJsonPrimitive && it.asJsonPrimitive.isNumber }?.asInt
        val method = obj.text("method")

        return PresentedDiagnosticObservation(
            name = name,
            value = value,
            unit = unit.takeIf { !it.isNullOrBlank() },
            referenceRange = range.takeIf { it.isNotBlank() },
            status = status,
            sourceText = sourceText,
            page = page,
            line = line,
            method = method,
            raw = obj
        )
    }

    fun presentReport(row: JsonObject): PresentedDiagnosticReport {
        val id = requireNotNull(row.recordId() ?: row.text("id")) { "Diagnostic report must have an ID" }
        val patientId = row.text("patientId") ?: row.text("patient_id")
        val rawPatient = row.text("patient")
        val assigned = !patientId.isNullOrBlank()
        val patient = if (assigned) {
            rawPatient?.takeIf { it.isNotBlank() } ?: "Assigned patient"
        } else {
            "Patient assignment required"
        }

        val test = row.text("test")?.takeIf { it.isNotBlank() } ?: "Test type not recorded"
        val day = recordDay(row.get("reportedAt")).ifBlank {
            recordDay(row.get("collectedAt")).ifBlank {
                recordDay(row.get("date")).ifBlank {
                    recordDay(row.get("created_at"))
                }
            }
        }
        val state = row.text("state")?.lowercase() ?: "unreviewed-legacy"
        val statusLabel = stateLabel(state)
        val work = doctorReportWork(row)
        val filename = row.text("filename")
        val fileUrl = row.text("fileUrl")
        val isPdf = filename?.endsWith(".pdf", ignoreCase = true) == true || fileUrl?.contains(".pdf", ignoreCase = true) == true
        val hasOriginal = !filename.isNullOrBlank() || !fileUrl.isNullOrBlank()
        val processingState = row.text("processingState") ?: "not-applicable"
        val processingMessage = row.text("processingMessage")
        val documentReviewState = row.text("documentReviewState")
        val replacementReason = row.text("replacementReason")
        val replacedBy = row.text("replacedBy")
        val multiplePatients = row.get("sourceIdentityReview")?.takeIf { it.isJsonObject }?.asJsonObject?.get("multiplePatients")?.let {
            runCatching { it.asBoolean }.getOrDefault(false)
        } == true
        val revision = row.get("revision")?.takeIf { it.isJsonPrimitive && it.asJsonPrimitive.isNumber }?.asInt ?: 0
        val notes = row.text("notes")
        val submissionNotes = row.text("submissionNotes")
        val legacy = row.text("sourceCollection") == "laboratories" || id.startsWith("legacy:")
        val laboratory = row.text("documentCategory").isNullOrBlank() || row.text("documentCategory") == "laboratory"

        val observations = row.get("biomarkers")?.takeIf { it.isJsonArray }?.asJsonArray?.mapNotNull {
            presentObservation(it)
        } ?: emptyList()

        return PresentedDiagnosticReport(
            id = id,
            patient = patient,
            patientId = patientId,
            assigned = assigned,
            report = labReportName(row),
            test = test,
            day = day,
            state = state,
            statusLabel = statusLabel,
            work = work,
            isPdf = isPdf,
            hasOriginal = hasOriginal,
            fileUrl = fileUrl,
            filename = filename,
            processingState = processingState,
            processingMessage = processingMessage,
            documentReviewState = documentReviewState,
            replacementReason = replacementReason,
            replacedBy = replacedBy,
            multiplePatients = multiplePatients,
            revision = revision,
            observations = observations,
            notes = notes,
            submissionNotes = submissionNotes,
            legacy = legacy,
            laboratory = laboratory,
            raw = row
        )
    }

    fun filterAndSortReports(
        reports: List<PresentedDiagnosticReport>,
        worklist: String = "awaitingDoctor",
        statusFilter: String = "All",
        testFilter: String = "All",
        query: String = "",
        sortOrder: String = "date"
    ): List<PresentedDiagnosticReport> {
        val needle = query.trim().lowercase()

        val filtered = reports.filter { row ->
            // Worklist filter
            val matchesWorklist = when (worklist) {
                "awaitingDoctor" -> row.work.awaitingDoctor
                "needsVerification" -> row.work.needsVerification
                "reviewed" -> row.work.reviewed
                "awaitingReplacement" -> row.work.awaitingReplacement
                "all" -> true
                else -> true
            }

            // Search query matching
            val matchesQuery = needle.isEmpty() || row.searchTokens.contains(needle)

            // Status filter
            val matchesStatus = when (statusFilter) {
                "All" -> true
                "pending" -> row.state != "verified"
                "unassigned" -> !row.assigned
                else -> row.state.equals(statusFilter, ignoreCase = true)
            }

            // Test category filter
            val matchesTest = testFilter == "All" || row.test.equals(testFilter, ignoreCase = true)

            matchesWorklist && matchesQuery && matchesStatus && matchesTest
        }

        return when (sortOrder) {
            "patient" -> filtered.sortedWith(compareBy({ it.patient.lowercase() }, { it.id }))
            "test" -> filtered.sortedWith(compareBy({ it.test.lowercase() }, { it.id }))
            "date" -> filtered.sortedWith(compareByDescending<PresentedDiagnosticReport> { it.day }.thenBy { it.id })
            else -> filtered.sortedWith(compareByDescending<PresentedDiagnosticReport> { it.day }.thenBy { it.id })
        }
    }
}

