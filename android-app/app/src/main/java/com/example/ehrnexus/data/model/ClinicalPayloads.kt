package com.example.ehrnexus.data.model

/** Explicit visit mapping. Missing/null measurements never invent patient facts. */
object ClinicalPayloads {
    private val vitals = setOf("bp", "hr", "temp", "temperatureUnit", "weight", "height", "rr", "spo2",
        "supplementalOxygen", "consciousness", "mentalStatus", "spo2Scale", "scale2Authorized", "hypercapnicRespiratoryFailure")
    private val clinical = setOf("sexAtBirth", "cardiovascularInputs", "isPregnant", "allergies", "allergyDetails",
        "allergyStatus", "activeProblems", "chronicConditions")
    private fun measured(value: Any?) = value != null && (value !is String || value.isNotBlank())

    fun patientUpdate(measurements: Map<String, Any?>, inputs: Map<String, Any?>): Map<String, Any?> {
        require((measurements.keys + inputs.keys).all { it in vitals || it in clinical }) { "Unsupported clinical input. Review the visit before signing." }
        val current = (measurements + inputs).filter { it.key in vitals && measured(it.value) }.toMutableMap()
        if (current.containsKey("temp")) current.putIfAbsent("temperatureUnit", "C")
        canonicalScale(current)
        val result = inputs.filter { it.key in clinical && measured(it.value) }.toMutableMap()
        if (current.isNotEmpty()) result["vitals"] = current.toMap()
        return result.toMap()
    }

    fun analysis(measurements: Map<String, Any?>, inputs: Map<String, Any?>): Map<String, Any?> {
        val update = patientUpdate(measurements, inputs)
        @Suppress("UNCHECKED_CAST")
        return (update["vitals"] as? Map<String, Any?>).orEmpty() + update.filterKeys { it != "vitals" }
    }

    /** Recover numeric enum representation only; never relocate old clinical facts. */
    fun recover(command: CompleteEncounterRequest): CompleteEncounterRequest {
        require(command.patientUpdate.keys.all { it == "vitals" || it in clinical }) { "Saved signing request needs clinical review in the web portal." }
        val raw = command.patientUpdate["vitals"]
        require(raw == null || raw is Map<*, *>) { "Saved measurements are invalid. Review the saved signing request." }
        @Suppress("UNCHECKED_CAST")
        val current = (raw as? Map<String, Any?>).orEmpty().toMutableMap()
        require(current.keys.all { it in vitals }) { "Saved clinical fields are misplaced. Review this request before creating a new signing command; do not retry blindly." }
        canonicalScale(current)
        return command.copy(patientUpdate = command.patientUpdate + if (raw != null) mapOf("vitals" to current.toMap()) else emptyMap())
    }

    private fun canonicalScale(values: MutableMap<String, Any?>) {
        val value = values["spo2Scale"] ?: return
        require(value is Number && value.toDouble() in listOf(1.0, 2.0)) { "Choose a valid SpO2 scale." }
        values["spo2Scale"] = value.toInt()
    }
}
