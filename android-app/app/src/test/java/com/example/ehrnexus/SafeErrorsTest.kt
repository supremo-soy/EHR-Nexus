package com.example.ehrnexus

import com.example.ehrnexus.data.api.*
import org.junit.Assert.*
import org.junit.Test

class SafeErrorsTest {
    @Test fun arbitraryExceptionsAndUntrustedReferencesCannotBecomeMessages() {
        val marker="PRIVATE_CLINICAL_SENTINEL sk_test_fixture_only"
        assertEquals("Refresh records.",safeFailureMessage(IllegalStateException(marker),"Refresh records."))
        assertFalse(SafeApiException(500,marker).message!!.contains(marker))
    }
    @Test fun usefulStatusAndValidatedReferenceRemainAvailable() {
        val error=SafeApiException(409,"a".repeat(32))
        assertEquals(409,error.status)
        assertTrue(safeFailureMessage(error,"fallback").contains("record changed"))
        assertTrue(error.message!!.contains("a".repeat(32)))
        assertTrue(SafeApiException(503).message!!.contains("may already have completed"))
    }
    @Test fun recentSignInRequiresNativeConfirmationAndRoleScopedPortalLinks() {
        assertTrue(SafeApiException(428).message!!.contains("sign-in in this app"))
        assertFalse(SafeApiException(428).message!!.contains("web portal"))
        assertEquals("https://clinic.test/dashboard/staff",PortalLinks.url("https://clinic.test",WebFeature.STAFF_ADMIN,"Doctor",false))
        assertNull(PortalLinks.url("https://clinic.test",WebFeature.STAFF_ADMIN,"Patient",false))
        assertNull(PortalLinks.url("http://clinic.test",WebFeature.STAFF_ADMIN,"Doctor",false))
    }
}
