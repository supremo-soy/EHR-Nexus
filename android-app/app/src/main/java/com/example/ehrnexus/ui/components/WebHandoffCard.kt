package com.example.ehrnexus.ui.components
import android.content.Intent
import android.net.Uri
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import com.example.ehrnexus.BuildConfig
import com.example.ehrnexus.data.api.PortalLinks
import com.example.ehrnexus.data.api.WebFeature
import com.example.ehrnexus.data.local.SessionManager

@Composable fun WebHandoffCard(feature:WebFeature,title:String,description:String,webBaseUrl:String=BuildConfig.WEB_BASE_URL) {
    val context=LocalContext.current
    val session=remember { SessionManager(context) }
    val url=PortalLinks.url(webBaseUrl,feature,session.getUserRole(),BuildConfig.DEBUG)
    var error by remember { mutableStateOf<String?>(null) }
    OutlinedCard(Modifier.fillMaxWidth()) { Column(Modifier.padding(16.dp),verticalArrangement=Arrangement.spacedBy(8.dp)) {
        Text(title,style=MaterialTheme.typography.titleMedium)
        Text(description,style=MaterialTheme.typography.bodyMedium)
        Text("Sign in separately in your browser. App credentials are not shared.",style=MaterialTheme.typography.bodySmall)
        if(url==null) Text("The clinic web address is not configured for this feature. Contact the clinic.",style=MaterialTheme.typography.bodySmall)
        error?.let { Text(it,color=MaterialTheme.colorScheme.error) }
        Button(enabled=url!=null,onClick={ try { context.startActivity(Intent(Intent.ACTION_VIEW,Uri.parse(url))) } catch (_:Exception) { error="No browser could open the portal. Contact the clinic." } },modifier=Modifier.heightIn(min=48.dp)) { Text("Open web portal") }
    } }
}
