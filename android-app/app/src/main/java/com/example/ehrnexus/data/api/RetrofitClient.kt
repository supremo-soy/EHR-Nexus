package com.example.ehrnexus.data.api

import android.content.Context
import com.example.ehrnexus.data.local.SessionManager
import okhttp3.Interceptor
import okhttp3.OkHttpClient
import okhttp3.Authenticator
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import java.util.concurrent.TimeUnit

class RetrofitClient private constructor(context: Context) {

    private val sessionManager = SessionManager(context)

    private val refreshLock = Any()

    private val tokenService: FirebaseTokenService by lazy {
        Retrofit.Builder().baseUrl("https://securetoken.googleapis.com/")
            .client(OkHttpClient.Builder().followRedirects(false).followSslRedirects(false)
                .connectTimeout(30, TimeUnit.SECONDS).readTimeout(30, TimeUnit.SECONDS).build())
            .addConverterFactory(GsonConverterFactory.create()).build()
            .create(FirebaseTokenService::class.java)
    }

    // Retry once; the refresh client has no authenticator or sensitive logging.
    private val authenticator = Authenticator { _, response ->
        if (response.priorResponse != null) {
            sessionManager.clearSession()
            null
        } else synchronized(refreshLock) {
            val currentToken = sessionManager.getAuthToken()
            if (currentToken == null) return@synchronized null
            if (response.request.header("Authorization") != "Bearer $currentToken") {
                return@synchronized response.request.newBuilder().header("Authorization", "Bearer $currentToken").build()
            }
            val refreshToken = sessionManager.getRefreshToken() ?: run {
                sessionManager.clearSession()
                return@synchronized null
            }
            try {
                val refreshed = tokenService.refresh(FIREBASE_API_KEY, refreshToken = refreshToken).execute()
                val tokens = refreshed.body()
                if (refreshed.isSuccessful && tokens != null) {
                    // Do not recreate a session that was signed out while refreshing.
                    if (sessionManager.getRefreshToken() != refreshToken) return@synchronized null
                    sessionManager.saveAuthSession(tokens.id_token, tokens.refresh_token)
                    response.request.newBuilder().header("Authorization", "Bearer ${tokens.id_token}").build()
                } else {
                    if (refreshed.code() in 400..499) sessionManager.clearSession()
                    null
                }
            } catch (_: Exception) { null }
        }
    }

    // Auth interceptor to inject "Authorization: Bearer <token>"
    private val authInterceptor = Interceptor { chain ->
        val original = chain.request()
        val builder = original.newBuilder()

        sessionManager.getAuthToken()?.let { token ->
            builder.header("Authorization", "Bearer $token")
        }

        builder.header("Content-Type", "application/json")
        chain.proceed(builder.build())
    }

    private val okHttpClient = OkHttpClient.Builder()
        .addInterceptor(authInterceptor)
        .authenticator(authenticator)
        .followRedirects(false)
        .followSslRedirects(false)
        .connectTimeout(30, TimeUnit.SECONDS)
        .readTimeout(30, TimeUnit.SECONDS)
        .build()

    // Backend Flask API
    fun getApiService(): EhrApiService {
        val baseUrl = sessionManager.getBaseUrl()
        return Retrofit.Builder()
            .baseUrl(baseUrl)
            .client(okHttpClient)
            .addConverterFactory(GsonConverterFactory.create())
            .build()
            .create(EhrApiService::class.java)
    }

    // Google Identity Toolkit for Firebase Auth
    val firebaseAuthService: FirebaseAuthService by lazy {
        val authClient = OkHttpClient.Builder()
            .followRedirects(false)
            .followSslRedirects(false)
            .connectTimeout(30, TimeUnit.SECONDS)
            .readTimeout(30, TimeUnit.SECONDS)
            .build()

        Retrofit.Builder()
            .baseUrl("https://identitytoolkit.googleapis.com/")
            .client(authClient)
            .addConverterFactory(GsonConverterFactory.create())
            .build()
            .create(FirebaseAuthService::class.java)
    }

    companion object {
        const val FIREBASE_API_KEY = "AIzaSyAhNGEpgE7GL5hX5LdKpTlHh4oX4y4ERXA"

        @Volatile
        private var instance: RetrofitClient? = null

        fun getInstance(context: Context): RetrofitClient {
            return instance ?: synchronized(this) {
                instance ?: RetrofitClient(context.applicationContext).also { instance = it }
            }
        }
    }
}
