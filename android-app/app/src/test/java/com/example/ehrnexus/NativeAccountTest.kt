package com.example.ehrnexus

import com.example.ehrnexus.data.api.*
import com.example.ehrnexus.data.model.*
import com.google.gson.Gson
import com.google.gson.JsonParser
import java.io.File
import java.io.IOException
import kotlinx.coroutines.runBlocking
import okhttp3.*
import okhttp3.ResponseBody.Companion.toResponseBody
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.MediaType.Companion.toMediaType
import org.junit.Assert.*
import org.junit.After
import org.junit.Test
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory

class NativeAccountTest {
    @After fun cleanup() {NativeAppearance.reset();ApplicationSessionAttention.reset()}
    private fun fixture(): com.google.gson.JsonObject {
        val path=generateSequence(File(System.getProperty("user.dir"))) {it.parentFile}
            .map {File(it,"security-tests/fixtures/android-account-contract.json")}.first {it.isFile}
        return JsonParser.parseString(path.readText()).asJsonObject
    }
    @Test fun accountFixtureRetainsFalsePreferencesAndExpectedRevision() {
        val json=fixture();val account=Gson().fromJson(json["account"],AccountSettings::class.java).checked()
        val prefs=account.preferences!!.checked();assertFalse(prefs.documents);assertFalse(prefs.system)
        assertEquals("dark",prefs.theme);assertEquals(7,account.revision)
        val request=SaveAccount(account.revision!!,account.name,account.phone,prefs)
        assertEquals(json["save"],Gson().toJsonTree(request))
    }
    @Test fun malformedSettingsCannotInventHealthyPreferences() {
        val json=fixture()["account"].asJsonObject
        json.getAsJsonObject("preferences").remove("documents")
        try {Gson().fromJson(json,AccountSettings::class.java).checked();fail("Missing flags must fail")}catch(_:IOException){}
        json.addProperty("revision",-1)
        try {Gson().fromJson(json,AccountSettings::class.java).checked();fail("Invalid revision must fail")}catch(_:IOException){}
    }
    @Test fun savedEnvelopeRequiresAnAccountAndDoesNotTreatHttpSuccessAsConfirmation() {
        val saved=Gson().fromJson("{}",AccountSaved::class.java);assertNull(saved.account)
        try {GenericResponse(status="error").confirmed();fail("Business error must fail")}catch(_:IOException){}
        GenericResponse(status="success").confirmed()
        assertFalse(accountWriteRequiresReload(SafeApiException(401)))
        assertFalse(accountWriteRequiresReload(SafeApiException(422)))
        assertTrue(accountWriteRequiresReload(SafeApiException(409)))
        assertTrue(accountWriteRequiresReload(SafeApiException(503)))
        assertTrue(accountWriteRequiresReload(IOException("uncertain")))
        try {MobileSessions(null).checked();fail("Missing sessions must not be empty success")}catch(_:IOException){}
        try {MobileSessions(listOf(MobileSession("id",null))).checked();fail("Missing current flag")}catch(_:IOException){}
    }
    @Test fun validationDistinguishesNumbersDatesAndAffiliationHours() {
        assertTrue(AccountInput.email(" patient@example.test "));assertFalse(AccountInput.email("not-an-email"))
        assertTrue(AccountInput.phone("+63 900 000 0000"));assertFalse(AccountInput.phone("secret"));assertFalse(AccountInput.phone("---"))
        assertTrue(AccountInput.date("2000-02-29"));assertFalse(AccountInput.date("2001-02-29"));assertFalse(AccountInput.date("2999-01-01"))
        assertFalse(AccountInput.text("\u0000name",150,true));assertFalse(AccountInput.text(" ",150,true))
        assertTrue(AccountInput.affiliations(listOf(Affiliation(name="Clinic",startTime="08:00",endTime="17:00"))))
        assertFalse(AccountInput.affiliations(listOf(Affiliation(name="Clinic",startTime="17:00",endTime="08:00"))))
    }
    @Test fun recoveryCooldownReservesBeforeUncertainDelivery() {
        var clock=1L;val gate=RecoveryCooldown{clock}
        assertTrue(gate.reserve());assertFalse(gate.reserve());assertEquals(60L,gate.remainingSeconds())
        clock+=59999;assertFalse(gate.reserve());clock++;assertTrue(gate.reserve())
    }
    @Test fun notificationLinksCannotEscapeRoleOrInvokeAnExternalUrl() {
        assertEquals("scheduling",notificationDestination(NotificationItem(href="/dashboard/scheduling"),"Doctor"))
        assertEquals("patient_appointments",notificationDestination(NotificationItem(href="/patient/appointments"),"Patient"))
        for(role in listOf("Doctor","Patient","Secretary","Administrator")) {
            assertNull(notificationDestination(NotificationItem(href="https://external.test/anything"),role))
            assertNull(notificationDestination(NotificationItem(href="/dashboard/scheduling?token=private"),role))
        }
        assertNull(notificationDestination(NotificationItem(href="/dashboard/orders"),"Patient"))
        assertNull(notificationDestination(NotificationItem(href="/dashboard/laboratories",kind="uploaded-document",documentId="../other"),"Doctor"))
    }
    @Test fun reauthenticationCannotSwitchOwnerOrRoleOrAcceptMissingAuthority() {
        val auth=FirebaseLoginResponse("token","owner@example.test","refresh","3600","owner")
        val profile=UserProfile(id="owner",role="Doctor")
        verifyReauthentication("owner","Doctor",auth,profile)
        for(candidate in listOf(profile.copy(id="other"),profile.copy(role="Patient"),profile.copy(role=null))) {
            try {verifyReauthentication("owner","Doctor",auth,candidate);fail("Mismatched identity must fail")}catch(_:IOException){}
        }
        try {verifyReauthentication("owner","Administrator",auth,profile.copy(role="Administrator"));fail("Retired role") }catch(_:IOException){}
    }
    @Test fun expiredRefreshRetainsWorkspaceAndRequestsExplicitReauthentication() {
        val store=Phase9ContractTest.Store();val before=store.snapshot()
        val request=Request.Builder().url("https://clinic.test/api/v1/account").tag(AuthSnapshot::class.java,before).header("Authorization","Bearer ${before.token}").build()
        val response=Response.Builder().request(request).protocol(Protocol.HTTP_1_1).code(401).message("Unauthorized").body("".toResponseBody()).build()
        assertNull(BoundSessionAuthenticator(store){throw ExpiredRefreshException()}.authenticate(null,response))
        assertEquals(before,store.snapshot());assertTrue(ApplicationSessionAttention.required.value)
    }
    @Test fun lateRefusalFromPreviousApplicationSessionCannotInvalidateFreshConfirmation() {
        val store=ApplicationSessionTest.Store();val original=store.snapshot()
        val client=OkHttpClient.Builder().addInterceptor(BoundSessionInterceptor(store)).addInterceptor { chain ->
            store.value=original.copy(sessionKey="22222222-2222-4222-8222-222222222222")
            Response.Builder().request(chain.request()).protocol(Protocol.HTTP_1_1).code(401).message("Unauthorized")
                .header("X-Application-Session","SESSION_EXPIRED").body("{}".toResponseBody()).build()
        }.build()
        try {client.newCall(Request.Builder().url("https://clinic.test/api/v1/account").build()).execute();fail("Old session response must be fenced")}catch(_:SessionChangedException){}
        assertFalse(ApplicationSessionAttention.required.value)
    }
    @Test fun multipartPhotoKeepsItsBoundaryAndRevisionWhileSessionHeadersAreBound() = runBlocking {
        val store=ApplicationSessionTest.Store();var seen: Request?=null
        val client=OkHttpClient.Builder().addInterceptor(BoundSessionInterceptor(store)).addInterceptor { chain ->
            seen=chain.request();Response.Builder().request(chain.request()).protocol(Protocol.HTTP_1_1).code(200).message("OK")
                .body("{\"account\":${fixture()["account"]}}".toResponseBody("application/json".toMediaType())).build()
        }.build()
        val api=Retrofit.Builder().baseUrl("https://clinic.test/api/v1/").client(client).addConverterFactory(GsonConverterFactory.create()).build().create(EhrApiService::class.java)
        val part=MultipartBody.Part.createFormData("file","test.png",byteArrayOf(1,2).toRequestBody("image/png".toMediaType()))
        api.uploadAccountPhoto(part,"7".toRequestBody("text/plain".toMediaType())).requiredBody().account!!.checked()
        val request=requireNotNull(seen);assertEquals("Bearer token",request.header("Authorization"))
        assertNotEquals("application/json",request.header("Content-Type"))
        assertTrue(request.body!!.contentType().toString().startsWith("multipart/form-data; boundary="))
        val buffer=okio.Buffer();request.body!!.writeTo(buffer);val body=buffer.readUtf8()
        assertTrue(body.contains("name=\"expectedRevision\""));assertTrue(body.contains("\r\n7\r\n"))
    }
}
