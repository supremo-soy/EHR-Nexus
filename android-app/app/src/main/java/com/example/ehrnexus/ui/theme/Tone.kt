package com.example.ehrnexus.ui.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.ReadOnlyComposable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color

/**
 * Status colours with one fixed meaning each (matching the web StatusPill):
 * green = done, blue = waiting for someone, indigo = being reviewed, rose = problem,
 * slate = neutral. Amber/yellow is never used; warnings are neutral slate.
 * Every value has a light and a dark variant so screens follow the phone's theme.
 */
@Immutable
data class StatusPalette(
    val success: Color, val successContainer: Color, val successBorder: Color,
    val info: Color, val infoContainer: Color, val infoBorder: Color,
    val review: Color, val reviewContainer: Color, val reviewBorder: Color,
    val problem: Color, val problemContainer: Color, val problemBorder: Color,
    val teal: Color, val tealContainer: Color,
    val violet: Color, val violetContainer: Color, val violetBorder: Color,
    val neutral: Color, val neutralContainer: Color,
)

val LightStatusPalette = StatusPalette(
    success = Color(0xFF047857), successContainer = Color(0xFFECFDF5), successBorder = Color(0xFFA7F3D0),
    info = Color(0xFF1D4ED8), infoContainer = Color(0xFFEFF6FF), infoBorder = Color(0xFFBFDBFE),
    review = Color(0xFF4338CA), reviewContainer = Color(0xFFEEF2FF), reviewBorder = Color(0xFFC7D2FE),
    problem = Color(0xFFB91C1C), problemContainer = Color(0xFFFEF2F2), problemBorder = Color(0xFFFECACA),
    teal = Color(0xFF0F766E), tealContainer = Color(0xFFF0FDFA),
    violet = Color(0xFF6D28D9), violetContainer = Color(0xFFF5F3FF), violetBorder = Color(0xFFDDD6FE),
    neutral = Color(0xFF475569), neutralContainer = Color(0xFFF1F5F9),
)

val DarkStatusPalette = StatusPalette(
    success = Color(0xFF6EE7B7), successContainer = Color(0xFF0B3B2E), successBorder = Color(0xFF065F46),
    info = Color(0xFFBFDBFE), infoContainer = Color(0xFF172554), infoBorder = Color(0xFF1E40AF),
    review = Color(0xFFC7D2FE), reviewContainer = Color(0xFF1E1B4B), reviewBorder = Color(0xFF3730A3),
    problem = Color(0xFFFECDD3), problemContainer = Color(0xFF4C0519), problemBorder = Color(0xFF9F1239),
    teal = Color(0xFF99F6E4), tealContainer = Color(0xFF042F2E),
    violet = Color(0xFFDDD6FE), violetContainer = Color(0xFF2E1065), violetBorder = Color(0xFF5B21B6),
    neutral = Color(0xFFCBD5E1), neutralContainer = Color(0xFF29384C),
)

val LocalStatusPalette = staticCompositionLocalOf { LightStatusPalette }

/** Theme-aware colour tokens. Use these instead of fixed hex values in screens. */
object Tone {
    // Neutrals (follow light/dark Material colour scheme)
    val ink: Color @Composable @ReadOnlyComposable get() = MaterialTheme.colorScheme.onSurface
    val muted: Color @Composable @ReadOnlyComposable get() = MaterialTheme.colorScheme.onSurfaceVariant
    val faint: Color @Composable @ReadOnlyComposable get() = MaterialTheme.colorScheme.outline
    val line: Color @Composable @ReadOnlyComposable get() = MaterialTheme.colorScheme.outlineVariant
    val page: Color @Composable @ReadOnlyComposable get() = MaterialTheme.colorScheme.background
    val card: Color @Composable @ReadOnlyComposable get() = MaterialTheme.colorScheme.surface
    val sunken: Color @Composable @ReadOnlyComposable get() = MaterialTheme.colorScheme.surfaceVariant
    // Actions
    val accent: Color @Composable @ReadOnlyComposable get() = MaterialTheme.colorScheme.primary
    val onAccent: Color @Composable @ReadOnlyComposable get() = MaterialTheme.colorScheme.onPrimary
    // Status
    val success: Color @Composable @ReadOnlyComposable get() = LocalStatusPalette.current.success
    val successContainer: Color @Composable @ReadOnlyComposable get() = LocalStatusPalette.current.successContainer
    val successBorder: Color @Composable @ReadOnlyComposable get() = LocalStatusPalette.current.successBorder
    val info: Color @Composable @ReadOnlyComposable get() = LocalStatusPalette.current.info
    val infoContainer: Color @Composable @ReadOnlyComposable get() = LocalStatusPalette.current.infoContainer
    val infoBorder: Color @Composable @ReadOnlyComposable get() = LocalStatusPalette.current.infoBorder
    val review: Color @Composable @ReadOnlyComposable get() = LocalStatusPalette.current.review
    val reviewContainer: Color @Composable @ReadOnlyComposable get() = LocalStatusPalette.current.reviewContainer
    val reviewBorder: Color @Composable @ReadOnlyComposable get() = LocalStatusPalette.current.reviewBorder
    val problem: Color @Composable @ReadOnlyComposable get() = LocalStatusPalette.current.problem
    val problemContainer: Color @Composable @ReadOnlyComposable get() = LocalStatusPalette.current.problemContainer
    val problemBorder: Color @Composable @ReadOnlyComposable get() = LocalStatusPalette.current.problemBorder
    val teal: Color @Composable @ReadOnlyComposable get() = LocalStatusPalette.current.teal
    val tealContainer: Color @Composable @ReadOnlyComposable get() = LocalStatusPalette.current.tealContainer
    val violet: Color @Composable @ReadOnlyComposable get() = LocalStatusPalette.current.violet
    val violetContainer: Color @Composable @ReadOnlyComposable get() = LocalStatusPalette.current.violetContainer
    val violetBorder: Color @Composable @ReadOnlyComposable get() = LocalStatusPalette.current.violetBorder
}
