package com.example.ehrnexus.ui.components

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Schedule
import androidx.compose.material3.Icon
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.ehrnexus.ui.theme.*

@Composable
fun EhrStatusBadge(
    status: String?,
    modifier: Modifier = Modifier,
    overrideLabel: String? = null
) {
    val cleanStatus = status?.trim()?.lowercase() ?: "pending"

    val (bgColor, textColor, borderColor, icon) = when (cleanStatus) {
        "confirmed", "approved", "released", "active", "ready", "finalized" -> {
            Tuple4(
                Color(0xFFDCFCE7), // emerald-100
                Color(0xFF15803D), // emerald-700
                Color(0xFFBBF7D0), // emerald-200
                Icons.Default.CheckCircle
            )
        }
        "pending", "pending review", "awaiting results", "draft" -> {
            Tuple4(
                Color(0xFFFEF3C7), // amber-100
                Color(0xFFB45309), // amber-700
                Color(0xFFFDE68A), // amber-200
                Icons.Default.Schedule
            )
        }
        "processing", "routine", "general" -> {
            Tuple4(
                Color(0xFFDBEAFE), // blue-100
                Color(0xFF1D4ED8), // blue-700
                Color(0xFFBFDBFE), // blue-200
                Icons.Default.Schedule
            )
        }
        "completed" -> {
            Tuple4(
                Color(0xFFE0E7FF), // indigo-100
                Color(0xFF4338CA), // indigo-700
                Color(0xFFC7D2FE), // indigo-200
                Icons.Default.CheckCircle
            )
        }
        "cancelled", "declined", "discontinued", "stat" -> {
            Tuple4(
                Color(0xFFFFE4E6), // rose-100
                Color(0xFFBE123C), // rose-700
                Color(0xFFFECDD3), // rose-200
                Icons.Default.Close
            )
        }
        else -> {
            Tuple4(
                Color(0xFFF1F5F9), // slate-100
                Color(0xFF475569), // slate-600
                Color(0xFFE2E8F0), // slate-200
                null
            )
        }
    }

    val displayLabel = overrideLabel ?: (status?.replaceFirstChar { it.uppercase() } ?: "Pending")

    Surface(
        modifier = modifier,
        shape = RoundedCornerShape(50),
        color = bgColor,
        border = BorderStroke(1.dp, borderColor)
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 9.dp, vertical = 3.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(4.dp)
        ) {
            if (icon != null) {
                Icon(
                    imageVector = icon,
                    contentDescription = null,
                    tint = textColor,
                    modifier = Modifier.size(12.dp)
                )
            }
            Text(
                text = displayLabel,
                color = textColor,
                fontSize = 11.sp,
                fontWeight = FontWeight.Bold
            )
        }
    }
}

private data class Tuple4<A, B, C, D>(val a: A, val b: B, val c: C, val d: D)
