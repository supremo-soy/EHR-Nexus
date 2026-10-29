package com.example.ehrnexus.data.model

import com.google.gson.*
import java.io.IOException
import java.security.MessageDigest

object ClinicManagement {
    private fun hash(value:String)=MessageDigest.getInstance("SHA-256").digest(value.toByteArray(Charsets.UTF_8)).joinToString(""){"%02x".format(it)}
    private fun quoted(value:String)="\""+buildString {value.forEach {char->append(when(char){'"'->"\\\"";'\\'->"\\\\";'\b'->"\\b";'\u000c'->"\\f";'\n'->"\\n";'\r'->"\\r";'\t'->"\\t";else->if(char.code !in 32..126)"\\u%04x".format(char.code) else char.toString()})}}+"\""
    // Match Python's ensure_ascii=True JSON exactly, including Unicode UID characters.
    fun invitationId(owner:String,key:String)=hash("[${quoted(owner)}, ${quoted(key)}]")
    fun invitation(first:String,middle:String,last:String,email:String,clinic:String,clinics:List<String>,key:String):JsonObject {
        require(listOf(first,last).all {AccountInput.text(it,150,true)} && AccountInput.text(middle,150))
        require(AccountInput.email(email) && clinic in clinics && key.matches(Regex("[A-Za-z0-9_-]{16,128}")))
        return JsonObject().apply {addProperty("f_name",first.trim());addProperty("m_name",middle.trim());addProperty("l_name",last.trim());addProperty("email",email.trim().lowercase());addProperty("clinic",clinic);addProperty("idempotencyKey",key)}
    }
    fun revision(row:JsonObject):Int {
        val value=row.get("revision")?:throw IOException()
        if(!value.isJsonPrimitive || !value.asJsonPrimitive.isNumber || !value.asString.matches(Regex("0|[1-9][0-9]*")))throw IOException()
        return value.asString.toIntOrNull()?:throw IOException()
    }
    fun flag(row:JsonObject,key:String)=row[key]?.let {it.isJsonPrimitive && it.asJsonPrimitive.isBoolean && it.asBoolean}==true
    fun invitationRow(row:JsonObject):JsonObject {
        require(row.recordId()?.matches(Regex("[a-f0-9]{64}"))==true);revision(row)
        require(!row.text("state").isNullOrBlank() && !row.text("expiresAt").isNullOrBlank())
        return row
    }
    fun reviewBody(row:JsonObject,action:String,reason:String=""):JsonObject {
        require(action in listOf("approve","return","decline","finalize") && row.text("status")=="Awaiting Doctor Approval")
        val digest=row.text("draftDigest")
        require(action in listOf("return","decline") || digest?.matches(Regex("[a-f0-9]{64}"))==true)
        require(reason.length<=3000 && (action !in listOf("return","decline") || reason.trim().isNotEmpty()))
        return JsonObject().apply {addProperty("expectedRevision",revision(row));if(digest?.matches(Regex("[a-f0-9]{64}"))==true)addProperty("expectedDraftDigest",digest);if(action!="finalize"){addProperty("action",action);addProperty("reason",reason.trim())}}
    }
}
