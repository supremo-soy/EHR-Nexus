package com.example.ehrnexus

import com.example.ehrnexus.data.model.*
import com.google.gson.*
import org.junit.Assert.*
import org.junit.Test
import java.io.File

class PatientRecordsTest {
    private fun fixture():JsonObject {
        val file=generateSequence(File(System.getProperty("user.dir"))){it.parentFile}.map {File(it,"security-tests/fixtures/android-patient-records-contract.json")}.first {it.isFile}
        return JsonParser.parseString(file.readText()).asJsonObject
    }
    private fun rows(key:String)=fixture().getAsJsonArray(key).map {it.asJsonObject}
    @Test fun onlyFinalizedClinicianDiagnosesCount() {
        assertEquals(listOf("signed"),rows("visits").filter {PatientRecords.diagnosis(it)!=null}.map {it.recordId()})
    }
    @Test fun draftAndUnsignedOrdersAreExcludedFromPatientCare() {
        assertEquals(listOf("rx","independent-one","independent-two"),rows("orders").filter {PatientRecords.visibleOrder(it)}.map {it.recordId()})
    }
    @Test fun sameDateWithoutExactVisitIdNeverLinksIndependentOrders() {
        val orders=rows("orders");assertNotEquals(PatientRecords.visitGroup(orders[1]),PatientRecords.visitGroup(orders[2]));assertEquals("Visit signed",PatientRecords.visitGroup(orders[0]))
    }
    @Test fun completedAndDiscontinuedArePastAndUnknownIsNotActive() {
        assertEquals(listOf("completed","stopped"),rows("medications").filter {PatientRecords.medicationMatches(it,"Past")}.map {it.recordId()})
        assertEquals(listOf("active"),rows("medications").filter {PatientRecords.medicationMatches(it,"Active")}.map {it.recordId()})
        assertEquals("unknown",PatientRecords.medicationStatus(rows("medications").last()))
    }
    @Test fun finishedFixedCoursesAreLabelledAndListedAsPast() {
        val today=java.time.LocalDate.of(2026,11,20)
        fun med(duration:String,start:String?)=JsonObject().apply {addProperty("status","Active");addProperty("duration",duration);start?.let {addProperty("startDate",it)}}
        assertTrue(PatientRecords.courseFinished(med("7 days","2026-11-10"),today))
        assertFalse(PatientRecords.courseFinished(med("7 days","2026-11-14"),today))
        assertFalse(PatientRecords.courseFinished(med("1 week","2026-11-14"),today))
        assertTrue(PatientRecords.courseFinished(med("1 month","2026-09-01"),today))
        assertFalse(PatientRecords.courseFinished(med("maintenance","2020-01-01"),today))
        assertFalse(PatientRecords.courseFinished(med("7 days",null),today))
        assertEquals("finished",PatientRecords.medicationStatus(med("7 days","2026-11-10"),today))
        assertEquals("active",PatientRecords.medicationStatus(med("7 days","2026-11-14"),today))
    }
    @Test fun retainedRequestIsExactSharedContractAndActorScoped() {
        val request=fixture().getAsJsonObject("request")
        assertEquals(request,PatientRecords.request(request.text("type")!!,request.text("reason")!!,request.text("idempotencyKey")!!))
        assertNotEquals(PatientRecords.requestId("patient-a","same-key"),PatientRecords.requestId("patient-b","same-key"))
    }
    @Test fun invalidTypesEmptyReasonsAndOversizedReasonsAreBlocked() {
        for(type in listOf("Unknown","Medical Records"))try {PatientRecords.request(type,"","valid-key");fail("Invalid request accepted")}catch(_:IllegalArgumentException){}
        try {PatientRecords.request("Medical Records","x".repeat(3001),"valid-key");fail("Oversized reason accepted")}catch(_:IllegalArgumentException){}
    }
    @Test fun pickerTypeSizeAndMagicMustAgree() {
        val header="%PDF-1.7".toByteArray();PatientRecords.validateUpload(header,"pdf",PatientRecords.maxUploadBytes.toLong())
        for(size in listOf(0L,PatientRecords.maxUploadBytes.toLong()+1))try {PatientRecords.validateUpload(header,"pdf",size);fail("Invalid size accepted")}catch(_:IllegalArgumentException){}
        try {PatientRecords.validateUpload(header,"png",10);fail("Mismatched magic accepted")}catch(_:IllegalArgumentException){}
        try {PatientRecords.extension("original.docx");fail("Unsupported native upload accepted")}catch(_:IllegalArgumentException){}
    }
    @Test fun instructionsAndZeroQuantitySurviveRecordPresentation() {
        val row=rows("medications").first();assertTrue(PatientRecords.matches(row,"Recorded directions"));assertEquals("0",clinicalText(row["quantity"]));assertEquals("Recorded duration",row.text("duration"))
        assertEquals("patient_documents",com.example.ehrnexus.data.api.notificationDestination(NotificationItem(href="/patient/records",kind="uploaded-document",documentId="guessed-id"),"Patient"))
        assertEquals("patient_records",com.example.ehrnexus.data.api.notificationDestination(NotificationItem(href="/patient/records",kind="record-request"),"Patient"))
        assertNull(com.example.ehrnexus.data.api.notificationDestination(NotificationItem(href="https://other.test/patient/records"),"Patient"))
    }
}
