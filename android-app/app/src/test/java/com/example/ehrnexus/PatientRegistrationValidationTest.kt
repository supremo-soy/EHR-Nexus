package com.example.ehrnexus

import com.example.ehrnexus.data.model.PatientRegistrationValidation as Validation
import org.junit.Assert.*
import org.junit.Test

class PatientRegistrationValidationTest {
    @Test fun acceptsAndNormalizesPhilippineMobileAndLandlineNumbers() {
        assertEquals("09171234567", Validation.philippinesPhone("0917 123 4567"))
        assertEquals("09171234567", Validation.philippinesPhone("+63 917 123 4567"))
        assertEquals("0281234567", Validation.philippinesPhone("(02) 8123-4567"))
        assertEquals("0321234567", Validation.philippinesPhone("+63 32 123 4567"))
    }

    @Test fun rejectsMissingForeignMalformedAndIncompleteNumbers() {
        listOf("", "+1 917 123 4567", "9171234567", "0917123456", "091712345678",
            "0917abc1234567", "+6309171234567", "0917+1234567", "02012345")
            .forEach { assertNull("Should reject $it", Validation.philippinesPhone(it)) }
    }

    @Test fun requiresExplicitGenderAndValidEmail() {
        assertFalse(Validation.gender("")); assertFalse(Validation.gender("Not recorded"))
        listOf("Male", "Female", "Other").forEach { assertTrue(Validation.gender(it)) }
        assertFalse(Validation.email("")); assertFalse(Validation.email("patient@"))
        assertFalse(Validation.email("x".repeat(250) + "@example.com"))
        assertTrue(Validation.email(" patient@example.com "))
    }
}
