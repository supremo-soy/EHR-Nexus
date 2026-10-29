package com.example.ehrnexus

import com.example.ehrnexus.data.model.Appointment
import com.example.ehrnexus.data.model.upcomingAppointments
import java.time.Instant
import java.util.TimeZone
import org.junit.Assert.*
import org.junit.Test

class UpcomingAppointmentsTest {
    private val now = Instant.parse("2026-10-24T01:00:00Z") // 09:00 Manila
    private fun booking(id: String, date: Any? = "2026-10-24", time: String? = "10:00", status: String? = "confirmed") =
        Appointment(id=id,date=date,time=time,status=status)

    @Test fun nextBookingIsNearestFutureStartRegardlessOfApiOrder() {
        val rows=listOf(booking("tomorrow","2026-10-25"),booking("afternoon",time="1:30 PM"),booking("past",time="08:30"),booking("nearest"))
        assertEquals(listOf("nearest","afternoon","tomorrow"),upcomingAppointments(rows,now).map { it.id })
    }

    @Test fun closedAndUnknownStatesAreNeverUpcoming() {
        val rows=listOf("expired","payment_review","completed","declined","cancelled","canceled","unknown").map { booking(it,status=it) }
        assertTrue(upcomingAppointments(rows,now).isEmpty())
        assertEquals(3,upcomingAppointments(listOf(booking("waiting",status="awaiting_payment"),booking("legacy",status=" Approved "),booking("pending",status="pending approval")),now).size)
    }

    @Test fun InvalidDatesAndUnrecordedTimesCannotBecomeTheNextAppointment() {
        val rows=listOf(booking("bad-date","2026-02-30"),booking("bad-time",time="25:00"),booking("missing-time",time=null),booking("missing-date",date=null))
        assertTrue(upcomingAppointments(rows,now).isEmpty())
    }

    @Test fun clinicTimezoneIsIndependentOfDeviceTimezoneIncludingLegacyTimestamps() {
        val previous=TimeZone.getDefault()
        try {
            TimeZone.setDefault(TimeZone.getTimeZone("America/Los_Angeles"))
            val midnightManila=Instant.parse("2026-10-23T16:00:00Z")
            val legacy=booking("legacy",date=mapOf("_seconds" to midnightManila.epochSecond))
            assertEquals(listOf("legacy"),upcomingAppointments(listOf(legacy),now).map { it.id })
        } finally { TimeZone.setDefault(previous) }
    }

    @Test fun equalStartTimesHaveStableIdOrderingAndExactNowIsIncluded() {
        assertEquals(listOf("a","b"),upcomingAppointments(listOf(booking("b",time="09:00"),booking("a",time="9:00 AM")),now).map { it.id })
    }
}
