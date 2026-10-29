package com.example.ehrnexus.data.api

import kotlinx.coroutines.*
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.sync.Mutex

// The query identity contains no credentials. Every transport remains bound to
// the same session generation; scope/cursor data never supplies authorization.
data class NativeReadScope(val ownerId: String, val role: String, val server: String,
    val generation: Long, val filter: String = "") {
    init { require(ownerId.isNotBlank() && role in listOf("Doctor", "Patient") && server.isNotBlank()) }
}
data class NativePageState<T>(val items: List<T> = emptyList(), val busy: Boolean = false,
    val hasMore: Boolean = true, val nextCursor: String? = null, val error: String? = null,
    val started: Boolean = false) {
    val loadedCount: Int get() = items.size
}

class ScopedPager<T>(scope: NativeReadScope, private val keyOf: (T) -> String?,
    private val fetch: suspend (NativeReadScope, String?) -> PageSlice<T>) {
    private val state = MutableStateFlow(NativePageState<T>())
    val pages: StateFlow<NativePageState<T>> = state
    private val fence = Any()
    private var currentScope = scope
    private var epoch = 0L
    private var lock = Mutex()
    private var request: Deferred<PageSlice<T>>? = null
    private val seen = mutableSetOf<String>()

    fun reset(scope: NativeReadScope) = synchronized(fence) {
        epoch++;currentScope = scope;request?.cancel();request = null;lock = Mutex();seen.clear()
        state.value = NativePageState()
    }
    fun clear() = synchronized(fence) {
        epoch++;request?.cancel();request = null;state.value = NativePageState(hasMore = false);seen.clear()
    }
    fun cancelRead() = synchronized(fence) { request?.cancel() }

    suspend fun loadNext() = supervisorScope {
        val captured = synchronized(fence) {
            if (!state.value.hasMore) return@supervisorScope
            Triple(epoch, currentScope, lock)
        }
        val (run, scope, gate) = captured
        if (!gate.tryLock()) return@supervisorScope
        try {
            val previous = synchronized(fence) {
                if (epoch != run) return@supervisorScope
                state.value.also { state.value = it.copy(busy = true, error = null) }
            }
            val pending = async(start = CoroutineStart.LAZY) { withTimeout(35000) { fetch(scope, previous.nextCursor) } }
            synchronized(fence) {
                if (epoch != run) { pending.cancel();return@supervisorScope }
                request = pending
            }
            val page = pending.await()
            synchronized(fence) {
                if (epoch != run) return@synchronized
                val keys = page.items.map { keyOf(it) }
                if (keys.any { it.isNullOrBlank() } || keys.toSet().size != keys.size ||
                    page.hasMore && (page.nextCursor.isNullOrBlank() || page.nextCursor in seen)) throw PageContractException()
                val merged = linkedMapOf<String, T>()
                previous.items.forEach { merged[requireNotNull(keyOf(it))] = it }
                page.items.forEach { merged[requireNotNull(keyOf(it))] = it }
                if (merged.size > 10000) throw PageContractException()
                page.nextCursor?.let { seen.add(it) }
                state.value = NativePageState(merged.values.toList(), false, page.hasMore, page.nextCursor, started = true)
            }
        } catch (_: TimeoutCancellationException) {
            synchronized(fence) {
                if (epoch == run) state.value = state.value.copy(busy = false,
                    error = "This page timed out. Retry or refresh; no change was submitted.")
            }
        } catch (error: CancellationException) {
            if (synchronized(fence) { epoch == run }) {
                synchronized(fence) { state.value = state.value.copy(busy = false) }
                throw error
            }
        } catch (error: Exception) {
            synchronized(fence) {
                if (epoch == run) state.value = state.value.copy(busy = false,
                    error = safeFailureMessage(error, "This page is unavailable. Previously loaded rows may be out of date. Retry or refresh before acting."))
            }
        } finally {
            synchronized(fence) { if (epoch == run) request = null }
            gate.unlock()
        }
    }
}
