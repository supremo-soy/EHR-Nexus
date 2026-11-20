package com.example.ehrnexus.ui.theme

import androidx.compose.runtime.Composable
import androidx.compose.runtime.ReadOnlyComposable
import androidx.compose.ui.graphics.Color

// Fixed brand values used only to build the light/dark colour schemes in Theme.kt.
val RawPrimaryBlue = Color(0xFF2563EB)
val RawPrimaryLight = Color(0xFFDBEAFE)
val RawBackgroundSlate = Color(0xFFF8FAFC)
val RawSurfaceWhite = Color(0xFFFFFFFF)
val RawTextDark = Color(0xFF1E293B)

// Named colours used by screens. They follow the phone's light/dark theme (see Tone).
// Amber/yellow names are kept for compatibility but render as neutral slate.
val PrimaryBlue: Color @Composable @ReadOnlyComposable get() = Tone.accent
val PrimaryLight: Color @Composable @ReadOnlyComposable get() = Tone.infoContainer
val SecondarySlate: Color @Composable @ReadOnlyComposable get() = Tone.muted
val BackgroundSlate: Color @Composable @ReadOnlyComposable get() = Tone.page
val SurfaceWhite: Color @Composable @ReadOnlyComposable get() = Tone.card
val TextDark: Color @Composable @ReadOnlyComposable get() = Tone.ink
val TextMuted: Color @Composable @ReadOnlyComposable get() = Tone.muted

val SuccessGreen: Color @Composable @ReadOnlyComposable get() = Tone.success
val SuccessBg: Color @Composable @ReadOnlyComposable get() = Tone.successContainer
val WarningAmber: Color @Composable @ReadOnlyComposable get() = Tone.muted
val WarningBg: Color @Composable @ReadOnlyComposable get() = Tone.sunken
val DangerRed: Color @Composable @ReadOnlyComposable get() = Tone.problem
val DangerBg: Color @Composable @ReadOnlyComposable get() = Tone.problemContainer
val BorderSlate: Color @Composable @ReadOnlyComposable get() = Tone.line

val StatBlueStart: Color @Composable @ReadOnlyComposable get() = Tone.infoContainer
val StatBlueEnd: Color @Composable @ReadOnlyComposable get() = Tone.infoContainer
val StatBlueBorder: Color @Composable @ReadOnlyComposable get() = Tone.infoBorder
val StatPurpleStart: Color @Composable @ReadOnlyComposable get() = Tone.violetContainer
val StatPurpleEnd: Color @Composable @ReadOnlyComposable get() = Tone.violetContainer
val StatPurpleBorder: Color @Composable @ReadOnlyComposable get() = Tone.violetBorder
val PurpleIcon: Color @Composable @ReadOnlyComposable get() = Tone.violet
val StatEmeraldStart: Color @Composable @ReadOnlyComposable get() = Tone.successContainer
val StatEmeraldEnd: Color @Composable @ReadOnlyComposable get() = Tone.successContainer
val StatEmeraldBorder: Color @Composable @ReadOnlyComposable get() = Tone.successBorder
val EmeraldIcon: Color @Composable @ReadOnlyComposable get() = Tone.success
val StatAmberStart: Color @Composable @ReadOnlyComposable get() = Tone.sunken
val StatAmberEnd: Color @Composable @ReadOnlyComposable get() = Tone.sunken
val StatAmberBorder: Color @Composable @ReadOnlyComposable get() = Tone.line
val AmberIcon: Color @Composable @ReadOnlyComposable get() = Tone.muted

// Compatibility aliases
val MedicalBlue: Color @Composable @ReadOnlyComposable get() = Tone.accent
val MedicalBlueLight: Color @Composable @ReadOnlyComposable get() = Tone.infoContainer
val MedicalBlueDark: Color @Composable @ReadOnlyComposable get() = Tone.info
val BackgroundLight: Color @Composable @ReadOnlyComposable get() = Tone.page
val SurfaceLight: Color @Composable @ReadOnlyComposable get() = Tone.card
val TextPrimary: Color @Composable @ReadOnlyComposable get() = Tone.ink
val TextSecondary: Color @Composable @ReadOnlyComposable get() = Tone.muted
val AlertRed: Color @Composable @ReadOnlyComposable get() = Tone.problem
val AlertRedBg: Color @Composable @ReadOnlyComposable get() = Tone.problemContainer
val CardBorder: Color @Composable @ReadOnlyComposable get() = Tone.line
