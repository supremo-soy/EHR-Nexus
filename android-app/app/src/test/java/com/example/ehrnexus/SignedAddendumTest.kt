package com.example.ehrnexus

import com.example.ehrnexus.data.model.ConsultationHistoryItem
import com.google.gson.Gson
import org.junit.Assert.*
import org.junit.Test

class SignedAddendumTest {
    @Test fun retainsActualAmendmentContractAndOriginalSoap() {
        val note = Gson().fromJson("""{"soap":{"subjective":"Original signed statement"},"addenda":[{"id":"a","text":"Correction recorded","authorId":"doctor-a","signedAt":"2026-10-26T10:00:00Z"}]}""", ConsultationHistoryItem::class.java)
        assertEquals("Original signed statement", note.soap?.subjective)
        assertEquals("doctor-a", note.addenda?.single()?.authorId)
        assertTrue(note.amendmentSummary.contains("Correction recorded"))
        assertTrue(note.amendmentSummary.contains("2026-10-26"))
        assertTrue(note.amendmentSummary.contains("Author ID: doctor-a"))
    }
    @Test fun legacyMissingMetadataRemainsExplicit() {
        assertEquals("", Gson().fromJson("{}", ConsultationHistoryItem::class.java).amendmentSummary)
        val note = Gson().fromJson("""{"addenda":[{"text":"Legacy amendment"}]}""", ConsultationHistoryItem::class.java)
        assertTrue(note.amendmentSummary.contains("Author not recorded"))
        assertTrue(note.amendmentSummary.contains("Unknown Date"))
    }
}
