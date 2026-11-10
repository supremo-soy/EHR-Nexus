package com.example.ehrnexus

import com.example.ehrnexus.data.model.WorkspaceDraft
import com.google.gson.JsonObject
import org.junit.Assert.*
import org.junit.Test

class WorkspaceRichNotesTest {
    private fun complete()=JsonObject().apply {WorkspaceDraft.notes.forEach {addProperty(it,"Clinician entry")}}
    @Test fun formattingAndNonbreakingSpacesCannotSatisfyRequiredNotes() {
        val form=complete().apply {addProperty("subjective","<p><strong>&nbsp;</strong><br/></p>")}
        assertTrue(WorkspaceDraft.issues(form).any {it.contains("subjective")})
    }
    @Test fun styledNotesArePreservedInTheSigningCommand() {
        val html="<p><b>Finding</b>: patient reports improvement.</p>"
        val form=complete().apply {addProperty("subjective",html)}
        assertTrue(WorkspaceDraft.issues(form).isEmpty())
        assertEquals(html,WorkspaceDraft.command(form,"patient","test-key").getAsJsonObject("soap")["subjective"].asString)
    }
}
