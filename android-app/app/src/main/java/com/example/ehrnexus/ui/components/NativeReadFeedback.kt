package com.example.ehrnexus.ui.components

import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier

/** Brief feedback for a newly failed read. Each screen retains its own inline error/retry. */
@Composable
fun NativeReadFeedback(failed:Boolean,enabled:Boolean,modifier:Modifier=Modifier) {
    val state=remember {SnackbarHostState()}
    LaunchedEffect(failed && enabled) {
        if(failed && enabled)state.showSnackbar("Some records could not refresh. Check this screen and retry.",
            actionLabel="Dismiss",duration=SnackbarDuration.Short)
        else state.currentSnackbarData?.dismiss()
    }
    SnackbarHost(state,modifier=modifier)
}
