package com.example.ehrnexus.data.model

import com.google.gson.*
import java.security.MessageDigest

object PatientRecords {
    val sections=listOf("Orders","Diagnoses","Visits","Medications","Documents","Requests")
    val requestTypes=listOf("Medical Certificate","Lab Report","Referral Letter","Medical Records")
    const val maxUploadBytes=15*1024*1024
    fun digest(bytes:ByteArray)=MessageDigest.getInstance("SHA-256").digest(bytes).joinToString(""){"%02x".format(it)}
    fun requestId(owner:String,key:String)="submission-"+digest("$owner:$key".toByteArray(Charsets.UTF_8))
    fun diagnosis(row:JsonObject):String? = if(row.text("status")?.trim()?.lowercase()=="finalized")
        row.text("finalDiagnosis")?.takeIf {clinicalText(JsonPrimitive(it)).isNotBlank()}
        else null
    fun visitGroup(row:JsonObject)=row.text("consultationId")?.takeIf {it.isNotBlank()}?.let {"Visit $it"}?:"Independent order ${row.recordId()} (no linked visit)"
    fun visibleOrder(row:JsonObject)=row.text("status")?.trim()?.lowercase() !in listOf("draft","unsigned")
    fun medicationStatus(row:JsonObject)=row.text("status")?.trim()?.lowercase()?.takeIf {it in listOf("active","completed","discontinued")}?:"unknown"
    fun medicationMatches(row:JsonObject,filter:String)=when(filter){"All"->true;"Past"->medicationStatus(row) in listOf("completed","discontinued");else->medicationStatus(row)==filter.lowercase()}
    fun matches(row:JsonObject,search:String)=search.isBlank() || clinicalText(row).contains(search.trim(),ignoreCase=true)
    fun extension(name:String)=name.substringAfterLast('.',"").lowercase().also {require(it in listOf("pdf","png","jpg","jpeg","jfif","webp","bmp"))}
    fun validateUpload(header:ByteArray,extension:String,size:Long) {
        require(size in 1..maxUploadBytes.toLong())
        val mime=ProtectedDocument.mime(header)
        require(mime==when(extension){"pdf"->"application/pdf";"png"->"image/png";"webp"->"image/webp";"bmp"->"image/bmp";"jpg","jpeg","jfif"->"image/jpeg";else->"unsupported"})
    }
    fun request(type:String,reason:String,key:String)=JsonObject().apply {
        require(type in requestTypes && reason.trim().isNotEmpty() && reason.length<=3000)
        require(key.matches(Regex("[A-Za-z0-9_-]{8,128}")))
        addProperty("type",type);addProperty("reason",reason.trim());addProperty("idempotencyKey",key)
    }
}
