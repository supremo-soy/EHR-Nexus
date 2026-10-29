package com.example.ehrnexus

import com.example.ehrnexus.data.api.*
import com.example.ehrnexus.data.model.*
import com.example.ehrnexus.ui.state.chartPatch
import com.google.gson.Gson
import com.google.gson.JsonParser
import org.junit.Assert.*
import org.junit.Test
import java.io.File
import java.io.IOException
import java.util.TimeZone

class DoctorWorkflowTest {
    @Test fun nativeBookingMatchesTheSharedBackendFixtureAndActorScopedId() {
        val file=generateSequence(File(System.getProperty("user.dir"))){it.parentFile}.map {File(it,"security-tests/fixtures/android-doctor-booking-contract.json")}.first {it.isFile}
        val fixture=JsonParser.parseString(file.readText()).asJsonObject
        val command=DoctorBookingCommand("record-a","doctor-a","2030-01-07","09:00","General Clinic",30,"Synthetic appointment review","11111111-1111-4111-8111-111111111111")
        assertEquals(fixture["command"],Gson().toJsonTree(command))
        assertEquals(fixture["expectedId"].asString,bookingCommandId("doctor-a",command.idempotencyKey))
        assertNotEquals(bookingCommandId("doctor-a",command.idempotencyKey),bookingCommandId("doctor-b",command.idempotencyKey))
    }
    @Test fun missingBookingStatusOrRevisionCannotBecomeConfirmedSuccess() {
        val saved=Gson().fromJson("""{"status":"success","appointment":{"id":"a","patientId":"p","revision":1}}""",BookingSaved::class.java)
        try {saved.checked();fail("Missing status must fail")}catch(_:IOException){}
        try {BookingSaved("success",Appointment(id="a",patientId="p",status="pending")).checked();fail("Missing revision must fail")}catch(_:IOException){}
    }
    @Test fun paidAndClosedBookingsDoNotExposeRescheduleOrCancellation() {
        val row=Appointment(id="a",revision=1,status="pending",paymentVersion=1,paymentStatus="unpaid")
        assertTrue(DoctorBookingPolicy.changeAllowed(row))
        assertFalse(DoctorBookingPolicy.changeAllowed(row.copy(checkoutAttemptId="checkout")))
        assertFalse(DoctorBookingPolicy.changeAllowed(row.copy(paymentStatus="paid")))
        assertFalse(DoctorBookingPolicy.changeAllowed(row.copy(status="completed")))
        assertTrue(DoctorBookingPolicy.preview(row,"confirm").contains("does not verify payment"))
    }
    @Test fun clinicDayConversionDoesNotUseTheDeviceTimezone() {
        val original=TimeZone.getDefault()
        try {
            TimeZone.setDefault(TimeZone.getTimeZone("Pacific/Honolulu"))
            assertEquals("2026-10-17",appointmentClinicDate("2026-10-16T20:00:00Z"))
            assertEquals("2026-10-16",appointmentClinicDate("October 16, 2026"))
            assertEquals("2026-10-16",appointmentClinicDate("2026-10-16"))
            assertEquals("2026-10-17",appointmentClinicDate("Fri, 16 Oct 2026 20:00:00 GMT"))
            assertNull(appointmentClinicDate(mapOf("_seconds" to Double.NaN)))
            assertNull(appointmentClinicDate("not a date"))
        } finally {TimeZone.setDefault(original)}
    }
    @Test fun chartEditsPreserveFalseAndUnknownWithoutSendingUnrelatedFacts() {
        assertEquals(mapOf("isPregnant" to false),chartPatch("isPregnant","false",false))
        assertEquals(mapOf("isPregnant" to null),chartPatch("isPregnant","",true))
        assertEquals(mapOf("activeProblems" to listOf("One","Two")),chartPatch("activeProblems","One\nTwo",false))
        try {chartPatch("role","Administrator",false);fail("Role is not a chart field")}catch(_:IllegalArgumentException){}
    }
    @Test fun validLegacyRecordReferencesAreNotRestrictedToFirebaseAlphanumericIds() {
        assertEquals("legacy.patient-1",JsonParser.parseString("""{"id":"legacy.patient-1"}""").asJsonObject.recordId())
        assertNull(JsonParser.parseString("""{"id":"../patient"}""").asJsonObject.recordId())
        assertNull(JsonParser.parseString("""{"id":"__internal__"}""").asJsonObject.recordId())
    }
    @Test fun malformedAvailabilityCannotProduceSelectableSlots() {
        try {BookingSlots("success",null).checked();fail("Missing slots")}catch(_:IOException){}
        try {BookingSlots("success",listOf("9:00 AM","9:00 AM")).checked();fail("Duplicate slots")}catch(_:IOException){}
        try {BookingSlots("success",listOf("not a time")).checked();fail("Invalid time")}catch(_:IOException){}
        assertEquals(emptyList<String>(),BookingSlots("success",emptyList()).checked())
    }
}
