package com.example.ehrnexus

import android.content.Context
import android.content.ContentValues
import android.graphics.Bitmap
import android.os.Build
import android.provider.MediaStore
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.test.onNode
import androidx.compose.ui.test.isDialog
import androidx.compose.ui.test.junit4.ComposeContentTestRule
import androidx.test.core.app.ApplicationProvider

/** Synthetic test windows only; never linked into the installed production app. */
internal fun ComposeContentTestRule.syntheticScreenshot(name:String,dialog:Boolean=false) {
    require(name.matches(Regex("[a-z0-9-]+")))
    if(Build.VERSION.SDK_INT<29)return // Cloud visual acceptance runs on API 36.
    val context=ApplicationProvider.getApplicationContext<Context>()
    val values=ContentValues().apply {
        put(MediaStore.MediaColumns.DISPLAY_NAME,"$name.png")
        put(MediaStore.MediaColumns.MIME_TYPE,"image/png")
        put(MediaStore.MediaColumns.RELATIVE_PATH,"Download/ehr-native-ui")
        put(MediaStore.MediaColumns.IS_PENDING,1)
    }
    val uri=requireNotNull(context.contentResolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI,values))
    requireNotNull(context.contentResolver.openOutputStream(uri)).use {stream->
        check((if(dialog)onNode(isDialog())else onRoot()).captureToImage().asAndroidBitmap().compress(Bitmap.CompressFormat.PNG,100,stream))
    }
    context.contentResolver.update(uri,ContentValues().apply {put(MediaStore.MediaColumns.IS_PENDING,0)},null,null)
}
