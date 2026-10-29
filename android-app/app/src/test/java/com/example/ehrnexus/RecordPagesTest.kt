package com.example.ehrnexus

import com.example.ehrnexus.data.api.RecordPage
import com.example.ehrnexus.data.api.completePages
import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test
import retrofit2.Response
import java.io.IOException

class RecordPagesTest {
    @Test fun emptyFilteredPageIsNotTheEnd() = runBlocking {
        val positions = mutableListOf<String?>()
        val result = completePages<String> { cursor ->
            positions.add(cursor)
            Response.success(if (cursor == null) RecordPage(emptyList(), true, "next") else RecordPage(listOf("synthetic"), false, null))
        }
        assertEquals(listOf(null, "next"), positions)
        assertEquals(listOf("synthetic"), result.body())
    }

    @Test fun repeatedCursorFailsInsteadOfReturningPartialContext() = runBlocking {
        try {
            completePages<String> { Response.success(RecordPage(listOf("synthetic"), true, "same")) }
            fail("Partial list must not be returned")
        } catch (expected: IOException) {
            assertTrue(expected.message!!.contains("Too many records"))
        }
    }
}
