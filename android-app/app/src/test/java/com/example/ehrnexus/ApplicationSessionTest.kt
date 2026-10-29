package com.example.ehrnexus

import com.example.ehrnexus.data.api.*
import okhttp3.*
import okhttp3.ResponseBody.Companion.toResponseBody
import okhttp3.RequestBody.Companion.toRequestBody
import org.junit.Assert.*
import org.junit.Test
import org.junit.After

class ApplicationSessionTest {
    @After fun cleanup() { ApplicationSessionAttention.reset() }
    class Store : AuthStateStore {
        var value=AuthSnapshot(1,"token","refresh","11111111-1111-4111-8111-111111111111")
        override fun snapshot()=value
        override fun replaceIfCurrent(expected:AuthSnapshot,tokens:RefreshedTokens)=false
        override fun clearIfCurrent(generation:Long):Boolean { error("Session refusal must retain the workspace") }
    }
    @Test fun bootstrapIsTheOnlyRequestAllowedWithoutAnActiveSession() {
        val store=Store();store.value=store.value.copy(sessionKey=null);var requests=0
        val client=OkHttpClient.Builder().addInterceptor(BoundSessionInterceptor(store)).addInterceptor { chain ->
            requests++;Response.Builder().request(chain.request()).protocol(Protocol.HTTP_1_1).code(200).message("OK").body("{}".toResponseBody()).build()
        }.build()
        try { client.newCall(Request.Builder().url("https://clinic.test/api/v1/profile").build()).execute();fail("Profile must require session") } catch (_:SafeApiException) { }
        client.newCall(Request.Builder().url("https://clinic.test/api/v1/account/sessions").post("{}".toRequestBody()).build()).execute().close()
        assertEquals(1,requests)
    }
    @Test fun renewalPrecedesTheUnchangedBusinessRequestAndUsesTheSameCredential() {
        val store=Store();var clock=1000L;val seen=mutableListOf<Request>()
        val client=OkHttpClient.Builder().addInterceptor(BoundSessionInterceptor(store) { clock }).addInterceptor { chain ->
            seen.add(chain.request());Response.Builder().request(chain.request()).protocol(Protocol.HTTP_1_1).code(200).message("OK").body("{}".toResponseBody()).build()
        }.build()
        client.newCall(Request.Builder().url("https://clinic.test/api/v1/profile").build()).execute().close();clock+=300001
        client.newCall(Request.Builder().url("https://clinic.test/api/v1/orders").post("retained command".toRequestBody()).build()).execute().close()
        assertEquals(3,seen.size);assertTrue(seen[1].url.encodedPath.endsWith("/account/sessions"));assertTrue(seen[2].url.encodedPath.endsWith("/orders"))
        val buffer=okio.Buffer();seen[2].body!!.writeTo(buffer);assertEquals("retained command",buffer.readUtf8())
        assertTrue(seen.all { it.header("X-Web-Session")==store.value.sessionKey })
    }
    @Test fun sessionRefusalCannotTriggerTokenRefreshOrClearUnsavedWork() {
        val store=Store();val original=store.snapshot()
        val request=Request.Builder().url("https://clinic.test/api/v1/orders").tag(AuthSnapshot::class.java,original).build()
        val response=Response.Builder().request(request).protocol(Protocol.HTTP_1_1).code(401).message("Unauthorized")
            .header("X-Application-Session","SESSION_EXPIRED").body("{}".toResponseBody()).build()
        assertNull(BoundSessionAuthenticator(store) { error("No automatic session recovery") }.authenticate(null,response))
        assertEquals(original,store.snapshot())
    }
    @Test fun anOldApiServiceCannotSendWithANewerAccountsCredentials() {
        val store=Store();var sent=0
        val client=OkHttpClient.Builder().addInterceptor(BoundSessionInterceptor(store))
            .addInterceptor(BoundGenerationInterceptor(store,1)).addInterceptor { chain ->
                sent++;Response.Builder().request(chain.request()).protocol(Protocol.HTTP_1_1).code(200).message("OK").body("{}".toResponseBody()).build()
            }.build()
        store.value=store.value.copy(generation=2,token="replacement-account")
        try {client.newCall(Request.Builder().url("https://old-server.test/api/v1/orders").post("retained command".toRequestBody()).build()).execute();fail("Old client must be fenced")}
        catch (_:SessionChangedException) { }
        assertEquals(0,sent)
    }
}
