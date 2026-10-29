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
    ElevatedCard(modifier.fillMaxWidth(),shape=RoundedCornerShape(24.dp),colors=CardDefaults.elevatedCardColors(containerColor=MaterialTheme.colorScheme.surface),elevation=CardDefaults.elevatedCardElevation(defaultElevation=1.dp),content=content)
}

@Composable fun DoctorPanel(title:String?=null,icon:ImageVector=Icons.Default.Assignment,content:@Composable ColumnScope.()->Unit) {
    DoctorCard {Column(Modifier.padding(20.dp),verticalArrangement=Arrangement.spacedBy(12.dp)) {
        if(title!=null)Row(verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)) {
            CareIcon(icon,tone=2)
            Text(title,style=MaterialTheme.typography.titleLarge,fontWeight=FontWeight.Bold,modifier=Modifier.weight(1f))
        }
        content()
    }}
}

@Composable fun DoctorHomeHero(onSchedule:()->Unit) = CareFeatureCard(
    "YOUR CLINIC, CONNECTED","Ready for the\ncare ahead.",
    "Bring your schedule, patient stories and clinical decisions together.","Open today's schedule",Icons.Default.MedicalServices,onSchedule)

@Composable fun DoctorMetric(label:String,value:String?,icon:ImageVector,tone:Int,onClick:()->Unit,modifier:Modifier=Modifier) {
    ElevatedCard(onClick=onClick,modifier=modifier,shape=RoundedCornerShape(22.dp),colors=CardDefaults.elevatedCardColors(containerColor=MaterialTheme.colorScheme.surface),elevation=CardDefaults.elevatedCardElevation(defaultElevation=1.dp)) {
        Column(Modifier.fillMaxWidth().padding(16.dp),verticalArrangement=Arrangement.spacedBy(10.dp)) {
            CareIcon(icon,tone=tone)
            Text(value?:"--",style=MaterialTheme.typography.headlineMedium,fontWeight=FontWeight.Bold)
            Text(label,style=MaterialTheme.typography.bodyMedium,color=MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}

@Composable fun DoctorPatientCard(name:String,status:String,age:String,provenance:String,mrn:String,onOpen:()->Unit) {
    DoctorPanel {
        Row(verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)) {
            CareIcon(Icons.Default.Person,tone=2)
            Column(Modifier.weight(1f)) {Text(name,style=MaterialTheme.typography.titleMedium,fontWeight=FontWeight.Bold);Text(mrn,style=MaterialTheme.typography.bodySmall,color=MaterialTheme.colorScheme.onSurfaceVariant)}
        }
        CareStatus(status)
        Text("Age $age | $provenance",style=MaterialTheme.typography.bodyMedium,color=MaterialTheme.colorScheme.onSurfaceVariant)
        FilledTonalButton(onClick=onOpen,modifier=Modifier.fillMaxWidth().heightIn(min=48.dp)){Text("Open patient chart")}
    }
}

@Composable fun DoctorQueueCard(name:String,detail:String,notice:String?,action:String,enabled:Boolean,onOpen:()->Unit) {
    DoctorPanel {
        Row(verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)) {
            CareIcon(Icons.Default.MedicalServices,tone=0)
            Text(name,style=MaterialTheme.typography.titleMedium,fontWeight=FontWeight.Bold,modifier=Modifier.weight(1f))
        }
        Text(detail,style=MaterialTheme.typography.bodyMedium,color=MaterialTheme.colorScheme.onSurfaceVariant)
        if(notice!=null)CareNote(notice)
        FilledTonalButton(onClick=onOpen,enabled=enabled,modifier=Modifier.fillMaxWidth().heightIn(min=48.dp)){Text(action)}
    }
}
