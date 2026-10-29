package com.example.ehrnexus

import android.content.Context
import android.content.ContextWrapper
import android.content.SharedPreferences
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.example.ehrnexus.data.local.SessionManager
import com.google.gson.JsonParser
import org.junit.After
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File

@RunWith(AndroidJUnit4::class)
class PatientRecordsSecurityTest {
    private val app=ApplicationProvider.getApplicationContext<Context>()
    private val directory=File(app.cacheDir,"phase8-isolated-tests")
    private val context=object:ContextWrapper(app) {
        override fun getApplicationContext():Context=this
        override fun getCacheDir():File=directory.apply {mkdirs()}
        override fun getSharedPreferences(name:String,mode:Int):SharedPreferences=super.getSharedPreferences("phase8_records_$name",mode)
    }
    @After fun cleanup(){app.deleteSharedPreferences("phase8_records_ehr_nexus_prefs");directory.walkBottomUp().forEach {it.delete()}}
    private fun patient():SessionManager=SessionManager(context).apply {saveAuthSession("synthetic-id-token","synthetic-refresh-token");saveUser("synthetic-patient","patient@example.test","Patient","Synthetic Patient")}
    @Test fun retainedUploadAndRecordRequestAreEncryptedAndSurviveRecreation() {
        val session=patient();val original=JsonParser.parseString("""{"requestId":"private-upload-key","extension":"pdf","sha256":"private-checksum"}""").asJsonObject
        session.savePatientOperation("patient-upload",original);session.savePatientOperation("record-request",original)
        val stored=context.getSharedPreferences("ehr_nexus_prefs",Context.MODE_PRIVATE).all.toString()
        assertFalse(stored.contains("private-upload-key"));assertFalse(stored.contains("private-checksum"))
        assertEquals(original,SessionManager(context).readPatientOperation("patient-upload"));assertEquals(original,SessionManager(context).readPatientOperation("record-request"))
    }
    @Test fun sameOwnerProfileRefreshKeepsOriginalButAccountChangeAndLogoutEraseIt() {
        val session=patient();val local=File(context.cacheDir,"patient_uploads/00000000-0000-0000-0000-000000000000.bin");local.parentFile!!.mkdirs();local.writeText("synthetic original")
        session.savePatientOperation("patient-upload",JsonParser.parseString("""{"requestId":"retained-original"}""").asJsonObject)
        session.saveUser("synthetic-patient","patient@example.test","Patient","Updated Synthetic Patient");assertTrue(local.exists());assertNotNull(session.readPatientOperation("patient-upload"))
        session.saveUser("another-patient","another@example.test","Patient","Another Patient");assertFalse(local.exists());assertNull(session.readPatientOperation("patient-upload"))
        local.writeText("another synthetic original");session.clearSession();assertFalse(local.exists())
    }
}
