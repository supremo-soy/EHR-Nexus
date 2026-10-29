package com.example.ehrnexus.data.model

data class NativeDestination(val route:String,val label:String,val icon:String)

/** Only stable browsing destinations are tabs. Editors keep their own Back/unsaved-work guard. */
object NativeNavigation {
    fun tabs(role:String):List<NativeDestination> = when(role) {
        "Doctor"->listOf(NativeDestination("doctor_dashboard","Home","home"),NativeDestination("patient_list","Patients","people"),
            NativeDestination("scheduling","Schedule","calendar"),NativeDestination("orders","Orders","orders"),NativeDestination("more","More","more"))
        "Patient"->listOf(NativeDestination("patient_dashboard","Home","home"),NativeDestination("patient_appointments","Visits","calendar"),
            NativeDestination("patient_medications","Medicines","medicines"),NativeDestination("patient_documents","Records","records"),NativeDestination("more","More","more"))
        else->emptyList()
    }
    fun home(role:String)=tabs(role).firstOrNull()?.route
    fun more(role:String):List<NativeDestination> = when(role) {
        "Doctor"->listOf(NativeDestination("consultations","Consultations","visits"),NativeDestination("diagnostics","Diagnostics","labs"),
            NativeDestination("document_approvals","Document approvals","records"),NativeDestination("staff","Clinic staff","people"))
        "Patient"->listOf(NativeDestination("patient_orders","Care orders","orders"),NativeDestination("patient_diagnoses","Diagnoses","care"),
            NativeDestination("patient_history","Visit history","visits"),NativeDestination("patient_records","Document requests","records"))
        else->emptyList()
    }
    fun browsing(role:String)=tabs(role).map {it.route}.toSet()+more(role).map {it.route}+if(tabs(role).isEmpty())emptySet() else setOf("notifications")
    fun selected(role:String,route:String?):String? = when {
        route==null || route !in browsing(role)->null
        tabs(role).any {it.route==route}->route
        else->"more"
    }
}
