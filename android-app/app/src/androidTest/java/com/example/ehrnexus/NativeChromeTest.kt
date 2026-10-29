package com.example.ehrnexus

import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.CompositionLocalProvider
import android.content.Context
import android.graphics.Bitmap
import androidx.test.core.app.ApplicationProvider
import androidx.compose.ui.graphics.asAndroidBitmap
import java.io.File
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.dp
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.example.ehrnexus.ui.components.*
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NativeChromeTest {
    @get:Rule val rule=createComposeRule()
    private fun snapshot(name:String) {
        val context=ApplicationProvider.getApplicationContext<Context>()
        val folder=File(context.getExternalFilesDir(null),"native-ui").apply {mkdirs()}
        File(folder,"$name.png").outputStream().use {rule.onRoot().captureToImage().asAndroidBitmap().compress(Bitmap.CompressFormat.PNG,100,it)}
    }
    @Test fun doctorTabsAreTouchSizedAndNavigateOnceWithoutReopeningCurrentTab() {
        val routes=mutableListOf<String>()
        rule.setContent {MaterialTheme {NativeBottomBar("Doctor","doctor_dashboard",2){routes.add(it)}}}
        rule.onNodeWithText("Home").performClick();assertTrue(routes.isEmpty())
        rule.onNodeWithText("Patients").assertHeightIsAtLeast(48.dp).performClick()
        assertEquals(listOf("patient_list"),routes)
        rule.onNodeWithText("Medicines").assertDoesNotExist()
    }
    @Test fun patientTabsRemainVisibleWithLargeTextAndNoDoctorNavigation() {
        var route=""
        rule.setContent {MaterialTheme(colorScheme=darkColorScheme()) {val d=LocalDensity.current
            CompositionLocalProvider(LocalDensity provides Density(d.density,1.3f)){NativeBottomBar("Patient","patient_dashboard",null){route=it}}
        }}
        rule.onNodeWithText("Visits").assertIsDisplayed().performClick();assertEquals("patient_appointments",route)
        rule.onNodeWithText("Records").assertIsDisplayed()
        rule.onNodeWithText("Patients").assertDoesNotExist()
        snapshot("patient-tabs-dark-large")
    }
    @Test fun morePreservesRoleScopedToolsAndConfirmsSignOut() {
        var signedOut=false
        rule.setContent {MaterialTheme {NativeMoreScreen("Doctor","Synthetic Doctor",3,{}, {signedOut=true})}}
        snapshot("doctor-more-light")
        rule.onNodeWithText("Clinic staff").performScrollTo().assertIsDisplayed()
        rule.onNodeWithText("Sign out").performScrollTo().performClick()
        assertFalse(signedOut)
        rule.onNodeWithText("Cancel").performClick();assertFalse(signedOut)
        rule.onNodeWithText("Sign out").performScrollTo().performClick()
        rule.onNode(hasText("Sign out") and hasAnyAncestor(isDialog())).performClick();assertTrue(signedOut)
    }
    @Test fun primaryAppBarHasNoDuplicateBackButEditorsKeepTheirGuardedBack() {
        var back=0
        rule.setContent {MaterialTheme {Column {
            CompositionLocalProvider(LocalNativeTab provides true){NativeAppBar("Home",onBack={back++})}
            CompositionLocalProvider(LocalNativeTab provides false){NativeAppBar("Private editor",onBack={back++})}
        }}}
        rule.onAllNodesWithContentDescription("Back").assertCountEquals(1)
        rule.onNodeWithContentDescription("Back").assertHeightIsAtLeast(48.dp).performClick();assertEquals(1,back)
    }
}
