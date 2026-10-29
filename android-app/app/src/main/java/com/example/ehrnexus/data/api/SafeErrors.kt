package com.example.ehrnexus.data.api

import java.io.IOException
enum class WorkspaceProblem(val guidance:String) {
    LINK("This private draft belongs to a different booking. Resume its linked draft through the consultation queue; no notes were changed."),
    PATIENT("The saved signing request does not match this canonical patient. Clinic review is required."),
    PRESERVE("The exact signing command could not be secured. No new signing request was sent; your editable inputs are retained."),
    REMOTE("The server draft differs from this signing request. Review its current version; nothing was merged or overwritten.")
}
class WorkspaceProblemException(val problem:WorkspaceProblem):IOException(problem.guidance)

// Provider bodies and exception text must not become UI messages.
class SafeApiException(val status: Int, reference: String? = null) : IOException(
    when (status) {
        401 -> "Your session expired. Sign in again."
        403 -> "This account cannot access these records."
        409 -> "The record changed. Reload before continuing."
        400, 422 -> "Review the required fields and accepted values."
        428 -> "Confirm your sign-in in this app before continuing."
        429 -> "Too many requests. Wait before trying again."
        else -> "The request could not be confirmed. Refresh records before retrying; a submitted change may already have completed."
    } + (reference?.takeIf { it.matches(Regex("[a-f0-9]{32}")) }?.let { " Support reference: $it" } ?: "")
)

fun <T> retrofit2.Response<T>.safeFailure() = SafeApiException(code(), headers()["X-Request-ID"])
fun safeFailureMessage(error: Throwable, fallback: String): String =
    if(error is WorkspaceProblemException)error.problem.guidance else if (error is SafeApiException) error.message ?: fallback else fallback
