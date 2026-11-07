package com.example.ehrnexus

import com.example.ehrnexus.ui.components.doctorNavItems
import org.junit.Assert.*
import org.junit.Test

class DoctorSidebarNavigationTest {

    @Test
    fun doctorSidebarReflectsWebDestinationsInExactOrder() {
        val expectedRoutes = listOf(
            "doctor_dashboard",
            "patient_list",
            "consultations",
            "orders",
            "diagnostics",
            "scheduling",
            "document_approvals"
        )
        val actualRoutes = doctorNavItems.map { it.route }
        assertEquals(expectedRoutes, actualRoutes)
    }

    @Test
    fun doctorSidebarLabelsMatchClinicalLanguage() {
        val expectedLabels = listOf(
            "Dashboard",
            "Patients",
            "Consultations",
            "Clinical Orders",
            "Diagnostics",
            "Scheduling",
            "Document Approvals"
        )
        val actualLabels = doctorNavItems.map { it.label }
        assertEquals(expectedLabels, actualLabels)
    }

    @Test
    fun doctorSidebarExcludesStaffManagement() {
        val routes = doctorNavItems.map { it.route }.toSet()
        assertFalse(
            "Staff Management must not be exposed in Android Doctor navigation",
            routes.contains("staff")
        )
    }

    @Test
    fun doctorSidebarHasNoDuplicateRoutes() {
        val routes = doctorNavItems.map { it.route }
        assertEquals(routes.size, routes.toSet().size)
    }

    @Test
    fun doctorSidebarExcludesPatientOnlyDestinations() {
        val routes = doctorNavItems.map { it.route }.toSet()
        val patientRoutes = setOf(
            "patient_dashboard",
            "patient_appointments",
            "patient_medications",
            "patient_diagnoses",
            "patient_history",
            "patient_records",
            "patient_documents"
        )
        for (patientRoute in patientRoutes) {
            assertFalse(
                "Doctor sidebar must not expose patient-only route: $patientRoute",
                routes.contains(patientRoute)
            )
        }
    }

    @Test
    fun doctorSidebarExcludesNotifications() {
        val routes = doctorNavItems.map { it.route }.toSet()
        assertFalse(
            "Notifications must be placed in the top bar header and excluded from the sidebar navigation",
            routes.contains("notifications")
        )
    }
}

