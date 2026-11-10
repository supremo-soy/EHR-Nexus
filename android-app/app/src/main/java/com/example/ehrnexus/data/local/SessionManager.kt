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
import com.example.ehrnexus.data.api.AuthStateStore
import com.example.ehrnexus.data.api.AuthSnapshot
import com.example.ehrnexus.data.api.RefreshedTokens
import okhttp3.OkHttpClient
import okhttp3.Request
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.coroutineScope
import java.util.concurrent.TimeUnit

class SessionManager(context: Context) : AuthStateStore {
    private val privateDoctorUploads=java.io.File(context.applicationContext.cacheDir,"doctor_uploads")
    private val privateUploads=java.io.File(context.applicationContext.cacheDir,"patient_uploads")
    private val privateDocuments=java.io.File(context.applicationContext.cacheDir,"native_documents")
    private val prefs = context.getSharedPreferences("ehr_nexus_prefs", Context.MODE_PRIVATE)

    companion object {
        private const val KEY_TOKEN = "encrypted_id_token"
        private const val KEY_REFRESH = "encrypted_refresh_token"
        private const val KEY_PENDING_ORDER = "encrypted_pending_order"
        private const val KEY_PENDING_BOOKING = "encrypted_pending_doctor_booking"
        private const val KEY_DOCTOR_OPERATION = "encrypted_doctor_operation_"
        private const val KEY_PENDING_COMPLETION = "encrypted_pending_completion_"
        private const val KEY_PATIENT_OPERATION = "encrypted_patient_operation_"
        private const val KEY_SESSION = "encrypted_application_session"
        private const val KEY_ALIAS = "ehr_nexus_session_v1"
        private val keyLock = Any()
        private val sessionLock = Any()
    }

    init {
        // Legacy plaintext sessions require a fresh sign-in after this update.
        if (prefs.contains("jwt_token") || prefs.contains("server_session_key")) clearSession()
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

    private fun decrypt(key: String, invalidateOnFailure: Boolean = true): String? {
        val stored = prefs.getString(key, null) ?: return null
        return try {
            val bytes = Base64.decode(stored, Base64.NO_WRAP)
            require(bytes.size > 12)
            val cipher = Cipher.getInstance("AES/GCM/NoPadding")
            cipher.init(Cipher.DECRYPT_MODE, encryptionKey(), GCMParameterSpec(128, bytes.copyOfRange(0, 12)))
            cipher.updateAAD(key.toByteArray(Charsets.UTF_8))
            String(cipher.doFinal(bytes.copyOfRange(12, bytes.size)), Charsets.UTF_8)
        } catch (_: Exception) {
            if (invalidateOnFailure) clearSession()
            null
        }
    }

    fun saveAuthSession(idToken: String, refreshToken: String) = synchronized(sessionLock) {
        val encryptedId = encrypt(idToken, KEY_TOKEN)
        val encryptedRefresh = encrypt(refreshToken, KEY_REFRESH)
        prefs.edit().putString(KEY_TOKEN, encryptedId).putString(KEY_REFRESH, encryptedRefresh)
            .putLong("session_generation", prefs.getLong("session_generation",0)+1)
            .putString(KEY_SESSION, encrypt(java.util.UUID.randomUUID().toString(),KEY_SESSION)).putBoolean("server_session_active",false)
            .remove("user_id").remove("user_email").remove("user_role").remove("user_name").apply()
    }

    fun getAuthToken(): String? = synchronized(sessionLock) { decrypt(KEY_TOKEN) }
    fun getRefreshToken(): String? = synchronized(sessionLock) { decrypt(KEY_REFRESH) }
    override fun snapshot(): AuthSnapshot = synchronized(sessionLock) {
        val token=decrypt(KEY_TOKEN);val refresh=decrypt(KEY_REFRESH)
        AuthSnapshot(prefs.getLong("session_generation",0),token,refresh,
            if(prefs.getBoolean("server_session_active",false)) decrypt(KEY_SESSION) else null)
    }
    override fun replaceIfCurrent(expected: AuthSnapshot, tokens: RefreshedTokens): Boolean = synchronized(sessionLock) {
        if(snapshot().generation!=expected.generation || getRefreshToken()!=expected.refresh || getAuthToken()!=expected.token) return@synchronized false
        prefs.edit().putString(KEY_TOKEN,encrypt(tokens.token,KEY_TOKEN)).putString(KEY_REFRESH,encrypt(tokens.refresh,KEY_REFRESH)).apply()
        true
    }
    override fun clearIfCurrent(generation: Long): Boolean = synchronized(sessionLock) {
        if(prefs.getLong("session_generation",0)!=generation) return@synchronized false
        clearSession();true
    }
    fun pendingSessionKey(): String? = synchronized(sessionLock) { decrypt(KEY_SESSION) }
    // Explicit same-account reauthentication retains generation-bound in-memory forms.
    // Staged credentials are installed only after their server session and profile validate.
    fun reauthenticateIfCurrent(expected: AuthSnapshot, owner: String, role: String, email: String,
        tokens: RefreshedTokens, sessionKey: String): Boolean = synchronized(sessionLock) {
        val current=snapshot()
        if(current.generation != expected.generation || current.sessionKey != expected.sessionKey || getUserId() != owner || getUserRole() != role || role !in listOf("Doctor","Patient")) return@synchronized false
        val id = encrypt(tokens.token,KEY_TOKEN);val refresh = encrypt(tokens.refresh,KEY_REFRESH);val key = encrypt(sessionKey,KEY_SESSION)
        prefs.edit().putString(KEY_TOKEN,id).putString(KEY_REFRESH,refresh).putString(KEY_SESSION,key)
            .putBoolean("server_session_active",true).putString("user_email",email).commit()
    }
    fun updateDisplayNameIfCurrent(generation: Long, name: String) = synchronized(sessionLock) {
        if(snapshot().generation == generation && isLoggedIn()) prefs.edit().putString("user_name",name).apply()
    }
    fun activateServerSession(generation: Long): Boolean = synchronized(sessionLock) {
        if(snapshot().generation!=generation || getAuthToken()==null) return@synchronized false
        prefs.edit().putBoolean("server_session_active",true).apply();true
    }
    fun observeInvalidation(callback: () -> Unit): () -> Unit {
        val listener=android.content.SharedPreferences.OnSharedPreferenceChangeListener { _,key ->
            if(key=="session_generation" && !isLoggedIn()) callback()
        }
        prefs.registerOnSharedPreferenceChangeListener(listener)
        return { prefs.unregisterOnSharedPreferenceChangeListener(listener) }
    }
    fun saveUserIfCurrent(generation: Long,userId:String,email:String,role:String,name:String?):Boolean = synchronized(sessionLock) {
        if(snapshot().generation!=generation || !isLoggedIn()) return@synchronized false
        saveUser(userId,email,role,name);true
    }

    fun saveUser(userId: String, email: String, role: String, name: String?) {
        prefs.all.keys.filter {it.startsWith(KEY_DOCTOR_OPERATION)}.forEach {key->
            val envelope=runCatching {com.google.gson.JsonParser.parseString(decrypt(key,false)).asJsonObject}.getOrNull()
            if(envelope!=null && (envelope["owner"]?.asString!=userId || envelope["server"]?.asString!=getBaseUrl() || role!="Doctor"))prefs.edit().remove(key).commit()
        }
        prefs.all.keys.filter {it.startsWith(KEY_PATIENT_OPERATION)}.forEach {key->
            val envelope=runCatching {com.google.gson.JsonParser.parseString(decrypt(key,false)).asJsonObject}.getOrNull()
            if(envelope!=null && (envelope["owner"]?.asString!=userId || envelope["server"]?.asString!=getBaseUrl() || role!="Patient"))prefs.edit().remove(key).commit()
        }
        if(getUserId()!=userId || getUserRole()!=role){privateDocuments.listFiles()?.forEach {it.delete()};privateUploads.listFiles()?.forEach {it.delete()};privateDoctorUploads.listFiles()?.forEach {it.delete()}}
        prefs.all.keys.filter {it.startsWith(KEY_PENDING_COMPLETION)}.forEach {key->
            val envelope=runCatching {com.google.gson.JsonParser.parseString(decrypt(key,false)).asJsonObject}.getOrNull()
            if(envelope!=null && (envelope.get("owner")?.asString!=userId || envelope.get("server")?.asString!=getBaseUrl() || role!="Doctor"))prefs.edit().remove(key).commit()
        }
        if(prefs.contains(KEY_PENDING_BOOKING)) {
            val retained=runCatching {com.google.gson.Gson().fromJson(decrypt(KEY_PENDING_BOOKING,false),BookingEnvelope::class.java)}.getOrNull()
            if(retained!=null && (retained.owner!=userId || retained.server!=getBaseUrl() || role!="Doctor"))prefs.edit().remove(KEY_PENDING_BOOKING).commit()
        }
        if (prefs.contains(KEY_PENDING_ORDER)) {
            val retained = runCatching {
                com.google.gson.Gson().fromJson(decrypt(KEY_PENDING_ORDER, false), PendingOrderEnvelope::class.java)
            }.getOrNull()
            // Successful sign-in as another owner never inherits this record.
            if (retained != null && (retained.owner != userId || retained.server != getBaseUrl() || role != "Doctor"))
                prefs.edit().remove(KEY_PENDING_ORDER).commit()
        }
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
            uri.path.trimEnd('/')=="/api/v1" &&
            (if(BuildConfig.DEBUG) uri.scheme=="https" || uri.scheme=="http" && com.example.ehrnexus.data.api.privateDevelopmentHost(uri.host)
             else uri.scheme=="https" && uri.host==URI(BuildConfig.API_BASE_URL).host && uri.port==URI(BuildConfig.API_BASE_URL).port)
    } catch (_: Exception) { false }

    fun serverSnapshot(): Pair<String,Long> = synchronized(sessionLock) {
        getBaseUrl() to prefs.getLong("session_generation",0)
    }

    fun setBaseUrl(url: String) = synchronized(sessionLock) {
        val cleanUrl = url.trim().let { if (it.endsWith("/")) it else "$it/" }
        require(validBaseUrl(cleanUrl)) { "Enter a valid HTTPS API URL (HTTP is available only in debug builds)." }
        if (cleanUrl != getBaseUrl()) clearSession()
        prefs.edit().putString("custom_base_url", cleanUrl).apply()
    }

    fun getCandidateUrls(): List<String> {
        val list = mutableListOf<String>()
        // 1. Primary configured URL from BuildConfig (e.g. ngrok domain)
        if (validBaseUrl(BuildConfig.API_BASE_URL)) {
            list.add(BuildConfig.API_BASE_URL)
        }
        val saved = prefs.getString("custom_base_url", null)
        if (saved != null && validBaseUrl(saved)) list.add(saved)
        // 2. Explicit ngrok domain
        val ngrokUrl = "https://gulf-galleria-frown.ngrok-free.dev/api/v1/"
        if (validBaseUrl(ngrokUrl)) list.add(ngrokUrl)
        // 3. USB debugging with adb reverse
        list.add("http://127.0.0.1:5000/api/v1/")
        // 4. Android Emulator
        list.add("http://10.0.2.2:5000/api/v1/")
        // 5. Host PC LAN IP resolved during build (for APK on physical phone over Wi-Fi)
        val devIp = runCatching {
            val field = BuildConfig::class.java.getField("DEV_HOST_IP")
            field.get(null) as? String
        }.getOrNull()
        if (!devIp.isNullOrBlank() && devIp != "10.0.2.2" && devIp != "127.0.0.1") {
            list.add("http://$devIp:5000/api/v1/")
        }
        list.add("http://localhost:5000/api/v1/")
        return list.filter { validBaseUrl(it) }.distinct()
    }

    private fun checkHealth(baseUrl: String): Boolean {
        return try {
            val probeClient = OkHttpClient.Builder()
                .connectTimeout(2500, TimeUnit.MILLISECONDS)
                .readTimeout(2500, TimeUnit.MILLISECONDS)
                .callTimeout(3000, TimeUnit.MILLISECONDS)
                .retryOnConnectionFailure(false)
                .followRedirects(false)
                .build()
            val healthUrl = baseUrl.trimEnd('/') + "/health"
            val request = Request.Builder()
                .url(healthUrl)
                .header("Cache-Control", "no-store")
                .header("ngrok-skip-browser-warning", "true")
                .get()
                .build()
            probeClient.newCall(request).execute().use { response ->
                if (response.isSuccessful) {
                    val body = response.body?.string().orEmpty()
                    body.contains("EHR Nexus API") || body.contains("success")
                } else false
            }
        } catch (_: Exception) {
            false
        }
    }

    private fun detectSubnetCandidates(): List<String> {
        val candidates = mutableListOf<String>()
        try {
            val interfaces = java.net.NetworkInterface.getNetworkInterfaces()
            while (interfaces.hasMoreElements()) {
                val iface = interfaces.nextElement()
                if (iface.isLoopback || !iface.isUp) continue
                val addrs = iface.inetAddresses
                while (addrs.hasMoreElements()) {
                    val addr = addrs.nextElement()
                    if (addr is java.net.Inet4Address && !addr.isLoopbackAddress) {
                        val ip = addr.hostAddress ?: continue
                        val parts = ip.split('.')
                        if (parts.size == 4) {
                            val prefix = "${parts[0]}.${parts[1]}.${parts[2]}"
                            candidates.add("http://$prefix.1:5000/api/v1/")
                            for (i in 100..115) {
                                candidates.add("http://$prefix.$i:5000/api/v1/")
                            }
                            for (i in 2..15) {
                                candidates.add("http://$prefix.$i:5000/api/v1/")
                            }
                        }
                    }
                }
            }
        } catch (_: Exception) {}
        return candidates.distinct().filter { validBaseUrl(it) }
    }

    suspend fun autoDetectServerUrl(): String? = withContext(Dispatchers.IO) {
        val current = getBaseUrl()
        if (checkHealth(current)) return@withContext current

        val candidates = getCandidateUrls().filter { it != current }
        if (candidates.isNotEmpty()) {
            val discovered = coroutineScope {
                val deferreds = candidates.map { url ->
                    async {
                        if (checkHealth(url)) url else null
                    }
                }
                deferreds.awaitAll().filterNotNull().firstOrNull()
            }
            if (discovered != null) {
                setBaseUrl(discovered)
                return@withContext discovered
            }
        }

        val subnetCandidates = detectSubnetCandidates().filter { it != current && !candidates.contains(it) }
        if (subnetCandidates.isNotEmpty()) {
            val subnetDiscovered = coroutineScope {
                val deferreds = subnetCandidates.map { url ->
                    async {
                        if (checkHealth(url)) url else null
                    }
                }
                deferreds.awaitAll().filterNotNull().firstOrNull()
            }
            if (subnetDiscovered != null) {
                setBaseUrl(subnetDiscovered)
                return@withContext subnetDiscovered
            }
        }

        null
    }

    fun clearSession() = synchronized(sessionLock) {
        val doctorEditor=prefs.edit();prefs.all.keys.filter {it.startsWith(KEY_DOCTOR_OPERATION)}.forEach {doctorEditor.remove(it)};doctorEditor.commit()
        val patientEditor=prefs.edit();prefs.all.keys.filter {it.startsWith(KEY_PATIENT_OPERATION)}.forEach {patientEditor.remove(it)};patientEditor.commit()
        privateDocuments.listFiles()?.forEach {it.delete()};privateUploads.listFiles()?.forEach {it.delete()};privateDoctorUploads.listFiles()?.forEach {it.delete()}
        val editor=prefs.edit();prefs.all.keys.filter {it.startsWith(KEY_PENDING_COMPLETION)}.forEach {editor.remove(it)};editor.commit()
        prefs.edit().remove("jwt_token").remove(KEY_TOKEN).remove(KEY_REFRESH)
            .putLong("session_generation",prefs.getLong("session_generation",0)+1)
            .remove("server_session_key").remove(KEY_SESSION).remove("server_session_active")
            .remove(KEY_PENDING_ORDER).remove(KEY_PENDING_BOOKING).remove("user_id").remove("user_email").remove("user_role").remove("user_name").apply()
    }
    private data class PendingOrderEnvelope(val owner: String, val server: String, val generation: Long,
        val command: com.example.ehrnexus.data.model.CreateOrderRequest)

    fun savePendingOrder(command: com.example.ehrnexus.data.model.CreateOrderRequest?) = synchronized(sessionLock) {
        if (command == null) {
            check(prefs.edit().remove(KEY_PENDING_ORDER).commit())
        } else {
            val owner = requireNotNull(getUserId())
            check(getUserRole() == "Doctor" && isLoggedIn())
            val encoded = com.google.gson.Gson().toJson(PendingOrderEnvelope(owner, getBaseUrl(), snapshot().generation, command))
            require(encoded.toByteArray(Charsets.UTF_8).size <= 65536)
            check(prefs.edit().putString(KEY_PENDING_ORDER, encrypt(encoded, KEY_PENDING_ORDER)).commit())
        }
    }

    fun readPendingOrder(): com.example.ehrnexus.data.model.CreateOrderRequest? = synchronized(sessionLock) {
        if (!prefs.contains(KEY_PENDING_ORDER)) return@synchronized null
        val encoded = decrypt(KEY_PENDING_ORDER, false) ?: throw java.io.IOException("Pending request recovery requires review")
        val row = com.google.gson.Gson().fromJson(encoded, PendingOrderEnvelope::class.java)
        check(row.owner == getUserId() && getUserRole() == "Doctor" && row.server == getBaseUrl() && row.generation <= snapshot().generation && snapshot().sessionKey != null && isLoggedIn())
        val command = row.command
        check(command.idempotencyKey?.matches(Regex("[A-Za-z0-9_-]{8,160}")) == true && command.patientId.isNotBlank() &&
            command.details?.isNotBlank() == true && command.type in com.example.ehrnexus.data.api.NativeOrderKind.values().map { it.apiValue })
        command
    }

    fun isLoggedIn(): Boolean = !getAuthToken().isNullOrEmpty()
    private fun completionStorageKey(patient:String)=KEY_PENDING_COMPLETION+java.security.MessageDigest.getInstance("SHA-256").digest(patient.toByteArray()).joinToString(""){"%02x".format(it)}
    fun savePendingCompletion(patient:String,value:com.google.gson.JsonObject?)=synchronized(sessionLock) {
        val key=completionStorageKey(patient)
        if(value==null)check(prefs.edit().remove(key).commit()) else {
            check(getUserRole()=="Doctor" && isLoggedIn())
            val row=com.google.gson.JsonObject().apply {addProperty("owner",requireNotNull(getUserId()));addProperty("server",getBaseUrl());add("value",value.deepCopy())}
            require(row.toString().toByteArray().size<=512*1024)
            check(prefs.edit().putString(key,encrypt(row.toString(),key)).commit())
        }
    }
    fun readPendingCompletion(patient:String):com.google.gson.JsonObject?=synchronized(sessionLock) {
        val key=completionStorageKey(patient);if(!prefs.contains(key))return@synchronized null
        val raw=decrypt(key,false)?:throw java.io.IOException("Pending signing recovery unavailable")
        val row=com.google.gson.JsonParser.parseString(raw).asJsonObject
        check(getUserRole()=="Doctor" && isLoggedIn() && row["owner"].asString==getUserId() && row["server"].asString==getBaseUrl())
        row.getAsJsonObject("value").deepCopy()
    }
    fun savePatientOperation(name:String,value:com.google.gson.JsonObject?)=synchronized(sessionLock) {
        val key=KEY_PATIENT_OPERATION+java.security.MessageDigest.getInstance("SHA-256").digest(name.toByteArray()).joinToString(""){"%02x".format(it)}
        if(value==null)check(prefs.edit().remove(key).commit()) else {
            check(isLoggedIn() && getUserRole()=="Patient")
            val row=com.google.gson.JsonObject().apply {addProperty("owner",requireNotNull(getUserId()));addProperty("server",getBaseUrl());add("value",value.deepCopy())}
            require(row.toString().toByteArray().size<=128*1024)
            check(prefs.edit().putString(key,encrypt(row.toString(),key)).commit())
        }
    }
    fun readPatientOperation(name:String):com.google.gson.JsonObject?=synchronized(sessionLock) {
        val key=KEY_PATIENT_OPERATION+java.security.MessageDigest.getInstance("SHA-256").digest(name.toByteArray()).joinToString(""){"%02x".format(it)}
        if(!prefs.contains(key))return@synchronized null
        val raw=decrypt(key,false)?:throw java.io.IOException("Private Patient recovery unavailable")
        val row=com.google.gson.JsonParser.parseString(raw).asJsonObject
        check(isLoggedIn() && getUserRole()=="Patient" && row["owner"].asString==getUserId() && row["server"].asString==getBaseUrl())
        row.getAsJsonObject("value").deepCopy()
    }
    fun saveDoctorOperation(name:String,value:com.google.gson.JsonObject?)=synchronized(sessionLock) {
        val key=KEY_DOCTOR_OPERATION+java.security.MessageDigest.getInstance("SHA-256").digest(name.toByteArray()).joinToString(""){"%02x".format(it)}
        if(value==null)check(prefs.edit().remove(key).commit()) else {
            check(isLoggedIn() && getUserRole()=="Doctor")
            val row=com.google.gson.JsonObject().apply {addProperty("owner",requireNotNull(getUserId()));addProperty("server",getBaseUrl());add("value",value.deepCopy())}
            require(row.toString().toByteArray().size<=128*1024)
            check(prefs.edit().putString(key,encrypt(row.toString(),key)).commit())
        }
    }
    fun readDoctorOperation(name:String):com.google.gson.JsonObject?=synchronized(sessionLock) {
        val key=KEY_DOCTOR_OPERATION+java.security.MessageDigest.getInstance("SHA-256").digest(name.toByteArray()).joinToString(""){"%02x".format(it)}
        if(!prefs.contains(key))return@synchronized null
        val raw=decrypt(key,false)?:throw java.io.IOException("Private Doctor recovery unavailable")
        val row=com.google.gson.JsonParser.parseString(raw).asJsonObject
        check(isLoggedIn() && getUserRole()=="Doctor" && row["owner"].asString==getUserId() && row["server"].asString==getBaseUrl())
        row.getAsJsonObject("value").deepCopy()
    }
    private data class BookingEnvelope(val owner:String,val server:String,val command:com.example.ehrnexus.data.model.DoctorBookingCommand)
    fun savePendingBooking(command: com.example.ehrnexus.data.model.DoctorBookingCommand?) = synchronized(sessionLock) {
        if(command==null)check(prefs.edit().remove(KEY_PENDING_BOOKING).commit()) else {
            check(isLoggedIn() && getUserRole()=="Doctor")
            val encoded=com.google.gson.Gson().toJson(BookingEnvelope(requireNotNull(getUserId()),getBaseUrl(),command))
            require(encoded.toByteArray().size<=65536)
            check(prefs.edit().putString(KEY_PENDING_BOOKING,encrypt(encoded,KEY_PENDING_BOOKING)).commit())
        }
    }
    fun readPendingBooking(): com.example.ehrnexus.data.model.DoctorBookingCommand? = synchronized(sessionLock) {
        if(!prefs.contains(KEY_PENDING_BOOKING))return@synchronized null
        val encoded=decrypt(KEY_PENDING_BOOKING,false) ?: throw java.io.IOException("Booking recovery unavailable")
        val row=com.google.gson.Gson().fromJson(encoded,BookingEnvelope::class.java)
        check(isLoggedIn() && getUserRole()=="Doctor" && row.owner==getUserId() && row.server==getBaseUrl())
        check(row.command.doctorId==row.owner && row.command.idempotencyKey.matches(Regex("[A-Za-z0-9_-]{8,160}")))
        row.command
    }
}
