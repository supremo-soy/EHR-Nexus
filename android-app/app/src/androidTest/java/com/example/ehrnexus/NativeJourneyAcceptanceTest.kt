package com.example.ehrnexus

import android.content.Context
import android.content.ContextWrapper
import android.content.SharedPreferences
import androidx.activity.ComponentActivity
import androidx.activity.compose.LocalActivityResultRegistryOwner
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.example.ehrnexus.data.api.RetrofitClient
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.*
import com.example.ehrnexus.ui.screens.doctor.DocumentApprovalsScreen
import com.example.ehrnexus.ui.screens.doctor.StaffManagementScreen
import com.example.ehrnexus.ui.screens.doctor.ClinicalOrdersScreen
import com.example.ehrnexus.ui.screens.patient.PatientCareScreen
import com.google.gson.*
import org.junit.*
import org.junit.Assert.*
import org.junit.runner.RunWith
import java.io.File
import java.net.InetAddress
import java.net.ServerSocket
import java.util.concurrent.CopyOnWriteArrayList
import java.util.concurrent.Executors

/** Real Compose screens + loopback HTTP only. Not a real-provider/backend authorization certification. */
@RunWith(AndroidJUnit4::class)
class NativeJourneyAcceptanceTest {
    @get:Rule val rule=createAndroidComposeRule<ComponentActivity>()
    private val app=ApplicationProvider.getApplicationContext<Context>()
    private val directory=File(app.cacheDir,"phase10-native-journeys")
    private val context=object:ContextWrapper(app) {
        override fun getApplicationContext():Context=this
        override fun getCacheDir():File=directory.apply {mkdirs()}
        override fun getSharedPreferences(name:String,mode:Int):SharedPreferences=super.getSharedPreferences("phase10_journey_$name",mode)
    }
    private lateinit var server:LoopbackClinic
    private val instanceField=RetrofitClient::class.java.getDeclaredField("instance").apply {isAccessible=true}
    private var previousClient:Any?=null
    @Before fun before(){previousClient=instanceField.get(null);instanceField.set(null,null);server=LoopbackClinic()}
    @After fun after(){server.close();SessionManager(context).clearSession();app.deleteSharedPreferences("phase10_journey_ehr_nexus_prefs");directory.walkBottomUp().forEach {it.delete()};instanceField.set(null,previousClient)}
    private fun session(role:String) {
        SessionManager(context).apply {setBaseUrl("http://127.0.0.1:${server.port}/api/v1/");saveAuthSession("synthetic-native-token","synthetic-refresh-token");saveUser("synthetic-owner","owner@example.test",role,"Synthetic Owner");activateServerSession(snapshot().generation)}
    }
    private fun staff() {rule.setContent {CompositionLocalProvider(LocalContext provides context, LocalActivityResultRegistryOwner provides rule.activity){MaterialTheme {StaffManagementScreen(onNavigate={},onLogout={})}}}}
    private fun awaitText(text:String){
        try {rule.waitUntil(20000){rule.onAllNodesWithText(text,substring=true).fetchSemanticsNodes().isNotEmpty()}}
        catch(failure:Throwable){println(rule.onRoot().printToString());runCatching {rule.syntheticScreenshot("journey-timeout")};throw failure}
    }
    private fun awaitEnabled(text:String){rule.waitUntil(10000){runCatching {rule.onNodeWithText(text).assertIsEnabled();true}.getOrDefault(false)}}
    private fun revealListText(text:String) {
        try {rule.waitUntil(20000){runCatching {
            // A tall card can already be composed while its child is offscreen.
            // Bring that exact child into view, rather than aligning the whole card.
            if(rule.onAllNodesWithText(text,substring=true).fetchSemanticsNodes().isEmpty())
                rule.onNode(hasScrollToIndexAction()).performScrollToNode(hasText(text,substring=true))
            rule.onNodeWithText(text,substring=true).performScrollTo().assertIsDisplayed();true
        }.getOrDefault(false)}}
        catch(failure:Throwable){println(rule.onRoot().printToString());runCatching {rule.syntheticScreenshot("clinic-scroll-timeout")};throw failure}
    }
    private fun field(label:String,value:String){
        val node=rule.onNodeWithText(label)
        if(runCatching {node.assertIsDisplayed()}.isFailure)node.performScrollTo()
        node.assertIsDisplayed().performTextInput(value)
    }

    @Test fun unconfiguredMailBlocksActualNativeInvitationFormWithoutPosting() {
        session("Doctor")
        server.respond={_,path,_->when(path){"/api/v1/doctors/secretaries"->200 to """{"status":"success","data":[]}""";"/api/v1/doctors/secretary-invitations"->200 to """{"status":"success","data":[],"clinics":["General Clinic"],"emailConfigured":false}""";else->503 to "{}"}}
        staff();awaitText("Invitation email is not configured")
        revealListText("Send invitation");rule.onNodeWithText("Send invitation").assertIsNotEnabled()
        assertTrue(server.requests.none {it.method=="POST"})
    }

    @Test fun actualNativeInvitePreservesPrivatePasswordAndUnconfirmedMailState() {
        session("Doctor")
        server.respond={method,path,raw->when {
            path=="/api/v1/doctors/secretaries"->200 to """{"status":"success","data":[]}"""
            path=="/api/v1/doctors/secretary-invitations"->200 to """{"status":"success","data":[],"clinics":["General Clinic"],"emailConfigured":true}"""
            method=="POST" && path=="/api/v1/doctors/create-secretary"->{val body=JsonParser.parseString(raw).asJsonObject;val id=ClinicManagement.invitationId("synthetic-owner",body.text("idempotencyKey")!!)
                201 to """{"status":"success","data":{"id":"$id","state":"pending","revision":2,"deliveryState":"unconfirmed","name":"Sample Secretary","email":"staff@example.test","clinic":"General Clinic","expiresAt":"2099-01-01T00:00:00Z","canResend":true,"canRevoke":true}}"""}
            else->503 to "{}"
        }}
        staff();revealListText("First name");awaitEnabled("First name")
        field("First name","Sample");field("Last name","Secretary");field("Invitation email address","staff@example.test")
        revealListText("Send invitation");awaitEnabled("Send invitation");rule.onNodeWithText("Send invitation").performClick()
        revealListText("Server invitation state: pending; email: unconfirmed")
        val posts=server.requests.filter {it.method=="POST"};assertEquals(1,posts.size)
        val body=JsonParser.parseString(posts.single().body).asJsonObject;assertFalse(body.has("password"));assertEquals("General Clinic",body.text("clinic"));assertTrue(body.text("idempotencyKey")!!.length>=16)
    }

    @Test fun patientPickerShowsNamesAndMrnButReturnsOnlyTheExactInternalIdentity() {
        session("Doctor");var selected="";var closed=false
        server.respond={method,path,_->if(method=="GET" && path=="/api/v1/patients/")200 to """{"patients":[{"id":"AbCdEfGhIjKlMnOp1234","name":"Synthetic Picker Patient","mrn":"MRN-123","dob":"2000-01-01"}],"hasMore":false,"nextCursor":null}""" else 404 to "{}"}
        rule.setContent {CompositionLocalProvider(LocalContext provides context, LocalActivityResultRegistryOwner provides rule.activity){com.example.ehrnexus.ui.theme.EhrNexusTheme {
            com.example.ehrnexus.ui.screens.doctor.DoctorPatientPicker("id-free-picker",{selected=it.id},{closed=true})
        }}}
        awaitText("Synthetic Picker Patient")
        rule.onNodeWithText("MRN MRN-123",substring=true).assertIsDisplayed()
        rule.onNodeWithText("AbCdEfGhIjKlMnOp1234",substring=true).assertDoesNotExist()
        rule.syntheticScreenshot("patient-picker-friendly-labels",dialog=true)
        rule.onNodeWithText("Synthetic Picker Patient").performClick()
        assertEquals("AbCdEfGhIjKlMnOp1234",selected);assertTrue(closed);assertEquals(0,server.requests.count {it.method!="GET"})
    }

    @Test fun styledDoctorDirectoryOpensExactPatientWithoutWritingRecords() {
        session("Doctor");var opened=""
        server.respond={method,path,_->if(method=="GET" && path=="/api/v1/patients/")200 to """{"patients":[{"id":"synthetic-ui-patient","name":"Synthetic Directory Patient","status":"Active","age":null,"ageProvenance":"Age unverified","mrn":"SYN-001"}],"hasMore":false,"nextCursor":null}""" else 404 to "{}"}
        rule.setContent {CompositionLocalProvider(LocalContext provides context, LocalActivityResultRegistryOwner provides rule.activity){com.example.ehrnexus.ui.theme.EhrNexusTheme {com.example.ehrnexus.ui.screens.doctor.PatientListScreen({}, {opened=it})}}}
        awaitText("1 matching records loaded")
        rule.onNode(hasScrollToIndexAction()).performScrollToNode(hasText("Synthetic Directory Patient"))
        rule.onNodeWithText("Synthetic Directory Patient").assertIsDisplayed()
        rule.onNodeWithText("Open record").performScrollTo().assertIsDisplayed()
        rule.syntheticScreenshot("doctor-care-directory")
        rule.onNodeWithText("Open record").performClick();assertEquals("synthetic-ui-patient",opened)
        assertEquals(0,server.requests.count {it.method!="GET"})
    }

    @Test fun patientDocumentCardShowsDoctorReviewStateWithoutWriting() {
        session("Patient")
        server.respond={method,path,_->if(method=="GET" && path=="/api/v1/laboratory")200 to """{"items":[{"id":"synthetic-document","test":"Synthetic lab report","status":"verified","documentCategory":"laboratory","documentReviewState":"reviewed","observationVerificationState":"unverified","processingState":"complete"}],"hasMore":false,"nextCursor":null}""" else 404 to "{}"}
        rule.setContent {CompositionLocalProvider(LocalContext provides context, LocalActivityResultRegistryOwner provides rule.activity){com.example.ehrnexus.ui.theme.EhrNexusTheme {PatientCareScreen("Documents",{})}}}
        awaitText("Synthetic lab report")
        revealListText("Reviewed by doctor")
        revealListText("Laboratory report")
        revealListText("Open document")
        rule.syntheticScreenshot("patient-care-documents")
        assertEquals(0,server.requests.count {it.method!="GET"})
    }

    @Test fun patientUnknownRecordRequestIsRetainedAndStatusCheckNeverReposts() {
        session("Patient")
        server.respond={method,path,_->when {method=="GET" && path=="/api/v1/requests/"->200 to """{"items":[],"hasMore":false,"nextCursor":null}""";method=="GET"->404 to "{}";else->503 to "{}"}}
        rule.setContent {CompositionLocalProvider(LocalContext provides context, LocalActivityResultRegistryOwner provides rule.activity){MaterialTheme {PatientCareScreen("Requests",{})}}}
        // The initial asynchronous list read changes header height; wait for the
        // known empty result before tapping rather than hitting a moving layout.
        awaitText("No document requests yet")
        awaitEnabled("Request clinic documents")
        rule.onNodeWithText("Request clinic documents").performScrollTo().performClick();awaitText("Reason for request")
        awaitEnabled("Reason for request (e.g., employment, school, travel, referral)");field("Reason for request (e.g., employment, school, travel, referral)","Synthetic native request")
        rule.onNodeWithText("Send document request").performScrollTo().performClick();awaitText("An exact request is retained and locked.")
        val original=SessionManager(context).readPatientOperation("record-request")!!
        awaitEnabled("Check saved request");rule.onNodeWithText("Check saved request").performScrollTo().performClick();awaitText("No saved request is confirmed")
        assertEquals(1,server.requests.count {it.method=="POST"});assertEquals(original,SessionManager(context).readPatientOperation("record-request"));assertFalse(original.has("patientId"))
    }

    @Test fun doctorUnknownReturnKeepsExactRevisionAndDigestWithoutInventedSuccess() {
        session("Doctor");val digest="a".repeat(64)
        val row="""{"id":"synthetic-review","patient":"Synthetic Patient","type":"Medical Certificate","status":"Awaiting Doctor Approval","revision":2,"draftDigest":"$digest"}"""
        server.respond={method,path,_->when {
            method=="GET" && path=="/api/v1/requests/"->200 to """{"items":[$row],"hasMore":false,"nextCursor":null}"""
            method=="GET" && path.endsWith("/doctor-review")->200 to """{"status":"success","request":$row,"signer":{"name":"Synthetic Doctor","license":"SYNTHETIC","signatureAvailable":true},"profileFingerprint":"${"b".repeat(64)}","source":null,"sourceCurrent":false,"canGenerateFinal":false}"""
            else->503 to "{}"
        }}
        rule.setContent {CompositionLocalProvider(LocalContext provides context, LocalActivityResultRegistryOwner provides rule.activity){MaterialTheme {DocumentApprovalsScreen({})}}}
        revealListText("Actions");rule.onNodeWithText("Actions").performClick()
        awaitText("Return for changes");rule.onNodeWithText("Return for changes").performClick();awaitText("Changes required")
        awaitEnabled("Changes required (required, max 3,000 chars)");field("Changes required (required, max 3,000 chars)","Synthetic correction needed")
        awaitEnabled("Return to front desk");rule.onNodeWithText("Return to front desk").performScrollTo().performClick()
        awaitText("Retained Action: return")
        val original=SessionManager(context).readDoctorOperation("document-approval/synthetic-review")!!
        awaitEnabled("Check server");rule.onNodeWithText("Check server").performScrollTo().performClick();awaitText("Current assigned request loaded")
        val body=JsonParser.parseString(server.requests.single {it.method=="POST"}.body).asJsonObject
        assertEquals(2,body["expectedRevision"].asInt);assertEquals(digest,body.text("expectedDraftDigest"));assertEquals(original,SessionManager(context).readDoctorOperation("document-approval/synthetic-review"))
    }

    @Test fun doctorOrdersFollowServerCursorAndDoNotReadLegacyPatientList() {
        session("Doctor")
        server.respond={method,path,_->if(method=="GET" && path=="/api/v1/orders") {
            if(server.requests.last().target.contains("cursor=next"))200 to """{"items":[{"id":"second-order","patient":"Second page patient","type":"Imaging","details":"Second page instructions","status":"pending"}],"hasMore":false,"nextCursor":null}"""
            else 200 to """{"items":[{"id":"first-order","patient":"First page patient","type":"Imaging","details":"First page instructions","status":"pending"}],"hasMore":true,"nextCursor":"next"}"""
        }else 503 to "{}"}
        rule.setContent {CompositionLocalProvider(LocalContext provides context, LocalActivityResultRegistryOwner provides rule.activity){MaterialTheme {ClinicalOrdersScreen({}, {}, {})}}}
        // The phone follows the server cursor itself and lists both pages together;
        // Next/Previous only page through rows already on the device.
        awaitText("First page patient");awaitText("Second page patient")
        awaitText("Showing 1–2 of 2 loaded orders")
        assertTrue(server.requests.any {it.path=="/api/v1/orders" && it.target.contains("cursor=next")})
        assertTrue(server.requests.none {it.path.startsWith("/api/v1/patients")})
        // Cursor paging with a page size the server accepts (1-100).
        assertTrue(server.requests.filter {it.path=="/api/v1/orders"}.all {
            it.target.contains("paging=cursor") && Regex("""pageSize=(\d+)""").find(it.target)?.groupValues?.get(1)?.toInt() in 1..100
        })
    }

    @Test fun orderPatientSelectorUsesIndexedPrefixSearchWithoutPostingAnOrder() {
        session("Doctor")
        server.respond={method,path,_->when {
            path=="/api/v1/orders"->200 to """{"items":[],"hasMore":false,"nextCursor":null}"""
            path=="/api/v1/patients/"->200 to """{"patients":[{"id":"selected-record","name":"Synthetic Selected Patient","mrn":"SYN-1001","status":"Active"}],"hasMore":false,"nextCursor":null,"pageSize":50,"searchMode":"name-prefix"}"""
            path=="/api/v1/patients/selected-record"->200 to """{"id":"selected-record","name":"Synthetic Selected Patient","status":"Active"}"""
            else->503 to "{}"
        }}
        rule.setContent {CompositionLocalProvider(LocalContext provides context, LocalActivityResultRegistryOwner provides rule.activity){MaterialTheme {ClinicalOrdersScreen({}, {}, {})}}}
        try {
            rule.waitUntil(10000){rule.onAllNodesWithTag("new-order-action").fetchSemanticsNodes().isNotEmpty()}
            rule.onNodeWithTag("new-order-action").assertIsDisplayed().performClick()
        }catch(failure:Throwable){
            println(rule.onRoot().printToString());rule.syntheticScreenshot("orders-action-failure");throw failure
        }
        revealListText("Find patient");rule.onNodeWithText("Find patient").performScrollTo().performClick()
        awaitText("Patient name prefix");awaitEnabled("Search active patients");field("Patient name prefix","Synthetic")
        rule.onNodeWithText("Search active patients").performClick()
        rule.waitUntil(10000){server.requests.any {it.path=="/api/v1/patients/" && it.target.contains("search=Synthetic")}}
        awaitEnabled("Synthetic Selected Patient");rule.onNodeWithText("Synthetic Selected Patient").performClick();awaitText("Reload patient")
        assertTrue(server.requests.filter {it.path=="/api/v1/patients/"}.all {it.target.contains("directoryMode=indexed") && it.target.contains("paginate=true") && it.target.contains("pageSize=50")})
        assertTrue(server.requests.none {it.method=="POST"})
    }
}

private class LoopbackClinic:AutoCloseable {
    data class Request(val method:String,val path:String,val body:String,val target:String=path)
    val requests=CopyOnWriteArrayList<Request>()
    @Volatile var respond: (String,String,String)->Pair<Int,String> = {_,_,_->503 to "{}"}
    private val socket=ServerSocket(0,8,InetAddress.getByName("127.0.0.1"))
    val port get()=socket.localPort
    private val workers=Executors.newFixedThreadPool(3)
    init {workers.submit {while(!socket.isClosed)try {val client=socket.accept();workers.submit {client.use {connection->
        connection.soTimeout=5000;val input=connection.getInputStream().bufferedReader(Charsets.UTF_8)
        val first=input.readLine()?.split(' ')?:return@use;var length=0
        var headers=0
        while(true){val header=input.readLine()?:throw java.io.IOException();if(header.isEmpty())break;require(++headers<=100);if(header.startsWith("Content-Length:",true))length=header.substringAfter(':').trim().toInt()}
        require(length in 0..262144);val data=CharArray(length);var offset=0;while(offset<length){val n=input.read(data,offset,length-offset);if(n<0)break;offset+=n}
        val path=first[1].substringBefore('?');val body=String(data,0,offset);requests.add(Request(first[0],path,body,first[1]));val (status,json)=respond(first[0],path,body);val bytes=json.toByteArray(Charsets.UTF_8)
        connection.getOutputStream().apply {write("HTTP/1.1 $status Synthetic\r\nContent-Type: application/json\r\nContent-Length: ${bytes.size}\r\nConnection: close\r\n\r\n".toByteArray());write(bytes);flush()}
    }}}catch(_:Exception){if(socket.isClosed)break}}}
    override fun close(){socket.close();workers.shutdownNow()}
}
