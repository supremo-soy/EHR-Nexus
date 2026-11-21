package com.example.ehrnexus.ui.theme

import android.app.Activity
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.ExperimentalMaterial3ExpressiveApi
import androidx.compose.material3.MaterialExpressiveTheme
import androidx.compose.material3.MotionScheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.SideEffect
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalView
import androidx.core.view.WindowCompat
import com.example.ehrnexus.data.model.AccountPreferences
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.unit.Density
import androidx.compose.material3.Shapes
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.ui.unit.dp

private val LightColorScheme = lightColorScheme(
    primary = RawPrimaryBlue,
    onPrimary = RawSurfaceWhite,
    primaryContainer = RawPrimaryLight,
    onPrimaryContainer = Color(0xFF102A56),
    secondary = Color(0xFF087F87),
    onSecondary = Color.White,
    secondaryContainer = Color(0xFFDDF3EF),
    onSecondaryContainer = Color(0xFF164B47),
    tertiary = Color(0xFF4338CA),
    tertiaryContainer = Color(0xFFEEF2FF),
    onTertiaryContainer = Color(0xFF312E81),
    background = RawBackgroundSlate,
    surface = RawSurfaceWhite,
    onBackground = RawTextDark,
    onSurface = RawTextDark,
    surfaceVariant = Color(0xFFEDF2F8),
    onSurfaceVariant = Color(0xFF46576C),
    outline = Color(0xFF94A3B8),
    outlineVariant = Color(0xFFDCE3ED)
)

private val DarkColorScheme = darkColorScheme(
    // Screens put white text on primary buttons, so dark mode keeps a mid blue.
    primary = Color(0xFF3B82F6),
    onPrimary = Color.White,
    primaryContainer = Color(0xFF183D70),
    onPrimaryContainer = Color(0xFFD9E7FF),
    secondary = Color(0xFF8ED8CB),
    onSecondary = Color(0xFF003B35),
    secondaryContainer = Color(0xFF163F40),
    onSecondaryContainer = Color(0xFFC9F5EB),
    tertiary = Color(0xFFA5B4FC),
    tertiaryContainer = Color(0xFF1E1B4B),
    onTertiaryContainer = Color(0xFFE0E7FF),
    background = Color(0xFF0F172A),
    surface = Color(0xFF1E293B),
    onBackground = RawBackgroundSlate,
    onSurface = RawBackgroundSlate,
    surfaceVariant = Color(0xFF29384C),
    onSurfaceVariant = Color(0xFFC2CDDC),
    outline = Color(0xFF7C8BA1),
    outlineVariant = Color(0xFF405167)
)

@OptIn(ExperimentalMaterial3ExpressiveApi::class)
@Composable
fun EhrNexusTheme(
    preferences: AccountPreferences = AccountPreferences(),
    darkTheme: Boolean = when(preferences.theme) { "dark" -> true; "light" -> false; else -> isSystemInDarkTheme() },
    content: @Composable () -> Unit
) {
    val colorScheme = if (darkTheme) DarkColorScheme else LightColorScheme
    val view = LocalView.current
    if (!view.isInEditMode) {
        SideEffect {
            // Edge-to-edge (enforced on Android 15+): the app draws behind the system bars,
            // so only the bar icon colours are set here.
            val window = (view.context as Activity).window
            WindowCompat.getInsetsController(window, view).isAppearanceLightStatusBars = !darkTheme
            WindowCompat.getInsetsController(window, view).isAppearanceLightNavigationBars = !darkTheme
        }
    }

    val density=LocalDensity.current
    val factor=when(preferences.textSize){"large"->1.15f;"larger"->1.3f;else->1f}
    CompositionLocalProvider(LocalDensity provides Density(density.density,density.fontScale*factor), LocalStatusPalette provides if (darkTheme) DarkStatusPalette else LightStatusPalette) {
    // Material 3 Expressive: springier motion and the expressive component styles.
    MaterialExpressiveTheme(
        colorScheme = colorScheme,
        motionScheme = MotionScheme.expressive(),
        shapes = Shapes(extraSmall=RoundedCornerShape(8.dp),small=RoundedCornerShape(12.dp),medium=RoundedCornerShape(16.dp),large=RoundedCornerShape(24.dp),extraLarge=RoundedCornerShape(28.dp)),
        content = content
    )
    }
}
