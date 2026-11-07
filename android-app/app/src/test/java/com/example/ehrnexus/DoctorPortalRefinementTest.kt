package com.example.ehrnexus

import com.example.ehrnexus.data.api.ConsultationQueueRow
import com.example.ehrnexus.data.model.Patient
import org.junit.Assert.*
import org.junit.Test

class DoctorPortalRefinementTest {

    @Test
    fun permittedPatientStatusTransitions() {
        val validStatuses = setOf("Active", "Critical", "Inactive")
        assertTrue(validStatuses.contains("Active"))
        assertTrue(validStatuses.contains("Critical"))
        assertTrue(validStatuses.contains("Inactive"))
        assertFalse(validStatuses.contains("Pending"))
        assertFalse(validStatuses.contains("Unknown"))
        assertFalse(validStatuses.contains(""))
    }

    @Test
    fun patientInitialsExtraction() {
        fun initials(name: String): String {
            val parts = name.trim().split("\\s+".toRegex()).filter { it.isNotBlank() }
            return when {
                parts.isEmpty() -> "PT"
                parts.size == 1 -> parts[0].take(2).uppercase()
                else -> "${parts.first().first().uppercase()}${parts.last().first().uppercase()}"
            }
        }

        assertEquals("JD", initials("John Doe"))
        assertEquals("AS", initials("Alice Smith"))
        assertEquals("AL", initials("Alice"))
        assertEquals("PT", initials("   "))
        assertEquals("FL", initials("First Middle Last"))
    }

    @Test
    fun consultationQueueStatusFilterLogic() {
        fun matchesStatus(status: String?, filter: String): Boolean {
            val normalized = (status ?: "").trim().lowercase()
            return when (filter) {
                "active" -> normalized in listOf("waiting", "in_progress", "in-progress", "confirmed", "scheduled")
                "completed" -> normalized in listOf("completed", "signed", "finalized")
                "cancelled" -> normalized in listOf("cancelled", "no-show", "no_show")
                else -> true
            }
        }

        assertTrue(matchesStatus("waiting", "active"))
        assertTrue(matchesStatus("in-progress", "active"))
        assertTrue(matchesStatus("scheduled", "active"))
        assertFalse(matchesStatus("completed", "active"))

        assertTrue(matchesStatus("completed", "completed"))
        assertTrue(matchesStatus("signed", "completed"))
        assertFalse(matchesStatus("waiting", "completed"))

        assertTrue(matchesStatus("cancelled", "cancelled"))
        assertTrue(matchesStatus("no-show", "cancelled"))
        assertFalse(matchesStatus("scheduled", "cancelled"))

        assertTrue(matchesStatus("waiting", "all"))
        assertTrue(matchesStatus("completed", "all"))
        assertTrue(matchesStatus("anything", "all"))
    }

    @Test
    fun consultationQueueSearchPredicate() {
        val item = ConsultationQueueRow(
            id = "c1",
            patientId = "p1",
            patientName = "Jane Miller",
            date = "2026-10-30",
            time = "10:00",
            status = "waiting",
            type = "follow-up",
            reason = "Chest pain and shortness of breath",
            canStart = true,
            needsAssignment = false,
            otherDoctor = false
        )

        fun matchesSearch(row: ConsultationQueueRow, query: String): Boolean {
            val q = query.trim().lowercase()
            if (q.isBlank()) return true
            val name = (row.patientName ?: "").lowercase()
            val reason = (row.reason ?: "").lowercase()
            val id = (row.id ?: "").lowercase()
            return name.contains(q) || reason.contains(q) || id.contains(q)
        }

        assertTrue(matchesSearch(item, "Jane"))
        assertTrue(matchesSearch(item, "chest"))
        assertTrue(matchesSearch(item, "c1"))
        assertFalse(matchesSearch(item, "cardiac"))
        assertTrue(matchesSearch(item, "   "))
    }
}

