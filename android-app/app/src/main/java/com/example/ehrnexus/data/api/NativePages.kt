package com.example.ehrnexus.data.api

import com.example.ehrnexus.data.model.*
import java.io.IOException
import java.time.LocalDate

class PageContractException: IOException("The page could not be confirmed. Refresh this list.")
data class PageSlice<T>(val items: List<T>, val hasMore: Boolean, val nextCursor: String?)

private fun <T> checked(items: List<T>?, more: Boolean?, cursor: String?): PageSlice<T> {
    if (items == null || more == null || items.size > 100 ||
        more && (cursor.isNullOrBlank() || cursor.length > 2048) || !more && cursor != null)
        throw PageContractException()
    return PageSlice(items, more, cursor)
}
fun <T> RecordPage<T>.checkedPage(): PageSlice<T> = checked(items, hasMore, nextCursor)

data class PatientDirectoryPage(val patients: List<Patient>?, val hasMore: Boolean?, val nextCursor: String?, val pageSize: Int?) {
    fun checkedPage(): PageSlice<Patient> = checked(patients, hasMore, nextCursor)
}
data class NativeNotificationPage(val notifications: List<NotificationItem>?, val nextCursor: String?) {
    fun checkedPage(): PageSlice<NotificationItem> = checked(notifications, nextCursor != null, nextCursor)
}
data class ConsultationQueueRow(val id: String?, val patientId: String?, val patientName: String?,
    val date: String?, val time: String?, val status: String?, val type: String?, val reason: String?,
    val canStart: Boolean?, val needsAssignment: Boolean?, val otherDoctor: Boolean?)
data class OwnedDraftSummary(val id: String?, val patientId: String?, val patientName: String?,
    val appointmentId: String?, val savedAt: Any?, val canResume: Boolean?, val blockedReason: String?)
data class NativeQueuePage(val clinicDate: String?, val appointments: List<ConsultationQueueRow>?,
    val drafts: List<OwnedDraftSummary>?, val completedToday: Int?, val hasMore: Boolean?,
    val nextCursor: String?, val countScope: String?) {
    fun validate(): NativeQueuePage {
        val day = runCatching { LocalDate.parse(clinicDate).toString() }.getOrNull()
        if (day != clinicDate || day == null || appointments == null || drafts == null || completedToday == null || completedToday < 0 ||
            countScope != "current-page" || appointments.size + drafts.size > 100 ||
            appointments.any { it.id.isNullOrBlank() || it.patientId.isNullOrBlank() || it.canStart == null } ||
            drafts.any { it.id.isNullOrBlank() || it.patientId.isNullOrBlank() || it.canResume == null }) throw PageContractException()
        checked(appointments, hasMore, nextCursor)
        return this
    }
}
