package com.example.ehrnexus.ui.state

import androidx.compose.runtime.*
import androidx.lifecycle.viewModelScope
import com.example.ehrnexus.data.api.*
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.*
import com.google.gson.JsonObject
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.launch
import java.io.IOException

class FeedbackReviewState(store: SessionManager, api: EhrApiService) : DoctorOwnedState(store, api) {
    var feedbackList by mutableStateOf<List<JsonObject>>(emptyList()); private set
    var ready by mutableStateOf(false); private set

    var tab by mutableStateOf("all")
    var search by mutableStateOf("")
    var actionFilter by mutableStateOf("all")

    var selectedFeedback by mutableStateOf<JsonObject?>(null); private set
    var outcome by mutableStateOf("")
    var reason by mutableStateOf("")
    var reviewError by mutableStateOf<String?>(null); private set
    var reviewBusy by mutableStateOf(false); private set
    var successToast by mutableStateOf<String?>(null)

    fun load() = act {
        ready = false
        val response = api.getDiagnosticFeedback(100).requiredBody()
        guard()
        require(response.text("status") == "success")
        val array = response.getAsJsonArray("feedback") ?: throw IOException("Invalid feedback response")
        feedbackList = array.mapNotNull { if (it.isJsonObject) it.asJsonObject else null }
        ready = true
    }

    fun openReview(row: JsonObject) {
        outcome = ""
        reason = ""
        reviewError = null
        selectedFeedback = row
    }

    fun dismissReview() {
        if (!reviewBusy) {
            selectedFeedback = null
            reviewError = null
        }
    }

    fun submitReview(onSuccess: (String) -> Unit = {}) {
        val selected = selectedFeedback ?: return
        val err = FeedbackPresentation.validateReview(outcome, reason)
        if (err != null) {
            reviewError = err
            return
        }
        val id = selected.recordId() ?: selected.text("id") ?: return
        val expectedStatus = selected.text("reviewStatus").orEmpty()

        viewModelScope.launch {
            if (!current() || reviewBusy) return@launch
            reviewBusy = true
            reviewError = null
            try {
                guard()
                val payload = mapOf(
                    "outcome" to outcome.trim(),
                    "reason" to reason.trim(),
                    "expectedReviewStatus" to expectedStatus
                )
                val response = api.reviewDiagnosticFeedback(id, payload).requiredBody()
                guard()
                require(response.text("status") == "success")
                selectedFeedback = null
                val toastMsg = "Reviewed outcome recorded for offline evaluation. No model was changed."
                successToast = toastMsg
                onSuccess(toastMsg)
                load()
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                if (current()) {
                    reviewError = safeFailureMessage(e, "Review could not be recorded. Check status and retry.")
                }
            } finally {
                if (current()) reviewBusy = false
            }
        }
    }

    fun counts(): Map<String, Int> {
        val total = feedbackList.size
        var pending = 0
        var reviewed = 0
        var legacy = 0
        for (row in feedbackList) {
            when (FeedbackPresentation.status(row)) {
                "pending" -> pending++
                "reviewed" -> reviewed++
                "legacy" -> legacy++
            }
        }
        return mapOf(
            "all" to total,
            "pending" to pending,
            "reviewed" to reviewed,
            "legacy" to legacy
        )
    }

    fun filteredList(): List<JsonObject> {
        val query = search.trim().lowercase()
        return feedbackList.filter { row ->
            val status = FeedbackPresentation.status(row)
            val matchesTab = when (tab) {
                "all" -> true
                else -> status == tab
            }
            val rowAction = row.text("action").orEmpty().lowercase()
            val matchesAction = when (actionFilter) {
                "all" -> true
                else -> rowAction == actionFilter.lowercase()
            }
            val matchesSearch = query.isEmpty() || listOfNotNull(
                row.text("condition"),
                row.text("patientName"),
                row.text("notes"),
                row.text("outcome")
            ).any { it.lowercase().contains(query) }

            matchesTab && matchesAction && matchesSearch
        }
    }

    fun clearFilters() {
        tab = "all"
        search = ""
        actionFilter = "all"
    }

    fun pause() {
        cancelReadAction()
    }

    override fun onCleared() {
        super.onCleared()
        feedbackList = emptyList()
        selectedFeedback = null
    }
}

