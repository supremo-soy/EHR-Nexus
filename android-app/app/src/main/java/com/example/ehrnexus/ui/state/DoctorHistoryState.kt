package com.example.ehrnexus.ui.state

import androidx.compose.runtime.*
import androidx.lifecycle.viewModelScope
import com.example.ehrnexus.data.api.*
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.*
import com.google.gson.JsonObject
import kotlinx.coroutines.*
import java.io.IOException

class DoctorHistoryState(store:SessionManager,api:EhrApiService):DoctorOwnedState(store,api) {
    var start by mutableStateOf("");var end by mutableStateOf("")
    var detail by mutableStateOf<JsonObject?>(null);private set
    private var initialized=false;private var read:Job?=null
    val pager=ScopedPager<JsonObject>(identity.copy(filter="[\"\",\"\"]"),{it.recordId()}) {scope,cursor ->
        val range=com.google.gson.Gson().fromJson(scope.filter,Array<String>::class.java)
        api.getDoctorHistoryRaw(range[0].takeIf{it.isNotBlank()},range[1].takeIf{it.isNotBlank()},cursor).requiredBody().checkedPage()
    }
    fun validRange()=(start.isBlank() || DoctorBookingPolicy.date(start)) && (end.isBlank() || DoctorBookingPolicy.date(end)) && (start.isBlank() || end.isBlank() || start<=end)
    fun start(){if(!initialized){initialized=true;apply()}}
    fun apply(){if(!validRange())return;pause();detail=null;pager.reset(identity.copy(filter=com.google.gson.Gson().toJson(listOf(start,end))));read=null;more()}
    fun more(){if(read?.isActive!=true)read=viewModelScope.launch {pager.loadNext()}}
    fun pause(){read?.cancel();pager.cancelRead()}
    fun open(id:String)=act {
        val result=api.getSignedRecordRaw(id).requiredBody();guard()
        if(!result.has("consultation") || !result["consultation"].isJsonObject || result.getAsJsonObject("consultation").recordId()!=id)throw IOException()
        detail=result
    }
    fun dismiss(){if(!busy)detail=null}
    override fun onCleared(){pause();pager.clear();detail=null;start="";end=""}
}
