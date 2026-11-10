package com.example.ehrnexus

import com.example.ehrnexus.data.model.NativeNavigation
import org.junit.Assert.*
import org.junit.Test

class NativeNavigationTest {
    @Test fun doctorHasFiveStableBrowsingTabsAndClinicToolsInMore() {
        assertEquals(listOf("doctor_dashboard","patient_list","scheduling","orders","more"),NativeNavigation.tabs("Doctor").map {it.route})
        assertFalse(NativeNavigation.more("Doctor").any {it.route=="staff"})
        assertEquals("more",NativeNavigation.selected("Doctor","document_approvals"))
    }
    @Test fun patientHasOwnCareTabsAndNoDoctorClinicTools() {
        assertEquals(listOf("patient_dashboard","patient_appointments","patient_medications","patient_documents","more"),NativeNavigation.tabs("Patient").map {it.route})
        assertFalse(NativeNavigation.browsing("Patient").contains("staff"))
        assertEquals("more",NativeNavigation.selected("Patient","patient_records"))
    }
    @Test fun formsAndConsultationEditorsCannotAcquireBottomTabNavigation() {
        for(role in listOf("Doctor","Patient"))for(route in listOf("account","login","consultation/patient/name","patient_chart/record")) {
            assertNull(NativeNavigation.selected(role,route))
        }
    }
    @Test fun unsupportedRolesHaveNoNativeNavigation() {
        for(role in listOf("Secretary","Administrator","Healthcare Worker","")) {
            assertTrue(NativeNavigation.tabs(role).isEmpty());assertTrue(NativeNavigation.more(role).isEmpty());assertTrue(NativeNavigation.browsing(role).isEmpty())
        }
    }
    @Test fun browsingDestinationsHaveUniqueRoutesAndPreserveTheirOwnHome() {
        for(role in listOf("Doctor","Patient")) {
            val routes=NativeNavigation.tabs(role).map {it.route}+NativeNavigation.more(role).map {it.route}
            assertEquals(routes.size,routes.toSet().size)
            assertEquals(NativeNavigation.tabs(role).first().route,NativeNavigation.home(role))
            assertNull(NativeNavigation.selected(role,"unknown"))
        }
    }
}
