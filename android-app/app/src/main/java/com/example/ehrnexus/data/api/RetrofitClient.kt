package com.example.ehrnexus.data.api

import android.content.Context
import com.example.ehrnexus.data.local.SessionManager
import okhttp3.Interceptor
import okhttp3.OkHttpClient
import okhttp3.Authenticator
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import java.util.concurrent.TimeUnit

/** The development tunnel's browser warning must not replace API JSON responses. */
private val tunnelHeader = Interceptor { chain ->
    val request = chain.request()
    val tunnel = request.url.isHttps && request.url.host.endsWith(".ngrok-free.dev")
    chain.proceed(if (tunnel) request.newBuilder().header("ngrok-skip-browser-warning", "1").build() else request)
}

class RetrofitClient private constructor(context: Context) {

    val firebaseApiKey: String = context.getString(com.example.ehrnexus.R.string.google_api_key).also {require(it.isNotBlank())}
    private val sessionManager = SessionManager(context)

    private val refreshLock = Any()

    private val tokenService: FirebaseTokenService by lazy {
        Retrofit.Builder().baseUrl("https://securetoken.googleapis.com/")
            .client(OkHttpClient.Builder().followRedirects(false).followSslRedirects(false)
                .connectTimeout(30, TimeUnit.SECONDS).readTimeout(30, TimeUnit.SECONDS).build())
            .addConverterFactory(GsonConverterFactory.create()).build()
            .create(FirebaseTokenService::class.java)
    }

    private val authenticator = BoundSessionAuthenticator(sessionManager) { refreshToken ->
        val response=tokenService.refresh(firebaseApiKey,refreshToken=refreshToken).execute()
        val value=response.body()
        if(response.isSuccessful && value!=null && value.id_token.isNotBlank() && value.refresh_token.isNotBlank())
            RefreshedTokens(value.id_token,value.refresh_token)
        else {
            if(response.code() in 400..499) throw ExpiredRefreshException()
            null
        }
    }
    private val authInterceptor = BoundSessionInterceptor(sessionManager)

    private val okHttpClient = OkHttpClient.Builder()
        .addInterceptor(tunnelHeader)
        .addInterceptor(authInterceptor)
        .authenticator(authenticator)
        .retryOnConnectionFailure(false)
        .followRedirects(false)
        .followSslRedirects(false)
        .connectTimeout(30, TimeUnit.SECONDS)
        .readTimeout(30, TimeUnit.SECONDS)
        .build()

    // Backend Flask API
    // Recovery and staged reauthentication must never carry the old account's credentials.
    fun getPublicApiService(token: String? = null, sessionKey: String? = null): EhrApiService {
        val (baseUrl,generation) = sessionManager.serverSnapshot()
        val client = OkHttpClient.Builder().retryOnConnectionFailure(false).followRedirects(false).followSslRedirects(false)
            .connectTimeout(30,TimeUnit.SECONDS).readTimeout(30,TimeUnit.SECONDS).addInterceptor(tunnelHeader).addInterceptor { chain ->
                if(sessionManager.serverSnapshot() != Pair(baseUrl,generation)) throw SessionChangedException()
                val request = chain.request().newBuilder().header("Cache-Control","no-store")
                token?.let { request.header("Authorization","Bearer $it") };sessionKey?.let { request.header("X-Web-Session",it) }
                val response = chain.proceed(request.build())
                if(sessionManager.serverSnapshot() != Pair(baseUrl,generation)) { response.close();throw SessionChangedException() }
                response
            }.build()
        return Retrofit.Builder().baseUrl(baseUrl).client(client).addConverterFactory(GsonConverterFactory.create()).build().create(EhrApiService::class.java)
    }

    fun getApiService(): EhrApiService {
        val (baseUrl,generation)=sessionManager.serverSnapshot()
        val boundClient=okHttpClient.newBuilder().addInterceptor(BoundGenerationInterceptor(sessionManager,generation)).build()
        return Retrofit.Builder()
            .baseUrl(baseUrl)
            .client(boundClient)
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

        @Volatile
        private var instance: RetrofitClient? = null

        fun getInstance(context: Context): RetrofitClient {
            return instance ?: synchronized(this) {
                instance ?: RetrofitClient(context.applicationContext).also { instance = it }
            }
        }
    }
}
