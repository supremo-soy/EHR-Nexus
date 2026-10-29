package com.example.ehrnexus

import com.example.ehrnexus.data.model.*
import com.google.gson.*
import org.junit.Assert.*
import org.junit.Test
import java.io.File
import java.io.IOException

class DiagnosticWorkflowTest {
    private fun fixture():JsonObject {
        val file=generateSequence(File(System.getProperty("user.dir"))){it.parentFile}.map {File(it,"security-tests/fixtures/android-diagnostic-contract.json")}.first {it.isFile}
        return JsonParser.parseString(file.readText()).asJsonObject
    }
    @Test fun sharedSourceRetainsStructuredRangesAndPageLineMethodMetadata() {
        val row=fixture().getAsJsonObject("source")
        assertEquals(row,DiagnosticWorkflow.source(row,"native-source"))
        assertTrue(DiagnosticWorkflow.issues(row.getAsJsonArray("biomarkers")).isEmpty())
        val changed=row.getAsJsonArray("biomarkers").deepCopy();changed[0].asJsonObject.addProperty("value","8.3")
        assertEquals(fixture()["correctedObservation"],changed[0])
        assertEquals(1,changed[0].asJsonObject.getAsJsonObject("source")["page"].asInt)
    }
    @Test fun revisionGenerationAndChecksumChangesInvalidateSourceComparison() {
        val row=fixture().getAsJsonObject("source");val version=DiagnosticWorkflow.sourceVersion(row)
        listOf("revision","processingGeneration","observationRevision").forEach {key->val changed=row.deepCopy().apply {addProperty(key,9)};assertFalse(WorkspaceDraft.same(version,DiagnosticWorkflow.sourceVersion(changed)))}
        val changed=row.deepCopy();changed.getAsJsonObject("sourceIdentityReview").addProperty("sourceSha256","changed")
        assertFalse(WorkspaceDraft.same(version,DiagnosticWorkflow.sourceVersion(changed)))
        assertEquals(row.getAsJsonObject("sourceIdentityReview"),version.getAsJsonObject("sourceIdentityReview"))
    }
    @Test fun futureObservationMetadataCannotBeSilentlyDroppedByCorrection() {
        val rows=fixture().getAsJsonObject("source").getAsJsonArray("biomarkers").deepCopy()
        rows[0].asJsonObject.add("futureClinicalField",JsonParser.parseString("""{"value":null,"affirmed":false}"""))
        assertTrue(DiagnosticWorkflow.issues(rows).any {it.contains("unsupported metadata")})
        assertTrue(rows[0].asJsonObject.has("futureClinicalField"))
    }
    @Test fun malformedResultsAndConflictingUnitsCannotBecomeValidObservations() {
        val rows=fixture().getAsJsonObject("source").getAsJsonArray("biomarkers").deepCopy()
        rows[0].asJsonObject.addProperty("value",true);assertTrue(DiagnosticWorkflow.issues(rows).isNotEmpty())
        rows[0].asJsonObject.addProperty("value","8.2");rows[0].asJsonObject.addProperty("units","mmol/L")
        assertTrue(DiagnosticWorkflow.issues(rows).any {it.contains("conflicting")})
        val report=fixture().getAsJsonObject("source").deepCopy().apply {remove("revision")}
        try {DiagnosticWorkflow.source(report,"native-source");fail("Revision is required")}catch(_:IOException){}
    }
    @Test fun taskResponseMustMatchRetainedOwnerPatientAndExplicitState() {
        val response=JsonParser.parseString("""{"ownerId":"doctor-a","patientId":"record-a","status":"PENDING","result":null}""").asJsonObject
        assertEquals(response,DiagnosticWorkflow.task(response,"doctor-a","record-a"))
        for(change in listOf("ownerId" to "doctor-b","patientId" to "record-b","status" to "UNKNOWN")){
            try {DiagnosticWorkflow.task(response.deepCopy().apply {addProperty(change.first,change.second)},"doctor-a","record-a");fail("Wrong task must fail")}catch(_:IOException){}
        }
        try {DiagnosticWorkflow.task(response.deepCopy().apply {addProperty("status","SUCCESS")},"doctor-a","record-a");fail("Malformed success must fail")}catch(_:IOException){}
    }
    @Test fun analysisSnapshotKeepsFalseUnknownAndCurrentUnitsButExcludesUnrelatedCommands() {
        val form=JsonParser.parseString("""{"subjective":"Synthetic cough","objective":"Source examination","isPregnant":null,"supplementalOxygen":false,"temp":98.6,"temperatureUnit":"F","ordersMeds":[{"name":"not AI input"}],"completionCommand":{"idempotencyKey":"never sent to AI"}}""").asJsonObject
        val current=DiagnosticWorkflow.analysisCurrent(form,null)
        assertTrue(current["isPregnant"].isJsonNull);assertFalse(current["supplementalOxygen"].asBoolean)
        assertEquals("F",current.text("temperatureUnit"));assertFalse(current.has("ordersMeds"));assertFalse(current.has("completionCommand"))
        assertFalse(current.has("rr"));assertFalse(current.has("age"))
    }
    @Test fun findingInterpretationChoicesMatchTheServerContractFixture() {
        val expected=fixture().getAsJsonObject("interpretation")
        DiagnosticWorkflow.interpretations.forEach {(key,values)->assertEquals(expected.getAsJsonArray(key).map {it.asString},values)}
        assertEquals(setOf("assertion","temporality","experiencer"),DiagnosticWorkflow.interpretations.keys)
    }
    @Test fun incompletePredictionCannotOfferLinkedFeedbackAndProvenanceRemainsRaw() {
        val prediction=JsonParser.parseString("""{"condition":"Synthetic candidate","predictionId":"prediction","contextHash":"context","provenance":{"engineVersion":"synthetic"},"coverage":{"abstained":true},"news2Risk":{"score":null},"findingEvidence":[{"assertion":"negated","temporality":"historical","experiencer":"family"}]}""").asJsonObject
        assertTrue(DiagnosticWorkflow.reviewable(prediction));assertTrue(prediction.getAsJsonObject("news2Risk")["score"].isJsonNull)
        assertFalse(DiagnosticWorkflow.reviewable(prediction.deepCopy().apply {remove("contextHash")}))
        assertTrue(clinicalText(prediction).contains("abstained"));assertTrue(clinicalText(prediction).contains("negated"))
    }
}
