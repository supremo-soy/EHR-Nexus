package com.example.ehrnexus

import com.example.ehrnexus.data.model.*
import com.google.gson.*
import okio.Buffer
import org.junit.Assert.*
import org.junit.Test
import java.io.File

class WorkspaceDraftTest {
    private fun fixture():JsonObject {
        val file=generateSequence(File(System.getProperty("user.dir"))){it.parentFile}.map {File(it,"security-tests/fixtures/android-workspace-contract.json")}.first {it.isFile}
        return JsonParser.parseString(file.readText()).asJsonObject
    }
    @Test fun sameFixtureAsWebAndBackendRetainsEverySupportedFact() {
        val data=fixture();val draft=data.getAsJsonObject("draft")
        assertEquals(emptyList<String>(),WorkspaceDraft.issues(draft))
        assertEquals(data["patientUpdate"],WorkspaceDraft.patientUpdate(draft))
        assertEquals(data["medications"],WorkspaceDraft.medications(draft))
    }
    @Test fun rawCompletionBodyPreservesExplicitNullFalseAndNumericRepresentation() {
        val form=fixture().getAsJsonObject("draft").deepCopy().apply {add("medicationReview",JsonObject().apply {addProperty("fingerprint","synthetic-review")})}
        val command=WorkspaceDraft.command(form,"record-a","synthetic-native-signing-key")
        val buffer=Buffer();WorkspaceDraft.body(command).writeTo(buffer)
        val decoded=JsonParser.parseString(buffer.readUtf8()).asJsonObject
        assertTrue(decoded.getAsJsonObject("patientUpdate")["isPregnant"].isJsonNull)
        assertFalse(decoded.getAsJsonObject("patientUpdate").getAsJsonObject("vitals")["supplementalOxygen"].asBoolean)
        assertEquals("0.5",decoded.getAsJsonArray("medications")[0].asJsonObject["quantity"].toString())
        assertEquals(fixture()["labs"],decoded["labs"])
        assertEquals(command,decoded)
        assertFalse(WorkspaceDraft.same(JsonParser.parseString("1"),JsonParser.parseString("1.0")))
    }
    @Test fun futureContentRemainsInEditableDraftButCannotDisappearDuringSigning() {
        val form=fixture().getAsJsonObject("draft").deepCopy().apply {add("futureClinicalFact",JsonParser.parseString("""{"unknown":null,"confirmed":false}"""))}
        val edited=WorkspaceDraft.edit(form,"plan",JsonPrimitive("New clinician plan"))
        assertEquals(form["futureClinicalFact"],edited["futureClinicalFact"])
        assertTrue("futureClinicalFact" in WorkspaceDraft.unsupported(edited))
        edited.getAsJsonArray("ordersLabs")[0].asJsonObject.addProperty("futureLabFact","retain this")
        assertTrue("lab request metadata" in WorkspaceDraft.unsupported(edited))
        try {WorkspaceDraft.command(edited,"record-a");fail("Unsupported facts must block signing")}catch(_:IllegalArgumentException){}
    }
    @Test fun pendingCompletionCannotBecomeANewEditableCommand() {
        val form=fixture().getAsJsonObject("draft").deepCopy().apply {add("completionCommand",JsonObject().apply {addProperty("idempotencyKey","retained-key")})}
        try {WorkspaceDraft.edit(form,"plan",JsonPrimitive("Changed"));fail("Pending command must stay immutable")}catch(_:IllegalArgumentException){}
        assertEquals("retained-key",form.getAsJsonObject("completionCommand").text("idempotencyKey"))
    }
    @Test fun clinicalEditsInvalidateOnlyTheRelevantReviewsAndNeverInventNegativeFacts() {
        assertEquals("First finding\nSecond finding < 5",clinicalText(JsonPrimitive("<p>First finding</p><p>Second finding &lt; 5</p>")))
        val form=fixture().getAsJsonObject("draft").deepCopy().apply {add("medicationReview",JsonObject());add("diagnosticSupport",JsonObject());addProperty("diagnosticInputVersion","old-input")}
        val edited=WorkspaceDraft.edit(form,"isPregnant",JsonPrimitive(false))
        assertFalse(edited.has("medicationReview"));assertFalse(edited.has("diagnosticSupport"));assertNotEquals("old-input",edited.text("diagnosticInputVersion"))
        assertFalse(edited["isPregnant"].asBoolean);assertTrue(form["isPregnant"].isJsonNull)
        assertTrue(WorkspaceDraft.edit(form,"plan",JsonPrimitive("Updated plan")).has("medicationReview"))
    }
    @Test fun changingOneCardiovascularFactorRetainsOtherKnownAndUnknownFacts() {
        val patient=JsonParser.parseString("""{"cardiovascularInputs":{"isSmoker":false,"hasDiabetes":true,"onBpMeds":null,"source":"recorded-context"}}""").asJsonObject
        val form=WorkspaceDraft.fresh(null).apply {add("cardiovascularInputs",JsonParser.parseString("""{"isSmoker":null}"""))}
        val updated=WorkspaceDraft.withPatientContext(form,patient).getAsJsonObject("cardiovascularInputs")
        assertTrue(updated["isSmoker"].isJsonNull);assertTrue(updated["hasDiabetes"].asBoolean);assertTrue(updated["onBpMeds"].isJsonNull)
        assertEquals("recorded-context",updated.text("source"))
        assertFalse(WorkspaceDraft.patientUpdate(WorkspaceDraft.fresh(null)).has("cardiovascularInputs"))
    }
    @Test fun contradictoryAllergyHistoryAndMalformedMeasurementsBlockSigning() {
        val form=fixture().getAsJsonObject("draft").deepCopy().apply {remove("allergies");remove("allergyDetails");addProperty("hr",true)}
        val patient=JsonParser.parseString("""{"allergies":["Synthetic substance"]}""").asJsonObject
        assertTrue(WorkspaceDraft.issuesWithContext(form,patient).any {it.contains("conflicts")})
        assertTrue(WorkspaceDraft.issues(form).any {it.contains("hr")})
        form.addProperty("hr","72 bpm");form.addProperty("allergies","");form.add("allergyDetails",JsonArray())
        assertTrue(WorkspaceDraft.issuesWithContext(form,patient).isEmpty())
    }
    @Test fun binaryTransportRejectsExternalOriginsQueriesAndEncodedTraversal() {
        val base="https://clinic.example.test/api/v1/"
        assertEquals("prescription_a.pdf",ProtectedDocument.filename(base,"/api/v1/upload/prescription_a.pdf"))
        assertEquals("image.png",ProtectedDocument.filename(base,"https://clinic.example.test/api/v1/upload/image.png"))
        listOf("https://other.test/api/v1/upload/a.pdf","//other.test/api/v1/upload/a.pdf","/api/v1/upload/a.pdf?token=secret","/api/v1/upload/%2e%2e%2fa.pdf","/api/v1/upload/../a.pdf","https://user@clinic.example.test/api/v1/upload/a.pdf","/api/v1/upload/a.html").forEach {
            try {ProtectedDocument.filename(base,it);fail("Unsafe reference accepted: $it")}catch(_:IllegalArgumentException){}
        }
    }
    @Test fun documentMagicRejectsHtmlAndJsonEvenWithAPdfFilename() {
        assertTrue(ProtectedDocument.fresh(1000,1001))
        assertFalse(ProtectedDocument.fresh(1000,1000+ProtectedDocument.lifetimeMs))
        assertFalse(ProtectedDocument.fresh(1001,1000))
        assertEquals("application/pdf",ProtectedDocument.mime("%PDF-1.7 synthetic".toByteArray()))
        for(body in listOf("<html>private error</html>","{\"error\":\"denied\"}",""))try {ProtectedDocument.mime(body.toByteArray());fail("Non-document accepted")}catch(_:IllegalArgumentException){}
    }
}
