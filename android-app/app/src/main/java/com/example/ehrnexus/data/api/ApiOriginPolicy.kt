package com.example.ehrnexus.data.api

import java.net.URI

/** Only the configured HTTPS origin or explicit local test endpoints may receive credentials. */
object ApiOriginPolicy {
    fun allows(url: String, configured: String, debug: Boolean): Boolean = try {
        val candidate = URI(url)
        val target = URI(configured)
        val shapeValid = !candidate.host.isNullOrBlank() && candidate.userInfo == null &&
            candidate.query == null && candidate.fragment == null && candidate.path.trimEnd('/') == "/api/v1"
        val defaultPort = { uri: URI -> if (uri.port == -1 && uri.scheme == "https") 443 else uri.port }
        val configuredOrigin = candidate.scheme == "https" && target.scheme == "https" &&
            candidate.host.equals(target.host, ignoreCase = true) && defaultPort(candidate) == defaultPort(target)
        // Only instrumentation/USB/emulator loopback endpoints are allowed without TLS.
        val localTest = debug && candidate.scheme == "http" &&
            candidate.host in setOf("127.0.0.1", "localhost", "10.0.2.2")
        shapeValid && (configuredOrigin || localTest)
    } catch (_: Exception) { false }
}
