package com.example.ehrnexus.ui.theme

import android.app.Activity
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.SideEffect
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.toArgb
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
    primary = PrimaryBlue,
    onPrimary = SurfaceWhite,
    primaryContainer = PrimaryLight,
    onPrimaryContainer = Color(0xFF102A56),
    secondary = Color(0xFF087F87),
    onSecondary = Color.White,
    secondaryContainer = Color(0xFFDDF3EF),
    onSecondaryContainer = Color(0xFF164B47),
    tertiary = Color(0xFF946018),
    tertiaryContainer = Color(0xFFFFEDCF),
    onTertiaryContainer = Color(0xFF654212),
    background = BackgroundSlate,
    surface = SurfaceWhite,
    onBackground = TextDark,
    onSurface = TextDark,
    surfaceVariant = Color(0xFFEDF2F8),
    onSurfaceVariant = Color(0xFF46576C),
    outlineVariant = Color(0xFFDCE3ED)
)

private val DarkColorScheme = darkColorScheme(
    primary = Color(0xFFA7C7FF),
    onPrimary = Color(0xFF092C62),
    primaryContainer = Color(0xFF183D70),
    onPrimaryContainer = Color(0xFFD9E7FF),
    secondary = Color(0xFF8ED8CB),
    onSecondary = Color(0xFF003B35),
    secondaryContainer = Color(0xFF163F40),
    onSecondaryContainer = Color(0xFFC9F5EB),
    tertiary = Color(0xFFF4C980),
    tertiaryContainer = Color(0xFF4C3A21),
    onTertiaryContainer = Color(0xFFFFE6BC),
    background = Color(0xFF0F172A),
    surface = Color(0xFF1E293B),
    onBackground = BackgroundSlate,
    onSurface = BackgroundSlate,
    surfaceVariant = Color(0xFF29384C),
    onSurfaceVariant = Color(0xFFC2CDDC),
    outlineVariant = Color(0xFF405167)
)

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
            val window = (view.context as Activity).window
            window.statusBarColor = colorScheme.surface.toArgb()
            window.navigationBarColor = colorScheme.surface.toArgb()
            WindowCompat.getInsetsController(window, view).isAppearanceLightStatusBars = !darkTheme
            WindowCompat.getInsetsController(window, view).isAppearanceLightNavigationBars = !darkTheme
        }
    }

    val density=LocalDensity.current
    val factor=when(preferences.textSize){"large"->1.15f;"larger"->1.3f;else->1f}
    CompositionLocalProvider(LocalDensity provides Density(density.density,density.fontScale*factor)) {
    MaterialTheme(
        colorScheme = colorScheme,
        shapes = Shapes(extraSmall=RoundedCornerShape(8.dp),small=RoundedCornerShape(12.dp),medium=RoundedCornerShape(16.dp),large=RoundedCornerShape(24.dp),extraLarge=RoundedCornerShape(28.dp)),
        content = content
    )
    }
}
