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

private val LightColorScheme = lightColorScheme(
    primary = PrimaryBlue,
    onPrimary = SurfaceWhite,
    primaryContainer = PrimaryLight,
    secondary = SecondarySlate,
    background = BackgroundSlate,
    surface = SurfaceWhite,
    onBackground = TextDark,
    onSurface = TextDark
)

private val DarkColorScheme = darkColorScheme(
    primary = PrimaryBlue,
    onPrimary = SurfaceWhite,
    secondary = SecondarySlate,
    background = Color(0xFF0F172A),
    surface = Color(0xFF1E293B),
    onBackground = BackgroundSlate,
    onSurface = BackgroundSlate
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
            WindowCompat.getInsetsController(window, view).isAppearanceLightStatusBars = !darkTheme
        }
    }

    val density=LocalDensity.current
    val factor=when(preferences.textSize){"large"->1.15f;"larger"->1.3f;else->1f}
    CompositionLocalProvider(LocalDensity provides Density(density.density,density.fontScale*factor)) {
    MaterialTheme(
        colorScheme = colorScheme,
        content = content
    )
    }
}
