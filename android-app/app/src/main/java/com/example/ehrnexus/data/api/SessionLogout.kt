package com.example.ehrnexus.data.api

import java.util.concurrent.atomic.AtomicBoolean
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.withTimeoutOrNull

data class LogoutOutcome(val serverRevoked: Boolean, val clearedCurrentAccount: Boolean)

class SessionLogout(private val timeoutMillis: Long = 5000) {
    private val busy = AtomicBoolean(false)
    suspend fun run(store: AuthStateStore, revoke: suspend () -> Boolean): LogoutOutcome? {
        if (!busy.compareAndSet(false, true)) return null
        val generation = store.snapshot().generation
        var revoked = false
        var cleared = false
        try {
            revoked = withTimeoutOrNull(timeoutMillis) { revoke() } == true
        } catch (error: CancellationException) { throw error }
        catch (_: Exception) { /* Local sign-out still proceeds; outcome stays explicit. */ }
        finally {
            try { cleared = store.clearIfCurrent(generation) }
            finally { busy.set(false) }
        }
        return LogoutOutcome(revoked, cleared)
    }
}
