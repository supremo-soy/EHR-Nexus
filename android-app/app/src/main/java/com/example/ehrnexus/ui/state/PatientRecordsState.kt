package com.example.ehrnexus.ui.state

import androidx.compose.runtime.*
import androidx.lifecycle.viewModelScope
import com.example.ehrnexus.data.api.*
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.*
import com.google.gson.*
import kotlinx.coroutines.*
import java.io.IOException
import java.util.UUID

class PatientRecordsState(store:SessionManager,api:EhrApiService,val section:String):PatientOwnedState(store,api) {
    var search by mutableStateOf("");var filter by mutableStateOf("All");var yearFilter by mutableStateOf("All")
    var consultations by mutableStateOf<List<JsonObject>>(emptyList()); private set
    val pager=ScopedPager<JsonObject>(identity.copy(filter=section),{it.recordId()}) {_,cursor->
        guard()
        val response=when(section){
            "Orders"->api.getPatientOrderPage(cursor)
            "Visits","Diagnoses"->api.getChartVisits(identity.ownerId,cursor=cursor)
            "Medications"->api.getPatientMedicationPage(identity.ownerId,cursor)
            "Documents"->api.getDiagnosticPage(cursor=cursor)
            "Requests"->api.getPatientRequests(cursor)
            else->throw IOException()
        }.requiredBody().checkedPage();guard();response
    }
    private var job:Job?=null
    private fun loadLinkedConsultations() {
        if (section == "Orders" && current()) {
            viewModelScope.launch {
                try {
                    val visitsRes = api.getChartVisits(identity.ownerId)
                    if (visitsRes.isSuccessful) {
                        consultations = visitsRes.body()?.items ?: emptyList()
                    }
                } catch (_: Exception) {
                    // Silently retain empty if visits fail; orders still display independently
                }
            }
        }
    }
    fun more(){if(current() && job?.isActive!=true)job=viewModelScope.launch {pager.loadNext()}}
    fun refresh(){pause();pager.reset(identity.copy(filter=section));more();loadLinkedConsultations()}
    fun start(){if(!pager.pages.value.started){more();loadLinkedConsultations()}}
    fun pause(){job?.cancel();pager.cancelRead()}
    var detail by mutableStateOf<JsonObject?>(null);private set
    var detailKind by mutableStateOf("");private set
    fun open(kind:String,id:String)=act {
        detail=null;detailKind=kind
        val body=when(kind){"Orders"->api.getOrderDetail(id);"Documents"->api.getDocumentDetail(id);"Requests"->api.getPatientRequest(id);else->api.getPatientSignedVisit(id)}.requiredBody();guard()
        val key=when(kind){"Orders"->"order";"Documents"->"lab";"Requests"->"request";else->"consultation"}
        require(body.getAsJsonObject(key)?.recordId()==id);detail=body
    }
    fun close(){if(!busy)detail=null}
    override fun onCleared(){pause();pager.clear();detail=null;consultations=emptyList();search="";filter="All";yearFilter="All"}
}

class PatientRecordRequestState(store:SessionManager,api:EhrApiService,val initialType:String="Medical Certificate"):PatientOwnedState(store,api) {
    var type by mutableStateOf(initialType);var reason by mutableStateOf("")
    var pending by mutableStateOf<JsonObject?>(null);private set
    var saved by mutableStateOf<JsonObject?>(null);private set
    var ready by mutableStateOf(false);private set
    fun load()=act {pending=store.readPatientOperation("record-request");guard();if(pending!=null)saved=null;ready=true}
    fun check()=act {
        val command=requireNotNull(pending)
        val response=api.getPatientRequest(PatientRecords.requestId(identity.ownerId,requireNotNull(command.text("idempotencyKey"))))
        guard()
        if(response.code()==404){message="No saved request is confirmed. Retain this exact request and retry unchanged if needed.";return@act}
        confirm(response.requiredBody())
    }
    private fun confirm(body:JsonObject) {
        val row=body.getAsJsonObject("request")?:throw IOException()
        require(row.recordId()==PatientRecords.requestId(identity.ownerId,requireNotNull(pending?.text("idempotencyKey"))))
        guard();store.savePatientOperation("record-request",null);pending=null;saved=row
        message="Request confirmed. The clinic prepares, approves and releases documents; sending a request does not release a document."
    }
    fun submit()=act {
        require(ready && saved==null)
        if(pending==null){val command=PatientRecords.request(type,reason,UUID.randomUUID().toString());store.savePatientOperation("record-request",command);pending=command}
        val body=api.createPatientRecordRequest(WorkspaceDraft.body(requireNotNull(pending))).requiredBody();guard();confirm(body)
    }
    fun another(newType:String="Medical Certificate")=act {require(saved!=null && store.readPatientOperation("record-request")==null);saved=null;reason="";type=newType}
    override fun onCleared(){reason="";pending=null;saved=null}
}
