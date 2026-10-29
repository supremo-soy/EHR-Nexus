package com.example.ehrnexus
import com.example.ehrnexus.data.api.*
import okhttp3.*
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.Assert.*
import org.junit.Test

class Phase9ContractTest {
    class Store : AuthStateStore {
        var value=AuthSnapshot(1,"old","refresh")
        override fun snapshot()=value
        override fun replaceIfCurrent(expected:AuthSnapshot,tokens:RefreshedTokens):Boolean {
            if(value!=expected)return false
            value=value.copy(token=tokens.token,refresh=tokens.refresh);return true
        }
        override fun clearIfCurrent(generation:Long):Boolean {
            if(value.generation!=generation)return false
            value=AuthSnapshot(generation+1,null,null);return true
        }
    }
    private fun unauthorized(state:AuthSnapshot):Response = Response.Builder().request(Request.Builder().url("https://clinic.test/api/v1/orders")
        .tag(AuthSnapshot::class.java,state).header("Authorization","Bearer ${state.token}").build())
        .protocol(Protocol.HTTP_1_1).code(401).message("Unauthorized").body("".toResponseBody()).build()
    @Test fun refreshCannotRecreateSignedOutSession() {
        val store=Store();val original=store.snapshot()
        val auth=BoundSessionAuthenticator(store) { store.clearIfCurrent(original.generation);RefreshedTokens("late","late-refresh") }
        assertNull(auth.authenticate(null,unauthorized(original)));assertNull(store.value.token)
    }
    @Test fun oldAccountRequestCannotReplayWithNewAccountCredentials() {
        val store=Store();val original=store.snapshot();store.value=AuthSnapshot(2,"new-account","new-refresh")
        val auth=BoundSessionAuthenticator(store) { error("Must not refresh") }
        assertNull(auth.authenticate(null,unauthorized(original)));assertEquals("new-account",store.value.token)
    }
    @Test fun successfulRefreshPreservesGenerationAndBody() {
        val store=Store();val response=unauthorized(store.snapshot())
        val result=BoundSessionAuthenticator(store) { RefreshedTokens("renewed","renewed-refresh") }.authenticate(null,response)
        assertEquals("Bearer renewed",result?.header("Authorization"));assertEquals(1,store.value.generation)
    }
    @Test fun transientRefreshFailureDoesNotClearSession() {
        val store=Store();val expected=store.snapshot()
        assertNull(BoundSessionAuthenticator(store) { throw java.io.IOException("network") }.authenticate(null,unauthorized(expected)))
        assertEquals(expected,store.value)
    }
    @Test fun handoffNeverIncludesTokensOrAllowsRetiredRoles() {
        assertEquals("https://portal.test/patient/appointments",PortalLinks.url("https://portal.test",WebFeature.PATIENT_PAYMENTS,"Patient",false))
        for(role in listOf("Doctor","Administrator","Secretary","Healthcare Worker")) assertNull(PortalLinks.url("https://portal.test",WebFeature.PATIENT_PAYMENTS,role,false))
        for(base in listOf("https://user:secret@portal.test","http://portal.test","https://portal.test?token=x","https://portal.test/subpath")) assertNull(PortalLinks.url(base,WebFeature.PATIENT_PAYMENTS,"Patient",false))
    }
    @Test fun failedReadsCannotBecomeSuccessfulEmptyLists() {
        for(code in listOf(401,403,404,409,428,500)) {
            try { retrofit2.Response.error<List<String>>(code,"{}".toResponseBody()).requiredBody();fail("Denied read cannot be empty success") } catch (_:java.io.IOException) { }
        }
    }

    @Test fun expiredRefreshCannotClearANewerAccount() {
        val store=Store();val expected=store.snapshot()
        assertNull(BoundSessionAuthenticator(store) {
            store.value=AuthSnapshot(2,"new-account","new-refresh")
            throw ExpiredRefreshException()
        }.authenticate(null,unauthorized(expected)))
        assertEquals("new-account",store.value.token)
    }
    @Test fun oldReadFailureCannotPolluteNewSessionStatus() {
        ApiReadStatus.reset(100)
        ApiReadStatus.record(99,"/patients",true)
        assertFalse(ApiReadStatus.failed.value)
        ApiReadStatus.record(100,"/orders",true)
        ApiReadStatus.record(100,"/patients",false)
        assertTrue(ApiReadStatus.failed.value)
        ApiReadStatus.record(100,"/orders",false)
        assertFalse(ApiReadStatus.failed.value)
    }

    @Test fun privateHttpHostsCannotBeImpersonatedByPublicDnsNames() {
        for(host in listOf("10.1.2.3","172.16.0.1","192.168.1.2","127.0.0.1","localhost"))assertTrue(privateDevelopmentHost(host))
        for(host in listOf("10.attacker.test","192.168.attacker.test","172.32.1.1","10.999.1.1","8.8.8.8"))assertFalse(privateDevelopmentHost(host))
    }
}
