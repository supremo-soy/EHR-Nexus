package com.example.ehrnexus.ui.state

import androidx.compose.runtime.*
import com.example.ehrnexus.data.api.*
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.*
import com.google.gson.*
import java.io.IOException
import java.util.UUID

class ClinicStaffState(store:SessionManager,api:EhrApiService):DoctorOwnedState(store,api) {
    var staff by mutableStateOf<List<JsonObject>>(emptyList());private set
    var invitations by mutableStateOf<List<JsonObject>>(emptyList());private set
    var clinics by mutableStateOf<List<String>>(emptyList());private set
    var emailConfigured by mutableStateOf(false);private set
    var ready by mutableStateOf(false);private set
    var first by mutableStateOf("");var middle by mutableStateOf("");var last by mutableStateOf("");var email by mutableStateOf("");var clinic by mutableStateOf("")
    var pending by mutableStateOf<JsonObject?>(null);private set
    var observed by mutableStateOf<JsonObject?>(null);private set
    var rejected by mutableStateOf(false);private set
    val editable get()=ready && current() && !busy && pending==null
    fun load()=act {
        ready=false;observed=null;pending=store.readDoctorOperation("clinic-invitation")
        val roster=api.getClinicStaff().requiredBody();guard();require(roster.text("status")=="success")
        val rows=roster.getAsJsonArray("data")?:throw IOException();require(rows.size()<=1000)
        val invitationBody=api.getClinicInvitations().requiredBody();guard();require(invitationBody.text("status")=="success")
        val entries=invitationBody.getAsJsonArray("data")?:throw IOException();require(entries.size()<=1000)
        val ownClinics=invitationBody.getAsJsonArray("clinics")?.map {require(it.isJsonPrimitive && it.asJsonPrimitive.isString);it.asString}?:throw IOException()
        require(ownClinics.isNotEmpty() && ownClinics.all {it.isNotBlank()})
        staff=rows.map {it.asJsonObject.also {row->require(row.recordId()!=null)}}
        invitations=entries.map {ClinicManagement.invitationRow(it.asJsonObject)}
        clinics=ownClinics.distinct();if(clinic !in clinics)clinic=clinics.first()
        require(invitationBody["emailConfigured"]?.let {it.isJsonPrimitive && it.asJsonPrimitive.isBoolean}==true)
        emailConfigured=ClinicManagement.flag(invitationBody,"emailConfigured");ready=true;reviewRequired=false
        message=if(pending!=null)"An exact invitation command is retained. Check its current state before retrying." else if(!emailConfigured)"Invitation email is not configured. The existing staff roster remains available." else null
    }
    private fun retain(value:JsonObject){guard();store.saveDoctorOperation("clinic-invitation",value);pending=value}
    private fun clear(){store.saveDoctorOperation("clinic-invitation",null);pending=null;rejected=false}
    fun invite()=act {
        require(ready && emailConfigured)
        if(pending==null){val body=ClinicManagement.invitation(first,middle,last,email,clinic,clinics,UUID.randomUUID().toString());retain(JsonObject().apply {addProperty("kind","create");addProperty("id",ClinicManagement.invitationId(identity.ownerId,requireNotNull(body.text("idempotencyKey"))));add("body",body)})}
        send()
    }
    fun action(row:JsonObject,action:String)=act {
        require(ready && pending==null && action in listOf("resend","revoke"))
        require(ClinicManagement.flag(row,if(action=="resend")"canResend" else "canRevoke"))
        if(action=="resend")require(emailConfigured)
        retain(JsonObject().apply {addProperty("kind",action);addProperty("id",requireNotNull(row.recordId()));add("body",JsonObject().apply {addProperty("action",action);addProperty("expectedRevision",ClinicManagement.revision(row))})})
        send()
    }
    private suspend fun send() {
        val command=requireNotNull(pending);rejected=false;observed=null
        try {
            val body=if(command.text("kind")=="create")api.inviteClinicStaff(WorkspaceDraft.body(command.getAsJsonObject("body"))) else api.manageClinicInvitation(requireNotNull(command.text("id")),WorkspaceDraft.body(command.getAsJsonObject("body")))
            val response=body.requiredBody();guard();require(response.text("status")=="success")
            val row=ClinicManagement.invitationRow(response.getAsJsonObject("data")?:throw IOException());require(row.recordId()==command.text("id"))
            invitations=(invitations.filter {it.recordId()!=row.recordId()}+row);observed=row;clear()
            if(command.text("kind")=="create"){first="";middle="";last="";email=""}
            message="Server invitation state: ${row.text("state")}; email: ${row.text("deliveryState")?:"unconfirmed"}. This does not confirm account activation or recipient delivery. Refresh the roster for current access."
        }catch(e:SafeApiException){rejected=e.status in setOf(400,403,409,422,428,429);throw e}
    }
    fun retry()=act {require(ready && pending!=null);send()}
    fun check()=act {
        val command=requireNotNull(pending);val response=api.getClinicInvitation(requireNotNull(command.text("id")));guard()
        if(response.code()==404){observed=null;message="No reserved invitation is confirmed for this exact command. Retain it and retry unchanged; absence does not prove that delivery or account preparation never started.";return@act}
        val body=response.requiredBody();require(body.text("status")=="success")
        val row=ClinicManagement.invitationRow(body.getAsJsonObject("data")?:throw IOException());require(row.recordId()==command.text("id"));observed=row
        if(command.text("kind")=="create") {invitations=invitations.filter {it.recordId()!=row.recordId()}+row;clear();message="Reserved invitation recovered. Review its actual state and email outcome; no mail was resent."}
        else message="Current invitation loaded. Review its revision/state before retrying or acknowledging a changed result. No email was sent by this check."
    }
    fun acknowledgeChanged()=act {
        val command=requireNotNull(pending);val current=api.getClinicInvitation(requireNotNull(command.text("id"))).requiredBody().getAsJsonObject("data")?:throw IOException();guard()
        require(command.text("kind")!="create" && ClinicManagement.revision(current)!=command.getAsJsonObject("body")["expectedRevision"].asInt)
        observed=ClinicManagement.invitationRow(current);invitations=invitations.filter {it.recordId()!=current.recordId()}+current;clear();message="Changed server state acknowledged. Review it before issuing any new action; prior mail delivery is not inferred."
    }
    fun releaseRejected()=act {
        require(rejected && pending?.text("kind")=="create")
        val response=api.getClinicInvitation(requireNotNull(pending?.text("id")));guard();require(response.code()==404)
        clear();message="Known rejected request released after checking its exact reference. Review details before a new invitation."
    }
    fun pause(){cancelReadAction()}
    override fun onCleared(){staff=emptyList();invitations=emptyList();pending=null;observed=null;first="";middle="";last="";email=""}
}
