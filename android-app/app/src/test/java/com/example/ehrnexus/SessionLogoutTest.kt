package com.example.ehrnexus

import com.example.ehrnexus.data.api.*
import kotlinx.coroutines.*
import org.junit.Assert.*
import org.junit.Test

class SessionLogoutTest {
    class Store: AuthStateStore {
        var value = AuthSnapshot(1, "token", "refresh", "session")
        var clears = 0
        override fun snapshot() = value
        override fun replaceIfCurrent(expected: AuthSnapshot, tokens: RefreshedTokens) = false
        override fun clearIfCurrent(generation: Long): Boolean {
            if (generation != value.generation) return false
            clears++;value = AuthSnapshot(generation+1, null, null, null);return true
        }
    }
    @Test fun revokeSeesCredentialsBeforeLocalWipe() = runBlocking {
        val store = Store()
        val result = SessionLogout().run(store) { assertEquals("token", store.snapshot().token);true }
        assertEquals(LogoutOutcome(true, true), result)
        assertNull(store.snapshot().token)
    }
    @Test fun failedOrTimedOutRevocationStillClearsAndIsNotReportedConfirmed() = runBlocking {
        for (timeout in listOf(false, true)) {
            val store = Store()
            val result = SessionLogout(20).run(store) { if (timeout) delay(1000) else throw IllegalStateException("PRIVATE");true }
            assertEquals(LogoutOutcome(false, true), result)
            assertEquals(1, store.clears)
        }
    }
    @Test fun doubleTapOnlyStartsOneRevocation() = runBlocking {
        val store = Store();val logout = SessionLogout();val started = CompletableDeferred<Unit>();val release = CompletableDeferred<Unit>()
        val first = async { logout.run(store) { started.complete(Unit);release.await();true } }
        started.await()
        assertNull(logout.run(store) { error("Second logout cannot submit") })
        release.complete(Unit);first.await()
        assertEquals(1, store.clears)
    }
    @Test fun anOldLogoutCannotClearANewerAccount() = runBlocking {
        val store = Store()
        val result = SessionLogout().run(store) { store.value = AuthSnapshot(2, "other-token", "other-refresh", "other-session");true }
        assertEquals(LogoutOutcome(true, false), result)
        assertEquals("other-token", store.snapshot().token)
    }
    @Test fun cancellationDoesNotLeaveCredentialsBehind() = runBlocking {
        val store = Store();val started = CompletableDeferred<Unit>()
        val job = launch { SessionLogout().run(store) { started.complete(Unit);delay(10000);true } }
        started.await();job.cancelAndJoin()
        assertNull(store.snapshot().token)
        assertEquals(1, store.clears)
    }
}
