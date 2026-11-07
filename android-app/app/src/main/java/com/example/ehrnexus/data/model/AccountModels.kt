package com.example.ehrnexus.data.model

import com.google.gson.JsonObject
import java.io.IOException

data class AccountPreferences(val theme: String = "system", val textSize: String = "normal", val density: String = "comfortable",
    val documents: Boolean = true, val appointments: Boolean = true, val system: Boolean = true, val reminders: Boolean = true,
    val screenTimeoutMinutes: Int = 15) {
    fun checked(): AccountPreferences {
        if (theme !in listOf("system","light","dark") || textSize !in listOf("normal","large","larger") || density !in listOf("comfortable","compact") || screenTimeoutMinutes !in listOf(0, 5, 10, 15, 30, 60)) throw IOException("Invalid preferences")
        return this
    }
}
data class ServerAccountPreferences(val theme: String?,val textSize: String?,val density: String?,val documents: Boolean?,val appointments: Boolean?,val system: Boolean?,val reminders: Boolean?,val screenTimeoutMinutes: Int? = null) {
    fun checked(): AccountPreferences {
        if(theme==null || textSize==null || density==null || documents==null || appointments==null || system==null || reminders==null)throw IOException("Incomplete preferences")
        return AccountPreferences(theme,textSize,density,documents,appointments,system,reminders,screenTimeoutMinutes ?: 15).checked()
    }
}
data class AccountSettings(val name: String?, val phone: String?, val photoDataUrl: String?, val preferences: ServerAccountPreferences?, val revision: Int?) {
    fun checked(): AccountSettings {
        if (name == null || phone == null || photoDataUrl == null || preferences == null || revision == null || revision < 0) throw IOException("Incomplete account response")
        preferences.checked();return this
    }
}
data class AccountSaved(val account: AccountSettings?)
data class SaveAccount(val expectedRevision: Int, val name: String? = null, val phone: String? = null,
    val preferences: AccountPreferences? = null, val removePhoto: Boolean? = null)
data class Affiliation(val id: com.google.gson.JsonElement? = null, val name: String = "", val type: String = "Clinic", val startTime: String = "", val endTime: String = "")
data class DoctorDetails(val specialty: String?, val license: String?, val extension: String?, val prcNumber: String?, val ptrNumber: String?,
    val signatureUrl: String?, val affiliations: List<Affiliation>?, val version: String?)
data class DoctorDetailsSaved(val details: DoctorDetails?)
data class EmergencyContact(val name: String = "", val phone: String = "", val relationship: String = "")
data class PatientDetails(val registeredName: String?, val dob: String?, val sexAtBirth: String?, val address: String?, val emergencyContact: EmergencyContact?,
    val guardianName: String?, val health: JsonObject?, val version: String?)
data class PatientDetailsSaved(val details: PatientDetails?)

object AccountInput {
    fun email(value: String) = value.trim().length <= 254 && value.trim().matches(Regex("[^@\\s]+@[^@\\s]+\\.[^@\\s]+"))
    fun text(value: String, maximum: Int, required: Boolean = false) = value.length <= maximum && (!required || value.trim().isNotEmpty()) && value.none { it.code < 32 || it.code == 127 }
    fun phone(value: String) = text(value,40) && (value.isBlank() || value.matches(Regex("[+0-9() .-]{3,40}")) && value.count {it.isDigit()} in 3..15)
    fun date(value: String): Boolean = value.isBlank() || runCatching {
        val day = java.time.LocalDate.parse(value)
        !day.isAfter(java.time.LocalDate.now()) && day.year >= 1900
    }.getOrDefault(false)
    fun affiliations(rows: List<Affiliation>) = rows.size <= 20 && rows.all {
        text(it.name,150,true) && it.type in listOf("Clinic","Hospital") &&
            (it.startTime.isEmpty() && it.endTime.isEmpty() || it.startTime.matches(Regex("(?:[01]\\d|2[0-3]):[0-5]\\d")) &&
            it.endTime.matches(Regex("(?:[01]\\d|2[0-3]):[0-5]\\d")) && it.startTime < it.endTime)
    }
    fun password(value: String): Boolean = value.length in 8..4096
}
