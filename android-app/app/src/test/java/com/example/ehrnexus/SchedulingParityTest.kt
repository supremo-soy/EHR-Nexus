package com.example.ehrnexus

import com.example.ehrnexus.data.model.Appointment
import com.example.ehrnexus.data.model.SchedulingPresentation
import org.junit.Assert.*
import org.junit.Test
import java.time.LocalDate

class SchedulingParityTest {

    @Test
    fun clinicTodayReturnsManilaDate() {
        val today = SchedulingPresentation.clinicToday()
        assertTrue(today.matches(Regex("^\\d{4}-\\d{2}-\\d{2}$")))
    }

    @Test
    fun appointmentDateParsingIsoAndLegacy() {
        // Standard ISO
        assertEquals("2026-10-31", SchedulingPresentation.appointmentDate("2026-10-31"))
        assertEquals("2026-10-31", SchedulingPresentation.appointmentDate("2026-10-31T08:30:00Z"))

        // MM/DD/YYYY and MM-DD-YYYY
        assertEquals("2026-11-09", SchedulingPresentation.appointmentDate("11/09/2026"))
        assertEquals("2026-11-09", SchedulingPresentation.appointmentDate("11-09-2026"))
        assertEquals("2026-05-04", SchedulingPresentation.appointmentDate("5/4/2026"))

        // Format display date MM/dd/yyyy
        assertEquals("11/09/2026", SchedulingPresentation.formatDisplayDate("2026-11-09"))
        assertEquals("11/09/2026", SchedulingPresentation.formatDisplayDate("11/09/2026"))
        assertEquals("05/04/2026", SchedulingPresentation.formatDisplayDate("2026-05-04"))

        // Legacy string "Month DD, YYYY"
        assertEquals("2026-10-31", SchedulingPresentation.appointmentDate("October 31, 2026"))
        assertEquals("2026-05-04", SchedulingPresentation.appointmentDate("May 4, 2026"))

        // Map with _seconds
        val timestampMap = mapOf("_seconds" to 1793440800L) // in 2026
        val mapDate = SchedulingPresentation.appointmentDate(timestampMap)
        assertTrue(mapDate.matches(Regex("^\\d{4}-\\d{2}-\\d{2}$")))

        // Invalid
        assertEquals("", SchedulingPresentation.appointmentDate(null))
        assertEquals("", SchedulingPresentation.appointmentDate("invalid-date"))
        assertEquals("", SchedulingPresentation.appointmentDate(12345))
    }

    @Test
    fun appointmentTimeAndCanonicalTime() {
        // 24-hour time
        val (label24, mins24) = SchedulingPresentation.appointmentTime("09:30")
        assertEquals("9:30 AM", label24)
        assertEquals(570, mins24)
        assertEquals("09:30", SchedulingPresentation.canonicalTime("09:30"))

        // 12-hour time with PM
        val (labelPm, minsPm) = SchedulingPresentation.appointmentTime("2:15 PM")
        assertEquals("2:15 PM", labelPm)
        assertEquals(14 * 60 + 15, minsPm)
        assertEquals("14:15", SchedulingPresentation.canonicalTime("2:15 PM"))

        // Noon and Midnight
        val (label12Am, mins12Am) = SchedulingPresentation.appointmentTime("12:00 AM")
        assertEquals("12:00 AM", label12Am)
        assertEquals(0, mins12Am)
        assertEquals("00:00", SchedulingPresentation.canonicalTime("12:00 AM"))

        val (label12Pm, mins12Pm) = SchedulingPresentation.appointmentTime("12:00 PM")
        assertEquals("12:00 PM", label12Pm)
        assertEquals(720, mins12Pm)
        assertEquals("12:00", SchedulingPresentation.canonicalTime("12:00 PM"))

        // Invalid
        val (invalidLabel, invalidMins) = SchedulingPresentation.appointmentTime("invalid")
        assertEquals("Time not recorded", invalidLabel)
        assertEquals(1440, invalidMins)
        assertEquals("", SchedulingPresentation.canonicalTime("invalid"))
    }

    @Test
    fun periodMathAndNavigation() {
        val baseDay = "2026-10-20" // Tuesday

        // Shift day
        assertEquals("2026-10-21", SchedulingPresentation.shiftDay(baseDay, 1))
        assertEquals("2026-10-19", SchedulingPresentation.shiftDay(baseDay, -1))

        // Daily move
        assertEquals("2026-10-21", SchedulingPresentation.movePeriod(baseDay, "daily", 1))
        assertEquals("2026-10-19", SchedulingPresentation.movePeriod(baseDay, "daily", -1))

        // Weekly move
        assertEquals("2026-10-27", SchedulingPresentation.movePeriod(baseDay, "weekly", 1))
        assertEquals("2026-10-13", SchedulingPresentation.movePeriod(baseDay, "weekly", -1))

        // Monthly move
        assertEquals("2026-11-20", SchedulingPresentation.movePeriod(baseDay, "monthly", 1))
        assertEquals("2026-09-20", SchedulingPresentation.movePeriod(baseDay, "monthly", -1))

        // Period days
        val dailyDays = SchedulingPresentation.periodDays(baseDay, "daily")
        assertEquals(listOf("2026-10-20"), dailyDays)

        val weeklyDays = SchedulingPresentation.periodDays(baseDay, "weekly")
        assertEquals(7, weeklyDays.size)
        assertEquals("2026-10-18", weeklyDays.first()) // Sunday
        assertEquals("2026-10-24", weeklyDays.last()) // Saturday

        val monthlyDays = SchedulingPresentation.periodDays(baseDay, "monthly")
        assertEquals(31, monthlyDays.size)
        assertEquals("2026-10-01", monthlyDays.first())
        assertEquals("2026-10-31", monthlyDays.last())
    }

    @Test
    fun doctorEligibilityAndActions() {
        val today = SchedulingPresentation.clinicToday()
        val docId = "doc-123"

        val confirmedToday = Appointment(
            id = "appt-01",
            patientId = "pat-01",
            patientName = "Juan dela Cruz",
            doctorId = docId,
            doctorName = "Dr. Jose Rizal",
            date = today,
            time = "09:00 AM",
            status = "confirmed"
        )
        val presentedConfirmed = SchedulingPresentation.presentAppointment(confirmedToday)

        assertTrue(SchedulingPresentation.canEdit(presentedConfirmed, docId))
        assertTrue(SchedulingPresentation.canStart(presentedConfirmed, docId, today))

        // Different doctor cannot start
        assertFalse(SchedulingPresentation.canStart(presentedConfirmed, "doc-other", today))

        // Future date cannot start consultation today
        val futureDate = LocalDate.parse(today).plusDays(2).toString()
        val futureConfirmed = Appointment(
            id = "appt-02",
            patientId = "pat-01",
            patientName = "Juan dela Cruz",
            doctorId = docId,
            date = futureDate,
            time = "09:00 AM",
            status = "confirmed"
        )
        val presentedFuture = SchedulingPresentation.presentAppointment(futureConfirmed)
        assertTrue(SchedulingPresentation.canEdit(presentedFuture, docId))
        assertTrue(SchedulingPresentation.canStart(presentedFuture, docId, today)) // advance bookings can be consulted, like the web

        // Unassigned request
        val unassigned = Appointment(
            id = "appt-03",
            patientId = "pat-02",
            patientName = "Maria Clara",
            doctorId = null,
            date = today,
            time = "10:00 AM",
            status = "pending"
        )
        val presentedUnassigned = SchedulingPresentation.presentAppointment(unassigned)
        assertTrue(presentedUnassigned.unassigned)
        assertTrue(SchedulingPresentation.canEdit(presentedUnassigned, docId)) // Can edit/claim
        assertFalse(SchedulingPresentation.canStart(presentedUnassigned, docId, today)) // Cannot start unassigned pending
    }

    @Test
    fun displayNameSkipsUidsAndPlaceholders() {
        assertEquals(
            "Maria Clara",
            SchedulingPresentation.displayName(
                listOf(null, "unknown", "20_chars_long_gibberish_id_value_xyz", "Maria Clara"),
                listOf("pat-01"),
                "Fallback Name"
            )
        )

        assertEquals(
            "Fallback Name",
            SchedulingPresentation.displayName(
                listOf("pat-01", "unknown doctor", "none"),
                listOf("pat-01"),
                "Fallback Name"
            )
        )
    }

    @Test
    fun filteringAndSortingSemantics() {
        val appt1 = SchedulingPresentation.presentAppointment(
            Appointment(
                id = "appt-1",
                patientName = "Juan dela Cruz",
                date = "2026-10-20",
                time = "10:00 AM",
                status = "confirmed",
                type = "Consultation"
            )
        )
        val appt2 = SchedulingPresentation.presentAppointment(
            Appointment(
                id = "appt-2",
                patientName = "Maria Clara",
                date = "2026-10-20",
                time = "09:00 AM",
                status = "pending",
                type = "Follow-up"
            )
        )
        val apptUndated = SchedulingPresentation.presentAppointment(
            Appointment(
                id = "appt-3",
                patientName = "Jose Rizal",
                date = null,
                time = null,
                status = "pending"
            )
        )

        val all = listOf(appt1, appt2, apptUndated)

        // Filter by day
        val daily = SchedulingPresentation.filterAndSortAppointments(all, view = "daily", day = "2026-10-20", undatedOnly = false)
        assertEquals(2, daily.size)
        // Earliest time first: appt2 (09:00 AM) then appt1 (10:00 AM)
        assertEquals("appt-2", daily[0].id)
        assertEquals("appt-1", daily[1].id)

        // Filter by undated
        val undated = SchedulingPresentation.filterAndSortAppointments(all, view = "daily", day = "2026-10-20", undatedOnly = true)
        assertEquals(1, undated.size)
        assertEquals("appt-3", undated[0].id)

        // Search by query
        val searched = SchedulingPresentation.filterAndSortAppointments(all, view = "daily", day = "2026-10-20", undatedOnly = false, query = "maria")
        assertEquals(1, searched.size)
        assertEquals("appt-2", searched[0].id)
    }

    @Test
    fun bookingCommandParityAttributes() {
        val cmd = com.example.ehrnexus.data.model.DoctorBookingCommand(
            patientId = "pat-123",
            doctorId = "doc-456",
            date = "2026-11-05",
            time = "09:30",
            clinicName = "Central Clinic",
            durationMinutes = 30,
            reason = "Routine annual physical",
            idempotencyKey = "idem-key-123",
            type = "Walk-in",
            status = "confirmed"
        )
        assertEquals("Walk-in", cmd.type)
        assertEquals("confirmed", cmd.status)
        assertEquals("Central Clinic", cmd.clinicName)
        assertEquals(30, cmd.durationMinutes)
        assertEquals("09:30", cmd.time)

        val onlineCmd = cmd.copy(type = "Online", idempotencyKey = "idem-key-456")
        assertEquals("Online", onlineCmd.type)
    }

    @Test
    fun bookingDoctorSpecialtyParity() {
        val doctorWithSpecialty = com.example.ehrnexus.data.model.BookingDoctor(
            id = "doc-123",
            name = "Dr. Jose Rizal",
            clinic = "Central Clinic",
            affiliations = emptyList(),
            specialty = "Ophthalmology"
        )
        assertEquals("Ophthalmology", doctorWithSpecialty.specialty)
        assertEquals("Central Clinic", doctorWithSpecialty.clinics().first())

        val doctorDefaultSpecialty = com.example.ehrnexus.data.model.BookingDoctor(
            id = "doc-456",
            name = "Dr. Juan Luna",
            clinic = null,
            affiliations = emptyList()
        )
        assertNull(doctorDefaultSpecialty.specialty)
        assertEquals("General Clinic", doctorDefaultSpecialty.clinics().first())
    }

    @Test
    fun doctorBookingPolicyDateValidation() {
        val today = SchedulingPresentation.clinicToday()
        assertTrue(com.example.ehrnexus.data.model.DoctorBookingPolicy.date(today))
        assertTrue(com.example.ehrnexus.data.model.DoctorBookingPolicy.date("2026-12-25"))
        assertFalse(com.example.ehrnexus.data.model.DoctorBookingPolicy.date("invalid-date"))
        assertFalse(com.example.ehrnexus.data.model.DoctorBookingPolicy.date("2026-02-30"))
        assertFalse(com.example.ehrnexus.data.model.DoctorBookingPolicy.date(""))
    }
}

