package com.example.ehrnexus

import com.example.ehrnexus.data.api.*
import kotlinx.coroutines.*
import org.junit.Assert.*
import org.junit.Test
import java.io.IOException

class ScopedPagerTest {
    private val scope = NativeReadScope("patient-a", "Patient", "https://clinic.test/api/v1/", 1)

    @Test fun eachActionFetchesOneBoundedPageAndAll1100RecordsRemainReachable() = runBlocking {
        var calls = 0
        val pager = ScopedPager(scope, { row: String -> row }) { _, cursor ->
            calls++;val start = cursor?.toInt() ?: 0
            PageSlice((start until start+100).map { "row-$it" }, start+100 < 1100, if (start+100 < 1100) (start+100).toString() else null)
        }
        pager.loadNext();assertEquals(1, calls);assertEquals(100, pager.pages.value.loadedCount)
        repeat(10) { pager.loadNext() }
        assertEquals(1100, pager.pages.value.loadedCount);assertFalse(pager.pages.value.hasMore)
        pager.loadNext();assertEquals(11, calls)
    }
    @Test fun emptyFilteredPageRetainsAVisibleContinuation() = runBlocking {
        val pager = ScopedPager(scope, { row: String -> row }) { _, cursor ->
            if (cursor == null) PageSlice(emptyList(), true, "next") else PageSlice(listOf("matched"), false, null)
        }
        pager.loadNext();assertTrue(pager.pages.value.items.isEmpty());assertTrue(pager.pages.value.hasMore)
        pager.loadNext();assertEquals(listOf("matched"), pager.pages.value.items)
    }
    @Test fun failedPagePreservesRowsAndRetriesTheSamePosition() = runBlocking {
        var fail = true;val positions = mutableListOf<String?>()
        val pager = ScopedPager(scope, { row: String -> row }) { _, cursor ->
            positions.add(cursor)
            if (cursor == null) PageSlice(listOf("first"), true, "next")
            else if (fail) throw IOException("PRIVATE_PROVIDER_TEXT") else PageSlice(listOf("second"), false, null)
        }
        pager.loadNext();pager.loadNext()
        assertEquals(listOf("first"), pager.pages.value.items)
        assertFalse(pager.pages.value.error.orEmpty().contains("PRIVATE_PROVIDER_TEXT"))
        fail = false;pager.loadNext()
        assertEquals(listOf(null, "next", "next"), positions)
        assertEquals(listOf("first", "second"), pager.pages.value.items)
    }
    @Test fun oldAccountResponseCannotRepopulateANewScopeEvenIfCancellationIsDelayed() = runBlocking {
        val started = CompletableDeferred<Unit>();val release = CompletableDeferred<Unit>()
        val pager = ScopedPager(scope, { row: String -> row }) { own, _ ->
            if (own.ownerId == "patient-a") withContext(NonCancellable) { started.complete(Unit);release.await() }
            PageSlice(listOf(own.ownerId), false, null)
        }
        val old = async { pager.loadNext() };started.await()
        pager.reset(scope.copy(ownerId = "patient-b", generation = 2))
        pager.loadNext();release.complete(Unit);old.await()
        assertEquals(listOf("patient-b"), pager.pages.value.items)
    }
    @Test fun filterOrServerChangesResetDataAndCursor() = runBlocking {
        val positions = mutableListOf<String?>()
        val pager = ScopedPager(scope, { row: String -> row }) { own, cursor -> positions.add(cursor);PageSlice(listOf(own.filter), true, "next") }
        pager.loadNext();pager.reset(scope.copy(server = "https://other.test/api/v1/", filter = "new-day"));pager.loadNext()
        assertEquals(listOf(null, null), positions)
        assertEquals(listOf("new-day"), pager.pages.value.items)
    }
    @Test fun concurrentTapsCannotFetchTheSamePositionTwice() = runBlocking {
        val started = CompletableDeferred<Unit>();val release = CompletableDeferred<Unit>();var calls = 0
        val pager = ScopedPager(scope, { row: String -> row }) { _, _ -> calls++;started.complete(Unit);release.await();PageSlice(listOf("row"), false, null) }
        val first = async { pager.loadNext() };started.await();pager.loadNext();release.complete(Unit);first.await()
        assertEquals(1, calls)
    }
    @Test fun repeatedContinuationAndMissingIdsFailWithoutDiscardingConfirmedRows() = runBlocking {
        val pager = ScopedPager(scope, { row: String -> row.takeIf { it.isNotBlank() } }) { _, _ -> PageSlice(listOf("valid"), true, "same") }
        pager.loadNext();pager.loadNext()
        assertNotNull(pager.pages.value.error)
        assertEquals(listOf("valid"), pager.pages.value.items)
        val invalid = ScopedPager(scope, { row: String -> row.takeIf { it.isNotBlank() } }) { _, _ -> PageSlice(listOf(""), false, null) }
        invalid.loadNext();assertNotNull(invalid.pages.value.error);assertFalse(invalid.pages.value.started)
    }
    @Test fun unsupportedRolesCannotOpenNativeDataScopes() {
        for (role in listOf("Secretary", "Administrator", "Healthcare Worker")) {
            try { scope.copy(role = role);fail("Unsupported native role") } catch (_: IllegalArgumentException) { }
        }
    }
}
