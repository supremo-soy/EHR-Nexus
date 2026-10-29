package com.example.ehrnexus.data.api

import java.io.IOException
import okhttp3.*
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.MediaType.Companion.toMediaType

data class AuthSnapshot(val generation: Long, val token: String?, val refresh: String?, val sessionKey: String? = null)
data class RefreshedTokens(val token: String, val refresh: String)
interface AuthStateStore {
    fun snapshot(): AuthSnapshot
    fun replaceIfCurrent(expected: AuthSnapshot, tokens: RefreshedTokens): Boolean
    fun clearIfCurrent(generation: Long): Boolean
}
class SessionChangedException : IOException("The account or server changed. Sign in again.")
class ExpiredRefreshException : IOException("Sign in again.")
object ApiReadStatus {
    private var generation = -1L
    private val paths = mutableSetOf<String>()
    private val mutable = kotlinx.coroutines.flow.MutableStateFlow(false)
    val failed: kotlinx.coroutines.flow.StateFlow<Boolean> = mutable
    @Synchronized fun record(epoch:Long,path:String,failure:Boolean) {
        if(epoch<generation)return
        if(epoch>generation) { generation=epoch;paths.clear() }
        if(failure)paths.add(path) else paths.remove(path)
        mutable.value=paths.isNotEmpty()
    }
    @Synchronized fun reset(epoch:Long) { generation=epoch;paths.clear();mutable.value=false }
}

object ApplicationSessionAttention {
    private val mutable=kotlinx.coroutines.flow.MutableStateFlow(false)
    val required:kotlinx.coroutines.flow.StateFlow<Boolean> = mutable
    fun requireSignIn() { mutable.value=true }
    fun reset() { mutable.value=false }
}

class BoundSessionInterceptor(private val store: AuthStateStore, private val clock:()->Long = { System.currentTimeMillis() }) : Interceptor {
    private val renewalLock=Any()
    private var lastRenewal=0L
    private var generation=-1L
    override fun intercept(chain: Interceptor.Chain): Response {
        val state = store.snapshot()
        val bootstrap=chain.request().method=="POST" && chain.request().url.encodedPath.trimEnd('/').endsWith("/account/sessions")
        if(!bootstrap && state.token!=null && state.sessionKey==null) {
            ApplicationSessionAttention.requireSignIn();throw SafeApiException(401)
        }
        val builder = chain.request().newBuilder().tag(AuthSnapshot::class.java, state)
            .header("Cache-Control", "no-store")
        state.token?.let { builder.header("Authorization", "Bearer $it") }
        state.sessionKey?.let { builder.header("X-Web-Session", it) }
        if(state.sessionKey!=null && !bootstrap) synchronized(renewalLock) {
            if(generation!=state.generation) { generation=state.generation;lastRenewal=clock() }
            if(clock()-lastRenewal>=300000) {
                val prefix=chain.request().url.encodedPath.substringBefore("/api/v1/")
                val url=chain.request().url.newBuilder().encodedPath(prefix+"/api/v1/account/sessions").query(null).build()
                val body=com.google.gson.Gson().toJson(mapOf("sessionKey" to state.sessionKey)).toRequestBody("application/json".toMediaType())
                chain.proceed(builder.url(url).post(body).build()).use { renewed ->
                    if(!renewed.isSuccessful) {
                        if(renewed.header("X-Application-Session")!=null)ApplicationSessionAttention.requireSignIn()
                        throw SafeApiException(renewed.code,renewed.header("X-Request-ID"))
                    }
                }
                if(store.snapshot().generation!=state.generation || store.snapshot().sessionKey!=state.sessionKey)throw SessionChangedException()
                lastRenewal=clock()
                // Renewal must never replace the retained business command.
                builder.url(chain.request().url).method(chain.request().method,chain.request().body)
            }
        }
        val response = try { chain.proceed(builder.build()) } catch(error:IOException) {
            if(store.snapshot().generation!=state.generation || store.snapshot().sessionKey!=state.sessionKey)throw SessionChangedException()
            if(chain.request().method=="GET")ApiReadStatus.record(state.generation,chain.request().url.encodedPath,true)
            throw error
        }
        if (store.snapshot().generation != state.generation || store.snapshot().sessionKey != state.sessionKey) { response.close(); throw SessionChangedException() }
        if(response.header("X-Application-Session")!=null || response.code==428)ApplicationSessionAttention.requireSignIn()
        if(chain.request().method=="GET")ApiReadStatus.record(state.generation,chain.request().url.encodedPath,!response.isSuccessful)
        return response
    }
}

class BoundSessionAuthenticator(private val store: AuthStateStore,
    private val refresh: (String) -> RefreshedTokens?) : Authenticator {
    private val lock = Any()
    override fun authenticate(route: Route?, response: Response): Request? = synchronized(lock) {
        val expected = response.request.tag(AuthSnapshot::class.java) ?: return@synchronized null
        val current = store.snapshot()
        if (current.generation != expected.generation || current.sessionKey != expected.sessionKey || current.token == null) return@synchronized null
        if(response.header("X-Application-Session")!=null)return@synchronized null
        if (response.priorResponse != null) { ApplicationSessionAttention.requireSignIn(); return@synchronized null }
        if (response.request.header("Authorization") != "Bearer ${current.token}") {
            return@synchronized response.request.newBuilder().header("Authorization", "Bearer ${current.token}").build()
        }
        try {
            val refreshToken=current.refresh ?: run { ApplicationSessionAttention.requireSignIn();return@synchronized null }
            val tokens = refresh(refreshToken) ?: return@synchronized null
            if (!store.replaceIfCurrent(current,tokens)) return@synchronized null
            response.request.newBuilder().header("Authorization", "Bearer ${tokens.token}").build()
        } catch (_:ExpiredRefreshException) { if(store.snapshot().generation == expected.generation) ApplicationSessionAttention.requireSignIn();null }
        catch (_: Exception) { null } // A network error must not destroy a valid newer session.
    }
}

// Retrofit services belong to the account/server generation that created them.
class BoundGenerationInterceptor(private val store:AuthStateStore,private val generation:Long):Interceptor {
    override fun intercept(chain:Interceptor.Chain):Response {
        if(store.snapshot().generation!=generation || chain.request().tag(AuthSnapshot::class.java)?.generation!=generation ||
            store.snapshot().sessionKey!=chain.request().tag(AuthSnapshot::class.java)?.sessionKey)
            throw SessionChangedException()
        return chain.proceed(chain.request())
    }
}

fun <T> retrofit2.Response<T>.requiredBody(): T {
    if (!isSuccessful) throw safeFailure()
    return body() ?: throw IOException("The server response was incomplete. Refresh before continuing.")
}
