package com.example.ehrnexus.data.model

/** Validates Philippine phone number formats, without claiming a number is active. */
object PatientRegistrationValidation {
    fun philippinesPhone(value: String): String? {
        val input = value.trim()
        if (input.isEmpty() || input.length > 40 || !input.matches(Regex("[+0-9() .-]+"))) return null
        val compact = input.replace(Regex("[() .-]"), "")
        val national = when {
            compact.startsWith("+63") -> compact.substring(3)
            compact.startsWith("0") -> compact.substring(1)
            else -> return null
        }
        val valid = national.matches(Regex("9[0-9]{9}")) ||
            national.matches(Regex("2[0-9]{8}")) ||
            national.matches(Regex("[3-8][0-9]{8,9}"))
        return if (valid) "0$national" else null
    }

    fun gender(value: String) = value in setOf("Male", "Female", "Other")

    fun email(value: String): Boolean {
        val trimmed = value.trim()
        return trimmed.length in 1..254 && trimmed.matches(Regex("[^@\\s]+@[^@\\s]+\\.[^@\\s]+"))
    }
}
