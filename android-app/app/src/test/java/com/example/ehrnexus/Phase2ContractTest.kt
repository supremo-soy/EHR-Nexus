package com.example.ehrnexus

import com.example.ehrnexus.data.model.*
import com.google.gson.Gson
import com.google.gson.JsonParser
import org.junit.Assert.*
import org.junit.Test

class Phase2ContractTest {
    private val gson = Gson()

    @Test fun registrationKeepsDobInsuranceAndCanonicalNames() {
        val request = CreatePatientRequest(firstName = "Synthetic", lastName = "Patient", gender = "unknown",
            dob = "2000-10-09", insuranceProvider = "Synthetic", policyNumber = "TEST", allergies = emptyList())
        val json = JsonParser.parseString(gson.toJson(request)).asJsonObject
        assertEquals("Synthetic", json["f_name"].asString)
        assertEquals("2000-10-09", json["dob"].asString)
        assertEquals("TEST", json["policyNumber"].asString)
        assertFalse(json.has("age"))
    }

    @Test fun unknownClinicalFactsStayUnknownOnReload() {
        val response = gson.fromJson("""{"status":"success","patient":{"id":"p","age":null,"gender":"unknown","allergies":null,"allergyStatus":"unknown"}}""", CreatePatientResponse::class.java)
        assertEquals("p", response.patient?.id)
        assertNull(response.patient?.age)
        assertNull(response.patient?.allergies)
        assertEquals("unknown", response.patient?.allergyStatus)
    }

    @Test fun patientCreationPreservesInvitationDeliveryStatus() {
        val response = gson.fromJson("""{"status":"success","patient":{"id":"p"},"invitationStatus":"needs-review"}""", CreatePatientResponse::class.java)
        assertEquals("needs-review", response.invitationStatus)
        assertEquals("p", response.patient?.id)
    }

    @Test fun generalConsultationCreationDefaultsToDraft() {
        val request = CreateConsultationRequest("p")
        assertEquals("Draft", request.status)
    }

    @Test fun onlyPrescriptionJobsOfferDocumentGeneration() {
        assertFalse(ClinicalOrder(type = "Laboratory Request", status = "pending").needsDocumentGeneration)
        assertFalse(ClinicalOrder(type = "Prescription", documentStatus = "ready").needsDocumentGeneration)
        assertFalse(ClinicalOrder(type = "Prescription").needsDocumentGeneration)
        assertTrue(ClinicalOrder(type = "Prescription", documentStatus = "failed").needsDocumentGeneration)
    }

    @Test fun completionPreservesRetryKeyAppointmentAndStructuredOrders() {
        val request = CompleteEncounterRequest(idempotencyKey = "same-key", appointmentId = "appointment-1", patientId = "p",
            soap = SoapNotes("S", "O", "A", "P"), finalDiagnosis = "Synthetic",
            medications = listOf(OrderMedication("Synthetic", "1 mg", "daily", "1 day")), labs = listOf(LabOrderItem("Synthetic panel")))
        val recovered = gson.fromJson(gson.toJson(request), CompleteEncounterRequest::class.java)
        assertEquals("same-key", recovered.idempotencyKey)
        assertEquals("appointment-1", recovered.appointmentId)
        assertEquals("1 mg", recovered.medications.first().dosage)
        assertEquals("Synthetic panel", recovered.labs.first().name)
    }

    @Test fun labReloadPreservesUnitAndReviewState() {
        val result = gson.fromJson("""{"id":"lab","state":"extracted","revision":2,"biomarkers":[{"name":"Synthetic","value":4.5,"unit":"mmol/L","referenceRange":"3–6"}]}""", LaboratoryResult::class.java)
        assertFalse(result.isReady)
        assertEquals("mmol/L", result.biomarkers.first().unit)
        assertEquals("3–6", result.biomarkers.first().referenceRange)
    }
}
