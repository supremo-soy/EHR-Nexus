package com.example.ehrnexus

import com.example.ehrnexus.data.model.*
import com.google.gson.Gson
import org.junit.Assert.*
import org.junit.Test

class ClinicalPayloadsTest {
    @Test fun mapsClinicalContextOutsideMeasurementsAndPreservesFalse() {
        val update = ClinicalPayloads.patientUpdate(mapOf("bp" to "120/80", "temp" to "", "weight" to null),
            mapOf("isPregnant" to false, "sexAtBirth" to "female", "cardiovascularInputs" to mapOf("isSmoker" to false), "supplementalOxygen" to false))
        assertEquals("female", update["sexAtBirth"])
        assertEquals(false, update["isPregnant"])
        val vitals = update["vitals"] as Map<*, *>
        assertFalse(vitals.containsKey("isPregnant"))
        assertFalse(vitals.containsKey("sexAtBirth"))
        assertFalse(vitals.containsKey("temp"))
        assertEquals(false, vitals["supplementalOxygen"])
        val current = ClinicalPayloads.analysis(mapOf("bp" to "120/80"), mapOf("isPregnant" to false))
        assertEquals(update["bp"], null)
        assertEquals("120/80", current["bp"])
        assertEquals(false, current["isPregnant"])
    }

    @Test fun unmeasuredValuesDoNotClearPatientFacts() {
        assertTrue(ClinicalPayloads.patientUpdate(mapOf("bp" to ""), mapOf("isPregnant" to null)).isEmpty())
    }

    @Test fun actualRequestRoundtripRecoversNumericEnumWithoutChangingCommandJson() {
        val gson = Gson()
        val command = CompleteEncounterRequest("synthetic-key", patientId="synthetic-patient", soap=SoapNotes(), finalDiagnosis="Synthetic",
            patientUpdate=ClinicalPayloads.patientUpdate(mapOf("bp" to "120/80"), mapOf("spo2Scale" to 1, "isPregnant" to false)))
        val raw = gson.toJson(command)
        val recovered = ClinicalPayloads.recover(gson.fromJson(raw, CompleteEncounterRequest::class.java))
        assertEquals(raw, gson.toJson(recovered))
        assertEquals(command.idempotencyKey, recovered.idempotencyKey)
    }

    @Test(expected=IllegalArgumentException::class) fun misplacedLegacyPendingCommandIsNotSilentlyRewritten() {
        ClinicalPayloads.recover(CompleteEncounterRequest("synthetic-key", patientId="synthetic-patient", soap=SoapNotes(), finalDiagnosis="Synthetic",
            patientUpdate=mapOf("vitals" to mapOf("sexAtBirth" to "female"))))
    }
}
