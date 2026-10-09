package com.example.ehrnexus

import com.example.ehrnexus.data.model.*
import com.google.gson.Gson
import org.junit.Assert.*
import org.junit.Test

class Phase3ContractTest {
    @Test fun legacyPercentagesNeverRenderAsDiagnosticProbabilities() {
        assertEquals("Ranking unavailable", AiCorrelationItem(probability = 90).displayProbability)
        assertEquals("Ranking score 2.0; not a probability", AiCorrelationItem(rankingScore = 2.0).displayProbability)
    }
    @Test fun recoveredSigningRetainsReviewFingerprintAndOverrides() {
        val gson = Gson()
        val request = CompleteEncounterRequest(idempotencyKey = "same-key", patientId = "p", soap = SoapNotes("S", "O", "A", "P"), finalDiagnosis = "Synthetic",
            medicationReview = mapOf("fingerprint" to "reviewed-context", "overrideConflictIds" to listOf("conflict"), "coverageAcknowledged" to true, "reason" to "Synthetic reviewed rationale"))
        val recovered = gson.fromJson(gson.toJson(request), CompleteEncounterRequest::class.java)
        assertEquals("reviewed-context", recovered.medicationReview?.get("fingerprint"))
        assertEquals(listOf("conflict"), recovered.medicationReview?.get("overrideConflictIds"))
        assertEquals(true, recovered.medicationReview?.get("coverageAcknowledged"))
    }
}
