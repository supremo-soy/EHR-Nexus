package com.example.ehrnexus

import android.content.Context
import android.content.ContextWrapper
import android.content.SharedPreferences
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.example.ehrnexus.data.local.SessionManager
import org.junit.After
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class SessionSecurityTest {
    private val appContext = ApplicationProvider.getApplicationContext<Context>()
    // Use isolated synthetic preferences; never alter a real device session.
    private val context = object : ContextWrapper(appContext) {
        override fun getSharedPreferences(name: String, mode: Int): SharedPreferences =
            super.getSharedPreferences("phase1_test_$name", mode)
    }
    private val prefs get() = context.getSharedPreferences("ehr_nexus_prefs", Context.MODE_PRIVATE)

    @After fun cleanup() { appContext.deleteSharedPreferences("phase1_test_ehr_nexus_prefs") }

    @Test fun tokensAreEncryptedAndSurviveSessionManagerRecreation() {
        SessionManager(context).saveAuthSession("synthetic-id-token", "synthetic-refresh-token")
        assertFalse(prefs.contains("jwt_token"))
        assertNotEquals("synthetic-id-token", prefs.getString("encrypted_id_token", null))
        assertNotEquals("synthetic-refresh-token", prefs.getString("encrypted_refresh_token", null))
        val reopened = SessionManager(context)
        assertFalse(prefs.contains("server_session_key"))
        assertNotNull(reopened.pendingSessionKey())
        assertNotEquals(reopened.pendingSessionKey(),prefs.getString("encrypted_application_session",null))
        assertEquals("synthetic-id-token", reopened.getAuthToken())
        assertEquals("synthetic-refresh-token", reopened.getRefreshToken())
        reopened.clearSession()
        assertNull(reopened.getAuthToken())
        assertNull(reopened.getRefreshToken())
    }

    @Test fun corruptedCiphertextFailsClosed() {
        val session = SessionManager(context)
        session.saveAuthSession("synthetic-id-token", "synthetic-refresh-token")
        prefs.edit().putString("encrypted_id_token", "invalid ciphertext").commit()
        assertNull(session.getAuthToken())
        assertFalse(session.isLoggedIn())
        assertNull(session.getRefreshToken())
    }

    @Test fun legacyPlaintextSessionRequiresSignIn() {
        prefs.edit().putString("jwt_token", "synthetic-legacy-token").commit()
        assertFalse(SessionManager(context).isLoggedIn())
        assertFalse(prefs.contains("jwt_token"))
        assertEquals("Patient", SessionManager(context).getUserRole())
    }

    @Test fun invalidServerUrlIsRejected() {
        try {
            SessionManager(context).setBaseUrl("https://user:password@example.test/api/v1/")
            fail("URL credentials must be rejected")
        } catch (_: IllegalArgumentException) { }
    }

    @Test fun oldDiscoveredLanServerIsDiscardedBeforeSignIn() {
        prefs.edit().putString("custom_base_url", "http://192.168.1.100:5000/api/v1/")
            .remove("configured_api_origin_v1").commit()
        val session = SessionManager(context)
        assertEquals(BuildConfig.API_BASE_URL, session.getBaseUrl())
        assertFalse(prefs.contains("custom_base_url"))
        session.saveAuthSession("synthetic-token", "synthetic-refresh")
        assertNotNull(session.pendingSessionKey())
        assertEquals("synthetic-token", session.getAuthToken())
    }

    @Test fun untrustedLanServerCannotBeSelected() {
        try {
            SessionManager(context).setBaseUrl("http://192.168.1.100:5000/api/v1/")
            fail("Unverified network hosts must be rejected")
        } catch (_: IllegalArgumentException) { }
    }

    @Test fun oldSessionWithUnknownOriginMustSignInAgain() {
        val old = SessionManager(context)
        old.saveAuthSession("synthetic-old-token", "synthetic-old-refresh")
        prefs.edit().remove("custom_base_url").remove("configured_api_origin_v1").commit()
        val migrated = SessionManager(context)
        assertNull(migrated.getAuthToken())
        assertNull(migrated.pendingSessionKey())
    }

    @Test fun lateRefreshCannotRestoreAnOldOrSignedOutAccount() {
        val session=SessionManager(context)
        session.saveAuthSession("synthetic-old","synthetic-old-refresh");val old=session.snapshot()
        session.clearSession()
        assertFalse(session.replaceIfCurrent(old,com.example.ehrnexus.data.api.RefreshedTokens("late","late-refresh")))
        session.saveAuthSession("synthetic-new","synthetic-new-refresh")
        assertFalse(session.clearIfCurrent(old.generation));assertEquals("synthetic-new",session.getAuthToken())
    }

    @Test fun serverChangeClearsTokensAndSessionHeaders() {
        val session=SessionManager(context);session.saveAuthSession("synthetic","synthetic-refresh")
        session.activateServerSession(session.snapshot().generation)
        assertNotNull(session.snapshot().sessionKey)
        session.setBaseUrl("http://127.0.0.1:5588/api/v1/")
        assertNull(session.getAuthToken());assertNull(session.snapshot().sessionKey)
    }
    private fun doctorSession(owner: String = "synthetic-doctor"): SessionManager {
        val session = SessionManager(context)
        session.saveAuthSession("synthetic-id-token", "synthetic-refresh-token")
        session.activateServerSession(session.snapshot().generation)
        session.saveUser(owner, "synthetic@example.test", "Doctor", "Synthetic Doctor")
        return session
    }
    @Test fun submittedBookingIsEncryptedAndSurvivesOnlySameOwnerRecovery() {
        val session=doctorSession()
        val command=com.example.ehrnexus.data.model.DoctorBookingCommand("synthetic-patient","synthetic-doctor","2030-01-07","09:00","General Clinic",30,"Private booking reason","11111111-1111-4111-8111-111111111111")
        session.savePendingBooking(command)
        val ciphertext=prefs.getString("encrypted_pending_doctor_booking",null)!!
        assertFalse(ciphertext.contains("Private booking reason"));assertFalse(ciphertext.contains("synthetic-patient"))
        assertEquals(command,SessionManager(context).readPendingBooking())
        session.saveAuthSession("same-owner-fresh","same-owner-refresh");session.activateServerSession(session.snapshot().generation)
        session.saveUser("synthetic-doctor","synthetic@example.test","Doctor","Synthetic Doctor")
        assertEquals(command,session.readPendingBooking())
        session.saveAuthSession("fresh","fresh-refresh");session.activateServerSession(session.snapshot().generation)
        session.saveUser("different-doctor","other@example.test","Doctor","Other Doctor")
        assertNull(session.readPendingBooking())
    }
    @Test fun logoutClearsBookingAndCorruptionCannotSilentlyAllowAReplacement() {
        val session=doctorSession()
        prefs.edit().putString("encrypted_pending_doctor_booking","unreadable").commit()
        try {session.readPendingBooking();fail("Corrupt recovery must block")}catch(_:Exception){}
        assertTrue(prefs.contains("encrypted_pending_doctor_booking"))
        assertTrue(session.isLoggedIn())
        session.clearSession();assertFalse(prefs.contains("encrypted_pending_doctor_booking"))
    }
    @Test fun explicitSameAccountReauthenticationPreservesGenerationAndEncryptedPendingCommand() {
        val session=doctorSession();val before=session.snapshot()
        val command=com.example.ehrnexus.data.model.CreateOrderRequest("synthetic-patient","Synthetic Patient",type="Imaging",details="Retained command",idempotencyKey="synthetic-retained-command")
        session.savePendingOrder(command)
        assertTrue(session.reauthenticateIfCurrent(before,"synthetic-doctor","Doctor","synthetic@example.test",
            com.example.ehrnexus.data.api.RefreshedTokens("fresh-token","fresh-refresh"),"11111111-1111-4111-8111-111111111111"))
        assertEquals(before.generation,session.snapshot().generation)
        assertEquals("fresh-token",session.getAuthToken());assertEquals(command,session.readPendingOrder())
        assertNotEquals("fresh-token",prefs.getString("encrypted_id_token",null))
    }
    @Test fun reauthenticationCannotReplaceAnotherAccountOrAnOldGeneration() {
        val session=doctorSession();val before=session.snapshot()
        val fresh=com.example.ehrnexus.data.api.RefreshedTokens("fresh","fresh-refresh")
        assertFalse(session.reauthenticateIfCurrent(before,"another-doctor","Doctor","other@example.test",fresh,"11111111-1111-4111-8111-111111111111"))
        assertEquals(before,session.snapshot())
        session.clearSession()
        assertFalse(session.reauthenticateIfCurrent(before,"synthetic-doctor","Doctor","synthetic@example.test",fresh,"11111111-1111-4111-8111-111111111111"))
        assertFalse(session.isLoggedIn())
    }

    @Test fun pendingOrderIsEncryptedAndRecoversOnlyAfterSameOwnerSignIn() {
        val session = doctorSession()
        val command = com.example.ehrnexus.data.model.CreateOrderRequest("synthetic-patient", "Private patient label",
            type = "Imaging", details = "Private clinical order details", idempotencyKey = "synthetic-retained-order")
        session.savePendingOrder(command)
        val bytes = requireNotNull(prefs.getString("encrypted_pending_order", null))
        assertFalse(bytes.contains("Private clinical"));assertFalse(bytes.contains("synthetic-retained-order"))
        assertEquals(command, SessionManager(context).readPendingOrder())
        // Cold start asks for sign-in again; same-owner authentication must not
        // silently discard a submitted unknown command or replay its POST.
        val signedInAgain = doctorSession()
        assertEquals(command, signedInAgain.readPendingOrder())
        val recovered = com.example.ehrnexus.data.api.OrderSubmission(initialPending = signedInAgain.readPendingOrder())
        assertTrue(recovered.uncertain)
        signedInAgain.clearSession()
        assertFalse(prefs.contains("encrypted_pending_order"))
    }

    @Test fun anotherOwnerOrServerCannotInheritAPendingOrder() {
        val command = com.example.ehrnexus.data.model.CreateOrderRequest("synthetic-patient", "Synthetic",
            type = "Imaging", details = "Private clinical details", idempotencyKey = "synthetic-retained-order")
        doctorSession().savePendingOrder(command)
        assertNull(doctorSession("another-doctor").readPendingOrder())
        val session = doctorSession();session.savePendingOrder(command)
        session.setBaseUrl("http://127.0.0.1:5588/api/v1/")
        assertFalse(prefs.contains("encrypted_pending_order"));assertNull(session.getAuthToken())
    }

    @Test fun corruptPendingCommandBlocksRecoveryWithoutInventingSuccess() {
        val session = doctorSession()
        prefs.edit().putString("encrypted_pending_order", "invalid ciphertext").commit()
        try { session.readPendingOrder();fail("Corrupt clinical recovery must be explicit") }
        catch (_: java.io.IOException) { }
        assertEquals("synthetic-id-token", session.getAuthToken())
        assertTrue(prefs.contains("encrypted_pending_order"))
    }

    @Test fun exactSigningRequestsForTwoPatientsSurviveRecreationWithoutPlaintext() {
        val session=doctorSession()
        val first=com.google.gson.JsonParser.parseString("""{"form":{"subjective":"Private synthetic note","completionCommand":{"idempotencyKey":"patient-one-command","patientUpdate":{"isPregnant":null},"medications":[{"quantity":0.5}]}},"submitted":true}""").asJsonObject
        val second=com.google.gson.JsonParser.parseString("""{"form":{"completionCommand":{"idempotencyKey":"patient-two-command"}}}""").asJsonObject
        session.savePendingCompletion("patient-one",first);session.savePendingCompletion("patient-two",second)
        assertEquals(first,SessionManager(context).readPendingCompletion("patient-one"))
        assertEquals(second,SessionManager(context).readPendingCompletion("patient-two"))
        val stored=prefs.all.filterKeys {it.startsWith("encrypted_pending_completion_")}
        assertEquals(2,stored.size);stored.values.forEach {assertFalse(it.toString().contains("Private synthetic note"));assertFalse(it.toString().contains("patient-one-command"))}
        session.savePendingCompletion("patient-one",null)
        assertEquals(second,session.readPendingCompletion("patient-two"))
        assertNull(doctorSession("different-doctor").readPendingCompletion("patient-two"))
    }
    @Test fun corruptSigningRecoveryBlocksWithoutClearingTheAuthenticatedSession() {
        val session=doctorSession();session.savePendingCompletion("synthetic-patient",com.google.gson.JsonObject())
        val key=prefs.all.keys.single {it.startsWith("encrypted_pending_completion_")}
        prefs.edit().putString(key,"corrupt ciphertext").commit()
        try {session.readPendingCompletion("synthetic-patient");fail("Recovery must fail explicitly")}catch(_:java.io.IOException){}
        assertEquals("synthetic-id-token",session.getAuthToken());assertTrue(prefs.contains(key))
        session.clearSession();assertFalse(prefs.contains(key))
    }
    @Test fun documentProviderIsPrivateAndOnlyGrantsExplicitContentAccess() {
        val info=appContext.packageManager.resolveContentProvider(appContext.packageName+".documents",0)!!
        assertFalse(info.exported);assertTrue(info.grantUriPermissions)
        assertEquals("com.example.ehrnexus.data.local.ClinicalDocumentProvider",info.name)
    }
    @Test fun diagnosticTaskFindingAndFeedbackRecoveryStayEncryptedAndPatientScoped() {
        val session=doctorSession()
        val retained=com.google.gson.JsonParser.parseString("""{"command":{"patient":{"id":"synthetic-patient"},"current":{"subjective":"Private synthetic AI source","isPregnant":null,"supplementalOxygen":false},"analysisRequestId":"synthetic-retained-analysis"},"taskId":"synthetic-task","pendingReview":{"requestId":"same-correction-key","reason":"Private synthetic correction"},"pendingFeedback":{"requestId":"same-feedback-key","notes":"Private synthetic feedback"}}""").asJsonObject
        session.savePendingCompletion("diagnostics/workspace/synthetic-patient",retained)
        val reopened=SessionManager(context)
        assertEquals(retained,reopened.readPendingCompletion("diagnostics/workspace/synthetic-patient"))
        assertNull(reopened.readPendingCompletion("diagnostics/workspace/another-patient"))
        prefs.all.filterKeys {it.startsWith("encrypted_pending_completion_")}.values.forEach {assertFalse(it.toString().contains("Private synthetic"));assertFalse(it.toString().contains("synthetic-task"))}
        assertNull(doctorSession("another-owner").readPendingCompletion("diagnostics/workspace/synthetic-patient"))
    }
    @Test fun diagnosticRecoveryDoesNotOverwriteSigningRecoveryAndLogoutClearsBoth() {
        val session=doctorSession()
        val signed=com.google.gson.JsonParser.parseString("""{"form":{"completionCommand":{"idempotencyKey":"retained-signing"}}}""").asJsonObject
        val analysis=com.google.gson.JsonParser.parseString("""{"taskId":"retained-analysis"}""").asJsonObject
        session.savePendingCompletion("synthetic-patient",signed);session.savePendingCompletion("diagnostics/workspace/synthetic-patient",analysis)
        assertEquals(signed,session.readPendingCompletion("synthetic-patient"));assertEquals(analysis,session.readPendingCompletion("diagnostics/workspace/synthetic-patient"))
        session.clearSession();assertTrue(prefs.all.keys.none {it.startsWith("encrypted_pending_completion_")})
    }
    @Test fun patientBookingAndCheckoutStayEncryptedAcrossRecreationWithoutLosingExactKeys() {
        val session=doctorSession();session.saveUser("synthetic-patient","patient@example.test","Patient","Synthetic Patient")
        val booking=com.google.gson.JsonParser.parseString("""{"patientId":"synthetic-patient","requestId":"same-booking-request","reason":"Private synthetic visit reason"}""").asJsonObject
        val checkout=com.google.gson.JsonParser.parseString("""{"appointmentId":"synthetic-booking","quoteId":"accepted-quote","idempotencyKey":"11111111-1111-4111-8111-111111111111"}""").asJsonObject
        session.savePatientOperation("booking-request",booking);session.savePatientOperation("checkout/synthetic-booking",checkout)
        val reopened=SessionManager(context)
        assertEquals(booking,reopened.readPatientOperation("booking-request"));assertEquals(checkout,reopened.readPatientOperation("checkout/synthetic-booking"))
        prefs.all.filterKeys {it.startsWith("encrypted_patient_operation_")}.values.forEach {assertFalse(it.toString().contains("Private synthetic"));assertFalse(it.toString().contains("accepted-quote"))}
        assertNull(reopened.readPatientOperation("checkout/another-booking"))
    }
    @Test fun anotherPatientOrServerCannotInheritBookingOrCheckoutRecovery() {
        val session=doctorSession();session.saveUser("patient-one","one@example.test","Patient","Synthetic One")
        val value=com.google.gson.JsonParser.parseString("""{"requestId":"private-request"}""").asJsonObject
        session.savePatientOperation("booking-request",value)
        session.saveUser("patient-two","two@example.test","Patient","Synthetic Two")
        assertNull(session.readPatientOperation("booking-request"))
        session.savePatientOperation("checkout/booking",value);session.setBaseUrl("http://127.0.0.1:5588/api/v1/")
        assertTrue(prefs.all.keys.none {it.startsWith("encrypted_patient_operation_")});assertNull(session.getAuthToken())
    }
    @Test fun corruptPatientRecoveryBlocksReplacementWithoutClearingAuthentication() {
        val session=doctorSession();session.saveUser("synthetic-patient","patient@example.test","Patient","Synthetic Patient")
        session.savePatientOperation("checkout/booking",com.google.gson.JsonObject())
        val key=prefs.all.keys.single {it.startsWith("encrypted_patient_operation_")};prefs.edit().putString(key,"corrupt ciphertext").commit()
        try {session.readPatientOperation("checkout/booking");fail("Corrupt checkout recovery must be explicit")}catch(_:java.io.IOException){}
        assertEquals("synthetic-id-token",session.getAuthToken());assertTrue(prefs.contains(key))
        session.clearSession();assertFalse(prefs.contains(key))
    }

}
