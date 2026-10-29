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
class ClinicManagementSecurityTest {
    private val app=ApplicationProvider.getApplicationContext<Context>()
    private val directory=File(app.cacheDir,"phase9-isolated-tests")
    private val context=object:ContextWrapper(app) {
        override fun getApplicationContext():Context=this
        override fun getCacheDir():File=directory.apply {mkdirs()}
        override fun getSharedPreferences(name:String,mode:Int):SharedPreferences=super.getSharedPreferences("phase9_clinic_$name",mode)
    }
    @After fun cleanup(){app.deleteSharedPreferences("phase9_clinic_ehr_nexus_prefs");directory.walkBottomUp().forEach {it.delete()}}
    private fun doctor()=SessionManager(context).apply {saveAuthSession("synthetic-id-token","synthetic-refresh-token");saveUser("doctor-one","one@example.test","Doctor","Synthetic Doctor")}
    @Test fun exactInvitationAndReviewRecoveryRemainEncryptedAndIsolatedAfterRecreation() {
        val session=doctor();val value=JsonParser.parseString("""{"pending":{"kind":"return","body":{"reason":"private-review-marker","expectedRevision":2}}}""").asJsonObject
        session.saveDoctorOperation("clinic-invitation",value);session.saveDoctorOperation("document-approval/request",value)
        assertFalse(context.getSharedPreferences("ehr_nexus_prefs",Context.MODE_PRIVATE).all.toString().contains("private-review-marker"))
        assertEquals(value,SessionManager(context).readDoctorOperation("document-approval/request"))
        session.saveUser("doctor-two","two@example.test","Doctor","Another Doctor");assertNull(session.readDoctorOperation("clinic-invitation"));assertNull(session.readDoctorOperation("document-approval/request"))
    }
    @Test fun patientCannotWriteDoctorRecoveryAndLogoutErasesSignedPdfCache() {
        val session=doctor();val cache=File(context.cacheDir,"doctor_uploads/00000000-0000-0000-0000-000000000000.bin");cache.parentFile!!.mkdirs();cache.writeText("synthetic signed original")
        session.saveDoctorOperation("document-approval/request",JsonParser.parseString("""{"pending":{"kind":"approve"}}""").asJsonObject)
        session.clearSession();assertFalse(cache.exists());assertNull(session.readDoctorOperation("document-approval/request"))
        session.saveAuthSession("synthetic-patient-token","synthetic-refresh");session.saveUser("patient","patient@example.test","Patient","Patient")
        try {session.saveDoctorOperation("clinic-invitation",JsonParser.parseString("{}").asJsonObject);fail("Patient stored Doctor action")}catch(_:IllegalStateException){}
    }
}
