package com.example.ehrnexus.data.api
import java.net.URI

enum class WebFeature(val route:String,val role:String) {
    PATIENT_PAYMENTS("/patient/appointments","Patient"), PATIENT_DOCUMENTS("/patient/records","Patient"),
    DOCTOR_DOCUMENTS("/dashboard/laboratories","Doctor"), DOCTOR_WORKSPACE("/dashboard/patients","Doctor"),
    STAFF_ADMIN("/dashboard/staff","Doctor")
}
object PortalLinks {
    fun url(base:String,feature:WebFeature,role:String,debug:Boolean):String? = try {
        val uri=URI(base)
        if(role!=feature.role || uri.host.isNullOrBlank() || uri.userInfo!=null || uri.query!=null || uri.fragment!=null ||
            uri.path !in listOf("","/") || !(uri.scheme=="https" || debug && uri.scheme=="http" && uri.host in listOf("127.0.0.1","localhost","10.0.2.2"))) null
        else uri.resolve(feature.route).toASCIIString()
    } catch (_:Exception) { null }
}

// No DNS lookup: debug HTTP accepts only literal private IPv4 addresses or localhost.
fun privateDevelopmentHost(host:String):Boolean {
    if(host=="localhost")return true
    val parts=host.split('.')
    if(parts.size!=4 || parts.any { it.isEmpty() || it.any { c -> c !in '0'..'9' } })return false
    val octets=parts.map { it.toIntOrNull() ?: return false }
    if(octets.any { it !in 0..255 })return false
    return octets[0]==10 || octets[0]==127 || octets[0]==192 && octets[1]==168 || octets[0]==172 && octets[1] in 16..31
}
