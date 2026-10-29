package com.example.ehrnexus.ui.components

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.content.pm.PackageManager
import com.example.ehrnexus.data.model.PatientBooking

/** Send only an allowlisted hosted checkout URL to an OS browser, with no app credentials. */
object HostedCheckout {
    fun open(context:Context,url:String) {
        require(PatientBooking.checkoutUrl(url))
        val manager=context.packageManager
        val browser=Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_APP_BROWSER)
        val browsers=manager.queryIntentActivities(browser,0).map {it.activityInfo.packageName}.toSet()
        val view=Intent(Intent.ACTION_VIEW,Uri.parse(url)).addCategory(Intent.CATEGORY_BROWSABLE)
        val preferred=manager.resolveActivity(view,PackageManager.MATCH_DEFAULT_ONLY)?.activityInfo?.packageName
        val selected=preferred?.takeIf {it in browsers}?:browsers.firstOrNull()?:throw IllegalStateException("Browser unavailable")
        context.startActivity(view.setPackage(selected))
    }
}
