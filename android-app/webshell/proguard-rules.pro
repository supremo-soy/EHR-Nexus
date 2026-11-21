# EHR Nexus Web keeps no reflection-based APIs; the web bridge uses WebMessageListener
# (no @JavascriptInterface), so R8 defaults are sufficient.
-keep class com.example.ehrnexus.web.ShellActivity { *; }
