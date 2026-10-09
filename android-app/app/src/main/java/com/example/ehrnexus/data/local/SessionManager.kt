package com.example.ehrnexus.data.local

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import com.example.ehrnexus.BuildConfig
import java.net.URI
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

class SessionManager(context: Context) {
    private val prefs = context.getSharedPreferences("ehr_nexus_prefs", Context.MODE_PRIVATE)

    companion object {
        private const val KEY_TOKEN = "encrypted_id_token"
        private const val KEY_REFRESH = "encrypted_refresh_token"
        private const val KEY_ALIAS = "ehr_nexus_session_v1"
        private val keyLock = Any()
    }

    init {
        // Legacy plaintext sessions require a fresh sign-in after this update.
        if (prefs.contains("jwt_token")) clearSession()
    }

    private fun encryptionKey(): SecretKey = synchronized(keyLock) {
        val store = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (store.getKey(KEY_ALIAS, null) as? SecretKey) ?: KeyGenerator.getInstance(
            KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore"
        ).apply {
            init(KeyGenParameterSpec.Builder(KEY_ALIAS, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .build())
        }.generateKey()
    }

    private fun encrypt(value: String, purpose: String): String {
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.ENCRYPT_MODE, encryptionKey())
        cipher.updateAAD(purpose.toByteArray(Charsets.UTF_8))
        val payload = cipher.iv + cipher.doFinal(value.toByteArray(Charsets.UTF_8))
        return Base64.encodeToString(payload, Base64.NO_WRAP)
    }

    private fun decrypt(key: String): String? {
        val stored = prefs.getString(key, null) ?: return null
        return try {
            val bytes = Base64.decode(stored, Base64.NO_WRAP)
            require(bytes.size > 12)
            val cipher = Cipher.getInstance("AES/GCM/NoPadding")
            cipher.init(Cipher.DECRYPT_MODE, encryptionKey(), GCMParameterSpec(128, bytes.copyOfRange(0, 12)))
            cipher.updateAAD(key.toByteArray(Charsets.UTF_8))
            String(cipher.doFinal(bytes.copyOfRange(12, bytes.size)), Charsets.UTF_8)
        } catch (_: Exception) {
            clearSession()
            null
        }
    }

    fun saveAuthSession(idToken: String, refreshToken: String) {
        val encryptedId = encrypt(idToken, KEY_TOKEN)
        val encryptedRefresh = encrypt(refreshToken, KEY_REFRESH)
        prefs.edit().putString(KEY_TOKEN, encryptedId).putString(KEY_REFRESH, encryptedRefresh).apply()
    }

    fun getAuthToken(): String? = decrypt(KEY_TOKEN)
    fun getRefreshToken(): String? = decrypt(KEY_REFRESH)

    fun saveUser(userId: String, email: String, role: String, name: String?) {
        prefs.edit().putString("user_id", userId).putString("user_email", email)
            .putString("user_role", role).putString("user_name", name).apply()
    }
    fun getUserRole(): String = prefs.getString("user_role", "Patient") ?: "Patient"
    fun getUserId(): String? = prefs.getString("user_id", null)
    fun getUserEmail(): String? = prefs.getString("user_email", null)
    fun getUserName(): String = prefs.getString("user_name", "User") ?: "User"

    fun getBaseUrl(): String {
        val saved = prefs.getString("custom_base_url", null)
        return if (saved != null && validBaseUrl(saved)) saved else BuildConfig.API_BASE_URL
    }

    private fun validBaseUrl(url: String): Boolean = try {
        val uri = URI(url)
        !uri.host.isNullOrBlank() && uri.userInfo == null && uri.query == null && uri.fragment == null &&
            (uri.scheme == "https" || (BuildConfig.DEBUG && uri.scheme == "http"))
    } catch (_: Exception) { false }

    fun setBaseUrl(url: String) {
        val cleanUrl = url.trim().let { if (it.endsWith("/")) it else "$it/" }
        require(validBaseUrl(cleanUrl)) { "Enter a valid HTTPS API URL (HTTP is available only in debug builds)." }
        if (cleanUrl != getBaseUrl()) clearSession()
        prefs.edit().putString("custom_base_url", cleanUrl).apply()
    }

    fun clearSession() {
        prefs.edit().remove("jwt_token").remove(KEY_TOKEN).remove(KEY_REFRESH)
            .remove("user_id").remove("user_email").remove("user_role").remove("user_name").apply()
    }
    fun isLoggedIn(): Boolean = !getAuthToken().isNullOrEmpty()
}
