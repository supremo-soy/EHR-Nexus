package com.example.ehrnexus.ui.state

import androidx.compose.runtime.*
import com.example.ehrnexus.data.api.*
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.*
import com.google.gson.JsonObject
import java.io.IOException
import java.util.UUID

class SignedClinicalState(store:SessionManager,api:EhrApiService,private val id:String):DoctorOwnedState(store,api) {
    var record by mutableStateOf<JsonObject?>(null);private set
    var text by mutableStateOf("")
    var pending by mutableStateOf<JsonObject?>(null);private set
    var blocked by mutableStateOf(false);private set
    var rejected by mutableStateOf(false);private set
    private val storageKey="addendum/$id"
    private suspend fun read() {
        val result=api.getSignedRecordRaw(id).requiredBody();guard()
        if(result.getAsJsonObject("consultation")?.recordId()!=id)throw IOException()
        record=result
    }
    fun load()=act {
        read()
        try {pending=store.readPendingCompletion(storageKey);pending?.text("text")?.let {text=it}}
        catch(_:Exception){blocked=true;throw IOException()}
    }
    fun append()=act {
        require(!blocked)
        val signed=record?.getAsJsonObject("consultation")?:throw IOException()
        require(signed.text("status")=="Finalized" && signed.text("doctorId")==identity.ownerId)
        if(pending==null){
            require(text.trim().length in 1..20000)
            val retained=JsonObject().apply {addProperty("text",text.trim());addProperty("idempotencyKey",UUID.randomUUID().toString())}
            store.savePendingCompletion(storageKey,retained);pending=retained
        }
        val command=requireNotNull(pending)
        rejected=false
        val response=try {api.appendSignedAddendum(id,mapOf("text" to requireNotNull(command.text("text")),"idempotencyKey" to requireNotNull(command.text("idempotencyKey")))).requiredBody()}
            catch(e:SafeApiException){rejected=e.status in setOf(400,401,403,404,422,428,429);throw e}
        guard()
        val savedId=response.text("id")?:throw IOException();if(response.text("status")!="success")throw IOException()
        read()
        val found=record?.getAsJsonObject("consultation")?.getAsJsonArray("addenda")?.singleOrNull {it.isJsonObject && it.asJsonObject.recordId()==savedId}?.asJsonObject
        if(found?.text("text")!=command.text("text") || found?.text("authorId")!=identity.ownerId)throw IOException()
        store.savePendingCompletion(storageKey,null);pending=null;text="";message="Signed addendum confirmed. Original SOAP and prescriptions are unchanged."
    }
    fun reviseRejected()=act {require(rejected && pending!=null);store.savePendingCompletion(storageKey,null);pending=null;rejected=false;message="Rejected request released. Review the text before signing again."}
    override fun onCleared(){record=null;text="";pending=null}
}

class ClinicalOrderState(store:SessionManager,api:EhrApiService,private val id:String):DoctorOwnedState(store,api) {
    var order by mutableStateOf<JsonObject?>(null);private set
    private suspend fun read():JsonObject {
        val value=api.getOrderDetail(id).requiredBody().getAsJsonObject("order")?:throw IOException();guard()
        if(value.recordId()!=id || value["revision"]?.asInt?.let {it>=0}!=true)throw IOException()
        order=value;return value
    }
    val mayChange get()=order?.let {row->row.text("type")?.lowercase() !in listOf("prescription","medication") && row.text("status")?.lowercase() in listOf("pending","processing") && row.text("resultId").isNullOrBlank() && row.text("resultUrl").isNullOrBlank()}==true
    fun load()=act {read();reviewRequired=false}
    fun status(next:String)=act(true) {
        require(mayChange && next in listOf("cancelled","processing"))
        val revision=requireNotNull(order)["revision"].asInt
        val result=api.updateOrderState(id,mapOf("status" to next,"expectedRevision" to revision)).requiredBody();guard()
        if(result.text("status")!="success")throw IOException()
        val latest=read();if(latest.text("status")!=next || latest["revision"].asInt!=revision+1)throw IOException()
        message="Order status confirmed."
    }
    fun generate()=act(true) {
        val row=read();require(row.text("type")?.equals("Prescription",true)==true && row.text("documentStatus") in listOf("pending","failed"))
        api.generateOrderDocument(id).requiredBody();guard();val latest=read()
        message=when(latest.text("documentStatus")){"ready"->"Signed document is ready.";"requires-review"->"The frozen prescription needs clinician review and correction/reissue. Retrying cannot repair signed content.";else->"Document generation is not yet confirmed ready. Reload its status."}
    }
    override fun onCleared(){order=null}
}
