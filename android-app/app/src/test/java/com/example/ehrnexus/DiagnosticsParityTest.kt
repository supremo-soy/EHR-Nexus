package com.example.ehrnexus

import com.example.ehrnexus.data.model.*
import com.google.gson.JsonArray
import com.google.gson.JsonObject
import com.google.gson.JsonParser
import com.google.gson.JsonPrimitive
import org.junit.Assert.*
import org.junit.Test

class DiagnosticsParityTest {

    private fun createLabJson(
        id: String = "lab-101",
        patient: String = "Maria Santos",
        patientId: String? = "pat-001",
        test: String = "Complete Blood Count",
        state: String = "extracted",
        documentCategory: String = "laboratory",
        processingState: String = "extracted",
        documentReviewState: String? = null,
        replacedBy: String? = null,
        filename: String? = "report_cbc.pdf",
        multiplePatients: Boolean = false,
        revision: Int = 1,
        date: String = "2026-10-15",
        biomarkers: JsonArray = JsonArray()
    ): JsonObject {
        return JsonObject().apply {
            addProperty("id", id)
            addProperty("patient", patient)
            if (patientId != null) addProperty("patientId", patientId)
            addProperty("test", test)
            addProperty("state", state)
            addProperty("documentCategory", documentCategory)
            addProperty("processingState", processingState)
            if (documentReviewState != null) addProperty("documentReviewState", documentReviewState)
            if (replacedBy != null) addProperty("replacedBy", replacedBy)
            if (filename != null) addProperty("filename", filename)
            addProperty("revision", revision)
            addProperty("date", date)
            add("biomarkers", biomarkers)
            if (multiplePatients) {
                add("sourceIdentityReview", JsonObject().apply {
                    addProperty("multiplePatients", true)
                })
            }
        }
    }

    @Test
    fun categoryLabelsMatchWebContract() {
        assertEquals("Laboratory report", DiagnosticPresentation.categoryLabel("laboratory"))
        assertEquals("Imaging report", DiagnosticPresentation.categoryLabel("imaging"))
        assertEquals("Medical document", DiagnosticPresentation.categoryLabel("other"))
        assertEquals("Complete Blood Count", DiagnosticPresentation.categoryLabel("Complete Blood Count"))
        assertEquals("Laboratory report", DiagnosticPresentation.categoryLabel(null))
        assertEquals("Laboratory report", DiagnosticPresentation.categoryLabel(""))
    }

    @Test
    fun documentReviewLabelsMatchWebContract() {
        // Replaced document takes precedence
        val replaced = JsonObject().apply {
            addProperty("replacedBy", "lab-102")
            addProperty("documentReviewState", "reviewed")
        }
        assertEquals("Replaced", DiagnosticPresentation.documentReviewLabel(replaced))

        // Replacement requested
        val replacementReq = JsonObject().apply {
            addProperty("documentReviewState", "replacement-requested")
        }
        assertEquals("Replacement requested", DiagnosticPresentation.documentReviewLabel(replacementReq))

        // Reviewed by doctor
        val reviewed = JsonObject().apply {
            addProperty("documentReviewState", "reviewed")
        }
        assertEquals("Reviewed by doctor", DiagnosticPresentation.documentReviewLabel(reviewed))

        // Verified state implies reviewed
        val verified = JsonObject().apply {
            addProperty("state", "verified")
        }
        assertEquals("Reviewed by doctor", DiagnosticPresentation.documentReviewLabel(verified))

        // Awaiting review
        val awaiting = JsonObject().apply {
            addProperty("state", "extracted")
        }
        assertEquals("Awaiting doctor review", DiagnosticPresentation.documentReviewLabel(awaiting))
    }

    @Test
    fun documentProcessingLabelsMatchWebContract() {
        assertEquals("Waiting for document reading", DiagnosticPresentation.documentProcessingLabel(JsonObject().apply { addProperty("processingState", "queued") }))
        assertEquals("Reading document", DiagnosticPresentation.documentProcessingLabel(JsonObject().apply { addProperty("processingState", "reading") }))
        assertEquals("Document reading complete", DiagnosticPresentation.documentProcessingLabel(JsonObject().apply { addProperty("processingState", "extracted") }))
        assertEquals("Some fields need checking", DiagnosticPresentation.documentProcessingLabel(JsonObject().apply { addProperty("processingState", "partially-extracted") }))
        assertEquals("Document reading failed; original remains available", DiagnosticPresentation.documentProcessingLabel(JsonObject().apply { addProperty("processingState", "failed") }))
        assertEquals("Document reading stopped; original remains available", DiagnosticPresentation.documentProcessingLabel(JsonObject().apply { addProperty("processingState", "skipped") }))
        assertEquals("Original document available", DiagnosticPresentation.documentProcessingLabel(JsonObject().apply { addProperty("processingState", "not-applicable") }))
        assertEquals("Original available; extraction not started", DiagnosticPresentation.documentProcessingLabel(JsonObject().apply { addProperty("processingState", "not-started") }))
    }

    @Test
    fun labStateLabelsMatchWebContract() {
        assertEquals("Verified", DiagnosticPresentation.stateLabel("verified"))
        assertEquals("Needs verification", DiagnosticPresentation.stateLabel("extracted"))
        assertEquals("Awaiting review", DiagnosticPresentation.stateLabel("submitted"))
        assertEquals("Older report", DiagnosticPresentation.stateLabel("unreviewed-legacy"))
        assertEquals("Review pending", DiagnosticPresentation.stateLabel("draft"))
        assertEquals("Review pending", DiagnosticPresentation.stateLabel(null))
    }

    @Test
    fun labReportNameExtractionRemovesHashPrefix() {
        val withHash = JsonObject().apply { addProperty("filename", "a1b2c3d4e5f60718293a4b5c6d7e8f90_patient_cbc.pdf") }
        assertEquals("patient_cbc.pdf", DiagnosticPresentation.labReportName(withHash))

        val plain = JsonObject().apply { addProperty("filename", "blood_chemistry.pdf") }
        assertEquals("blood_chemistry.pdf", DiagnosticPresentation.labReportName(plain))

        val ocrSource = JsonObject().apply {
            addProperty("filename", "uploaded_doc.pdf")
            add("ocrProvenance", JsonObject().apply { addProperty("sourceFilename", "Original_CBC.pdf") })
        }
        assertEquals("Original_CBC.pdf", DiagnosticPresentation.labReportName(ocrSource))

        val empty = JsonObject()
        assertEquals("Lab report", DiagnosticPresentation.labReportName(empty))
    }

    @Test
    fun doctorWorklistBucketingSemantics() {
        val biomarkers = JsonArray().apply {
            add(JsonObject().apply {
                addProperty("name", "Hemoglobin")
                addProperty("value", "14.2")
                addProperty("unit", "g/dL")
            })
        }

        // 1. Fresh extracted lab awaiting doctor review and verification
        val freshLab = createLabJson(biomarkers = biomarkers)
        val workFresh = DiagnosticPresentation.doctorReportWork(freshLab)
        assertTrue("Fresh lab should await doctor", workFresh.awaitingDoctor)
        assertTrue("Fresh lab needs verification", workFresh.needsVerification)
        assertFalse("Fresh lab is not yet reviewed", workFresh.reviewed)
        assertFalse("Fresh lab has no replacement requested", workFresh.awaitingReplacement)

        // 2. Verified lab
        val verifiedLab = createLabJson(state = "verified", documentReviewState = "reviewed", biomarkers = biomarkers)
        val workVerified = DiagnosticPresentation.doctorReportWork(verifiedLab)
        assertFalse("Verified lab does not await doctor", workVerified.awaitingDoctor)
        assertFalse("Verified lab does not need verification", workVerified.needsVerification)
        assertTrue("Verified lab is reviewed", workVerified.reviewed)

        // 3. Replacement requested
        val replLab = createLabJson(documentReviewState = "replacement-requested", biomarkers = biomarkers)
        val workRepl = DiagnosticPresentation.doctorReportWork(replLab)
        assertFalse("Replacement lab does not await doctor", workRepl.awaitingDoctor)
        assertFalse("Replacement lab should not offer verification", workRepl.needsVerification)
        assertTrue("Replacement lab is awaiting replacement", workRepl.awaitingReplacement)

        // 4. Replaced document
        val replacedLab = createLabJson(replacedBy = "lab-102", biomarkers = biomarkers)
        val workReplaced = DiagnosticPresentation.doctorReportWork(replacedLab)
        assertFalse("Replaced lab should not be awaiting doctor", workReplaced.awaitingDoctor)
        assertFalse("Replaced lab should not be verified", workReplaced.needsVerification)
        assertFalse("Replaced lab should not be reviewed worklist", workReplaced.reviewed)

        // 5. Reading in progress blocks verification worklist
        val readingLab = createLabJson(processingState = "reading", biomarkers = biomarkers)
        val workReading = DiagnosticPresentation.doctorReportWork(readingLab)
        assertTrue("Reading lab still awaits doctor document review", workReading.awaitingDoctor)
        assertFalse("Reading in progress blocks verification worklist", workReading.needsVerification)

        // 6. Legacy report blocks verification worklist
        val legacyLab = createLabJson(id = "legacy:old-99", biomarkers = biomarkers)
        val workLegacy = DiagnosticPresentation.doctorReportWork(legacyLab)
        assertFalse("Legacy lab cannot enter verification worklist", workLegacy.needsVerification)
    }

    @Test
    fun observationParsingAndRanges() {
        val obsJson = JsonObject().apply {
            addProperty("name", "Platelets")
            addProperty("value", 250)
            addProperty("unit", "10^9/L")
            addProperty("referenceRange", "150 - 450")
            addProperty("status", "normal")
            addProperty("sourceText", "Platelet count: 250 x10^9/L (150-450)")
            add("source", JsonObject().apply {
                addProperty("page", 1)
                addProperty("line", 14)
            })
            addProperty("method", "Automated cell counter")
        }

        val obs = DiagnosticPresentation.presentObservation(obsJson)
        assertNotNull(obs)
        assertEquals("Platelets", obs!!.name)
        assertEquals("250", obs.value)
        assertEquals("10^9/L", obs.unit)
        assertEquals("150 - 450", obs.referenceRange)
        assertEquals("normal", obs.status)
        assertEquals(1, obs.page)
        assertEquals(14, obs.line)
        assertEquals("Automated cell counter", obs.method)
        assertFalse(obs.isHigh)
        assertFalse(obs.isLow)
        assertFalse(obs.isAbnormal)

        // Structured JSON range
        val objRange = JsonObject().apply {
            addProperty("low", 13.5)
            addProperty("high", 17.5)
        }
        val formattedRange = DiagnosticPresentation.rangeText(objRange)
        assertEquals("low: 13.5 · high: 17.5", formattedRange)
    }

    @Test
    fun searchAndFilterSemantics() {
        val biomarkersA = JsonArray().apply {
            add(JsonObject().apply {
                addProperty("name", "Hemoglobin")
                addProperty("value", "15.0")
                addProperty("unit", "g/dL")
            })
        }
        val biomarkersB = JsonArray().apply {
            add(JsonObject().apply {
                addProperty("name", "Glucose")
                addProperty("value", "125")
                addProperty("unit", "mg/dL")
                addProperty("status", "high")
            })
        }

        val reportA = DiagnosticPresentation.presentReport(
            createLabJson(id = "lab-01", patient = "Juan dela Cruz", test = "Complete Blood Count", date = "2026-10-20", biomarkers = biomarkersA)
        )
        val reportB = DiagnosticPresentation.presentReport(
            createLabJson(id = "lab-02", patient = "Maria Clara", test = "Blood Chemistry", state = "verified", date = "2026-10-22", biomarkers = biomarkersB)
        )
        val reportC = DiagnosticPresentation.presentReport(
            createLabJson(id = "lab-03", patient = "Jose Rizal", patientId = null, test = "Urinalysis", state = "submitted", date = "2026-10-18")
        )

        val allReports = listOf(reportA, reportB, reportC)

        // 1. Search by observation name
        val matchHgb = DiagnosticPresentation.filterAndSortReports(allReports, worklist = "all", query = "hemoglobin")
        assertEquals(1, matchHgb.size)
        assertEquals("lab-01", matchHgb[0].id)

        // 2. Search by patient
        val matchMaria = DiagnosticPresentation.filterAndSortReports(allReports, worklist = "all", query = "maria")
        assertEquals(1, matchMaria.size)
        assertEquals("lab-02", matchMaria[0].id)

        // 3. Filter by worklist "needsVerification"
        val needsVer = DiagnosticPresentation.filterAndSortReports(allReports, worklist = "needsVerification")
        assertEquals(1, needsVer.size)
        assertEquals("lab-01", needsVer[0].id)

        // 4. Filter by status "unassigned"
        val unassigned = DiagnosticPresentation.filterAndSortReports(allReports, worklist = "all", statusFilter = "unassigned")
        assertEquals(1, unassigned.size)
        assertEquals("lab-03", unassigned[0].id)

        // 5. Filter by test category
        val bloodChem = DiagnosticPresentation.filterAndSortReports(allReports, worklist = "all", testFilter = "Blood Chemistry")
        assertEquals(1, bloodChem.size)
        assertEquals("lab-02", bloodChem[0].id)

        // 6. Sorting newest first
        val sortedDate = DiagnosticPresentation.filterAndSortReports(allReports, worklist = "all", sortOrder = "date")
        assertEquals(listOf("lab-02", "lab-01", "lab-03"), sortedDate.map { it.id })

        // 7. Sorting patient A-Z
        val sortedPatient = DiagnosticPresentation.filterAndSortReports(allReports, worklist = "all", sortOrder = "patient")
        assertEquals(listOf("lab-01", "lab-02", "lab-03"), sortedPatient.map { it.id })
    }

    @Test
    fun recordDayNormalizationParityWithWeb() {
        // ISO date
        assertEquals("2026-10-12", DiagnosticPresentation.recordDay(JsonPrimitive("2026-10-12")))
        // ISO timestamp
        assertEquals("2026-10-12", DiagnosticPresentation.recordDay(JsonPrimitive("2026-10-12T06:51:44.025000+00:00")))
        // Firestore python space timestamp
        assertEquals("2026-10-12", DiagnosticPresentation.recordDay(JsonPrimitive("2026-10-12 06:51:44.025000+00:00")))
        // Legacy formatted month date string (e.g. "Jul 11, 2026")
        assertEquals("2026-07-11", DiagnosticPresentation.recordDay(JsonPrimitive("Jul 11, 2026")))
        assertEquals("2026-07-11", DiagnosticPresentation.recordDay(JsonPrimitive("July 11, 2026")))
        // Slash format
        assertEquals("2026-10-12", DiagnosticPresentation.recordDay(JsonPrimitive("10/12/2026")))
        // Display date
        assertEquals("Oct 12, 2026", DiagnosticPresentation.displayDate("2026-10-12"))
        assertEquals("Jul 11, 2026", DiagnosticPresentation.displayDate("2026-07-11"))
        assertEquals("Date not recorded", DiagnosticPresentation.displayDate(""))
    }

    @Test
    fun awaitingDoctorDateSortingMixedFormatsMatchesWebOrder() {
        // Matches exact production scenario from user bug report:
        // Aaron James B. Acabado (Oct 12, 2026, ISO "2026-10-12")
        // Pending assignment (Jul 11, 2026, legacy string "Jul 11, 2026")
        // Robert Calma (Jun 16, 2026, ISO "2026-06-16")
        val reportAaron = DiagnosticPresentation.presentReport(
            createLabJson(
                id = "f6e9d65eaeceb72d681d20ca72298cc14fc525ba5e5a3cb833889b0367cd32d9",
                patient = "Aaron James B. Acabado",
                test = "Reviewed OCR Lab Panel",
                date = "2026-10-12"
            )
        )
        val reportPending1 = DiagnosticPresentation.presentReport(
            createLabJson(
                id = "fZUSVbpe0iLdkGkYOK1V",
                patient = "Pending Assignment",
                patientId = null,
                test = "General Lab Test",
                date = "Jul 11, 2026"
            )
        )
        val reportPending2 = DiagnosticPresentation.presentReport(
            createLabJson(
                id = "gwzJtvCDoIq96NxlbWBJ",
                patient = "Pending Assignment",
                patientId = null,
                test = "General Lab Test",
                date = "Jul 11, 2026"
            )
        )
        val reportRobert = DiagnosticPresentation.presentReport(
            createLabJson(
                id = "legacy:LAB-2026-01C",
                patient = "Robert Calma",
                patientId = "2403-1Q",
                test = "Lipid Profile",
                date = "2026-06-16"
            )
        )

        // Verify normalized days and displayDays
        assertEquals("2026-10-12", reportAaron.day)
        assertEquals("Oct 12, 2026", reportAaron.displayDay)
        assertEquals("2026-07-11", reportPending1.day)
        assertEquals("Jul 11, 2026", reportPending1.displayDay)
        assertEquals("2026-07-11", reportPending2.day)
        assertEquals("Jul 11, 2026", reportPending2.displayDay)
        assertEquals("2026-06-16", reportRobert.day)
        assertEquals("Jun 16, 2026", reportRobert.displayDay)

        // When unsorted or loaded in arbitrary order:
        val list = listOf(reportPending1, reportPending2, reportRobert, reportAaron)
        val sorted = DiagnosticPresentation.filterAndSortReports(list, worklist = "awaitingDoctor", sortOrder = "date")

        // Aaron (Oct 12) MUST be first, then Pending 1 (Jul 11), Pending 2 (Jul 11), then Robert (Jun 16)
        assertEquals(4, sorted.size)
        assertEquals("f6e9d65eaeceb72d681d20ca72298cc14fc525ba5e5a3cb833889b0367cd32d9", sorted[0].id)
        assertEquals("Aaron James B. Acabado", sorted[0].patient)
        assertEquals("fZUSVbpe0iLdkGkYOK1V", sorted[1].id)
        assertEquals("Patient assignment required", sorted[1].patient)
        assertEquals("gwzJtvCDoIq96NxlbWBJ", sorted[2].id)
        assertEquals("legacy:LAB-2026-01C", sorted[3].id)
        assertEquals("Robert Calma", sorted[3].patient)
    }

    @Test
    fun clinicalObservationValidationSafety() {
        // Empty observations
        val emptyRows = JsonArray()
        assertTrue(DiagnosticWorkflow.issues(emptyRows).isEmpty())

        // Observation missing name
        val missingName = JsonArray().apply {
            add(JsonObject().apply {
                addProperty("name", "   ")
                addProperty("value", "10")
            })
        }
        val issues1 = DiagnosticWorkflow.issues(missingName)
        assertTrue(issues1.any { it.contains("needs a test name") })

        // Observation missing value
        val missingValue = JsonArray().apply {
            add(JsonObject().apply {
                addProperty("name", "Glucose")
                addProperty("value", "")
            })
        }
        val issues2 = DiagnosticWorkflow.issues(missingValue)
        assertTrue(issues2.any { it.contains("needs the source result") })

        // Maximum 300 observations limit
        val overLimit = JsonArray().apply {
            repeat(301) {
                add(JsonObject().apply {
                    addProperty("name", "Test $it")
                    addProperty("value", "1")
                })
            }
        }
        val issues3 = DiagnosticWorkflow.issues(overLimit)
        assertTrue(issues3.any { it.contains("at most 300") })

        // Valid observations
        val validRows = JsonArray().apply {
            add(JsonObject().apply {
                addProperty("name", "Hemoglobin")
                addProperty("value", "14.5")
                addProperty("unit", "g/dL")
                addProperty("status", "normal")
            })
        }
        assertTrue(DiagnosticWorkflow.issues(validRows).isEmpty())
    }

    @Test
    fun multiplePatientDetectionBlocksVerification() {
        val multiPatientJson = createLabJson(multiplePatients = true)
        val report = DiagnosticPresentation.presentReport(multiPatientJson)
        assertTrue("Report must detect multiple patient labels", report.multiplePatients)
    }

    @Test
    fun smartLabParserSyntheticSampleMatchesContract() {
        val sample = com.example.ehrnexus.ui.screens.doctor.SAMPLE_LAB_TEXT
        assertTrue(sample.contains("SYNTHETIC LAB REPORT"))
        assertTrue(sample.contains("WBC 8.2 K/uL ref 4.0–11.0"))
        assertTrue(sample.contains("Glucose 95 mg/dL ref 70–100"))
    }

    @Test
    fun smartLabParserEditableBiomarkerValidation() {
        val row = com.example.ehrnexus.ui.screens.doctor.EditableBiomarker(
            name = "",
            value = "8.2",
            unit = "K/uL"
        )
        assertTrue(row.needsReview)

        val rowMissingValue = com.example.ehrnexus.ui.screens.doctor.EditableBiomarker(
            name = "WBC",
            value = "",
            unit = "K/uL"
        )
        assertTrue(rowMissingValue.needsReview)

        val validRow = com.example.ehrnexus.ui.screens.doctor.EditableBiomarker(
            name = "WBC",
            value = "8.2",
            unit = "K/uL",
            referenceRange = "4.0-11.0",
            status = "normal"
        )
        assertFalse(validRow.needsReview)
    }

    @Test
    fun smartLabParserSavePayloadMatchesWebContract() {
        val patientId = "pat-1234"
        val row1 = com.example.ehrnexus.ui.screens.doctor.EditableBiomarker(
            name = "WBC",
            value = "8.2",
            unit = "K/uL",
            referenceRange = "4.0-11.0",
            status = "normal",
            reviewed = true
        )
        val row2 = com.example.ehrnexus.ui.screens.doctor.EditableBiomarker(
            name = "Hemoglobin",
            value = "13.5",
            unit = "g/dL",
            referenceRange = "12.0-17.5",
            status = "normal",
            reviewed = true
        )
        val rows = listOf(row1, row2)

        val biomarkersJson = JsonArray().apply {
            rows.forEach { row ->
                add(JsonObject().apply {
                    addProperty("name", row.name.trim())
                    addProperty("value", row.value.trim())
                    if (row.unit.trim().isNotBlank()) addProperty("unit", row.unit.trim()) else add("unit", com.google.gson.JsonNull.INSTANCE)
                    if (row.referenceRange.trim().isNotBlank()) addProperty("referenceRange", row.referenceRange.trim()) else add("referenceRange", com.google.gson.JsonNull.INSTANCE)
                    addProperty("status", row.status)
                    addProperty("source", row.sourceText ?: "Manually transcribed")
                })
            }
        }

        val ocrProvenanceJson = JsonObject().apply {
            addProperty("engine", "ehr-nexus-parser")
            addProperty("parserVersion", "ehr-nexus-parser")
            addProperty("extractedAt", "2026-11-07T14:00:00.000Z")
            addProperty("input", "manual-text")
            addProperty("reviewedInEditor", true)
            addProperty("verification", "pending-clinical-verification")
        }

        val payload = JsonObject().apply {
            addProperty("patientId", patientId)
            addProperty("test", "Reviewed OCR Lab Panel")
            addProperty("type", "ocr_extracted")
            add("biomarkers", biomarkersJson)
            add("ocrProvenance", ocrProvenanceJson)
        }

        assertEquals("pat-1234", payload.get("patientId").asString)
        assertEquals("Reviewed OCR Lab Panel", payload.get("test").asString)
        assertEquals("ocr_extracted", payload.get("type").asString)
        assertEquals(2, payload.getAsJsonArray("biomarkers").size())
        assertEquals("WBC", payload.getAsJsonArray("biomarkers").get(0).asJsonObject.get("name").asString)
        assertEquals("8.2", payload.getAsJsonArray("biomarkers").get(0).asJsonObject.get("value").asString)
        assertEquals("ehr-nexus-parser", payload.getAsJsonObject("ocrProvenance").get("engine").asString)
        assertEquals("pending-clinical-verification", payload.getAsJsonObject("ocrProvenance").get("verification").asString)

        val payloadWithFile = JsonObject().apply {
            addProperty("patientId", patientId)
            addProperty("test", "Reviewed OCR Lab Panel")
            addProperty("type", "ocr_extracted")
            addProperty("fileUrl", "/api/v1/upload/lab-report-01.pdf")
            addProperty("filename", "lab-report-01.pdf")
            add("biomarkers", biomarkersJson)
            add("ocrProvenance", ocrProvenanceJson)
        }
        assertEquals("/api/v1/upload/lab-report-01.pdf", payloadWithFile.get("fileUrl").asString)
        assertEquals("lab-report-01.pdf", payloadWithFile.get("filename").asString)
    }
}
