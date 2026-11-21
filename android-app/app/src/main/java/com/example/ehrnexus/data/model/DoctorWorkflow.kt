package com.example.ehrnexus.data.model

import com.google.gson.JsonElement
import com.google.gson.JsonObject
import java.io.IOException
import java.security.MessageDigest
import java.time.LocalDate

// Null-safe readers: server rows may store null or a different JSON type for optional fields.
fun JsonObject.obj(key: String): JsonObject? = get(key)?.takeIf { it.isJsonObject }?.asJsonObject
fun JsonObject.arr(key: String): com.google.gson.JsonArray? = get(key)?.takeIf { it.isJsonArray }?.asJsonArray
fun JsonObject.num(key: String): Number? = get(key)?.takeIf { it.isJsonPrimitive && it.asJsonPrimitive.isNumber }?.asNumber
fun JsonObject.flag(key: String): Boolean = get(key)?.takeIf { it.isJsonPrimitive && it.asJsonPrimitive.isBoolean }?.asBoolean == true
fun JsonObject.text(key: String): String? = get(key)?.takeIf {it.isJsonPrimitive && it.asJsonPrimitive.isString}?.asString
fun JsonObject.recordId(): String? = text("id")?.takeIf {it.isNotBlank() && it==it.trim() && '/' !in it && it !in listOf(".","..") && it.toByteArray(Charsets.UTF_8).size<=1500 && !(it.startsWith("__") && it.endsWith("__"))}
fun bookingCommandId(owner: String,key: String) = "doctor-booking-"+MessageDigest.getInstance("SHA-256").digest("$owner:$key".toByteArray()).joinToString(""){"%02x".format(it)}
data class DoctorBookingCommand(val patientId: String,val doctorId: String,val date: String,val time: String,
    val clinicName: String,val durationMinutes: Int,val reason: String,val idempotencyKey: String,
    val type: String = "Consultation",val status: String = "pending",val timezone: String = "Asia/Manila")
data class BookingSaved(val status: String?,val appointment: Appointment?) {
    fun checked(): Appointment {
        val row=appointment ?: throw IOException("Incomplete booking response")
        if(status!="success" || row.id.isNullOrBlank() || row.patientId.isNullOrBlank() || row.status.isNullOrBlank() || row.revision==null || row.revision<0)throw IOException("Invalid booking response")
        return row
    }
}
data class BookingDoctor(val id: String?,val name: String?,val clinic: String?,val affiliations: List<Affiliation>?,val specialty: String? = null) {
    fun clinics(): List<String> = affiliations.orEmpty().map {it.name}.filter {!it.isNullOrBlank()}.distinct().ifEmpty {listOf(clinic?.takeIf {it.isNotBlank()}?:"General Clinic")}
}
data class BookingDoctors(val status: String?,val data: List<BookingDoctor>?)
data class BookingSlots(val status: String?,val slots: List<String>?) {
    fun checked(): List<String> {
        val time=Regex("(?:(?:[1-9]|1[0-2]):[0-5][0-9] (?:AM|PM)|(?:[01][0-9]|2[0-3]):[0-5][0-9])")
        if(status!="success" || slots==null || slots.size>300 || slots.any {!it.matches(time)} || slots.distinct().size!=slots.size)throw IOException("Invalid availability")
        return slots
    }
}
object DoctorBookingPolicy {
    fun closed(row: Appointment) = row.status?.lowercase() in setOf("completed","cancelled","canceled","declined","expired","payment_review")
    fun financial(row: Appointment) = row.paymentVersion==1 && (!row.checkoutAttemptId.isNullOrBlank() || row.paymentStatus=="paid" || (row.paidCreditMinor?:0)>0)
    fun changeAllowed(row: Appointment) = row.revision!=null && !row.status.isNullOrBlank() && !closed(row) && !financial(row)
    fun preview(row: Appointment,action: String) = when {
        closed(row) -> "This booking is closed. Create a new booking if needed."
        financial(row) && action!="confirm" -> "A checkout or payment is attached. Clinic payment reconciliation is required; cancellation and rescheduling are not available here."
        row.paymentVersion==1 && action=="confirm" -> "Approval does not verify payment. The server may keep this booking awaiting payment until provider confirmation."
        else -> "The server checks the current revision, availability and booking policy before applying this change."
    }
    fun date(value: String) = runCatching {LocalDate.parse(value).toString()==value}.getOrDefault(false)
}
fun appointmentClinicDate(value:Any?):String? = runCatching {
    val zone=java.time.ZoneId.of("Asia/Manila")
    when(value){
        is Map<*,*> -> ((value["_seconds"]?:value["seconds"]) as? Number)?.takeIf {it.toDouble().isFinite()}?.toLong()?.let {java.time.Instant.ofEpochSecond(it).atZone(zone).toLocalDate().toString()}
        is String -> if(DoctorBookingPolicy.date(value))value else {
            runCatching {java.time.Instant.parse(value).atZone(zone).toLocalDate().toString()}.getOrNull() ?:
            runCatching {java.time.ZonedDateTime.parse(value,java.time.format.DateTimeFormatter.RFC_1123_DATE_TIME).withZoneSameInstant(zone).toLocalDate().toString()}.getOrNull() ?:
            listOf("MMMM d, yyyy","MMM d, yyyy").firstNotNullOfOrNull {pattern->runCatching {LocalDate.parse(value,java.time.format.DateTimeFormatter.ofPattern(pattern,java.util.Locale.ENGLISH)).toString()}.getOrNull()}
        }
        else -> null
    }
}.getOrNull()
fun clinicalText(value: JsonElement?): String = when {
    value==null || value.isJsonNull -> "Not recorded"
    value.isJsonArray -> if(value.asJsonArray.size()==0)"No entries recorded" else value.asJsonArray.joinToString("\n"){clinicalText(it)}
    value.isJsonObject -> value.asJsonObject.entrySet().joinToString("\n"){(key,item)->"${key.replace(Regex("([a-z])([A-Z])"),"$1 $2")}: ${clinicalText(item)}"}
    value.asJsonPrimitive.isBoolean -> if(value.asBoolean)"Yes" else "No"
    else -> value.asString.replace(Regex("(?i)</(?:p|div|li|h[1-6]|tr)>|<br\\s*/?>"),"\n").replace(Regex("<[^>]*>"),"")
        .replace("&nbsp;"," ").replace("&lt;","<").replace("&gt;",">").replace("&quot;","\"").replace("&#39;","'").replace("&amp;","&").trim()
        .let {if(it.length>30000)it.take(30000)+"\n[Display limited to 30,000 characters; review the original document for the remaining text.]" else it}
}
