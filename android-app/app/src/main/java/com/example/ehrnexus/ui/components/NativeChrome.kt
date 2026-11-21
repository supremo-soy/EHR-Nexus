package com.example.ehrnexus.ui.components

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.Logout
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.example.ehrnexus.data.model.NativeNavigation

val LocalNativeTab = staticCompositionLocalOf { false }
val LocalPatientDrawerOpen = staticCompositionLocalOf<(() -> Unit)?> { null }
val LocalDoctorDrawerOpen = staticCompositionLocalOf<(() -> Unit)?> { null }

fun nativeIcon(key:String):ImageVector=when(key) {
    "home"->Icons.Default.Home;"people"->Icons.Default.People;"calendar"->Icons.Default.CalendarToday
    "orders"->Icons.Default.Assignment;"medicines"->Icons.Default.Medication;"records"->Icons.Default.FolderOpen
    "visits"->Icons.Default.History;"labs"->Icons.Default.Science;"care"->Icons.Default.Favorite
    else->Icons.Default.MoreHoriz
}

@Composable fun NativeBottomBar(role:String,currentRoute:String?,unread:Int?,onNavigate:(String)->Unit) {
    val selected=NativeNavigation.selected(role,currentRoute)?:return
    NavigationBar(containerColor=MaterialTheme.colorScheme.surface,tonalElevation=0.dp) {
        NativeNavigation.tabs(role).forEach {tab->NavigationBarItem(
            selected=selected==tab.route,onClick={if(currentRoute!=tab.route)onNavigate(tab.route)},
            icon={if(tab.route=="more" && unread!=null && unread>0)BadgedBox(badge={Badge()}){Icon(nativeIcon(tab.icon),null)} else Icon(nativeIcon(tab.icon),null)},
            label={Text(tab.label,maxLines=1,overflow=TextOverflow.Ellipsis)},alwaysShowLabel=true)
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable fun NativeAppBar(title:String,onBack:(()->Unit)?=null,onRefresh:(()->Unit)?=null,
    actions:@Composable RowScope.()->Unit={}) {
    val openDrawer = LocalDoctorDrawerOpen.current ?: LocalPatientDrawerOpen.current
    TopAppBar(
        title={Text(title,maxLines=1,overflow=TextOverflow.Ellipsis,style=MaterialTheme.typography.titleLarge,fontWeight=androidx.compose.ui.text.font.FontWeight.Bold,modifier=Modifier.semantics {heading()})},
        navigationIcon={
            if(onBack!=null && !LocalNativeTab.current) {
                IconButton(onClick=onBack,modifier=Modifier.size(48.dp)){Icon(Icons.AutoMirrored.Filled.ArrowBack,"Back")}
            } else if(openDrawer != null) {
                IconButton(onClick=openDrawer,modifier=Modifier.size(48.dp)){Icon(Icons.Default.Menu,"Navigation menu")}
            }
        },
        actions={
            if(onRefresh!=null)IconButton(onClick=onRefresh,modifier=Modifier.size(48.dp)){Icon(Icons.Default.Refresh,"Refresh")}
            if(onBack!=null && openDrawer!=null)IconButton(onClick=openDrawer,modifier=Modifier.size(48.dp)){Icon(Icons.Default.Menu,"Navigation menu")}
            actions()
        },
        colors=TopAppBarDefaults.topAppBarColors(containerColor=MaterialTheme.colorScheme.background))
}

@Composable fun NativeSectionTitle(title:String,action:String?=null,onAction:()->Unit={}) {
    Row(Modifier.fillMaxWidth().heightIn(min=48.dp),verticalAlignment=Alignment.CenterVertically) {
        Text(title,style=MaterialTheme.typography.titleMedium,modifier=Modifier.weight(1f).semantics {heading()})
        if(action!=null)TextButton(onClick=onAction){Text(action)}
    }
}

@Composable fun NativeMenuRow(title:String,subtitle:String?=null,icon:ImageVector,onClick:()->Unit,destructive:Boolean=false) {
    val tint=if(destructive)MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.primary
    ListItem(modifier=Modifier.fillMaxWidth().clickable(onClick=onClick).heightIn(min=56.dp),
        headlineContent={Text(title,color=if(destructive)tint else MaterialTheme.colorScheme.onSurface)},
        supportingContent=if(subtitle!=null){{Text(subtitle)}}else null,leadingContent={Icon(icon,null,tint=tint)},
        trailingContent={Icon(Icons.Default.ChevronRight,null,tint=MaterialTheme.colorScheme.onSurfaceVariant)},
        colors=ListItemDefaults.colors(containerColor=MaterialTheme.colorScheme.surface))
}

@Composable fun NativeMoreScreen(role:String,name:String,unread:Int?,onNavigate:(String)->Unit,onLogout:()->Unit) {
    var confirmLogout by remember {mutableStateOf(false)}
    Scaffold(topBar={NativeAppBar("More")}) {padding->
        LazyColumn(Modifier.fillMaxSize().padding(padding),contentPadding=PaddingValues(start=16.dp,end=16.dp,bottom=24.dp),verticalArrangement=Arrangement.spacedBy(8.dp)) {
            item {Surface(Modifier.fillMaxWidth(),shape=RoundedCornerShape(16.dp),color=MaterialTheme.colorScheme.primaryContainer) {
                Row(Modifier.padding(horizontal=14.dp,vertical=12.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)) {
                    Surface(shape=CircleShape,color=MaterialTheme.colorScheme.surface,modifier=Modifier.size(40.dp)) {
                        Box(contentAlignment=Alignment.Center){Icon(Icons.Default.Person,null,tint=MaterialTheme.colorScheme.primary,modifier=Modifier.size(22.dp))}
                    }
                    Column(Modifier.weight(1f)){Text(name,style=MaterialTheme.typography.titleMedium,fontWeight=androidx.compose.ui.text.font.FontWeight.SemiBold,maxLines=1);Text(if(role=="Doctor")"Doctor workspace" else "Patient account",style=MaterialTheme.typography.bodySmall)}
                }
            }}
            // Grouped lists (one rounded surface, thin dividers), like the system Settings app.
            item {NativeSectionTitle(if(role=="Doctor")"Clinic tools" else "Your care")}
            item {NativeMenuGroup {
                NativeNavigation.more(role).forEachIndexed {index,destination->
                    if(index>0)NativeMenuDivider()
                    NativeMenuRow(destination.label,icon=nativeIcon(destination.icon),onClick={onNavigate(destination.route)})
                }
            }}
            item {NativeSectionTitle("Account")}
            item {NativeMenuGroup {
                NativeMenuRow("Notifications",unread?.let {if(it>0)"$it unread in the latest page" else "No unread items in the latest page"},Icons.Default.Notifications,{onNavigate("notifications")})
                NativeMenuDivider()
                NativeMenuRow("Settings", "Profile, appearance and security",Icons.Default.Settings,{onNavigate("account")})
                NativeMenuDivider()
                NativeMenuRow("Sign out",icon=Icons.AutoMirrored.Filled.Logout,onClick={confirmLogout=true},destructive=true)
            }}
        }
    }
    if(confirmLogout)AlertDialog(onDismissRequest={confirmLogout=false},title={Text("Sign out?")},text={Text("Private saved work on this device will be cleared. Make sure your changes are saved before signing out.")},
        confirmButton={TextButton(onClick={confirmLogout=false;onLogout()}){Text("Sign out")}},dismissButton={TextButton(onClick={confirmLogout=false}){Text("Cancel")}})
}

@Composable private fun NativeMenuGroup(content:@Composable ColumnScope.()->Unit) {
    Surface(Modifier.fillMaxWidth(),shape=RoundedCornerShape(16.dp),color=MaterialTheme.colorScheme.surface,
        border=androidx.compose.foundation.BorderStroke(1.dp,MaterialTheme.colorScheme.outlineVariant.copy(alpha=.5f))) {Column(content=content)}
}

@Composable private fun NativeMenuDivider() = HorizontalDivider(Modifier.padding(start=56.dp),color=MaterialTheme.colorScheme.outlineVariant.copy(alpha=.5f))
