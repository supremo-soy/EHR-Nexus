package com.example.ehrnexus
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.dp
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.example.ehrnexus.data.api.WebFeature
import com.example.ehrnexus.ui.components.WebHandoffCard
import com.example.ehrnexus.ui.screens.login.LoginScreen
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class Phase9UiTest {
    @get:Rule val rule=createComposeRule()
    @Test fun unavailableHandoffIsExplicitAndHasAccessibleTouchSizeAtLargeText() {
        rule.setContent { MaterialTheme { val density=LocalDensity.current
            CompositionLocalProvider(LocalDensity provides Density(density.density,2f)) {
                WebHandoffCard(WebFeature.PATIENT_PAYMENTS,"Appointments and payments","Use the web portal for checkout.",webBaseUrl="")
            }
        } }
        rule.onNodeWithText("Open web portal").assertIsNotEnabled().assertHeightIsAtLeast(48.dp)
        rule.onNodeWithText("The clinic web address is not configured for this feature. Contact the clinic.").assertIsDisplayed()
    }
    @Test fun loginEmptyInputHasAnAccessibleErrorWithoutMakingANetworkRequest() {
        rule.setContent { MaterialTheme { LoginScreen { error("Empty credentials cannot navigate") } } }
        rule.onNodeWithText("Sign In",useUnmergedTree=true).performClick()
        rule.onNodeWithText("Please enter a valid email and password.").assertIsDisplayed()
        rule.onNodeWithContentDescription("Show password").assertExists()
    }
    @Test fun forgotPasswordIsAccessibleAndDoesNotSendWithoutAValidEmail() {
        rule.setContent { MaterialTheme { LoginScreen { error("Recovery must not navigate as a signed-in account") } } }
        rule.onNodeWithText("Forgot password?").performScrollTo().performClick()
        rule.onNodeWithText("Reset your password").assertIsDisplayed()
        rule.onNodeWithText("Request reset link").assertIsNotEnabled()
    }
    @Test fun savedDarkThemeAndTextSizeOverrideDeviceWithoutResettingOnComposition() {
        var scale=0f;var luminance=1f
        rule.setContent {
            com.example.ehrnexus.ui.theme.EhrNexusTheme(preferences=com.example.ehrnexus.data.model.AccountPreferences(theme="dark",textSize="larger")) {
                scale=LocalDensity.current.fontScale
                luminance=MaterialTheme.colorScheme.background.luminance()
                androidx.compose.material3.Text("Account preferences")
            }
        }
        rule.onNodeWithText("Account preferences").assertIsDisplayed()
        rule.runOnIdle {org.junit.Assert.assertTrue(scale>=1.3f);org.junit.Assert.assertTrue(luminance<0.3f)}
    }
}
