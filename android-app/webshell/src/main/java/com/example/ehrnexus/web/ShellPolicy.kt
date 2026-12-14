package com.example.ehrnexus.web

import java.net.URI

/**
 * Pure rules for the website shell (no Android types, so they are unit-tested on the JVM).
 * Only the EHR Nexus website loads inside the app; everything else leaves the app.
 */
object ShellPolicy {

    enum class Navigation { LOAD_IN_APP, OPEN_OUTSIDE, BLOCK }

    /** The website origin as "https://host[:port]", used to restrict the web bridge. */
    fun origin(webUrl: String): String {
        val u = URI(webUrl)
        val port = if (u.port == -1 || u.port == 443) "" else ":${u.port}"
        return "https://${u.host.lowercase()}$port"
    }

    fun isWebsite(url: String?, webUrl: String): Boolean {
        val u = parse(url) ?: return false
        val site = URI(webUrl)
        return u.scheme.equals("https", true) &&
            u.host != null && u.host.equals(site.host, true) &&
            effectivePort(u) == effectivePort(site) &&
            u.userInfo == null
    }

    /** What to do when the page tries to open [url] in the main window. */
    fun navigation(url: String?, webUrl: String): Navigation {
        if (url.isNullOrBlank()) return Navigation.BLOCK
        if (isWebsite(url, webUrl)) return Navigation.LOAD_IN_APP
        val scheme = parse(url)?.scheme?.lowercase() ?: return Navigation.BLOCK
        return when (scheme) {
            "https", "http", "mailto", "tel" -> Navigation.OPEN_OUTSIDE
            else -> Navigation.BLOCK // javascript:, file:, content:, intent:, data:, blob: never navigate the app
        }
    }

    /** Invitation pages the app opens from a tapped link (the same paths as the manifest's App Links). */
    // Clinic administrators and secretaries use the website: their portals are not offered in the app.
    val INVITATION_PATHS = listOf("/doctor/activate", "/patient/activate")

    /**
     * The page to load for a link handed to the app, or null to open the home page instead.
     * Only this website's invitation pages are accepted; the private proof in the #fragment is kept.
     */
    fun incomingLink(url: String?, webUrl: String): String? {
        if (!isWebsite(url, webUrl)) return null
        val path = parse(url)?.path.orEmpty().lowercase().trimEnd('/')
        return if (path in INVITATION_PATHS) url!!.trim() else null
    }

    /** Secretary and administrator portals are not offered in the phone app. */
    fun isUnsupportedPortal(url: String?, webUrl: String): Boolean {
        if (!isWebsite(url, webUrl)) return false
        val path = parse(url)?.path.orEmpty().lowercase()
        return listOf("/secretary", "/admin").any { path == it || path.startsWith("$it/") }
    }

    /** A safe file name for a file handed to another app. */
    fun fileName(hint: String?, mime: String?, stamp: Long): String {
        val base = hint.orEmpty().substringAfterLast('/').substringAfterLast('\\')
            .replace(Regex("[^A-Za-z0-9._ -]"), "_").trim().trimStart('.').take(80)
        val ext = extension(mime)
        val name = base.ifBlank { "EHR-Nexus-document-$stamp" }
        return if (ext != null && !name.lowercase().endsWith(".$ext")) "$name.$ext" else name
    }

    fun extension(mime: String?): String? = when (mime?.substringBefore(';')?.trim()?.lowercase()) {
        "application/pdf" -> "pdf"
        "text/csv" -> "csv"
        "text/calendar" -> "ics"
        "image/png" -> "png"
        "image/jpeg" -> "jpg"
        "text/plain" -> "txt"
        else -> null
    }

    /** Largest file (decoded bytes) the app accepts from the website. */
    const val MAX_FILE_BYTES = 25 * 1024 * 1024

    private fun parse(url: String?): URI? = runCatching { URI(url!!.trim()) }.getOrNull()

    private fun effectivePort(u: URI): Int = if (u.port == -1) 443 else u.port
}
