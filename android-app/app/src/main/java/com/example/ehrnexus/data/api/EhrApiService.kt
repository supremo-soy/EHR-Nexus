package com.example.ehrnexus.data.api

import com.example.ehrnexus.data.model.*
import retrofit2.Response
import retrofit2.http.*

interface EhrApiService {
    @GET("orders")
    suspend fun getDoctorOrdersPage(@Query("status") status:String="all",@Query("cursor") cursor:String?=null,@Query("paging") paging:String="cursor",@Query("pageSize") pageSize:Int=50):Response<RecordPage<ClinicalOrder>>
    @GET("orders/{id}")
    suspend fun getOrderReceipt(@Path("id") id:String):Response<OrderReceipt>
    @GET("patients/")
    suspend fun getOrderPatientDirectory(@Query("search") search:String?=null,@Query("startAfter") cursor:String?=null,
        @Query("pageSize") pageSize:Int=50,@Query("paginate") paginate:String="true",@Query("status") status:String="Active",@Query("directoryMode") mode:String="indexed"):Response<PatientDirectoryPage>
    @GET("doctors/secretaries")
    suspend fun getClinicStaff():Response<com.google.gson.JsonObject>
    @GET("doctors/secretary-invitations")
    suspend fun getClinicInvitations():Response<com.google.gson.JsonObject>
    @GET("doctors/secretary-invitations/{id}")
    suspend fun getClinicInvitation(@Path("id") id:String):Response<com.google.gson.JsonObject>
    @POST("doctors/create-secretary")
    suspend fun inviteClinicStaff(@Body body:okhttp3.RequestBody):Response<com.google.gson.JsonObject>
    @POST("doctors/secretary-invitations/{id}/actions")
    suspend fun manageClinicInvitation(@Path("id") id:String,@Body body:okhttp3.RequestBody):Response<com.google.gson.JsonObject>
    @GET("requests/")
    suspend fun getDoctorApprovalPage(@Query("status") status:String="all",@Query("cursor") cursor:String?=null,@Query("paging") paging:String="cursor",@Query("pageSize") size:Int=50):Response<RecordPage<com.google.gson.JsonObject>>
    @GET("requests/{id}/doctor-review")
    suspend fun getDoctorRequestReview(@Path("id") id:String):Response<com.google.gson.JsonObject>
    @Streaming @GET("requests/{id}/doctor-document")
    suspend fun readDoctorRequestDocument(@Path("id") id:String,@Query("version") version:String):Response<okhttp3.ResponseBody>
    @POST("requests/{id}/actions")
    suspend fun reviewClinicRequest(@Path("id") id:String,@Body body:okhttp3.RequestBody):Response<com.google.gson.JsonObject>
    @POST("requests/{id}/finalize-draft")
    suspend fun signClinicRequest(@Path("id") id:String,@Body body:okhttp3.RequestBody):Response<com.google.gson.JsonObject>
    @GET("requests/")
    suspend fun getPatientRequests(@Query("cursor") cursor:String?=null,@Query("paging") paging:String="cursor",@Query("pageSize") size:Int=50):Response<RecordPage<com.google.gson.JsonObject>>
    @GET("requests/{id}")
    suspend fun getPatientRequest(@Path("id") id:String):Response<com.google.gson.JsonObject>
    @POST("requests/")
    suspend fun createPatientRecordRequest(@Body body:okhttp3.RequestBody):Response<com.google.gson.JsonObject>
    @Streaming @GET("requests/{id}/released-document")
    suspend fun readReleasedPatientDocument(@Path("id") id:String):Response<okhttp3.ResponseBody>
    @GET("consultations/patient-record/{id}")
    suspend fun getPatientSignedVisit(@Path("id") id:String):Response<com.google.gson.JsonObject>
    @GET("orders")
    suspend fun getPatientOrderPage(@Query("cursor") cursor:String?=null,@Query("paging") paging:String="cursor",@Query("pageSize") size:Int=50):Response<RecordPage<com.google.gson.JsonObject>>
    @GET("medications/{id}")
    suspend fun getPatientMedicationPage(@Path("id") id:String,@Query("cursor") cursor:String?=null,@Query("paging") paging:String="cursor",@Query("pageSize") size:Int=50):Response<RecordPage<com.google.gson.JsonObject>>
    @Multipart @POST("upload/")
    suspend fun uploadPatientOriginal(@Header("X-Upload-Request-ID") requestId:String,@Part file:okhttp3.MultipartBody.Part):Response<com.google.gson.JsonObject>
    @Multipart @POST("upload/")
    suspend fun uploadFile(@Part file:okhttp3.MultipartBody.Part):Response<com.google.gson.JsonObject>
    @POST("upload/request-status")
    suspend fun getPatientUploadReceipt(@Body body:okhttp3.RequestBody):Response<com.google.gson.JsonObject>
    @POST("upload/{filename}/scan")
    suspend fun retryPatientScan(@Path("filename") filename:String,@Body body:Map<String,String> = emptyMap()):Response<com.google.gson.JsonObject>
    @POST("laboratory/submissions")
    suspend fun submitPatientOriginal(@Body body:okhttp3.RequestBody):Response<com.google.gson.JsonObject>
    @GET("payments/preview")
    suspend fun getPatientFee(@Query("doctorId") doctor:String,@Query("clinicName") clinic:String,@Query("serviceId") service:String="consultation"):Response<com.google.gson.JsonObject>
    @POST("payments/quotes")
    suspend fun createPatientQuote(@Body body:Map<String,String>):Response<com.google.gson.JsonObject>
    @POST("appointments/")
    suspend fun requestPatientBooking(@Body body:okhttp3.RequestBody):Response<com.google.gson.JsonObject>
    @POST("appointments/request-status")
    suspend fun getPatientBookingRequest(@Body body:okhttp3.RequestBody):Response<com.google.gson.JsonObject>
    @GET("appointments/{id}")
    suspend fun getPatientBooking(@Path("id") id:String):Response<com.google.gson.JsonObject>
    @PUT("appointments/{id}")
    suspend fun changePatientBooking(@Path("id") id:String,@Body body:okhttp3.RequestBody):Response<com.google.gson.JsonObject>
    @GET("payments/appointments/{id}")
    suspend fun getPatientPayment(@Path("id") id:String):Response<com.google.gson.JsonObject>
    @POST("payments/checkout")
    suspend fun getPatientCheckout(@Body body:okhttp3.RequestBody):Response<com.google.gson.JsonObject>
    @GET("laboratory")
    suspend fun getDiagnosticPage(@Query("patientId") patient:String?=null,@Query("status") status:String="all",@Query("cursor") cursor:String?=null,@Query("paging") paging:String="cursor",@Query("pageSize") size:Int=50):Response<RecordPage<com.google.gson.JsonObject>>
    @GET("upload/{filename}/scan")
    suspend fun getSourceScan(@Path("filename") filename:String):Response<com.google.gson.JsonObject>
    @POST("laboratory/{id}/review")
    suspend fun reviewDiagnosticSource(@Path("id") id:String,@Body body:okhttp3.RequestBody):Response<com.google.gson.JsonObject>
    @POST("laboratory/{id}/document-review")
    suspend fun reviewOriginalDocument(@Path("id") id:String,@Body body:okhttp3.RequestBody):Response<com.google.gson.JsonObject>
    @POST("laboratory/{id}/retry-reading")
    suspend fun retryDiagnosticReading(@Path("id") id:String,@Body body:Map<String,Int>):Response<com.google.gson.JsonObject>
    @POST("ai/correlate")
    suspend fun submitDiagnosticAnalysis(@Body body:okhttp3.RequestBody):Response<com.google.gson.JsonObject>
    @POST("ai/analysis-requests/status")
    suspend fun getAnalysisRequestStatus(@Body body:Map<String,String>):Response<com.google.gson.JsonObject>
    @GET("tasks/{id}")
    suspend fun readDiagnosticTask(@Path("id") id:String):Response<com.google.gson.JsonObject>
    @POST("ai/tasks/{id}/context-status")
    suspend fun checkDiagnosticContext(@Path("id") id:String,@Body body:okhttp3.RequestBody):Response<com.google.gson.JsonObject>
    @POST("ai/tasks/{id}/finding-reviews")
    suspend fun correctDiagnosticFinding(@Path("id") id:String,@Body body:okhttp3.RequestBody):Response<com.google.gson.JsonObject>
    @POST("ai/feedback")
    suspend fun sendDiagnosticFeedback(@Body body:okhttp3.RequestBody):Response<com.google.gson.JsonObject>
    @GET("ai/feedback")
    suspend fun getDiagnosticFeedback(@Query("limit") limit:Int=100):Response<com.google.gson.JsonObject>
    @POST("ai/feedback/{id}/review")
    suspend fun reviewDiagnosticFeedback(@Path("id") id:String,@Body body:Map<String,String>):Response<com.google.gson.JsonObject>
    @POST("consultations/{id}/addenda")
    suspend fun appendSignedAddendum(@Path("id") id:String,@Body body:Map<String,String>):Response<com.google.gson.JsonObject>
    @PUT("orders/{id}")
    suspend fun updateOrderState(@Path("id") id:String,@Body body:Map<String,@JvmSuppressWildcards Any>):Response<com.google.gson.JsonObject>
    @GET("patients/{id}/draft")
    suspend fun getWorkspaceDraft(@Path("id") id:String):Response<com.google.gson.JsonObject>
    @PUT("patients/{id}/draft")
    suspend fun putWorkspaceDraft(@Path("id") id:String,@Body body:okhttp3.RequestBody):Response<com.google.gson.JsonObject>
    @POST("consultations/complete")
    suspend fun completeWorkspace(@Body body:okhttp3.RequestBody):Response<com.google.gson.JsonObject>
    @POST("consultations/completion-status")
    suspend fun getCompletionStatus(@Body body:okhttp3.RequestBody):Response<com.google.gson.JsonObject>
    @POST("ai/medication-check")
    suspend fun reviewWorkspaceMedications(@Body body:okhttp3.RequestBody):Response<com.google.gson.JsonObject>
    @GET("doctors/availability/{id}")
    suspend fun getFollowUpSlots(@Path("id") id:String,@Query("date") date:String,@Query("durationMinutes") duration:Int=30):Response<BookingSlots>
    @GET("orders/{id}")
    suspend fun getOrderDetail(@Path("id") id:String):Response<com.google.gson.JsonObject>
    @GET("laboratory/{id}")
    suspend fun getDocumentDetail(@Path("id") id:String):Response<com.google.gson.JsonObject>
    @Streaming @GET("upload/{filename}")
    suspend fun downloadDocument(@Path("filename") filename:String):Response<okhttp3.ResponseBody>
    @GET("appointments/{id}")
    suspend fun getAppointment(@Path("id") id: String): Response<BookingSaved>
    @GET("appointments/")
    suspend fun getDoctorSchedulePage(@Query("date") date: String? = null,@Query("status") status: String = "all",
        @Query("cursor") cursor: String? = null,@Query("paging") paging: String = "cursor",@Query("pageSize") size: Int = 50): Response<RecordPage<Appointment>>
    @POST("appointments/")
    suspend fun createDoctorBooking(@Body body: DoctorBookingCommand): Response<BookingSaved>
    @PUT("appointments/{id}")
    suspend fun changeDoctorBooking(@Path("id") id: String,@Body body: Map<String,@JvmSuppressWildcards Any?>): Response<BookingSaved>
    @GET("doctors/")
    suspend fun getBookingDoctors(): Response<BookingDoctors>
    @GET("doctors/availability/{id}")
    suspend fun getBookingSlots(@Path("id") id: String,@Query("date") date: String,@Query("durationMinutes") duration: Int,
        @Query("clinicName") clinic: String,@Query("excludeAppointmentId") exclude: String? = null): Response<BookingSlots>
    @GET("patients/{id}")
    suspend fun getChartPatient(@Path("id") id: String): Response<com.google.gson.JsonObject>
    @PUT("patients/{id}")
    suspend fun editChartPatient(@Path("id") id: String,@Body patch: Map<String,@JvmSuppressWildcards Any?>): Response<GenericResponse>
    @GET("consultations/{id}")
    suspend fun getChartVisits(@Path("id") id: String,@Query("cursor") cursor: String? = null,@Query("paging") paging: String = "cursor",@Query("pageSize") size: Int = 50): Response<RecordPage<com.google.gson.JsonObject>>
    @GET("medications/{id}")
    suspend fun getChartMedications(@Path("id") id: String,@Query("cursor") cursor: String? = null,@Query("paging") paging: String = "cursor",@Query("pageSize") size: Int = 50): Response<RecordPage<com.google.gson.JsonObject>>
    @PUT("medications/{id}")
    suspend fun reconcileChartMedication(@Path("id") id: String,@Body patch: Map<String,@JvmSuppressWildcards Any?>): Response<GenericResponse>
    @GET("orders")
    suspend fun getChartOrders(@Query("patientId") id: String,@Query("cursor") cursor: String? = null,@Query("paging") paging: String = "cursor",@Query("pageSize") size: Int = 50): Response<RecordPage<com.google.gson.JsonObject>>
    @GET("laboratory")
    suspend fun getChartDocuments(@Query("patientId") id: String,@Query("cursor") cursor: String? = null,@Query("paging") paging: String = "cursor",@Query("pageSize") size: Int = 50): Response<RecordPage<com.google.gson.JsonObject>>
    @GET("consultations/history")
    suspend fun getDoctorHistoryRaw(@Query("startDate") start: String? = null,@Query("endDate") end: String? = null,
        @Query("cursor") cursor: String? = null,@Query("paging") paging: String = "cursor",@Query("pageSize") size: Int = 50): Response<RecordPage<com.google.gson.JsonObject>>
    @GET("consultations/record/{id}")
    suspend fun getSignedRecordRaw(@Path("id") id: String): Response<com.google.gson.JsonObject>
    @POST("auth/password-reset")
    suspend fun requestPasswordReset(@Body body: Map<String,String>): Response<GenericResponse>
    @GET("account")
    suspend fun getAccount(): Response<AccountSettings>
    @PUT("account")
    suspend fun saveAccount(@Body body: SaveAccount): Response<AccountSaved>
    @Multipart @POST("account/photo")
    suspend fun uploadAccountPhoto(@Part file: okhttp3.MultipartBody.Part, @Part("expectedRevision") revision: okhttp3.RequestBody): Response<AccountSaved>
    @GET("profile/doctor-details")
    suspend fun getDoctorDetails(): Response<DoctorDetails>
    @PUT("profile/doctor-details")
    suspend fun saveDoctorDetails(@Body body: Map<String,@JvmSuppressWildcards Any?>): Response<DoctorDetailsSaved>
    @GET("profile/patient-details")
    suspend fun getPatientDetails(): Response<PatientDetails>
    @PUT("profile/patient-details")
    suspend fun savePatientDetails(@Body body: Map<String,@JvmSuppressWildcards Any?>): Response<PatientDetailsSaved>
    @POST("account/issues")
    suspend fun reportAccountIssue(@Body body: Map<String,String>): Response<GenericResponse>
    @PUT("notifications/read-all")
    suspend fun markAllNotificationsRead(): Response<GenericResponse>

    @GET("appointments/")
    suspend fun getAppointmentsPage(@Query("date") date: String? = null, @Query("cursor") cursor: String? = null, @Query("paging") paging: String = "cursor", @Query("pageSize") pageSize: Int = 100): Response<RecordPage<Appointment>>

    @GET("orders")
    suspend fun getOrdersPage(@Query("cursor") cursor: String? = null, @Query("paging") paging: String = "cursor", @Query("pageSize") pageSize: Int = 100): Response<RecordPage<ClinicalOrder>>

    @GET("laboratory")
    suspend fun getLaboratoryResultsPage(@Query("cursor") cursor: String? = null, @Query("paging") paging: String = "cursor", @Query("pageSize") pageSize: Int = 100): Response<RecordPage<LaboratoryResult>>

    @GET("medications/{patientId}")
    suspend fun getMedicationsPage(@Path("patientId") patientId: String, @Query("cursor") cursor: String? = null, @Query("paging") paging: String = "cursor", @Query("pageSize") pageSize: Int = 100): Response<RecordPage<Medication>>

    @GET("consultations/{patientId}")
    suspend fun getConsultationsPage(@Path("patientId") patientId: String, @Query("cursor") cursor: String? = null, @Query("paging") paging: String = "cursor", @Query("pageSize") pageSize: Int = 100): Response<RecordPage<ConsultationHistoryItem>>

    @GET("consultations/history")
    suspend fun getDoctorConsultationsHistoryPage(@Query("startDate") startDate: String? = null, @Query("endDate") endDate: String? = null, @Query("cursor") cursor: String? = null, @Query("paging") paging: String = "cursor", @Query("pageSize") pageSize: Int = 50): Response<RecordPage<ConsultationHistoryItem>>

    @GET("consultations/record/{id}")
    suspend fun getConsultationRecord(@Path("id") id: String): Response<ConsultationRecordDetail>

    @GET("patients/")
    suspend fun getPatientDirectoryPage(@Query("search") search: String? = null, @Query("status") status: String? = null,
        @Query("gender") gender: String? = null, @Query("startAfter") cursor: String? = null,
        @Query("pageSize") pageSize: Int = 50, @Query("paginate") paginate: String = "true",
        @Query("includeArchived") includeArchived: String? = null): Response<PatientDirectoryPage>

    @GET("notifications")
    suspend fun getNotificationPage(@Query("cursor") cursor: String? = null,
        @Query("pageSize") pageSize: Int = 50,
        @Query("newerThan") newerThan: String? = null): Response<NativeNotificationPage>

    @GET("consultations/queue")
    suspend fun getNativeConsultationQueue(@Query("cursor") cursor: String? = null,
        @Query("pageSize") pageSize: Int = 50): Response<NativeQueuePage>

    // --- Profile & Role ---
    @GET("profile/")
    suspend fun getProfile(): Response<UserProfile>

    @POST("account/sessions")
    suspend fun registerMobileSession(@Body body: Map<String,String>): Response<GenericResponse>
    @GET("account/sessions")
    suspend fun getMobileSessions(): Response<MobileSessions>
    @DELETE("account/sessions/{id}")
    suspend fun revokeMobileSession(@Path("id") id: String): Response<GenericResponse>

    // --- Dashboard ---
    @GET("dashboard/")
    suspend fun getDashboardStats(): Response<DashboardStats>

    // --- Patients ---
    @GET("patients/")
    suspend fun getPatients(
        @Query("search") search: String? = null,
        @Query("status") status: String? = null
    ): Response<List<Patient>>

    @GET("patients/{id}")
    suspend fun getPatientById(@Path("id") patientId: String): Response<Patient>

    @POST("patients/")
    suspend fun createPatient(@Body request: CreatePatientRequest): Response<CreatePatientResponse>

    // --- Appointments ---
    @GET("appointments/")
    suspend fun getAppointments(
        @Query("date") date: String? = null
    ): Response<List<Appointment>>

    @POST("appointments/")
    suspend fun createAppointment(@Body appointment: CreateAppointmentRequest): Response<Appointment>

    @PUT("appointments/{id}")
    suspend fun updateAppointment(
        @Path("id") id: String,
        @Body body: Map<String, @JvmSuppressWildcards Any?>
    ): Response<GenericResponse>

    @GET("medications/{patientId}")
    suspend fun getMedications(@Path("patientId") patientId: String): Response<List<Medication>>

    @GET("notifications")
    suspend fun getNotifications(): Response<List<NotificationItem>>

    @PUT("notifications/{id}/read")
    suspend fun markNotificationRead(@Path("id") id: String): Response<GenericResponse>

    // --- Consultations ---
    @GET("consultations/{patientId}")
    suspend fun getConsultations(@Path("patientId") patientId: String): Response<List<ConsultationHistoryItem>>

    @GET("consultations/history")
    suspend fun getDoctorConsultationsHistory(
        @Query("startDate") startDate: String? = null,
        @Query("endDate") endDate: String? = null
    ): Response<List<ConsultationHistoryItem>>

    @POST("consultations/complete")
    suspend fun completeEncounter(@Body request: CompleteEncounterRequest): Response<CompleteEncounterResponse>

    @GET("patients/{id}/draft")
    suspend fun getClinicalDraft(@Path("id") patientId: String): Response<ClinicalDraftResponse>

    @PUT("patients/{id}/draft")
    suspend fun saveClinicalDraft(@Path("id") patientId: String, @Body draft: Map<String, @JvmSuppressWildcards Any?>): Response<GenericResponse>

    @DELETE("patients/{id}/draft")
    suspend fun deleteClinicalDraft(@Path("id") patientId: String, @Query("expectedRevision") expectedRevision: Int): Response<GenericResponse>

    @POST("orders/{id}/document")
    suspend fun generateOrderDocument(@Path("id") id: String): Response<DocumentGenerationResponse>

    @Streaming
    @GET("orders/{id}/lab-request.pdf")
    suspend fun readLabRequest(@Path("id") id: String): Response<okhttp3.ResponseBody>

    @Streaming
    @POST("orders/prescription-draft.pdf")
    suspend fun readPrescriptionDraft(@Body body: com.google.gson.JsonObject): Response<okhttp3.ResponseBody>

    @Streaming
    @GET("orders/{id}/prescription-preview.pdf")
    suspend fun readPrescriptionPreview(@Path("id") id: String): Response<okhttp3.ResponseBody>

    @POST("consultations/")
    suspend fun createConsultation(@Body request: CreateConsultationRequest): Response<CreateConsultationResponse>

    @PUT("consultations/{id}")
    suspend fun updateConsultation(
        @Path("id") id: String,
        @Body body: Map<String, @JvmSuppressWildcards Any?>
    ): Response<GenericResponse>

    @POST("consultations/{id}/addenda")
    suspend fun appendConsultationAddendum(@Path("id") id: String, @Body body: Map<String, String>): Response<GenericResponse>

    @POST("consultations/{id}/finalize")
    suspend fun finalizeConsultation(@Path("id") id: String): Response<GenericResponse>

    // --- Clinical Orders (Prescriptions & Labs) ---
    @GET("orders")
    suspend fun getOrders(): Response<List<ClinicalOrder>>

    @POST("orders")
    suspend fun createOrder(@Body order: CreateOrderRequest): Response<CreateOrderResponse>

    @PUT("orders/{id}")
    suspend fun updateOrder(
        @Path("id") id: String,
        @Body body: Map<String, @JvmSuppressWildcards Any?>
    ): Response<GenericResponse>

    // --- Laboratory & Diagnostics ---
    @GET("laboratory")
    suspend fun getLaboratoryResults(): Response<List<LaboratoryResult>>

    @POST("laboratory")
    suspend fun uploadLabResult(@Body lab: CreateLabRequest): Response<CreateLabResponse>

    @POST("laboratory")
    suspend fun submitLaboratoryResult(@Body body: okhttp3.RequestBody): Response<com.google.gson.JsonObject>

    @POST("upload/extract-labs")
    suspend fun extractLabs(@Body body: okhttp3.RequestBody): Response<com.google.gson.JsonObject>

    // --- AI Engine & CDS Hooks ---
    @POST("ai/correlate")
    suspend fun correlateDiagnostics(
        @Body body: Map<String, @JvmSuppressWildcards Any?>
    ): Response<Map<String, Any?>>

    @GET("tasks/{taskId}")
    suspend fun getTaskStatus(@Path("taskId") taskId: String): Response<Map<String, Any?>>

    @POST("ai/medication-check")
    suspend fun reviewPrescribing(@Body body: Map<String, Any?>): Response<Map<String, Any?>>

    @POST("cds-services/patient-view")
    suspend fun getCDSHooks(@Body body: Map<String, String>): Response<Map<String, Any?>>

    // --- Staff Management & Secretaries ---
    @GET("doctors/secretaries")
    suspend fun getSecretaries(): Response<SecretaryApiResponse<List<Secretary>>>

    @POST("doctors/create-secretary")
    suspend fun createSecretary(
        @Body request: CreateSecretaryRequest
    ): Response<SecretaryApiResponse<Secretary>>
}

// Separate interface for Google Identity Toolkit (Firebase Auth via REST)
interface FirebaseAuthService {
    @POST("v1/accounts:signInWithPassword")
    suspend fun signInWithEmailPassword(
        @Query("key") apiKey: String,
        @Body request: FirebaseLoginRequest
    ): Response<FirebaseLoginResponse>

    @POST("v1/accounts:update")
    suspend fun updatePassword(
        @Query("key") apiKey: String,
        @Body request: FirebaseUpdatePasswordRequest
    ): Response<FirebaseUpdatePasswordResponse>
}

data class FirebaseRefreshResponse(val id_token: String, val refresh_token: String)

interface FirebaseTokenService {
    @retrofit2.http.FormUrlEncoded
    @POST("v1/token")
    fun refresh(
        @Query("key") apiKey: String,
        @retrofit2.http.Field("grant_type") grantType: String = "refresh_token",
        @retrofit2.http.Field("refresh_token") refreshToken: String
    ): retrofit2.Call<FirebaseRefreshResponse>
}

data class MobileSession(val id:String,val current:Boolean?, val label:String? = null, val lastSeenAt:String? = null)
data class MobileSessions(val sessions:List<MobileSession>?) {
    fun checked(): List<MobileSession> {
        val rows=sessions ?: throw java.io.IOException("Incomplete session list")
        if(rows.size>20 || rows.any {it.id.isNullOrBlank() || it.current==null} || rows.map {it.id}.toSet().size!=rows.size || rows.count {it.current==true}>1)
            throw java.io.IOException("Invalid session list")
        return rows
    }
}

data class ConsultationRecordDetail(val consultation: ConsultationHistoryItem, val orders: List<ClinicalOrder>)
data class OrderReceipt(val status:String?,val order:ClinicalOrder?) {
    fun checked(id:String):ClinicalOrder=order?.takeIf {status=="success" && it.id==id}?:throw java.io.IOException("Exact order could not be confirmed")
}
