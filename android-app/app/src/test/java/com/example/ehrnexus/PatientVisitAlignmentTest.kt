package com.example.ehrnexus

import com.example.ehrnexus.ui.screens.patient.*
import com.google.gson.JsonParser
import org.junit.Assert.*
import org.junit.Test
import java.time.Instant

class PatientVisitAlignmentTest {
    private fun row(json: String) = JsonParser.parseString(json).asJsonObject

    @Test fun clinicDatesMatchAcrossTimestampRepresentations() {
        val instant = "2026-10-29T17:30:00Z"
        val seconds = Instant.parse(instant).epochSecond
        assertEquals("2026-10-30", clinicRecordDay(instant))
        assertEquals("2026-10-30", clinicRecordDay("2026-10-29T19:30:00+0200"))
        for (field in listOf("seconds", "_seconds")) {
            assertEquals("2026-10-30", patientRecordDay(row("""{"$field":$seconds,"_nanoseconds":999999999}""")))
        }
        assertEquals("2026-10-29", clinicRecordDay("2026-10-29"))
        assertEquals("Oct 30, 2026", formatClinicDate(instant))
    }

    @Test fun invalidDatesDoNotBecomeRawPatientFacingText() {
        for (value in listOf(null, "", "garbage", "2026-02-30", "2026-99-01")) {
            assertEquals("Date not recorded", formatClinicDate(value))
        }
        assertEquals("2026-10-30", patientEncounterDay(row("""{"encounterDate":{},"date":"2026-10-30"}""")))
        assertEquals("", patientRecordDay(row("""{"_seconds":"bad"}""")))
    }

    @Test fun visitStatesIncludeHistoricalAndUnknownEntries() {
        assertEquals("progress", patientVisitState(" pending "))
        assertEquals("progress", patientVisitState("in-progress"))
        assertEquals("completed", patientVisitState("Completed"))
        assertEquals("cancelled", patientVisitState("canceled"))
        assertEquals("unknown", patientVisitState(null))
        assertEquals("finalized", patientVisitState(" FINALIZED "))
    }

    @Test fun addendaUseSignedDatesAndRemainSeparateInNewestFirstOrder() {
        val visit = row("""{"status":"Finalized","addenda":[null,7,{"text":"Earlier","date":"2026-10-28"},{"text":"Latest","signedAt":"2026-10-29T17:00:00Z","date":"2026-10-01"},{"text":""}]}""")
        val updates = patientVisitAddenda(visit)
        assertEquals(listOf("Latest", "Earlier"), updates.map { it.text })
        assertEquals(listOf("2026-10-30", "2026-10-28"), updates.map { it.day })
        visit.addProperty("status", "Draft")
        assertTrue(patientVisitAddenda(visit).isEmpty())
    }

    @Test fun draftContentIsExcludedEvenFromSearchAndVitals() {
        val visit = row("""{"status":"Draft","date":"2026-10-30","doctorName":"Alice Lee","finalDiagnosis":"Private diagnosis","soap":{"plan":"Hidden plan"},"clinicalSnapshot":{"vitals":{"bp":"120/80","temp":98.6,"temperatureUnit":"F"}}}""")
        assertFalse(patientVisitMatches(visit, "Private"))
        assertFalse(patientVisitMatches(visit, "Hidden"))
        assertTrue(patientVisitMatches(visit, "Alice"))
        assertNull(patientEncounterVitals(visit))
        visit.addProperty("status", "Finalized")
        assertTrue(patientVisitMatches(visit, "Private"))
        assertEquals("37.0 °C", patientEncounterVitals(visit)?.temperature)
        assertEquals("120/80 mmHg", patientEncounterVitals(visit)?.bloodPressure)
    }

    @Test fun cliniciansAndSignedMeasurementsUseSafeFallbacks() {
        assertEquals("Clinician not recorded", patientVisitDoctor(row("""{"doctorName":"a@clinic.test"}""")))
        assertEquals("Dr. Alice Lee", patientVisitDoctor(row("""{"doctorName":"unknown","doctor":"Alice Lee"}""")))
        assertNull(patientEncounterVitals(row("""{"status":"Finalized","date":"2026-10-30","vitals":{"bp":"120/80"}}""")))
        assertEquals("0 beats/min", patientEncounterVitals(row("""{"status":"Finalized","date":"2026-10-30","clinicalSnapshot":{"vitals":{"hr":0}}}"""))?.heartRate)
    }
}
