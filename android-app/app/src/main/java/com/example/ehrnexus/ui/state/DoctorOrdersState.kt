package com.example.ehrnexus.ui.state

import androidx.compose.runtime.*
import androidx.lifecycle.viewModelScope
import com.example.ehrnexus.data.api.*
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.*
import kotlinx.coroutines.*

class DoctorOrdersState(store:SessionManager,api:EhrApiService):DoctorOwnedState(store,api) {
    val pager=CursorWindowPager<ClinicalOrder>(identity.copy(filter="pending"),{it.id}) {scope,cursor->
        guard();api.getDoctorOrdersPage(status=scope.filter,cursor=cursor).requiredBody().checkedPage().also {guard()}
    }
    private var job:Job?=null;private var selected="pending"
    fun start(){if(!pager.pages.value.started && job?.isActive!=true)first()}
    private fun launch(read:suspend()->Unit){if(current() && job?.isActive!=true)job=viewModelScope.launch {read()}}
    fun first()=launch {pager.first()}
    fun next()=launch {pager.next()}
    fun previous()=launch {pager.previous()}
    fun retry()=launch {pager.retry()}
    fun reload()=launch {pager.reload()}
    fun refresh(status:String=selected){require(status in listOf("all","pending","completed"));pause();selected=status;pager.reset(identity.copy(filter=status));first()}
    fun pause(){job?.cancel();job=null;pager.cancel()}
    override fun onCleared(){pause();pager.clear()}
}

class DoctorOrderPatientState(store:SessionManager,api:EhrApiService):DoctorOwnedState(store,api) {
    var query by mutableStateOf("");var applied by mutableStateOf("");private set
    var patient by mutableStateOf<Patient?>(null);private set
    val pager=CursorWindowPager<Patient>(identity,{it.id}) {scope,cursor->
        guard();api.getOrderPatientDirectory(search=scope.filter.takeIf {it.isNotBlank()},cursor=cursor).requiredBody().checkedPage().also {guard()}
    }
    private var job:Job?=null
    fun start(){if(!pager.pages.value.started && job?.isActive!=true)search()}
    private fun launch(read:suspend()->Unit){if(current() && job?.isActive!=true)job=viewModelScope.launch {read()}}
    fun search(){require(query.length<=150);pause();applied=query.trim();pager.reset(identity.copy(filter=applied));launch {pager.first()}}
    fun next()=launch {pager.next()}
    fun previous()=launch {pager.previous()}
    fun retry()=launch {pager.retry()}
    fun choose(id:String)=act {patient=null;val row=api.getPatientById(id).requiredBody();guard();require(row.id==id);patient=row}
    fun pause(){job?.cancel();job=null;pager.cancel();cancelReadAction()}
    override fun onCleared(){pause();pager.clear();patient=null;query=""}
}
