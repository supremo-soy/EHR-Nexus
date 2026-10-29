package com.example.ehrnexus

import com.example.ehrnexus.data.api.*
import com.example.ehrnexus.data.model.*
import com.google.gson.Gson
import com.google.gson.reflect.TypeToken
import org.junit.Assert.*
import org.junit.Test
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.ResponseBody.Companion.toResponseBody

class NativePagesTest {
    private val gson = Gson()
    @Test fun missingOrInconsistentContinuationIsNotHealthyEndOfList() {
        val type = object: TypeToken<RecordPage<Appointment>>() {}.type
        for (json in listOf("{}", "{\"items\":[]}", "{\"items\":[],\"hasMore\":true}", "{\"items\":[],\"hasMore\":false,\"nextCursor\":\"unexpected\"}")) {
            try { gson.fromJson<RecordPage<Appointment>>(json, type).checkedPage();fail("Invalid page cannot pass") }
            catch (_: PageContractException) { }
        }
    }
    @Test fun endpointSpecificEnvelopesKeepTheirActualContracts() {
        val directory = gson.fromJson("""{"patients":[{"id":"p"}],"hasMore":true,"nextCursor":"directory-position","pageSize":50}""", PatientDirectoryPage::class.java)
        assertEquals("p", directory.checkedPage().items.single().id)
        assertEquals("directory-position", directory.checkedPage().nextCursor)
        val notifications = gson.fromJson("""{"notifications":[],"nextCursor":"next-notice"}""", NativeNotificationPage::class.java)
        assertTrue(notifications.checkedPage().hasMore)
        val queue = gson.fromJson("""{"clinicDate":"2026-10-28","appointments":[],"drafts":[{"id":"draft","patientId":"p","canResume":false,"blockedReason":"Review retained drafts"}],"completedToday":0,"hasMore":true,"nextCursor":"queue-position","countScope":"current-page"}""", NativeQueuePage::class.java).validate()
        assertEquals(false, queue.drafts?.single()?.canResume)
        assertEquals("current-page", queue.countScope)
    }
    @Test fun clinicalAndPaymentModelsRetainUnknownFalseAndProvenance() {
        val patient = gson.fromJson("""{"id":"p","sexAtBirth":"female","isPregnant":false,"cardiovascularInputs":{"isSmoker":false},"ageProvenance":"reported","version":"reviewed-version"}""", Patient::class.java)
        assertEquals(false, patient.isPregnant)
        assertEquals(false, patient.cardiovascularInputs?.get("isSmoker"))
        assertEquals("reported", patient.ageProvenance)
        assertNull(gson.fromJson("""{"id":"legacy"}""", Patient::class.java).sexAtBirth)
        val booking = gson.fromJson("""{"paymentVersion":1,"paymentStatus":"awaiting_payment","feeQuote":{"amountMinor":50000,"currency":"PHP"},"paymentDueAt":"2026-10-28T10:00:00Z","checkoutAttemptId":"attempt"}""", Appointment::class.java)
        assertEquals("awaiting_payment", booking.paymentStatus)
        assertEquals("attempt", booking.checkoutAttemptId)
        assertEquals("PHP", booking.feeQuote?.get("currency"))
        val drug = gson.fromJson("""{"name":"Synthetic","quantity":0.5,"sig":"Recorded instructions","ingredients":["Synthetic ingredient"]}""", OrderMedication::class.java)
        assertEquals(.5, requireNotNull(drug.quantity), 0.0)
        assertEquals("Recorded instructions", drug.sig)
        assertEquals(listOf("Synthetic ingredient"), drug.ingredients)
    }
    @Test fun absentProfileRoleCannotSilentlyAuthorizeAPatientPortal() {
        assertNull(gson.fromJson("{}", UserProfile::class.java).role)
        assertEquals("Doctor", gson.fromJson("""{"role":"Doctor"}""", UserProfile::class.java).role)
    }
    @Test fun realHistoryRequestUsesTheBackendSupportedPageSize() = kotlinx.coroutines.runBlocking {
        val base = generateSequence(java.io.File(".").absoluteFile) { it.parentFile }
            .first { java.io.File(it, "security-tests/fixtures/android-history-contract.json").isFile }
        val expected = com.google.gson.JsonParser.parseString(java.io.File(base, "security-tests/fixtures/android-history-contract.json").readText()).asJsonObject
        var requested: okhttp3.HttpUrl? = null
        val client = okhttp3.OkHttpClient.Builder().addInterceptor { chain ->
            requested = chain.request().url
            okhttp3.Response.Builder().request(chain.request()).protocol(okhttp3.Protocol.HTTP_1_1).code(200).message("OK")
                .body("{\"items\":[],\"hasMore\":false}".toResponseBody("application/json".toMediaType())).build()
        }.build()
        val api = retrofit2.Retrofit.Builder().baseUrl("https://synthetic.test/api/v1/").client(client)
            .addConverterFactory(retrofit2.converter.gson.GsonConverterFactory.create()).build().create(EhrApiService::class.java)
        assertFalse(api.getDoctorConsultationsHistoryPage().requiredBody().checkedPage().hasMore)
        assertEquals("/api/v1"+expected.get("path").asString, requested?.encodedPath)
        for ((key,value) in expected.getAsJsonObject("query").entrySet()) assertEquals(value.asString, requested?.queryParameter(key))
    }
    @Test fun malformedQueueDoesNotProvideStartAuthority() {
        for (json in listOf("{}", """{"clinicDate":"invalid","appointments":[],"drafts":[],"completedToday":0,"hasMore":false,"countScope":"current-page"}""")) {
            try { gson.fromJson(json, NativeQueuePage::class.java).validate();fail("Queue must be confirmed") }
            catch (_: PageContractException) { }
        }
    }
}
