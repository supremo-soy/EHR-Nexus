package com.example.ehrnexus.ui.components

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp

@Composable fun DoctorCard(modifier:Modifier=Modifier,content:@Composable ColumnScope.()->Unit) {
    // Flat white card with a thin light border (no shadow).
    OutlinedCard(modifier.fillMaxWidth(),shape=RoundedCornerShape(16.dp),colors=CardDefaults.outlinedCardColors(containerColor=MaterialTheme.colorScheme.surface),border=androidx.compose.foundation.BorderStroke(1.dp,MaterialTheme.colorScheme.outlineVariant.copy(alpha=.6f)),content=content)
}

@Composable fun DoctorPanel(title:String?=null,icon:ImageVector=Icons.Default.Assignment,content:@Composable ColumnScope.()->Unit) {
    DoctorCard {Column(Modifier.padding(14.dp),verticalArrangement=Arrangement.spacedBy(8.dp)) {
        if(title!=null)Row(verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)) {
            CareIcon(icon,tone=2)
            Text(title,style=MaterialTheme.typography.titleMedium,fontWeight=FontWeight.Bold,modifier=Modifier.weight(1f))
        }
        content()
    }}
}

@Composable fun DoctorHomeHero(onSchedule:()->Unit) = CareFeatureCard(
    "YOUR CLINIC, CONNECTED","Ready for the\ncare ahead.",
    "Bring your schedule, patient stories and clinical decisions together.","Open today's schedule",Icons.Default.MedicalServices,onSchedule)

@Composable fun DoctorMetric(label:String,value:String?,icon:ImageVector,tone:Int,onClick:()->Unit,modifier:Modifier=Modifier) { com.example.ehrnexus.ui.components.CompactStat(label, value ?: "--", modifier, icon, onClick = onClick) }

@Composable fun DoctorPatientCard(name:String,status:String,age:String,provenance:String,mrn:String,onOpen:()->Unit) {
    DoctorPanel {
        Row(verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)) {
            CareIcon(Icons.Default.Person,tone=2)
            Column(Modifier.weight(1f)) {Text(name,style=MaterialTheme.typography.titleMedium,fontWeight=FontWeight.Bold);Text(mrn,style=MaterialTheme.typography.bodySmall,color=MaterialTheme.colorScheme.onSurfaceVariant)}
        }
        CareStatus(status)
        Text("Age $age | $provenance",style=MaterialTheme.typography.bodyMedium,color=MaterialTheme.colorScheme.onSurfaceVariant)
        Button(onClick=onOpen,modifier=Modifier.fillMaxWidth().heightIn(min=48.dp)){Text("Open patient chart")}
    }
}

@Composable fun DoctorQueueCard(name:String,detail:String,notice:String?,action:String,enabled:Boolean,onOpen:()->Unit) {
    DoctorPanel {
        Row(verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)) {
            Icon(Icons.Default.MedicalServices,null,tint=MaterialTheme.colorScheme.primary,modifier=Modifier.size(20.dp))
            Column(Modifier.weight(1f)) {
                Text(name,style=MaterialTheme.typography.titleMedium,fontWeight=FontWeight.Bold,maxLines=1,overflow=androidx.compose.ui.text.style.TextOverflow.Ellipsis)
                Text(detail,style=MaterialTheme.typography.bodySmall,color=MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
        if(notice!=null)CareNote(notice)
        Button(onClick=onOpen,enabled=enabled,modifier=Modifier.fillMaxWidth().heightIn(min=48.dp)){Text(action)}
    }
}
