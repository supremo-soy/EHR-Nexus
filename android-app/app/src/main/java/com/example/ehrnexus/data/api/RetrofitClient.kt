package com.example.ehrnexus.data.api

import android.content.Context
import com.example.ehrnexus.data.local.SessionManager
import okhttp3.Interceptor
import okhttp3.OkHttpClient
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import java.util.concurrent.TimeUnit

class RetrofitClient private constructor(context: Context) {

    private val sessionManager = SessionManager(context)

    // Logging interceptor for debugging requests in Logcat
    private val loggingInterceptor = HttpLoggingInterceptor().apply {
        level = HttpLoggingInterceptor.Level.BODY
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
        .addInterceptor(loggingInterceptor)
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
            .addInterceptor(loggingInterceptor)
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
