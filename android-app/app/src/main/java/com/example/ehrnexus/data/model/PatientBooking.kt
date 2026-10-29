package com.example.ehrnexus.data.model

import com.google.gson.*
import java.io.IOException
import java.net.URI
import java.time.Instant
import java.text.NumberFormat
import java.util.Locale

object PatientBooking {
    fun command(patient:String,doctor:String,clinic:String,date:String,time:String,duration:Int,reason:String,quote:JsonObject,key:String):JsonObject {
        fee(quote,doctor,clinic,true);require(quote.text("patientId")==patient && DoctorBookingPolicy.date(date) && date>=quote.text("clinicDate").orEmpty() && duration in 5..240 && key.matches(Regex("[A-Za-z0-9_-]{8,160}")))
        return JsonObject().apply {addProperty("patientId",patient);addProperty("doctorId",doctor);addProperty("clinicName",clinic);addProperty("date",date);addProperty("time",time);addProperty("durationMinutes",duration);addProperty("timezone","Asia/Manila");addProperty("type","Consultation");addProperty("status","pending");addProperty("reason",reason.trim());addProperty("quoteId",quote.recordId());addProperty("acceptedPolicyVersion",quote.text("policyVersion"));addProperty("requestId",key)}
    }
    fun integer(row:JsonObject,key:String,min:Long=0,max:Long=9007199254740991L):Long {
        val item=row[key]?:throw IOException()
        if(!item.isJsonPrimitive || !item.asJsonPrimitive.isNumber || !item.toString().matches(Regex("[0-9]+")))throw IOException()
        return item.asLong.also {if(it !in min..max)throw IOException()}
    }
    fun flag(row:JsonObject,key:String):Boolean {
        val value=row[key]?:throw IOException();if(!value.isJsonPrimitive || !value.asJsonPrimitive.isBoolean)throw IOException();return value.asBoolean
    }
    fun fee(row:JsonObject,doctor:String,clinic:String,quote:Boolean=false):JsonObject {
        val service=row["service"]?.takeIf {it.isJsonObject}?.asJsonObject?:throw IOException()
        if(row.text("mode")!="sandbox" || !flag(row,"demo") || flag(row,"estimateOnly")==quote || row.text("doctorId")!=doctor || row.text("clinicName")!=clinic || row.text("currency")!="PHP" || row.text("policyVersion").isNullOrBlank() || row.text("paymentDue")!="after_clinic_approval" || service.text("id")!="consultation" || service.text("appointmentType")!="Consultation")throw IOException()
        integer(service,"amountMinor",2000,10000000)
        listOf("paymentDeadlineHours","cancellationNoticeDays","refundPercent","noShowRefundPercent").forEach {integer(row,it,0,if(it.endsWith("Percent"))100 else 100000)}
        val methods=row["methods"]?.takeIf {it.isJsonArray}?.asJsonArray?:throw IOException()
        if(methods.map {it.takeIf {it.isJsonObject}?.asJsonObject?.text("id")}!=listOf("gcash","paymaya","card"))throw IOException()
        flag(row,"checkoutAvailable")
        if(quote){if(row.recordId()==null || integer(row,"amountMinor")!=integer(service,"amountMinor") || !future(row.text("expiresAt")))throw IOException()}
        if(!DoctorBookingPolicy.date(row.text("clinicDate").orEmpty()))throw IOException()
        return row
    }
    fun future(value:String?)=runCatching {Instant.parse(value).isAfter(Instant.now())}.getOrDefault(false)
    fun appointment(row:JsonObject,id:String?=null):JsonObject {
        if(row.recordId()==null || id!=null && row.recordId()!=id || row.text("patientId").isNullOrBlank() || row.text("status").isNullOrBlank())throw IOException()
        integer(row,"revision",0,Int.MAX_VALUE.toLong());return row
    }
    fun payment(row:JsonObject,id:String):JsonObject {
        if(row.text("appointmentId")!=id || row.text("mode")!="sandbox" || row.text("status").isNullOrBlank() || row.text("paymentStatus").isNullOrBlank())throw IOException()
        flag(row,"checkoutAvailable");flag(row,"checkoutRecoverable");flag(row,"changeRequiresAcceptance")
        listOf("paymentReferences","refunds").forEach {if(row[it]?.isJsonArray!=true)throw IOException()}
        listOf("totalPaidMinor","refundedMinor","pendingRefundMinor","remainingCreditMinor","amountDueMinor","creditReturnMinor").forEach {integer(row,it)}
        row["feeQuote"]?.takeUnless {it.isJsonNull}?.let {item->
            if(!item.isJsonObject || item.asJsonObject.text("currency")!="PHP" || item.asJsonObject.text("policyVersion").isNullOrBlank())throw IOException()
            integer(item.asJsonObject,"amountMinor",1)
        }
        return row
    }
    fun canCheckout(row:JsonObject):Boolean=runCatching {
        val fee=row.getAsJsonObject("feeQuote")?:return false
        row.text("mode")=="sandbox" && flag(row,"checkoutAvailable") && row.text("status")=="awaiting_payment" && row.text("paymentStatus")!="paid" && future(row.text("paymentDueAt")) && fee.text("currency")=="PHP" && integer(fee,"amountMinor",1)>0 && integer(row,"amountDueMinor",1)>0 &&
            (row.text("attemptStatus") in listOf(null,"ready") || row.text("attemptStatus")=="unconfirmed" && flag(row,"checkoutRecoverable"))
    }.getOrDefault(false)
    fun mutable(row:JsonObject)=runCatching {
        appointment(row);row.text("status") in listOf("pending","awaiting_payment","confirmed","approved") &&
            !(row["paymentVersion"]?.asInt==1 && (!row.text("checkoutAttemptId").isNullOrBlank() || row.text("paymentStatus")=="paid" || (row["paidCreditMinor"]?.asLong?:0)>0 || !future(row.text("reservationExpiresAt"))))
    }.getOrDefault(false)
    fun checkoutUrl(value:String):Boolean=runCatching {val uri=URI(value);uri.scheme=="https" && uri.host=="checkout.paymongo.com" && uri.rawUserInfo==null && uri.port in listOf(-1,443) && uri.rawFragment==null && !uri.rawPath.isNullOrBlank() && value.none {it.code<33 || it.code==127}}.getOrDefault(false)
    fun money(value:Long)=NumberFormat.getCurrencyInstance(Locale.forLanguageTag("en-PH")).format(value/100.0)
}
