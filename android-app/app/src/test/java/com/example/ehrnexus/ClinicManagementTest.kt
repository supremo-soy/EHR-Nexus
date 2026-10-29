package com.example.ehrnexus

import com.example.ehrnexus.data.api.notificationDestination
import com.example.ehrnexus.data.model.*
import com.google.gson.*
import org.junit.Assert.*
import org.junit.Test
import java.io.File
import java.io.IOException

class ClinicManagementTest {
    private fun fixture():JsonObject {
        val file=generateSequence(File(System.getProperty("user.dir"))){it.parentFile}.map {File(it,"security-tests/fixtures/android-clinic-management-contract.json")}.first {it.isFile}
        return JsonParser.parseString(file.readText()).asJsonObject
    }
    @Test fun nativeInvitationMatchesSharedBackendBodyWithoutPassword() {
        val data=fixture();val body=data.getAsJsonObject("invitation")
        assertEquals(body,ClinicManagement.invitation("Sample","","Secretary","staff@example.test","General Clinic",listOf("General Clinic"),body.text("idempotencyKey")!!))
        assertFalse(body.has("password"));assertEquals(data.text("invitationId"),ClinicManagement.invitationId("doctor-a",body.text("idempotencyKey")!!))
    }
    @Test fun unicodeOwnerUsesExactPythonJsonFingerprintAndCannotShareAnotherDoctorsKey() {
        val data=fixture();val key=data.getAsJsonObject("invitation").text("idempotencyKey")!!
        assertEquals(data.text("unicodeInvitationId"),ClinicManagement.invitationId(data.text("unicodeOwner")!!,key))
        assertNotEquals(ClinicManagement.invitationId("doctor-a",key),ClinicManagement.invitationId("doctor-b",key))
    }
    @Test fun invitationRejectsUnownedClinicInvalidNameEmailAndShortKey() {
        for(clinic in listOf("Another clinic",""))try {ClinicManagement.invitation("Sample","","Secretary","staff@example.test",clinic,listOf("General Clinic"),"synthetic-command-12345");fail("Unowned clinic accepted")}catch(_:IllegalArgumentException){}
        try {ClinicManagement.invitation("","","Secretary","invalid","General Clinic",listOf("General Clinic"),"short");fail("Invalid invitation accepted")}catch(_:IllegalArgumentException){}
    }
    @Test fun revisionsRequireNonnegativeIntegralNumbersAndFlagsRequireBooleans() {
        for(json in listOf("true","2.5","-1","\"2\"","null"))try {ClinicManagement.revision(JsonParser.parseString("""{"revision":$json}""").asJsonObject);fail("Invalid revision accepted")}catch(_:IOException){}
        assertFalse(ClinicManagement.flag(JsonParser.parseString("""{"canResend":"true"}""").asJsonObject,"canResend"))
    }
    @Test fun returnBodyIsBoundToExactRevisionAndPreparedDigest() {
        val data=fixture();assertEquals(data.getAsJsonObject("returnBody"),ClinicManagement.reviewBody(data.getAsJsonObject("request"),"return","Prepare a corrected document"))
    }
    @Test fun approvedOrChangedRequestCannotBecomeANewReviewCommand() {
        val data=fixture().getAsJsonObject("request").deepCopy();data.addProperty("status","Approved")
        try {ClinicManagement.reviewBody(data,"approve");fail("Closed review accepted")}catch(_:IllegalArgumentException){}
        data.addProperty("status","Awaiting Doctor Approval");data.remove("draftDigest")
        try {ClinicManagement.reviewBody(data,"finalize");fail("Unconfirmed prepared source accepted")}catch(_:IllegalArgumentException){}
    }
    @Test fun missingDocumentCanBeReturnedButReasonCannotBeEmpty() {
        val row=fixture().getAsJsonObject("request").deepCopy().apply {remove("draftDigest")}
        assertFalse(ClinicManagement.reviewBody(row,"return","Missing draft; prepare again").has("expectedDraftDigest"))
        try {ClinicManagement.reviewBody(row,"return","");fail("Empty correction reason accepted")}catch(_:IllegalArgumentException){}
        try {ClinicManagement.reviewBody(row,"decline","");fail("Empty decline reason accepted")}catch(_:IllegalArgumentException){}
        assertEquals("decline",ClinicManagement.reviewBody(row,"decline","Synthetic decline reason").text("action"))
    }
    @Test fun requestNotificationsUseDoctorApprovalListWithoutTrustingAnEmbeddedId() {
        assertEquals("document_approvals",notificationDestination(NotificationItem(href="/dashboard/requests",kind="record-request",requestId="guessed-id"),"Doctor"))
        assertNull(notificationDestination(NotificationItem(href="/dashboard/requests"),"Patient"))
        assertNull(notificationDestination(NotificationItem(href="https://other.test/dashboard/requests"),"Doctor"))
    }
}
