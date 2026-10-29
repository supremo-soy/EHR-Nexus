package com.example.ehrnexus

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.material.icons.filled.*
import androidx.compose.runtime.*
import com.example.ehrnexus.ui.screens.doctor.WorkflowField
import com.example.ehrnexus.ui.screens.doctor.DoctorChoices
import android.content.Context
import android.graphics.Bitmap
import androidx.test.core.app.ApplicationProvider
import androidx.compose.ui.graphics.asAndroidBitmap
import java.io.File
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.dp
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.graphics.toPixelMap
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.example.ehrnexus.ui.components.*
import com.example.ehrnexus.ui.theme.EhrNexusTheme
import com.example.ehrnexus.ui.screens.login.LoginScreen
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NativeChromeTest {
    @get:Rule val rule=createComposeRule()
    @Test fun doctorTabsAreTouchSizedAndNavigateOnceWithoutReopeningCurrentTab() {
        val routes=mutableListOf<String>()
        rule.setContent {EhrNexusTheme {NativeBottomBar("Doctor","doctor_dashboard",2){routes.add(it)}}}
        rule.onNodeWithText("Home").performClick();assertTrue(routes.isEmpty())
        rule.onNodeWithText("Patients").assertHeightIsAtLeast(48.dp).performClick()
        assertEquals(listOf("patient_list"),routes)
        rule.onNodeWithText("Medicines").assertDoesNotExist()
    }
    @Test fun patientTabsRemainVisibleWithLargeTextAndNoDoctorNavigation() {
        var route=""
        rule.setContent {EhrNexusTheme(darkTheme=true) {val d=LocalDensity.current
            CompositionLocalProvider(LocalDensity provides Density(d.density,1.3f)){NativeBottomBar("Patient","patient_dashboard",null){route=it}}
        }}
        rule.onNodeWithText("Visits").assertIsDisplayed().performClick();assertEquals("patient_appointments",route)
        rule.onNodeWithText("Records").assertIsDisplayed()
        rule.onNodeWithText("Meds").assertIsDisplayed()
        rule.onNodeWithText("Patients").assertDoesNotExist()
        rule.syntheticScreenshot("patient-tabs-dark-large")
    }
    @Test fun morePreservesRoleScopedToolsAndConfirmsSignOut() {
        var signedOut=false
        rule.setContent {EhrNexusTheme {NativeMoreScreen("Doctor","Synthetic Doctor",3,{}, {signedOut=true})}}
        rule.syntheticScreenshot("doctor-more-light")
        rule.onNodeWithText("Clinic staff").performScrollTo().assertIsDisplayed()
        rule.onNode(hasScrollToIndexAction()).performScrollToNode(hasText("Sign out"))
        rule.onNodeWithText("Sign out").performClick()
        assertFalse(signedOut)
        rule.onNodeWithText("Cancel").performClick();assertFalse(signedOut)
        rule.onNode(hasScrollToIndexAction()).performScrollToNode(hasText("Sign out"))
        rule.onNodeWithText("Sign out").performClick()
        rule.onNode(hasText("Sign out") and hasAnyAncestor(isDialog())).performClick();assertTrue(signedOut)
    }
    @Test fun primaryAppBarHasNoDuplicateBackButEditorsKeepTheirGuardedBack() {
        var back=0
        rule.setContent {EhrNexusTheme {Column {
            CompositionLocalProvider(LocalNativeTab provides true){NativeAppBar("Home",onBack={back++})}
            CompositionLocalProvider(LocalNativeTab provides false){NativeAppBar("Private editor",onBack={back++})}
        }}}
        rule.onAllNodesWithContentDescription("Back").assertCountEquals(1)
        rule.onNodeWithContentDescription("Back").assertHeightIsAtLeast(48.dp).performClick();assertEquals(1,back)
    }
    @Test fun datePickerPreservesDateOnlyValueAndCancelKeepsTheExistingInput() {
        var value="2030-01-07"
        rule.setContent {EhrNexusTheme {var date by remember {mutableStateOf(value)}
            WorkflowField("Schedule date",date,10){date=it;value=it}
        }}
        rule.onNodeWithContentDescription("Choose Schedule date").performClick()
        rule.onNodeWithText("Cancel").performClick();assertEquals("2030-01-07",value)
        rule.onNodeWithContentDescription("Choose Schedule date").performClick()
        rule.onNodeWithText("Choose date").performClick();assertEquals("2030-01-07",value)
    }
    @Test fun longChoiceListUsesNativeSheetAndReturnsOneExactSelection() {
        val changes=mutableListOf<String>()
        rule.setContent {EhrNexusTheme {DoctorChoices("Booking status","pending",listOf("all","pending","confirmed","completed","cancelled")){changes.add(it)}}}
        rule.onNodeWithText("pending").performClick()
        rule.onNodeWithText("confirmed").performClick()
        assertEquals(listOf("confirmed"),changes)
        rule.onNodeWithText("confirmed").assertDoesNotExist()
    }

    @Test fun serverSheetShowsInvalidAddressBesideTheFieldWithoutSigningIn() {
        rule.setContent {EhrNexusTheme {LoginScreen {error("Server configuration must not sign in")}}}
        rule.onNodeWithText("Server Settings (Host IP)").performScrollTo().performClick()
        rule.onNodeWithText("API address").performTextReplacement("http://external.example.test/api/v1/")
        rule.onNodeWithText("Save Server URL").performScrollTo().performClick()
        rule.onNodeWithText("Use an HTTPS API URL ending in /api/v1/.").assertIsDisplayed()
        rule.onNodeWithText("Connect to your clinic").assertIsDisplayed()
    }

    @Test fun loginStaysLightInsideADarkParentAndHasNoWhiteLogoBacking() {
        rule.setContent {EhrNexusTheme(darkTheme=true){LoginScreen {error("No sign-in expected")}}}
        rule.onNodeWithText("Welcome back").assertIsDisplayed()
        val pixels=rule.onRoot().captureToImage().toPixelMap()
        assertTrue(pixels[8,8].luminance()>0.8f)
        rule.syntheticScreenshot("login-light-on-dark-device")
    }
    @Test fun failedReadHasBriefDismissibleBottomFeedbackWithoutPersistentRedBanner() {
        rule.setContent {EhrNexusTheme {NativeReadFeedback(true,true)}}
        rule.waitUntil(5000){rule.onAllNodesWithText("Dismiss").fetchSemanticsNodes().isNotEmpty()}
        rule.onNodeWithText("Some records could not refresh. Check this screen and retry.").assertIsDisplayed()
        rule.onNodeWithText("Dismiss").performClick()
        rule.onNodeWithText("Some records could not refresh. Check this screen and retry.").assertDoesNotExist()
    }
    @Test fun loginDoesNotInheritPreviousReadFailureFeedback() {
        rule.setContent {EhrNexusTheme {Column {LoginScreen {};NativeReadFeedback(true,false)}}}
        rule.onNodeWithText("Some records could not refresh. Check this screen and retry.").assertDoesNotExist()
        rule.onNodeWithText("Welcome back").assertIsDisplayed()
    }

    @Test fun patientCareHomeHeroAndTilesKeepExactNavigation() {
        var route=""
        rule.setContent {CarePreview {Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(20.dp),verticalArrangement=Arrangement.spacedBy(16.dp)) {
            CareWelcome("Synthetic Patient")
            CareVisitHero {route="patient_appointments"}
            Row(horizontalArrangement=Arrangement.spacedBy(12.dp)) {
                CareRecordTile("Orders","6 records",androidx.compose.material.icons.Icons.Default.Assignment,0,{route="patient_orders"},Modifier.weight(1f))
                CareRecordTile("Documents","1 record",androidx.compose.material.icons.Icons.Default.Description,1,{route="patient_documents"},Modifier.weight(1f))
            }
        }}}
        rule.syntheticScreenshot("patient-care-home")
        rule.onNodeWithText("Appointments and payments").performClick();assertEquals("patient_appointments",route)
        rule.onNodeWithText("Documents").performScrollTo().performClick();assertEquals("patient_documents",route)
    }
    @Test fun appointmentCardKeepsServerStatusAndExactOpenAction() {
        var opened=false
        rule.setContent {CarePreview {Column(Modifier.fillMaxSize().padding(20.dp)) {
            CarePageIntro("Your next chapter","Care starts with a visit","Plan ahead. Stay close to your care team.",androidx.compose.material.icons.Icons.Default.CalendarToday)
            CareAppointmentCard("Synthetic Doctor","2030-01-07","10:30 AM","cancelled","Not required / legacy",null){opened=true}
        }}}
        rule.onNodeWithText("Booking: cancelled").assertIsDisplayed()
        rule.onNodeWithText("Payment: Not required / legacy").assertIsDisplayed()
        rule.syntheticScreenshot("patient-care-appointment")
        rule.onNodeWithText("Review appointment / payment").assertHeightIsAtLeast(48.dp).performClick();assertTrue(opened)
    }
    @Test fun careEmptyStateSupportsDarkLargeTextWithoutInventedRecords() {
        rule.setContent {CarePreview(dark=true) {val d=LocalDensity.current
            CompositionLocalProvider(LocalDensity provides Density(d.density,1.3f)) {
                Column(Modifier.fillMaxSize().padding(20.dp)) {
                    CarePageIntro("Your care library","Your medicines","Saved instructions, all in one place.",androidx.compose.material.icons.Icons.Default.Medication)
                    CareEmptyState("No medicines to show yet","No matching records on the loaded pages.",androidx.compose.material.icons.Icons.Default.Medication)
                }
            }
        }}
        rule.onNodeWithText("No medicines to show yet").assertIsDisplayed()
        rule.onNodeWithText("No matching records on the loaded pages.").assertIsDisplayed()
        rule.syntheticScreenshot("patient-care-dark-empty")
    }

    @Test fun doctorHeroAndMetricsNavigateWithoutInventingMissingCounts() {
        var route=""
        rule.setContent {CarePreview {Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(20.dp),verticalArrangement=Arrangement.spacedBy(16.dp)) {
            CareWelcome("Synthetic Doctor","YOUR CLINICAL WORKSPACE","Your clinical workspace")
            DoctorHomeHero {route="schedule"}
            Row(horizontalArrangement=Arrangement.spacedBy(12.dp)) {
                DoctorMetric("Appointments",null,androidx.compose.material.icons.Icons.Default.CalendarToday,0,{route="schedule"},Modifier.weight(1f))
                DoctorMetric("Draft visits","3",androidx.compose.material.icons.Icons.Default.EditNote,1,{route="consultations"},Modifier.weight(1f))
            }
        }}}
        rule.syntheticScreenshot("doctor-care-home")
        rule.onNodeWithText("Open today's schedule").performClick();assertEquals("schedule",route)
        rule.onNodeWithText("--").performScrollTo().assertIsDisplayed()
        rule.onNodeWithText("Draft visits").performScrollTo().performClick();assertEquals("consultations",route)
        rule.onNodeWithText("0").assertDoesNotExist()
    }
    @Test fun doctorPatientCardSupportsDarkLargeTextAndKeepsUnknownAgeAndIdentity() {
        var patient=""
        rule.setContent {CarePreview(dark=true) {val d=LocalDensity.current
            CompositionLocalProvider(LocalDensity provides Density(d.density,1.3f)) {
                Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(20.dp),verticalArrangement=Arrangement.spacedBy(16.dp)) {
                    CarePageIntro("Patient directory","People at the heart of care","Find a patient and continue their story.",androidx.compose.material.icons.Icons.Default.People)
                    DoctorPatientCard("Synthetic Patient With A Long Name","Active","N/A","Age unverified","MRN not recorded"){patient="synthetic-exact-patient"}
                }
            }
        }}
        rule.onNodeWithText("Age N/A | Age unverified").performScrollTo().assertIsDisplayed()
        rule.onNodeWithText("MRN not recorded").assertExists()
        rule.syntheticScreenshot("doctor-care-patient-dark-large")
        rule.onNodeWithText("Open patient chart").performScrollTo().assertHeightIsAtLeast(48.dp).performClick()
        assertEquals("synthetic-exact-patient",patient)
    }
    @Test fun doctorQueueBlockedActionCannotStartAndEligibleDraftKeepsItsAction() {
        var opened=false;var resumed=false
        rule.setContent {CarePreview {Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(20.dp),verticalArrangement=Arrangement.spacedBy(16.dp)) {
            DoctorQueueCard("Synthetic Patient","09:00 AM | pending","Doctor assignment is required in scheduling.","Start scheduled visit",false){opened=true}
            DoctorQueueCard("Synthetic Draft","Your private saved draft",null,"Resume saved draft",true){resumed=true}
        }}}
        rule.onNodeWithText("Start scheduled visit").assertIsNotEnabled().performTouchInput {click()}
        assertFalse(opened)
        rule.syntheticScreenshot("doctor-care-queue")
        rule.onNodeWithText("Resume saved draft").performScrollTo().assertIsEnabled().performClick();assertTrue(resumed)
    }

    @Test fun savedClinicalRecordDoesNotShowDatabaseIdsEvenWhenExpanded() {
        val token="AbCdEfGhIjKlMnOp1234"
        val row=com.google.gson.JsonParser.parseString("""{"id":"AbCdEfGhIjKlMnOp1234","name":"Synthetic record","status":"reviewed","details":{"orderId":"HiddenOrderToken12345","instructions":"Keep the saved clinical instruction"}}""").asJsonObject
        rule.setContent {CarePreview {Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(20.dp)) {
            com.example.ehrnexus.ui.screens.doctor.SavedRecord(row,initialExpanded=true)
        }}}
        rule.onNodeWithText(token,substring=true).assertDoesNotExist()
        rule.onNodeWithText("HiddenOrderToken12345",substring=true).assertDoesNotExist()
        rule.onNodeWithText("Keep the saved clinical instruction",substring=true).assertIsDisplayed()
        assertEquals(token,row.get("id").asString)
    }

}


@Composable private fun CarePreview(dark:Boolean=false,content:@Composable ()->Unit) {
    EhrNexusTheme(darkTheme=dark) {
        Surface(Modifier.fillMaxSize(),color=MaterialTheme.colorScheme.background,contentColor=MaterialTheme.colorScheme.onBackground) {content()}
    }
}
