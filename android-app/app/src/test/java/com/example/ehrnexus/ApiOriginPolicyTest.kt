package com.example.ehrnexus

import com.example.ehrnexus.data.api.ApiOriginPolicy
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ApiOriginPolicyTest {
    private val configured = "https://clinic.example.test/api/v1/"

    @Test fun onlyConfiguredHttpsOriginIsAccepted() {
        assertTrue(ApiOriginPolicy.allows(configured, configured, false))
        assertTrue(ApiOriginPolicy.allows("https://clinic.example.test:443/api/v1/", configured, true))
        assertFalse(ApiOriginPolicy.allows("https://attacker.example.test/api/v1/", configured, true))
        assertFalse(ApiOriginPolicy.allows("https://clinic.example.test:444/api/v1/", configured, true))
        assertFalse(ApiOriginPolicy.allows("https://clinic.example.test/api/v1/?token=x", configured, true))
        assertFalse(ApiOriginPolicy.allows("https://user@clinic.example.test/api/v1/", configured, true))
    }

    @Test fun localHttpIsLimitedToExplicitDebugTestHosts() {
        assertTrue(ApiOriginPolicy.allows("http://127.0.0.1:5588/api/v1/", configured, true))
        assertTrue(ApiOriginPolicy.allows("http://10.0.2.2:5000/api/v1/", configured, true))
        assertFalse(ApiOriginPolicy.allows("http://192.168.1.5:5000/api/v1/", configured, true))
        assertFalse(ApiOriginPolicy.allows("http://127.0.0.1:5588/api/v1/", configured, false))
    }
}
