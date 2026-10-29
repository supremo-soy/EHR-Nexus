package com.example.ehrnexus

import android.content.Context
import android.graphics.Bitmap
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.test.junit4.ComposeContentTestRule
import androidx.test.core.app.ApplicationProvider
import androidx.test.platform.app.InstrumentationRegistry
import java.io.File

/** Synthetic test windows only. Never used by the installed app or with a real account. */
internal fun ComposeContentTestRule.syntheticScreenshot(name:String) {
    require(name.matches(Regex("[a-z0-9-]+")))
    val context=ApplicationProvider.getApplicationContext<Context>()
    val file=File(context.getExternalFilesDir(null),"$name.png")
    file.outputStream().use {onRoot().captureToImage().asAndroidBitmap().compress(Bitmap.CompressFormat.PNG,100,it)}
    // UTP uninstalls the APK after tests and removes its external directory. Copy synthetic
    // evidence before that cleanup; shell access is limited to this disposable test emulator.
    val command="mkdir -p /sdcard/Download/ehr-native-ui && cp ${file.absolutePath} /sdcard/Download/ehr-native-ui/$name.png"
    InstrumentationRegistry.getInstrumentation().uiAutomation.executeShellCommand(command).use {descriptor->
        android.os.ParcelFileDescriptor.AutoCloseInputStream(descriptor).use {it.readBytes()}
    }
    file.delete()
}
