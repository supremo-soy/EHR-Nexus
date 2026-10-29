package com.example.ehrnexus

import com.example.ehrnexus.data.model.*
import com.google.gson.*
import okio.Buffer
import org.junit.Assert.*
import org.junit.Test
import java.io.File
import java.io.IOException

class PatientBookingTest {
    private fun fixture():JsonObject {
        val file=generateSequence(File(System.getProperty("user.dir"))){it.parentFile}.map {File(it,"security-tests/fixtures/android-patient-booking-contract.json")}.first {it.isFile}
        return JsonParser.parseString(file.readText()).asJsonObject
    }
    private fun quote()=fixture().getAsJsonObject("preview").deepCopy().apply {addProperty("patientId","record-a");addProperty("estimateOnly",false);addProperty("id","replaced-by-test-quote");addProperty("amountMinor",50000);addProperty("expiresAt","2099-01-01T00:00:00Z")}
    @Test fun nativeRequestBodyMatchesSharedBackendContractWithoutInventedApproval() {
        val data=fixture();val source=data.getAsJsonObject("command")
        val command=PatientBooking.command("record-a","doctor-a","General Clinic","2030-01-07","09:00",30,"Synthetic native consultation request",quote(),source.text("requestId")!!)
        assertEquals(source,command);assertEquals("pending",command.text("status"));assertFalse(command.has("paymentStatus"));assertFalse(command.has("amountMinor"))
        val buffer=Buffer();WorkspaceDraft.body(command).writeTo(buffer);assertEquals(command,JsonParser.parseString(buffer.readUtf8()))
    }
    @Test fun feeRequiresTheCorrectDoctorClinicCurrencyMethodsAndExplicitSandboxMode() {
        val fee=fixture().getAsJsonObject("preview");assertEquals(fee,PatientBooking.fee(fee,"doctor-a","General Clinic"))
        listOf("mode" to "live","doctorId" to "another-doctor","clinicName" to "Another clinic","currency" to "USD").forEach {(key,value)->try {PatientBooking.fee(fee.deepCopy().apply {addProperty(key,value)},"doctor-a","General Clinic");fail("Wrong fee accepted")}catch(_:IOException){}}
        try {PatientBooking.fee(fee.deepCopy().apply {remove("checkoutAvailable")},"doctor-a","General Clinic");fail("Missing configuration flag")}catch(_:IOException){}
    }
    @Test fun expiredOrChangedQuoteCannotBecomeAnAcceptedRequest() {
        val fee=quote();fee.addProperty("expiresAt","2000-01-01T00:00:00Z")
        try {PatientBooking.fee(fee,"doctor-a","General Clinic",true);fail("Expired quote accepted")}catch(_:IOException){}
        val changed=quote().apply {addProperty("amountMinor",1)}
        try {PatientBooking.fee(changed,"doctor-a","General Clinic",true);fail("Changed amount accepted")}catch(_:IOException){}
        try {PatientBooking.integer(JsonParser.parseString("""{"amountMinor":50000.5}""").asJsonObject,"amountMinor");fail("Fractional minor amount accepted")}catch(_:IOException){}
    }
    @Test fun hostedCheckoutRejectsExternalHostsCredentialsFragmentsAndSchemes() {
        assertTrue(PatientBooking.checkoutUrl(fixture().text("checkoutUrl")!!))
        listOf("http://checkout.paymongo.com/a","https://checkout.paymongo.com.evil.test/a","https://user:secret@checkout.paymongo.com/a","intent://checkout.paymongo.com/a","javascript:alert(1)","https://checkout.paymongo.com:444/a","https://checkout.paymongo.com/a#return=paid","https://other.test/a").forEach {assertFalse(it,PatientBooking.checkoutUrl(it))}
    }
    @Test fun unpaidMutableBookingsBecomeRestrictedOnceCheckoutCreditOrTerminalStateIsAttached() {
        val row=JsonParser.parseString("""{"id":"a","patientId":"record-a","revision":1,"status":"pending","paymentVersion":1,"paymentStatus":"unpaid","reservationExpiresAt":"2099-01-01T00:00:00Z"}""").asJsonObject
        assertTrue(PatientBooking.mutable(row))
        for(status in listOf("completed","cancelled","declined","expired","payment_review","unknown"))assertFalse(PatientBooking.mutable(row.deepCopy().apply {addProperty("status",status)}))
        assertFalse(PatientBooking.mutable(row.deepCopy().apply {addProperty("checkoutAttemptId","saved-attempt")}))
        assertFalse(PatientBooking.mutable(row.deepCopy().apply {addProperty("paidCreditMinor",100)}))
        assertFalse(PatientBooking.mutable(row.deepCopy().apply {addProperty("paymentStatus","paid")}))
    }
    @Test fun returnOrReadyCheckoutCannotImplyPaymentAndAmbiguousAttemptsCannotStartAgain() {
        val row=fixture().getAsJsonObject("payment");assertEquals(row,PatientBooking.payment(row,"patient-booking-example"));assertTrue(PatientBooking.canCheckout(row));assertEquals("processing",row.text("paymentStatus"))
        listOf("creating","unconfirmed","expiring","expired","failed","paid","unknown").forEach {assertFalse(PatientBooking.canCheckout(row.deepCopy().apply {addProperty("attemptStatus",it)}))}
        assertTrue(PatientBooking.canCheckout(row.deepCopy().apply {addProperty("attemptStatus","unconfirmed");addProperty("checkoutRecoverable",true)}))
        assertFalse(PatientBooking.canCheckout(row.deepCopy().apply {addProperty("paymentStatus","paid")}))
        assertFalse(PatientBooking.canCheckout(row.deepCopy().apply {addProperty("status","pending")}))
    }
    @Test fun disabledOrExpiredCollectionStaysUnavailableAndMalformedReceiptsCannotBeSuccess() {
        val row=fixture().getAsJsonObject("payment")
        assertFalse(PatientBooking.canCheckout(row.deepCopy().apply {addProperty("checkoutAvailable",false)}))
        assertFalse(PatientBooking.canCheckout(row.deepCopy().apply {addProperty("paymentDueAt","2000-01-01T00:00:00Z")}))
        try {PatientBooking.appointment(JsonParser.parseString("""{"id":"a","patientId":"p","status":"pending"}""").asJsonObject);fail("Revision required")}catch(_:IOException){}
        try {PatientBooking.payment(row,"another-appointment");fail("Wrong payment receipt")}catch(_:IOException){}
    }
    @Test fun paymentAndRefundProvenanceSurviveWithoutBeingConvertedIntoFinancialActions() {
        val row=fixture().getAsJsonObject("payment").deepCopy()
        row.getAsJsonArray("paymentReferences").add(JsonParser.parseString("""{"reference":"pay_synthetic","amountMinor":50000,"currency":"PHP","verifiedAt":"2026-10-28T12:00:00Z","refundedMinor":10000}"""))
        row.getAsJsonArray("refunds").add(JsonParser.parseString("""{"id":"refund-a","state":"pending","amountMinor":10000,"kind":"patient_cancellation"}"""))
        val checked=PatientBooking.payment(row,"patient-booking-example")
        assertEquals(row.getAsJsonArray("refunds"),checked.getAsJsonArray("refunds"));assertEquals("pay_synthetic",checked.getAsJsonArray("paymentReferences")[0].asJsonObject.text("reference"))
    }
}
