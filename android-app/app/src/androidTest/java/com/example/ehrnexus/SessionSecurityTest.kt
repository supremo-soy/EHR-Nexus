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
}
