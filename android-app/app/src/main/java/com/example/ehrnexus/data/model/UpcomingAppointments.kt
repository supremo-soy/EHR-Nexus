package com.example.ehrnexus.data.model

import java.time.Instant
import java.time.LocalDate
import java.time.LocalTime
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.format.ResolverStyle
import java.util.Locale

private val clinicZone = ZoneId.of("Asia/Manila")
private val upcomingStatuses = setOf("pending", "pending approval", "awaiting_payment", "confirmed", "approved")
private val appointmentTimeFormats = listOf("H:mm", "h:mm a").map {
    DateTimeFormatter.ofPattern(it, Locale.ENGLISH).withResolverStyle(ResolverStyle.STRICT)
}

/** Future open bookings ordered by their clinic start, independent of device timezone. */
fun upcomingAppointments(appointments: List<Appointment>, now: Instant = Instant.now()): List<Appointment> =
    appointments.mapNotNull { appointment ->
        if (appointment.status?.trim()?.lowercase(Locale.ROOT) !in upcomingStatuses) return@mapNotNull null
        val day = when (val date = appointment.date) {
            is String -> runCatching { LocalDate.parse(date.trim()) }.getOrNull()
            is Map<*, *> -> (date["_seconds"] as? Number)?.toLong()?.let {
                runCatching { Instant.ofEpochSecond(it).atZone(clinicZone).toLocalDate() }.getOrNull()
            }
            else -> null
        } ?: return@mapNotNull null
        val time = appointment.time?.trim()?.uppercase(Locale.ENGLISH)?.let { value ->
            appointmentTimeFormats.firstNotNullOfOrNull { format -> runCatching { LocalTime.parse(value, format) }.getOrNull() }
        } ?: return@mapNotNull null
        val start = day.atTime(time).atZone(clinicZone).toInstant()
        if (start.isBefore(now)) null else appointment to start
    }.sortedWith(compareBy<Pair<Appointment, Instant>> { it.second }.thenBy { it.first.id.orEmpty() })
        .map { it.first }
