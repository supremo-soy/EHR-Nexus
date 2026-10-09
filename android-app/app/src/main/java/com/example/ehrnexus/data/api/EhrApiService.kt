package com.example.ehrnexus.data.api

import com.example.ehrnexus.data.model.*
import retrofit2.Response
import retrofit2.http.*

interface EhrApiService {

    // --- Profile & Role ---
    @GET("profile/")
    suspend fun getProfile(): Response<UserProfile>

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
    suspend fun generateOrderDocument(@Path("id") id: String): Response<GenericResponse>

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

    // --- AI Engine & CDS Hooks ---
    @POST("ai/correlate")
    suspend fun correlateDiagnostics(
        @Body body: Map<String, @JvmSuppressWildcards Any?>
    ): Response<Map<String, Any?>>

    @GET("tasks/{taskId}")
    suspend fun getTaskStatus(@Path("taskId") taskId: String): Response<Map<String, Any?>>

    @POST("ai/medication-check")
    suspend fun reviewPrescribing(@Body body: Map<String, Any?>): Response<Map<String, Any?>>

    @POST("cds-hooks/patient-view")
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
