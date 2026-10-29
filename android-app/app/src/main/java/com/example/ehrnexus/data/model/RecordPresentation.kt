package com.example.ehrnexus.data.model

import com.google.gson.*

/** Presentation-only copy. Never pass this filtered tree back to a save/sign/API operation. */
object RecordPresentation {
    private val hidden=setOf("id","ids","uid","uids","firebaseid","firebaseuid","patientid","doctorid","orderid","orderids","consultationid","appointmentid","taskid","findingid","predictionid","reviewid","sourceorderid","resultid","replacesid","replacedby","followupid","inputfingerprint","contexthash","noteshash","sourcechecksum","sourcefilename","storagepath","fileurl","documenturl","pdfurl")
    private val actors=setOf("createdby","updatedby","reviewedby","verifiedby","finalizedby","reconciledby","requestedby")
    private fun normalized(key:String)=key.filter {it.isLetterOrDigit()}.lowercase()
    fun hiddenKey(key:String):Boolean {
        val words=key.replace(Regex("([a-z0-9])([A-Z])"),"$1 $2").lowercase().split(Regex("[^a-z0-9]+"))
        return normalized(key) in hidden || words.lastOrNull() in setOf("id","ids","uid","uids")
    }
    fun visible(key:String,value:JsonElement):Boolean {
        // Human prescription numbers are useful; raw database prescription IDs are not.
        if(normalized(key)=="prescriptionid")return value.isJsonPrimitive && value.asJsonPrimitive.isString && value.asString.startsWith("RX-")
        if(hiddenKey(key))return false
        if(normalized(key) in actors && value.isJsonPrimitive && value.asJsonPrimitive.isString && value.asString.matches(Regex("[A-Za-z0-9_-]{20,128}")))return false
        return true
    }
    fun copy(value:JsonElement?):JsonElement = when {
        value==null || value.isJsonNull->JsonNull.INSTANCE
        value.isJsonObject->JsonObject().apply {value.asJsonObject.entrySet().forEach {(key,child)->if(visible(key,child))add(key,copy(child))}}
        value.isJsonArray->JsonArray().apply {value.asJsonArray.forEach {add(copy(it))}}
        else->value.deepCopy()
    }
}
fun recordDisplayText(value:JsonElement?)=clinicalText(RecordPresentation.copy(value))
