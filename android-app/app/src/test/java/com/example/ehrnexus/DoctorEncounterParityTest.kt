package com.example.ehrnexus

import com.example.ehrnexus.ui.screens.doctor.*
import com.google.gson.JsonArray
import com.google.gson.JsonObject
import org.junit.Assert.*
import org.junit.Test

class DoctorEncounterParityTest {

    @Test
    fun testFormatEncounterDay_formatsStandardAndIsoDates() {
        val row1 = JsonObject().apply {
            addProperty("encounterDate", "2026-11-06")
        }
        assertEquals("Nov 6, 2026", formatEncounterDay(row1))

        val row2 = JsonObject().apply {
            addProperty("date", "2026-10-30T17:14:31.982000+08:00")
        }
        assertEquals("Oct 30, 2026", formatEncounterDay(row2))

        val rowEmpty = JsonObject()
        assertEquals("Date not recorded", formatEncounterDay(rowEmpty))
    }

    @Test
    fun testExtractEncounterDoctor_extractsAndSanitizesName() {
        val rowWithDoctor = JsonObject().apply {
            addProperty("doctorName", "Paul B. Rodriguez")
        }
        assertEquals("Paul B. Rodriguez", extractEncounterDoctor(rowWithDoctor))

        val rowWithFinalizedBy = JsonObject().apply {
            addProperty("finalizedBy", "Dr. Jane Doe")
        }
        assertEquals("Dr. Jane Doe", extractEncounterDoctor(rowWithFinalizedBy))

        val rowWithEmail = JsonObject().apply {
            addProperty("doctorName", "doctor@hospital.org")
        }
        assertEquals("Clinician not recorded", extractEncounterDoctor(rowWithEmail))

        val rowWithPlaceholder = JsonObject().apply {
            addProperty("doctorName", "unknown doctor")
        }
        assertEquals("Clinician not recorded", extractEncounterDoctor(rowWithPlaceholder))
    }

    @Test
    fun testExtractEncounterNotes_extractsSoapNotesAndCleansHtml() {
        val soap = JsonObject().apply {
            addProperty("subjective", "<p dir=\"ltr\">Chief complaint: for follow up.<br/>History: with diabetes type 2 for 5 months now.</p>")
            addProperty("objective", "Vitals stable. BP 120/80.")
            addProperty("assessment", "Diabetes type 2, controlled.")
            addProperty("plan", "Continue metformin 500mg daily.")
        }
        val row = JsonObject().apply {
            add("soap", soap)
        }

        val notes = extractEncounterNotes(row)
        assertEquals(4, notes.size)
        assertEquals("History / symptoms", notes[0].title)
        assertTrue(notes[0].text.contains("Chief complaint: for follow up."))
        assertTrue(notes[0].text.contains("with diabetes type 2 for 5 months now."))
        assertFalse(notes[0].text.contains("<p"))
        assertFalse(notes[0].text.contains("dir="))

        assertEquals("Examination / findings", notes[1].title)
        assertEquals("Vitals stable. BP 120/80.", notes[1].text)

        assertEquals("Assessment", notes[2].title)
        assertEquals("Diabetes type 2, controlled.", notes[2].text)

        assertEquals("Care plan", notes[3].title)
        assertEquals("Continue metformin 500mg daily.", notes[3].text)
    }

    @Test
    fun testExtractEncounterAddenda_parsesAndSorts() {
        val addenda = JsonArray().apply {
            add(JsonObject().apply {
                addProperty("text", "Lab results reviewed. Normal.")
                addProperty("signedAt", "2026-11-06T10:00:00+08:00")
            })
        }
        val row = JsonObject().apply {
            add("addenda", addenda)
        }

        val extracted = extractEncounterAddenda(row)
        assertEquals(1, extracted.size)
        assertEquals("Lab results reviewed. Normal.", extracted[0].text)
        assertEquals("Nov 6, 2026", extracted[0].date)
    }

    @Test
    fun testGetEncounterSortMillis_sortsNewestFirst() {
        val older = JsonObject().apply {
            addProperty("id", "v1")
            addProperty("date", "2026-10-30T17:14:31.982000+08:00")
        }
        val newer = JsonObject().apply {
            addProperty("id", "v2")
            addProperty("encounterDate", "2026-11-06")
        }
        val newest = JsonObject().apply {
            addProperty("id", "v3")
            addProperty("date", "2026-11-07T08:30:00+08:00")
        }

        val list = listOf(older, newest, newer)
        val sorted = list.sortedByDescending { getEncounterSortMillis(it) }

        assertEquals("v3", sorted[0].get("id").asString)
        assertEquals("v2", sorted[1].get("id").asString)
        assertEquals("v1", sorted[2].get("id").asString)
    }
}

