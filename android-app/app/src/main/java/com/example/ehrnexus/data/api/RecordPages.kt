package com.example.ehrnexus.data.api

import com.example.ehrnexus.data.model.*
import retrofit2.Response
import java.io.IOException

data class RecordPage<T>(val items: List<T>?, val hasMore: Boolean?, val nextCursor: String?)

// The API instance is bound to a session generation by RetrofitClient. A
// changed account/server aborts a continuation before data can be combined.
internal suspend fun <T> completePages(fetch: suspend (String?) -> Response<RecordPage<T>>): Response<List<T>> {
    val rows = mutableListOf<T>()
    val cursors = mutableSetOf<String>()
    var cursor: String? = null
    repeat(200) {
        val response = fetch(cursor)
        if (!response.isSuccessful) return Response.error(response.errorBody() ?: throw IOException("Records unavailable"), response.raw())
        val page = response.body() ?: throw IOException("List could not be confirmed")
        val checked = page.checkedPage()
        rows.addAll(checked.items)
        if (rows.size > 10000) throw IOException("Too many records. Narrow the filters or use the web portal.")
        if (!checked.hasMore) return Response.success(rows.toList())
        val next = checked.nextCursor ?: throw IOException("List continuation unavailable")
        if (!cursors.add(next) || rows.size > 10000) throw IOException("Too many records. Narrow the filters or use the web portal.")
        cursor = next
    }
    throw IOException("Too many records. Narrow the filters or use the web portal.")
}

suspend fun EhrApiService.loadAppointments(date: String? = null) = completePages { getAppointmentsPage(date, it) }
suspend fun EhrApiService.loadOrders() = completePages { getOrdersPage(it) }
suspend fun EhrApiService.loadLaboratoryResults() = completePages { getLaboratoryResultsPage(it) }
suspend fun EhrApiService.loadMedications(patientId: String) = completePages { getMedicationsPage(patientId, it) }
suspend fun EhrApiService.loadConsultations(patientId: String) = completePages { getConsultationsPage(patientId, it) }
suspend fun EhrApiService.loadDoctorConsultationsHistory(startDate: String? = null, endDate: String? = null) = completePages { getDoctorConsultationsHistoryPage(startDate, endDate, it) }
