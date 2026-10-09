package com.example.ehrnexus.ui.components

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Composable
import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.unit.dp
import com.example.ehrnexus.R

@Composable
fun EhrNexusLogo(modifier: Modifier = Modifier.width(200.dp)) {
    val logoSurface = if (MaterialTheme.colorScheme.surface.luminance() < 0.5f) Color.White else Color.Transparent
    Image(
        painter = painterResource(R.drawable.ehr_nexus_logo),
        contentDescription = "EHR Nexus",
        modifier = modifier.aspectRatio(2170f / 725f).clip(RoundedCornerShape(10.dp)).background(logoSurface),
        contentScale = ContentScale.Fit
    )
}
