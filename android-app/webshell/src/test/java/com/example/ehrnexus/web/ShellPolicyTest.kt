package com.example.ehrnexus.web

import com.example.ehrnexus.web.ShellPolicy.Navigation
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ShellPolicyTest {
    private val site = "https://ehr-nexus.vercel.app/"

    @Test fun onlyTheWebsiteLoadsInsideTheApp() {
        assertEquals(Navigation.LOAD_IN_APP, ShellPolicy.navigation("https://ehr-nexus.vercel.app/dashboard", site))
        assertEquals(Navigation.LOAD_IN_APP, ShellPolicy.navigation("https://EHR-NEXUS.vercel.app/patient/orders?tab=1", site))
        assertEquals(Navigation.OPEN_OUTSIDE, ShellPolicy.navigation("https://example.org/page", site))
        assertEquals(Navigation.OPEN_OUTSIDE, ShellPolicy.navigation("https://ehr-nexus.vercel.app.evil.example/", site))
        assertEquals(Navigation.OPEN_OUTSIDE, ShellPolicy.navigation("http://ehr-nexus.vercel.app/", site)) // never plain HTTP inside
        assertEquals(Navigation.OPEN_OUTSIDE, ShellPolicy.navigation("https://ehr-nexus.vercel.app:8443/", site))
        assertEquals(Navigation.OPEN_OUTSIDE, ShellPolicy.navigation("mailto:clinic@example.test", site))
        assertEquals(Navigation.OPEN_OUTSIDE, ShellPolicy.navigation("tel:+630000000", site))
    }

    @Test fun dangerousSchemesNeverNavigate() {
        listOf("javascript:alert(1)", "file:///sdcard/x.pdf", "content://x/y", "intent://x#Intent;end", "data:text/html,hi", "blob:https://ehr-nexus.vercel.app/1", "", null, "::not a url")
            .forEach { assertEquals(it.toString(), Navigation.BLOCK, ShellPolicy.navigation(it, site)) }
    }

    @Test fun credentialsInTheUrlAreNotTheWebsite() {
        assertFalse(ShellPolicy.isWebsite("https://user:pw@ehr-nexus.vercel.app/", site))
    }

    @Test fun bridgeOriginIsSchemeAndHostOnly() {
        assertEquals("https://ehr-nexus.vercel.app", ShellPolicy.origin(site))
        assertEquals("https://clinic.example:8443", ShellPolicy.origin("https://Clinic.Example:8443/"))
    }

    @Test fun secretaryAndAdminPortalsShowTheComputerNotice() {
        assertTrue(ShellPolicy.isUnsupportedPortal("https://ehr-nexus.vercel.app/secretary", site))
        assertTrue(ShellPolicy.isUnsupportedPortal("https://ehr-nexus.vercel.app/secretary/payments", site))
        assertTrue(ShellPolicy.isUnsupportedPortal("https://ehr-nexus.vercel.app/admin/users", site))
        assertFalse(ShellPolicy.isUnsupportedPortal("https://ehr-nexus.vercel.app/dashboard", site))
        assertFalse(ShellPolicy.isUnsupportedPortal("https://ehr-nexus.vercel.app/patient/records", site))
        assertFalse(ShellPolicy.isUnsupportedPortal("https://ehr-nexus.vercel.app/administration-help", site))
        assertFalse(ShellPolicy.isUnsupportedPortal("https://example.org/admin", site))
    }

    @Test fun fileNamesAreSafeAndCarryTheRightExtension() {
        assertEquals("prescription.pdf", ShellPolicy.fileName("prescription", "application/pdf", 1))
        assertEquals("prescription.pdf", ShellPolicy.fileName("prescription.pdf", "application/pdf", 1))
        assertEquals("EHR-Nexus-document-7.pdf", ShellPolicy.fileName("", "application/pdf", 7))
        assertEquals("passwd.pdf", ShellPolicy.fileName("../../etc/passwd", "application/pdf", 1))
        assertEquals("hidden", ShellPolicy.fileName(".hidden", "application/octet-stream", 1))
        assertEquals("appointment.ics", ShellPolicy.fileName("appointment.ics", "text/calendar", 1))
        assertEquals("report.csv", ShellPolicy.fileName("report", "text/csv;charset=utf-8", 1))
        assertTrue(ShellPolicy.fileName("a".repeat(300), "application/pdf", 1).length <= 84)
    }

    @Test fun doctorPatientAndClinicInvitationLinksOpenFromOutside() {
        val doctor = "https://ehr-nexus.vercel.app/doctor/activate#invitation=abc&token=xyz"
        val patient = "https://ehr-nexus.vercel.app/patient/activate#invitation=abc&token=xyz"
        assertEquals(doctor, ShellPolicy.incomingLink(doctor, site)) // the private proof in the fragment is kept
        assertEquals(patient, ShellPolicy.incomingLink(patient, site))
        val clinic = "https://ehr-nexus.vercel.app/clinic/activate#invitation=abc&token=xyz"
        assertEquals(clinic, ShellPolicy.incomingLink(clinic, site)) // clinic administrators set up in the app too
        listOf(
            "https://ehr-nexus.vercel.app/staff/activate#invitation=abc", // secretary portal is website-only
            "https://ehr-nexus.vercel.app/dashboard",
            "https://ehr-nexus.vercel.app.evil.example/doctor/activate",
            "http://ehr-nexus.vercel.app/doctor/activate",
            "https://user:pw@ehr-nexus.vercel.app/doctor/activate",
            "javascript:alert(1)", "", null,
        ).forEach { assertEquals(it.toString(), null, ShellPolicy.incomingLink(it, site)) }
    }
}
