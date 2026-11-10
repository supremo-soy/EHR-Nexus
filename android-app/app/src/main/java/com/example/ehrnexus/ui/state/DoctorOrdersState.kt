package com.example.ehrnexus.ui.state

import androidx.compose.runtime.*
import androidx.lifecycle.viewModelScope
import com.example.ehrnexus.data.api.*
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.*
import com.google.gson.Gson
import kotlinx.coroutines.*
import java.io.IOException

class DoctorOrdersState(store: SessionManager, api: EhrApiService) : DoctorOwnedState(store, api) {
    var orders by mutableStateOf<List<ClinicalOrder>?>(null)
        private set
    var isLoading by mutableStateOf(false)
        private set
    var isRefreshing by mutableStateOf(false)
        private set
    var error by mutableStateOf<String?>(null)
        private set
    var actionError by mutableStateOf<String?>(null)
        private set
    var working by mutableStateOf<Map<String, String>>(emptyMap())
        private set
    var pdfRecovery by mutableStateOf<Map<String, Boolean>>(emptyMap())
        private set

    private var loadJob: Job? = null
    private var actionJobs = mutableMapOf<String, Job>()

    fun start() {
        if (orders == null && loadJob?.isActive != true) {
            load()
        }
    }

    fun load(force: Boolean = false) {
        if (!current()) return
        if (loadJob?.isActive == true && !force) return
        loadJob?.cancel()

        if (orders == null) {
            isLoading = true
        } else {
            isRefreshing = true
        }

        loadJob = viewModelScope.launch {
            try {
                guard()
                val response = api.loadOrders()
                guard()
                if (response.isSuccessful && response.body() != null) {
                    orders = response.body()
                    error = null
                    actionError = null
                } else {
                    val message = if (orders != null) {
                        "Orders could not be refreshed. Previously loaded records remain available."
                    } else {
                        "Orders could not be loaded."
                    }
                    error = message
                }
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                if (current()) {
                    error = if (orders != null) {
                        "Orders could not be refreshed. Previously loaded records remain available."
                    } else {
                        "Orders could not be loaded."
                    }
                }
            } finally {
                if (current()) {
                    isLoading = false
                    isRefreshing = false
                }
            }
        }
    }

    fun reload() = load(force = true)

    fun upsert(row: ClinicalOrder, merge: Boolean = false) {
        if (!current() || row.id.isNullOrBlank()) return
        val currentOrders = orders ?: emptyList()
        val next = if (merge) {
            val existing = currentOrders.firstOrNull { it.id == row.id }
            val merged = if (existing != null) {
                existing.copy(
                    patientId = row.patientId ?: existing.patientId,
                    patient = row.patient ?: existing.patient,
                    consultationId = row.consultationId ?: existing.consultationId,
                    type = row.type ?: existing.type,
                    details = row.details ?: existing.details,
                    medications = row.medications ?: existing.medications,
                    priority = row.priority ?: existing.priority,
                    status = row.status ?: existing.status,
                    date = row.date ?: existing.date,
                    doctorName = row.doctorName ?: existing.doctorName,
                    prescriptionId = row.prescriptionId ?: existing.prescriptionId,
                    pdfUrl = row.pdfUrl ?: existing.pdfUrl,
                    documentStatus = row.documentStatus ?: existing.documentStatus,
                    signatureUrl = row.signatureUrl ?: existing.signatureUrl,
                    revision = row.revision ?: existing.revision,
                    resultId = row.resultId ?: existing.resultId,
                    resultUrl = row.resultUrl ?: existing.resultUrl
                )
            } else row
            listOf(merged) + currentOrders.filter { it.id != row.id }
        } else {
            listOf(row) + currentOrders.filter { it.id != row.id }
        }
        orders = next
        isLoading = false
    }

    fun updateOrderStatus(
        order: ClinicalOrder,
        nextStatus: String,
        onSuccess: (ClinicalOrder) -> Unit
    ) {
        val orderId = order.id ?: return
        if (working.containsKey(orderId)) return
        working = working + (orderId to "saving")
        actionError = null

        val job = viewModelScope.launch {
            try {
                guard()
                val revision = order.revision ?: 0
                val response = api.updateOrderState(
                    orderId,
                    mapOf("status" to nextStatus, "expectedRevision" to revision)
                )
                guard()
                if (!response.isSuccessful) {
                    if (response.code() == 409) {
                        throw SafeApiException(409)
                    }
                    throw IOException(response.safeFailure().message ?: "Order status could not be confirmed. Refresh this order.")
                }
                val body = response.body() ?: throw IOException("Empty response")
                if (body.text("status") != "success") {
                    throw IOException("Order status could not be confirmed. Refresh this order.")
                }
                val orderJson = body.getAsJsonObject("order") ?: throw IOException("Order record missing")
                val updatedOrder = Gson().fromJson(orderJson, ClinicalOrder::class.java)
                if (updatedOrder.id != orderId || updatedOrder.status != nextStatus) {
                    throw IOException("Order status could not be confirmed. Refresh this order.")
                }
                upsert(updatedOrder)
                actionError = null
                onSuccess(updatedOrder)
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                if (current()) {
                    val msg = if (e is SafeApiException && e.status == 409) {
                        "This order changed. Reload orders before updating it."
                    } else {
                        safeFailureMessage(e, "Order status could not be confirmed. Refresh this order.")
                    }
                    actionError = msg
                }
            } finally {
                if (current()) {
                    working = working - orderId
                    actionJobs.remove(orderId)
                }
            }
        }
        actionJobs[orderId] = job
    }

    fun generatePdf(
        order: ClinicalOrder,
        onSuccess: (ClinicalOrder) -> Unit
    ) {
        val orderId = order.id ?: return
        if (working.containsKey(orderId)) return
        working = working + (orderId to "pdf")
        actionError = null

        val job = viewModelScope.launch {
            try {
                guard()
                val response = api.generateOrderDocument(orderId)
                guard()
                if (!response.isSuccessful) {
                    if (response.code() == 409) {
                        throw SafeApiException(409)
                    }
                    throw IOException(response.safeFailure().message ?: "PDF generation could not be confirmed. Refresh this order before retrying.")
                }
                val body = response.body() ?: throw IOException("Empty document response")
                val url = body.document?.url
                if (body.status != "success" || url.isNullOrBlank()) {
                    throw IOException("PDF generation could not be confirmed. Refresh this order before retrying.")
                }
                pdfRecovery = pdfRecovery - orderId
                val updated = order.copy(pdfUrl = url, documentStatus = "ready")
                upsert(updated, merge = true)
                actionError = null
                onSuccess(updated)
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                if (current()) {
                    if (e is SafeApiException && e.status == 409) {
                        val updated = order.copy(documentStatus = "requires-review")
                        upsert(updated, merge = true)
                        actionError = "This saved prescription requires clinician review and correction/reissue. Retrying the PDF cannot repair its signed data."
                    } else {
                        actionError = safeFailureMessage(e, "PDF generation could not be confirmed. Refresh this order before retrying.")
                    }
                }
            } finally {
                if (current()) {
                    working = working - orderId
                    actionJobs.remove(orderId)
                }
            }
        }
        actionJobs[orderId] = job
    }

    fun markPdfRecovery(orderId: String) {
        pdfRecovery = pdfRecovery + (orderId to true)
    }

    fun clearActionError() {
        actionError = null
    }

    fun pause() {
        loadJob?.cancel()
        loadJob = null
        actionJobs.values.forEach { it.cancel() }
        actionJobs.clear()
        working = emptyMap()
    }

    override fun onCleared() {
        pause()
        orders = null
        error = null
        actionError = null
        working = emptyMap()
        pdfRecovery = emptyMap()
    }
}

class DoctorOrderPatientState(store:SessionManager,api:EhrApiService):DoctorOwnedState(store,api) {
    var query by mutableStateOf("");var applied by mutableStateOf("");private set
    var patient by mutableStateOf<Patient?>(null);private set
    val pager=CursorWindowPager<Patient>(identity,{it.id}) {scope,cursor->
        guard();api.getOrderPatientDirectory(search=scope.filter.takeIf {it.isNotBlank()},cursor=cursor).requiredBody().checkedPage().also {guard()}
    }
    private var job:Job?=null
    fun start(){if(!pager.pages.value.started && job?.isActive!=true)search()}
    private fun launch(read:suspend()->Unit){if(current() && job?.isActive!=true)job=viewModelScope.launch {read()}}
    fun search(){require(query.length<=150);pause();applied=query.trim();pager.reset(identity.copy(filter=applied));launch {pager.first()}}
    fun next()=launch {pager.next()}
    fun previous()=launch {pager.previous()}
    fun retry()=launch {pager.retry()}
    fun choose(id:String)=act {patient=null;val row=api.getPatientById(id).requiredBody();guard();require(row.id==id);patient=row}
    fun pause(){job?.cancel();job=null;pager.cancel();cancelReadAction()}
    override fun onCleared(){pause();pager.clear();patient=null;query=""}
}
