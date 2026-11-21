package com.example.ehrnexus.ui.components

import com.example.ehrnexus.ui.theme.Tone

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

// Fixed high-contrast hero colors; surrounding surfaces follow account appearance.
private val Ocean: Color @androidx.compose.runtime.Composable @androidx.compose.runtime.ReadOnlyComposable get() = Tone.info
private val Lagoon: Color @androidx.compose.runtime.Composable @androidx.compose.runtime.ReadOnlyComposable get() = Tone.teal

@Composable fun CareIcon(icon:ImageVector,modifier:Modifier=Modifier,tone:Int=0) {
    val colors=when(tone%3){1->MaterialTheme.colorScheme.tertiaryContainer to MaterialTheme.colorScheme.onTertiaryContainer
        2->MaterialTheme.colorScheme.secondaryContainer to MaterialTheme.colorScheme.onSecondaryContainer
        else->MaterialTheme.colorScheme.primaryContainer to MaterialTheme.colorScheme.onPrimaryContainer}
    Surface(modifier.size(48.dp),shape=RoundedCornerShape(16.dp),color=colors.first) {
        Box(contentAlignment=Alignment.Center){Icon(icon,null,tint=colors.second,modifier=Modifier.size(24.dp))}
    }
}

@Composable fun CareWelcome(name:String,eyebrow:String="YOUR CARE SPACE",subtitle:String="A little care, every day.") {
    Row(Modifier.fillMaxWidth().padding(vertical=4.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)) {
        Column(Modifier.weight(1f)) {
            Text(eyebrow,style=MaterialTheme.typography.labelSmall,color=MaterialTheme.colorScheme.primary,letterSpacing=1.2.sp)
            Text("Hello, $name",style=MaterialTheme.typography.titleLarge,fontWeight=FontWeight.Bold,maxLines=1,overflow=androidx.compose.ui.text.style.TextOverflow.Ellipsis)
            Text(subtitle,style=MaterialTheme.typography.bodySmall,color=MaterialTheme.colorScheme.onSurfaceVariant)
        }
        Surface(shape=CircleShape,color=MaterialTheme.colorScheme.secondaryContainer,modifier=Modifier.size(40.dp)) {
            Box(contentAlignment=Alignment.Center){Icon(Icons.Default.Person,null,tint=MaterialTheme.colorScheme.onSecondaryContainer,modifier=Modifier.size(20.dp))}
        }
    }
}

@Composable fun CareVisitHero(onVisit:()->Unit) = CareFeatureCard(
    "HERE FOR YOUR NEXT STEP","Make time for\nyour health.",
    "Plan a visit, check clinic approval and keep your care moving.","Appointments and payments",Icons.Default.Favorite,onVisit)

@Composable fun CareFeatureCard(eyebrow:String,title:String,description:String,action:String,icon:ImageVector,onAction:()->Unit) {
    Card(onClick=onAction,shape=RoundedCornerShape(22.dp),modifier=Modifier.fillMaxWidth(),colors=CardDefaults.cardColors(containerColor=Ocean)) {
        Box(Modifier.fillMaxWidth().background(Brush.linearGradient(listOf(Ocean,Lagoon)))) {
            Column(Modifier.padding(18.dp),verticalArrangement=Arrangement.spacedBy(8.dp)) {
                Row(verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(10.dp)) {
                    Surface(shape=CircleShape,color=Color.White.copy(alpha=.16f),modifier=Modifier.size(32.dp)) {
                        Box(contentAlignment=Alignment.Center){Icon(icon,null,tint=Color.White)}
                    }
                    Text(eyebrow,color=Color.White,style=MaterialTheme.typography.labelMedium,letterSpacing=1.sp,modifier=Modifier.weight(1f))
                }
                Text(title.replace('\n',' '),style=MaterialTheme.typography.titleLarge,fontWeight=FontWeight.Bold,color=Color.White)
                Text(description,style=MaterialTheme.typography.bodySmall,color=Color.White.copy(alpha=.92f),maxLines=2,overflow=androidx.compose.ui.text.style.TextOverflow.Ellipsis)
                Button(onClick=onAction,colors=ButtonDefaults.buttonColors(containerColor=Color.White,contentColor=Ocean),contentPadding=PaddingValues(horizontal=16.dp,vertical=8.dp),modifier=Modifier.heightIn(min=48.dp)) {
                    Text(action,fontWeight=FontWeight.SemiBold)
                }
            }
        }
    }
}

@Composable fun CareRecordTile(title:String,detail:String,icon:ImageVector,tone:Int,onClick:()->Unit,modifier:Modifier=Modifier) {
    ElevatedCard(onClick=onClick,modifier=modifier,shape=RoundedCornerShape(22.dp),colors=CardDefaults.elevatedCardColors(containerColor=MaterialTheme.colorScheme.surface),elevation=CardDefaults.elevatedCardElevation(defaultElevation=1.dp)) {
        Column(Modifier.fillMaxWidth().padding(12.dp),verticalArrangement=Arrangement.spacedBy(6.dp)) {
            CareIcon(icon,tone=tone)
            Text(title,style=MaterialTheme.typography.titleSmall,fontWeight=FontWeight.SemiBold)
            Text(detail,style=MaterialTheme.typography.bodySmall,color=MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}

@Composable fun CarePageIntro(eyebrow:String,title:String,description:String,icon:ImageVector) {
    Row(Modifier.fillMaxWidth().padding(vertical=2.dp),horizontalArrangement=Arrangement.spacedBy(12.dp),verticalAlignment=Alignment.CenterVertically) {
        Column(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(2.dp)) {
            Text(eyebrow.uppercase(),style=MaterialTheme.typography.labelSmall,color=MaterialTheme.colorScheme.primary,letterSpacing=1.2.sp)
            Text(title,style=MaterialTheme.typography.titleLarge,fontWeight=FontWeight.Bold)
            Text(description,style=MaterialTheme.typography.bodySmall,color=MaterialTheme.colorScheme.onSurfaceVariant,maxLines=2,overflow=androidx.compose.ui.text.style.TextOverflow.Ellipsis)
        }
        CareIcon(icon,tone=1)
    }
}

@Composable fun CareNote(text:String,icon:ImageVector=Icons.Default.Info) {
    Surface(shape=RoundedCornerShape(12.dp),color=MaterialTheme.colorScheme.secondaryContainer.copy(alpha=.55f),modifier=Modifier.fillMaxWidth()) {
        Row(Modifier.padding(10.dp),horizontalArrangement=Arrangement.spacedBy(8.dp)) {
            Icon(icon,null,tint=MaterialTheme.colorScheme.onSecondaryContainer,modifier=Modifier.size(18.dp))
            Text(text,style=MaterialTheme.typography.bodySmall,color=MaterialTheme.colorScheme.onSecondaryContainer)
        }
    }
}

@Composable fun CareEmptyState(title:String,description:String,icon:ImageVector) {
    Column(Modifier.fillMaxWidth().padding(horizontal=20.dp,vertical=32.dp),horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.spacedBy(14.dp)) {
        Surface(shape=CircleShape,color=MaterialTheme.colorScheme.primaryContainer.copy(alpha=.5f),modifier=Modifier.size(100.dp)) {
            Box(contentAlignment=Alignment.Center){CareIcon(icon,Modifier.size(60.dp),tone=1)}
        }
        Text(title,style=MaterialTheme.typography.titleLarge,fontWeight=FontWeight.Bold,textAlign=androidx.compose.ui.text.style.TextAlign.Center)
        Text(description,style=MaterialTheme.typography.bodyMedium,color=MaterialTheme.colorScheme.onSurfaceVariant,textAlign=androidx.compose.ui.text.style.TextAlign.Center)
    }
}

@Composable fun CareStatus(label:String) {
    // Neutral presentation: labels are exact server values, never inferred payment proof.
    Surface(shape=RoundedCornerShape(10.dp),color=MaterialTheme.colorScheme.secondaryContainer) {
        Text(label,modifier=Modifier.padding(horizontal=10.dp,vertical=6.dp),style=MaterialTheme.typography.labelMedium,color=MaterialTheme.colorScheme.onSecondaryContainer)
    }
}

@Composable fun CareAppointmentCard(doctor:String,date:String,time:String,status:String,payment:String,due:String?,onOpen:()->Unit) {
    ElevatedCard(Modifier.fillMaxWidth(),shape=RoundedCornerShape(18.dp),colors=CardDefaults.elevatedCardColors(containerColor=MaterialTheme.colorScheme.surface),elevation=CardDefaults.elevatedCardElevation(defaultElevation=1.dp)) {
        Column(Modifier.padding(14.dp),verticalArrangement=Arrangement.spacedBy(8.dp)) {
            Row(horizontalArrangement=Arrangement.spacedBy(12.dp),verticalAlignment=Alignment.CenterVertically) {
                Surface(shape=RoundedCornerShape(12.dp),color=MaterialTheme.colorScheme.primaryContainer,modifier=Modifier.size(40.dp)) {
                    Box(contentAlignment=Alignment.Center){Icon(Icons.Default.CalendarToday,null,tint=MaterialTheme.colorScheme.onPrimaryContainer,modifier=Modifier.size(20.dp))}
                }
                Column(Modifier.weight(1f)) {
                    Text(doctor,style=MaterialTheme.typography.titleSmall,fontWeight=FontWeight.Bold,maxLines=1,overflow=androidx.compose.ui.text.style.TextOverflow.Ellipsis)
                    Text("$date · $time · Manila time",style=MaterialTheme.typography.bodySmall,color=MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
            Row(horizontalArrangement=Arrangement.spacedBy(8.dp),verticalAlignment=Alignment.CenterVertically) {
                CareStatus("Booking: $status")
                Text("Payment: $payment",style=MaterialTheme.typography.bodySmall,color=MaterialTheme.colorScheme.onSurfaceVariant,modifier=Modifier.weight(1f))
            }
            due?.let {CareNote("Pay by: $it",Icons.Default.Schedule)}
            FilledTonalButton(onClick=onOpen,modifier=Modifier.fillMaxWidth().heightIn(min=48.dp)) {Text("Review appointment / payment")}
        }
    }
}
