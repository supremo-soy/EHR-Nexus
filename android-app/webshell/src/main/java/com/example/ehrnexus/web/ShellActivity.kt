package com.example.ehrnexus.web

import android.annotation.SuppressLint
import android.content.ActivityNotFoundException
import android.content.Intent
import android.content.res.Configuration
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.net.Uri
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.util.Base64
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.webkit.CookieManager
import android.webkit.PermissionRequest
import android.webkit.RenderProcessGoneDetail
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebSettings
import android.webkit.WebStorage
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Button
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.TextView
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.addCallback
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.content.ContextCompat
import androidx.core.content.FileProvider
import androidx.core.splashscreen.SplashScreen.Companion.installSplashScreen
import androidx.core.view.ViewCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.webkit.WebSettingsCompat
import androidx.webkit.WebViewCompat
import androidx.webkit.WebViewFeature
import org.json.JSONObject
import java.io.File
import java.util.concurrent.Executors

/**
 * EHR Nexus Web: shows the EHR Nexus website full-screen and adds what a website cannot do
 * on its own (file picker, opening PDFs, back button, offline screen). Only the website's own
 * origin loads inside the app; other links open in the phone's browser.
 */
class ShellActivity : ComponentActivity() {

    private val webUrl = BuildConfig.WEB_URL
    private val origin by lazy { ShellPolicy.origin(webUrl) }
    private val io = Executors.newSingleThreadExecutor()
    private val main = Handler(Looper.getMainLooper())

    private lateinit var root: FrameLayout
    private lateinit var web: WebView
    private lateinit var progress: ProgressBar
    private lateinit var offline: View
    private lateinit var portalNotice: View

    private var firstPageShown = false
    private var mainFrameFailed = false
    private var bridgeAtDocumentStart = false
    private var fileCallback: ValueCallback<Array<Uri>>? = null

    private val pickFiles = registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
        val callback = fileCallback
        fileCallback = null
        callback?.onReceiveValue(WebChromeClient.FileChooserParams.parseResult(result.resultCode, result.data))
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        val splash = installSplashScreen()
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        val started = SystemClock.uptimeMillis()
        // Keep the splash until the website first paints (at most 4 seconds).
        splash.setKeepOnScreenCondition { !firstPageShown && SystemClock.uptimeMillis() - started < 4000 }

        buildViews()
        configureWebView()
        // A tapped invitation link (App Link) opens that page; otherwise restore or open the home page.
        val link = if (savedInstanceState == null) ShellPolicy.incomingLink(intent?.dataString, webUrl) else null
        when {
            link != null -> web.loadUrl(link)
            savedInstanceState == null || web.restoreState(savedInstanceState) == null -> web.loadUrl(webUrl)
        }

        onBackPressedDispatcher.addCallback(this) {
            when {
                portalNotice.visibility == View.VISIBLE || offline.visibility == View.VISIBLE -> finish()
                web.canGoBack() -> web.goBack()
                else -> finish()
            }
        }
    }

    // ---------------------------------------------------------------- views

    private fun buildViews() {
        root = FrameLayout(this).apply { setBackgroundColor(color(R.color.shell_background)) }
        web = WebView(this).apply { visibility = View.INVISIBLE }
        progress = ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal).apply {
            max = 100
            visibility = View.GONE
            progressTintList = android.content.res.ColorStateList.valueOf(color(R.color.shell_action))
        }
        offline = messageView(
            R.string.offline_title, R.string.offline_body,
            getString(R.string.retry) to { retry() },
            null
        )
        portalNotice = messageView(
            R.string.role_title, R.string.role_body,
            getString(R.string.open_browser) to { openOutside(webUrl) },
            getString(R.string.sign_out) to { signOut() }
        )
        root.addView(web, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
        root.addView(progress, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(3)).apply { gravity = Gravity.TOP })
        root.addView(offline, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
        root.addView(portalNotice, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
        setContentView(root)

        // Edge-to-edge: keep the website clear of the status bar, navigation bar and keyboard.
        ViewCompat.setOnApplyWindowInsetsListener(root) { view, insets ->
            val bars = insets.getInsets(WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.displayCutout() or WindowInsetsCompat.Type.ime())
            view.setPadding(bars.left, bars.top, bars.right, bars.bottom)
            WindowInsetsCompat.CONSUMED
        }
        val night = (resources.configuration.uiMode and Configuration.UI_MODE_NIGHT_MASK) == Configuration.UI_MODE_NIGHT_YES
        WindowCompat.getInsetsController(window, root).apply {
            isAppearanceLightStatusBars = !night
            isAppearanceLightNavigationBars = !night
        }
    }

    private fun messageView(title: Int, body: Int, primary: Pair<String, () -> Unit>, secondary: Pair<String, () -> Unit>?): View =
        LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER
            setPadding(dp(32), dp(32), dp(32), dp(32))
            setBackgroundColor(color(R.color.shell_background))
            visibility = View.GONE
            isClickable = true
            addView(ImageView(context).apply {
                setImageResource(R.drawable.ehr_nexus_mark)
                contentDescription = null
            }, LinearLayout.LayoutParams(dp(64), dp(64)).apply { bottomMargin = dp(20) })
            addView(TextView(context).apply {
                setText(title); textSize = 20f; setTypeface(typeface, Typeface.BOLD)
                setTextColor(color(R.color.shell_text)); gravity = Gravity.CENTER
            })
            addView(TextView(context).apply {
                setText(body); textSize = 15f; setTextColor(color(R.color.shell_muted)); gravity = Gravity.CENTER
                setLineSpacing(0f, 1.2f)
            }, LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply { topMargin = dp(8); bottomMargin = dp(24) })
            addView(button(primary.first, filled = true, primary.second))
            secondary?.let { addView(button(it.first, filled = false, it.second), LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply { topMargin = dp(8) }) }
        }

    private fun button(label: String, filled: Boolean, onClick: () -> Unit) = Button(this).apply {
        text = label
        isAllCaps = false
        textSize = 15f
        minHeight = dp(48)
        minWidth = dp(200)
        setPadding(dp(24), 0, dp(24), 0)
        stateListAnimator = null
        setTextColor(if (filled) 0xFFFFFFFF.toInt() else color(R.color.shell_action))
        background = GradientDrawable().apply {
            cornerRadius = dp(24).toFloat()
            if (filled) setColor(color(R.color.shell_action)) else { setColor(0x00000000); setStroke(dp(1), color(R.color.shell_action)) }
        }
        setOnClickListener { onClick() }
    }

    // ---------------------------------------------------------------- web view

    @SuppressLint("SetJavaScriptEnabled")
    private fun configureWebView() {
        WebView.setWebContentsDebuggingEnabled(BuildConfig.DEBUG)
        web.settings.apply {
            javaScriptEnabled = true          // the website is a JavaScript app
            domStorageEnabled = true          // keeps the sign-in session between opens
            allowFileAccess = false
            allowContentAccess = false
            setSupportMultipleWindows(false)
            javaScriptCanOpenWindowsAutomatically = false
            mixedContentMode = WebSettings.MIXED_CONTENT_NEVER_ALLOW
            mediaPlaybackRequiresUserGesture = true
            setGeolocationEnabled(false)
            userAgentString = "$userAgentString EHRNexusAndroidWeb/${BuildConfig.VERSION_NAME}"
        }
        if (WebViewFeature.isFeatureSupported(WebViewFeature.ALGORITHMIC_DARKENING)) {
            // The website has its own dark mode; never let the WebView invert its colours.
            WebSettingsCompat.setAlgorithmicDarkeningAllowed(web.settings, false)
        }
        CookieManager.getInstance().apply {
            setAcceptCookie(true)
            setAcceptThirdPartyCookies(web, false)
        }

        // The file bridge is available only to the website's own origin, in the main frame.
        if (WebViewFeature.isFeatureSupported(WebViewFeature.WEB_MESSAGE_LISTENER)) {
            WebViewCompat.addWebMessageListener(web, ShellBridge.NAME, setOf(origin)) { _, message, _, isMainFrame, _ ->
                if (isMainFrame) message.data?.let { onBridgeMessage(it) }
            }
            if (WebViewFeature.isFeatureSupported(WebViewFeature.DOCUMENT_START_SCRIPT)) {
                WebViewCompat.addDocumentStartJavaScript(web, ShellBridge.SCRIPT, setOf(origin))
                bridgeAtDocumentStart = true
            }
        }

        web.setDownloadListener { url, _, _, _, _ ->
            if (url.startsWith("https://") || url.startsWith("http://")) openOutside(url)
        }

        web.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
                if (!request.isForMainFrame) return false
                return when (ShellPolicy.navigation(request.url.toString(), webUrl)) {
                    ShellPolicy.Navigation.LOAD_IN_APP -> false
                    ShellPolicy.Navigation.OPEN_OUTSIDE -> { openOutside(request.url.toString()); true }
                    ShellPolicy.Navigation.BLOCK -> true
                }
            }

            override fun onPageStarted(view: WebView, url: String?, favicon: android.graphics.Bitmap?) {
                mainFrameFailed = false
            }

            override fun onPageCommitVisible(view: WebView, url: String?) {
                // Show the page at its first frame (the website's own skeleton), not after every file has loaded.
                if (!mainFrameFailed) {
                    offline.visibility = View.GONE
                    web.visibility = View.VISIBLE
                    firstPageShown = true
                }
            }

            override fun onPageFinished(view: WebView, url: String?) {
                if (!bridgeAtDocumentStart && ShellPolicy.isWebsite(url, webUrl)) view.evaluateJavascript(ShellBridge.SCRIPT, null)
                if (!mainFrameFailed) {
                    offline.visibility = View.GONE
                    web.visibility = View.VISIBLE
                    firstPageShown = true
                }
            }

            override fun onReceivedError(view: WebView, request: WebResourceRequest, error: WebResourceError) {
                if (request.isForMainFrame) showOffline()
            }

            override fun doUpdateVisitedHistory(view: WebView, url: String?, isReload: Boolean) {
                // Single-page navigation (history.pushState) also lands here.
                portalNotice.visibility = if (ShellPolicy.isUnsupportedPortal(url, webUrl)) View.VISIBLE else View.GONE
            }

            override fun onRenderProcessGone(view: WebView, detail: RenderProcessGoneDetail): Boolean {
                // The web engine stopped (low memory or crash): start a fresh screen instead of closing the app.
                root.removeView(web)
                web.destroy()
                recreate()
                return true
            }
        }

        web.webChromeClient = object : WebChromeClient() {
            override fun onProgressChanged(view: WebView, newProgress: Int) {
                progress.progress = newProgress
                progress.visibility = if (newProgress in 1..99) View.VISIBLE else View.GONE
            }

            override fun onShowFileChooser(view: WebView, callback: ValueCallback<Array<Uri>>, params: FileChooserParams): Boolean {
                fileCallback?.onReceiveValue(null)
                fileCallback = callback
                return try {
                    pickFiles.launch(params.createIntent())
                    true
                } catch (e: ActivityNotFoundException) {
                    fileCallback = null
                    callback.onReceiveValue(null)
                    toast(R.string.no_file_picker)
                    true
                }
            }

            override fun onPermissionRequest(request: PermissionRequest) {
                request.deny() // the website does not use the camera, microphone or other device APIs
            }
        }
    }

    // ---------------------------------------------------------------- bridge

    private fun onBridgeMessage(raw: String) {
        val message = runCatching { JSONObject(raw) }.getOrNull() ?: return
        when (message.optString("type")) {
            "file" -> saveAndOpen(message.optString("data"), message.optString("mime"), message.optString("name"))
            "open" -> {
                val url = message.optString("url")
                when (ShellPolicy.navigation(url, webUrl)) {
                    ShellPolicy.Navigation.LOAD_IN_APP -> web.loadUrl(url)
                    ShellPolicy.Navigation.OPEN_OUTSIDE -> openOutside(url)
                    ShellPolicy.Navigation.BLOCK -> Unit
                }
            }
            "error" -> toast(R.string.file_failed)
        }
    }

    private fun saveAndOpen(base64: String, mime: String, name: String) {
        if (base64.length.toLong() * 3 / 4 > ShellPolicy.MAX_FILE_BYTES) { toast(R.string.file_too_large); return }
        val type = mime.ifBlank { "application/octet-stream" }
        io.execute {
            val file = runCatching {
                val dir = File(cacheDir, "shared").apply { mkdirs() }
                // Files are temporary: remove ones older than a day.
                dir.listFiles()?.filter { System.currentTimeMillis() - it.lastModified() > 86_400_000L }?.forEach { it.delete() }
                File(dir, ShellPolicy.fileName(name, type, System.currentTimeMillis())).apply {
                    writeBytes(Base64.decode(base64, Base64.DEFAULT))
                }
            }.getOrNull()
            main.post {
                if (file == null) { toast(R.string.file_failed); return@post }
                val uri = FileProvider.getUriForFile(this, "$packageName.files", file)
                val view = Intent(Intent.ACTION_VIEW).setDataAndType(uri, type).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                try {
                    startActivity(view)
                } catch (e: ActivityNotFoundException) {
                    val share = Intent(Intent.ACTION_SEND).setType(type).putExtra(Intent.EXTRA_STREAM, uri).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                    try { startActivity(Intent.createChooser(share, getString(R.string.save_or_share))) } catch (e2: ActivityNotFoundException) { toast(R.string.no_viewer) }
                }
            }
        }
    }

    // ---------------------------------------------------------------- actions

    private fun openOutside(url: String) {
        try {
            startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)).addCategory(Intent.CATEGORY_BROWSABLE))
        } catch (e: ActivityNotFoundException) {
            toast(R.string.no_viewer)
        }
    }

    private fun showOffline() {
        mainFrameFailed = true
        firstPageShown = true
        web.visibility = View.INVISIBLE
        offline.visibility = View.VISIBLE
    }

    private fun retry() {
        offline.visibility = View.GONE
        val current = web.url
        if (current.isNullOrBlank() || !ShellPolicy.isWebsite(current, webUrl)) web.loadUrl(webUrl) else web.reload()
    }

    /** Clears this app's sign-in (website storage and cookies) and returns to the login page. */
    private fun signOut() {
        web.evaluateJavascript(
            "try{localStorage.clear();sessionStorage.clear();if(indexedDB.databases){indexedDB.databases().then(function(d){d.forEach(function(x){indexedDB.deleteDatabase(x.name);});});}}catch(e){}",
            null
        )
        WebStorage.getInstance().deleteAllData()
        CookieManager.getInstance().removeAllCookies(null)
        web.clearHistory()
        portalNotice.visibility = View.GONE
        main.postDelayed({ web.loadUrl(webUrl) }, 400)
    }

    // ---------------------------------------------------------------- lifecycle

    /** The app is already open (single task) and another invitation link was tapped. */
    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        ShellPolicy.incomingLink(intent.dataString, webUrl)?.let { link ->
            portalNotice.visibility = View.GONE
            web.loadUrl(link)
        }
    }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        web.saveState(outState)
    }

    override fun onResume() { super.onResume(); web.onResume() }
    override fun onPause() { web.onPause(); CookieManager.getInstance().flush(); super.onPause() }

    override fun onDestroy() {
        fileCallback?.onReceiveValue(null)
        fileCallback = null
        io.shutdown()
        if (web.parent != null) { root.removeView(web); web.destroy() }
        super.onDestroy()
    }

    private fun toast(text: Int) = Toast.makeText(this, text, Toast.LENGTH_LONG).show()
    private fun color(id: Int) = ContextCompat.getColor(this, id)
    private fun dp(value: Int) = (value * resources.displayMetrics.density).toInt()
}
