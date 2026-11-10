package com.example.ehrnexus.ui.screens.account

import com.example.ehrnexus.ui.components.NativeAppBar
import android.graphics.BitmapFactory
import android.util.Base64
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.Image
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalLifecycleOwner
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.lifecycle.*
import androidx.lifecycle.viewmodel.compose.viewModel
import com.example.ehrnexus.data.api.*
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.*
import com.example.ehrnexus.ui.state.*
import kotlinx.coroutines.*

@Composable private inline fun <reified T: ViewModel> ownedModel(store: SessionManager, tag: String, noinline factory: () -> T): T {
    val key="${store.getUserId()}:${store.getBaseUrl()}:${store.snapshot().generation}:$tag"
    return viewModel(key=key,factory=object: ViewModelProvider.Factory {
        @Suppress("UNCHECKED_CAST") override fun <V: ViewModel> create(modelClass: Class<V>): V = factory() as V
    })
}

@Composable private fun Field(label: String,value: String,change: (String)->Unit,enabled: Boolean,maximum: Int,
    valid: Boolean=true,hint: String="",phone: Boolean=false) {
    OutlinedTextField(value,onValueChange={if(it.length<=maximum)change(it)},label={Text(label)},enabled=enabled,
        isError=!valid,supportingText={if(!valid || hint.isNotEmpty())Text(if(!valid)"Review $label. $hint" else hint)},
        keyboardOptions=KeyboardOptions(keyboardType=if(phone)KeyboardType.Phone else KeyboardType.Text),modifier=Modifier.fillMaxWidth())
}
@Composable private fun Choices(label: String,value: String,options: List<String>,enabled: Boolean,change: (String)->Unit) {
    Text(label,style=MaterialTheme.typography.titleSmall)
    Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),horizontalArrangement=Arrangement.spacedBy(8.dp)) {
        options.forEach { option -> FilterChip(selected=value==option,onClick={change(option)},enabled=enabled,label={Text(option.replaceFirstChar { it.uppercase() })}) }
    }
}
@Composable private fun StoredImage(value: String?,label: String) {
    val bitmap=remember(value) { runCatching {
        if(value==null || value.length>400000 || !value.startsWith("data:image/"))null else {
            val bytes=Base64.decode(value.substringAfter("base64,"),Base64.DEFAULT)
            val options=BitmapFactory.Options().apply { inJustDecodeBounds=true };BitmapFactory.decodeByteArray(bytes,0,bytes.size,options)
            if(options.outWidth !in 1..2048 || options.outHeight !in 1..2048)null else BitmapFactory.decodeByteArray(bytes,0,bytes.size)
        }
    }.getOrNull() }
    if(bitmap!=null)Image(bitmap.asImageBitmap(),label,Modifier.size(96.dp)) else Text("$label: not recorded")
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable fun AccountScreen(onBack: ()->Unit,onLogout: ()->Unit,onReauthenticate: ()->Unit = {}) {
    val context=LocalContext.current;val store=remember { SessionManager(context) }
    if(!store.isLoggedIn() || store.getUserRole() !in listOf("Doctor","Patient"))return
    val model=ownedModel(store,"account") { AccountViewModel(store,RetrofitClient.getInstance(context).getApiService()) }
    if(!model.current())return
    var tab by rememberSaveable { mutableStateOf("Profile") };var reload by remember { mutableStateOf(false) }
    var revoke by remember { mutableStateOf<MobileSession?>(null) };var signaturePicker by rememberSaveable { mutableStateOf(false) }
    val scope=rememberCoroutineScope()
    val picker=rememberLauncherForActivityResult(ActivityResultContracts.GetContent()) { uri ->
        if(uri!=null)scope.launch {
            try {
                val result=withContext(Dispatchers.IO) {
                    val mime=context.contentResolver.getType(uri) ?: ""
                    require(mime in listOf("image/png","image/jpeg","image/webp"))
                    val output=java.io.ByteArrayOutputStream()
                    context.contentResolver.openInputStream(uri).use { source ->
                        requireNotNull(source);val buffer=ByteArray(8192)
                        while(true) { val n=source.read(buffer);if(n<0)break;require(output.size()+n<=2097152);output.write(buffer,0,n) }
                    }
                    Pair(output.toByteArray(),mime)
                }
                if(model.current()) {
                    if(signaturePicker) model.saveDetails("data:${result.second};base64,"+Base64.encodeToString(result.first,Base64.NO_WRAP))
                    else model.photo(result.first,result.second)
                }
            } catch(e: CancellationException) { throw e } catch(_:Exception) { if(model.current())model.localError("Choose a PNG, JPEG or WebP image up to 2 MB. The image could not be loaded.") }
        }
    }
    LaunchedEffect(model) { model.start() }
    LaunchedEffect(tab,model.busy) { if(tab=="Security")model.startSessions() }
    val enabled=!model.busy && !model.requiresReload
    val spacing=if(NativeAppearance.preferences.collectAsState().value.density=="compact")8.dp else 16.dp
    Scaffold(topBar={NativeAppBar("Settings",onBack=onBack)}) { insets ->
        LazyColumn(Modifier.fillMaxSize().padding(insets).padding(horizontal=16.dp),verticalArrangement=Arrangement.spacedBy(spacing)) {
            item { Row(Modifier.horizontalScroll(rememberScrollState()),horizontalArrangement=Arrangement.spacedBy(8.dp)) {
                listOf("Profile","Details","Appearance","Notifications","Security","Help").forEach { label -> FilterChip(selected=tab==label,onClick={tab=label},label={Text(label)}) }
            } }
            item {
                if(model.busy)LinearProgressIndicator(Modifier.fillMaxWidth())
                model.message?.let { Text(it,modifier=Modifier.semantics {liveRegion=LiveRegionMode.Polite},color=if(model.requiresReload)MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.onSurface) }
                if(model.requiresReload)Text("Your inputs are retained. Reload and review server values before another change.")
                OutlinedButton(onClick={reload=true},enabled=!model.busy) { Text("Reload server values") }
            }
            if(tab=="Profile") item {
                Text(store.getUserEmail().orEmpty());Text("${model.role} account")
                StoredImage(model.account?.photoDataUrl,"Profile photo")
                Row(Modifier.horizontalScroll(rememberScrollState()),horizontalArrangement=Arrangement.spacedBy(8.dp)) {
                    OutlinedButton(onClick={signaturePicker=false;picker.launch("image/*")},enabled=enabled && model.account!=null) {Text("Choose photo")}
                    TextButton(onClick={model.removePhoto()},enabled=enabled && !model.account?.photoDataUrl.isNullOrBlank()) {Text("Remove photo")}
                }
                Text("PNG, JPEG or WebP, up to 2 MB. Photo changes save immediately.")
                Field("Display name",model.name,{model.name=it},enabled,150,AccountInput.text(model.name,150,true))
                Field("Contact number",model.phone,{model.phone=it},enabled,40,AccountInput.phone(model.phone),phone=true)
                Button(onClick={model.save()},enabled=enabled && model.account!=null && AccountInput.text(model.name,150,true) && AccountInput.phone(model.phone)) {Text("Save profile")}
            }
            if(tab=="Appearance") item {
                Text("Saved appearance is shared with your web account. Opening settings keeps the current theme.")
                Choices("Theme",model.preferences.theme,listOf("system","light","dark"),enabled) {model.preferences=model.preferences.copy(theme=it)}
                Choices("Text size",model.preferences.textSize,listOf("normal","large","larger"),enabled) {model.preferences=model.preferences.copy(textSize=it)}
                Choices("Layout density",model.preferences.density,listOf("comfortable","compact"),enabled) {model.preferences=model.preferences.copy(density=it)}
                Button(onClick={model.savePreferences()},enabled=enabled && model.account!=null) {Text("Save preferences")}
            }
            if(tab=="Notifications") item {
                listOf("documents","appointments","system","reminders").forEach { name ->
                    val prefs=model.preferences
                    val checked=when(name){"documents"->prefs.documents;"appointments"->prefs.appointments;"system"->prefs.system;else->prefs.reminders}
                    Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceBetween) {
                        Text(name.replaceFirstChar{it.uppercase()},Modifier.weight(1f).padding(top=12.dp))
                        Switch(checked,onCheckedChange={value -> model.preferences=when(name){"documents"->prefs.copy(documents=value);"appointments"->prefs.copy(appointments=value);"system"->prefs.copy(system=value);else->prefs.copy(reminders=value)}},enabled=enabled)
                    }
                }
                Button(onClick={model.savePreferences()},enabled=enabled && model.account!=null) {Text("Save preferences")}
            }
            if(tab=="Details" && model.role=="Doctor" && model.doctor!=null) item {
                Text("Professional details",style=MaterialTheme.typography.titleLarge)
                model.professional.forEach { (key,value) -> Field(when(key){"prcNumber"->"PRC number";"ptrNumber"->"PTR number";else->key.replaceFirstChar {it.uppercase()}},value,
                    {model.professional=model.professional+(key to it)},enabled,if(key=="specialty")150 else 60,AccountInput.text(value,if(key=="specialty")150 else 60)) }
                model.affiliations.forEachIndexed { index,aff ->
                    fun update(value: Affiliation) {model.affiliations=model.affiliations.toMutableList().also {it[index]=value}}
                    Field("Clinic / hospital name",aff.name,{update(aff.copy(name=it))},enabled,150,AccountInput.text(aff.name,150,true))
                    Choices("Affiliation type",aff.type,listOf("Clinic","Hospital"),enabled){update(aff.copy(type=it))}
                    Field("Start time (HH:mm)",aff.startTime,{update(aff.copy(startTime=it))},enabled,5)
                    Field("End time (HH:mm)",aff.endTime,{update(aff.copy(endTime=it))},enabled,5)
                    TextButton(onClick={model.affiliations=model.affiliations.filterIndexed {i,_->i!=index}},enabled=enabled){Text("Remove affiliation")}
                }
                if(!AccountInput.affiliations(model.affiliations))Text("Add an affiliation name and valid hours, with start before end.",color=MaterialTheme.colorScheme.error)
                OutlinedButton(onClick={model.affiliations=model.affiliations+Affiliation()},enabled=enabled && model.affiliations.size<20){Text("Add affiliation")}
                Button(onClick={model.saveDetails()},enabled=enabled && AccountInput.affiliations(model.affiliations) && model.professional.all {AccountInput.text(it.value,if(it.key=="specialty")150 else 60)}){Text("Save professional details")}
                StoredImage(model.doctor?.signatureUrl,"Signature")
                OutlinedButton(onClick={signaturePicker=true;picker.launch("image/*")},enabled=enabled){Text("Choose signature image")}
                TextButton(onClick={model.saveDetails("")},enabled=enabled && !model.doctor?.signatureUrl.isNullOrBlank()){Text("Remove signature")}
                Text("Signature changes save immediately. Existing signed documents stay unchanged.")
            }
            if(tab=="Details" && model.role=="Patient" && model.patient!=null) item {
                Text("Registered name: ${model.patient?.registeredName.orEmpty()}")
                Field("Date of birth (YYYY-MM-DD)",model.dob,{model.dob=it},enabled,10,AccountInput.date(model.dob),"Leave blank if unknown.")
                Choices("Sex at birth",model.sex,listOf("unknown","female","male","other"),enabled){model.sex=it}
                Field("Address",model.address,{model.address=it},enabled,500,AccountInput.text(model.address,500))
                Field("Emergency contact name",model.contact.name,{model.contact=model.contact.copy(name=it)},enabled,150,AccountInput.text(model.contact.name,150))
                Field("Emergency contact number",model.contact.phone,{model.contact=model.contact.copy(phone=it)},enabled,40,AccountInput.phone(model.contact.phone),phone=true)
                Field("Relationship",model.contact.relationship,{model.contact=model.contact.copy(relationship=it)},enabled,60,AccountInput.text(model.contact.relationship,60))
                val valid=AccountInput.date(model.dob) && AccountInput.text(model.address,500) && AccountInput.text(model.contact.name,150) && AccountInput.text(model.contact.relationship,60) && AccountInput.phone(model.contact.phone) && (model.contact.name.isBlank()==model.contact.phone.isBlank())
                if(!valid)Text("Review the date and add both emergency contact name and number, or leave both blank.",color=MaterialTheme.colorScheme.error)
                Button(onClick={model.saveDetails()},enabled=enabled && valid){Text("Save patient details")}
                Text("Recorded health summary (read only)",style=MaterialTheme.typography.titleMedium)
                Text("Guardian: ${model.patient?.guardianName?.takeIf {it.isNotBlank()}?:"Not recorded"}")
                model.patient?.health?.entrySet()?.forEach { (key,value) -> Text("$key: ${if(value.isJsonNull)"Not recorded" else value.toString()}") }
                Text("Ask your clinic to correct clinical facts or your registered name.")
            }
            if(tab=="Security") {
                item { Text("Active sessions",style=MaterialTheme.typography.titleLarge);OutlinedButton(onClick={model.loadSessions()},enabled=!model.busy){Text("Refresh sessions")}
                    Text("Revoking a session may also invalidate sessions from the same sign-in.") }
                items(model.sessions,key={it.id}) { session ->
                    Text("${session.label?:"Device"}${if(session.current==true)" · This session" else ""}");Text(session.lastSeenAt?:"Last seen unavailable")
                    if(session.current==false)OutlinedButton(onClick={revoke=session},enabled=enabled){Text("Revoke session")}
                }
                item { OutlinedButton(onClick=onReauthenticate,enabled=!model.busy){Text("Confirm sign-in")};Button(onClick=onLogout,enabled=!model.busy){Text("Sign out of this device")};Text("To change your password, sign out and choose Forgot password. Completing the reset does not sign this app in automatically.") }
            }
            if(tab=="Help") item {
                Text("Report a problem",style=MaterialTheme.typography.titleLarge)
                Text("Do not include passwords, private links or patient clinical details. This report goes to system administrators.")
                Choices("Category",model.category,listOf("Interface","Loading","Account","Other"),enabled){model.category=it}
                Field("Problem description",model.description,{model.description=it},enabled,2000)
                Button(onClick={model.report()},enabled=enabled && model.description.trim().isNotEmpty()){Text("Send problem report")}
            }
            item { Spacer(Modifier.height(24.dp)) }
        }
    }
    if(reload)AlertDialog(onDismissRequest={reload=false},title={Text("Reload server values?")},text={Text("This replaces unsaved profile, appearance and detail edits with current server values.")},
        confirmButton={TextButton(onClick={reload=false;model.load()}){Text("Reload")}},dismissButton={TextButton(onClick={reload=false}){Text("Keep editing")}})
    revoke?.let { value -> AlertDialog(onDismissRequest={revoke=null},title={Text("Revoke this session?")},text={Text(value.label?:"Device")},confirmButton={TextButton(onClick={revoke=null;model.revoke(value.id)}){Text("Revoke")}},dismissButton={TextButton(onClick={revoke=null}){Text("Cancel")}}) }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable fun NotificationsScreen(onBack: ()->Unit,onNavigate: (String)->Unit,onBadgeSnapshot: (Int,String?)->Unit = {_,_->}) {
    val context=LocalContext.current;val store=remember{SessionManager(context)}
    val owner=store.getUserId() ?: return;val role=store.getUserRole()
    if(role !in listOf("Doctor","Patient") || !store.isLoggedIn())return
    val scope=remember(owner,role,store.snapshot().generation,store.getBaseUrl()){NativeReadScope(owner,role,store.getBaseUrl(),store.snapshot().generation)}
    val model=ownedModel(store,"notifications"){NotificationViewModel(scope,RetrofitClient.getInstance(context).getApiService())}
    if(store.snapshot().generation!=scope.generation || store.getUserId()!=owner)return
    val page by model.pager.pages.collectAsState()
    LaunchedEffect(page.items,page.started) {
        if(page.started && page.error == null) onBadgeSnapshot(page.items.take(50).count {!it.read},page.items.firstOrNull()?.id)
    }
    val spacing=if(NativeAppearance.preferences.collectAsState().value.density=="compact")8.dp else 16.dp
    val lifecycle=LocalLifecycleOwner.current
    DisposableEffect(model,lifecycle) {
        val observer=LifecycleEventObserver {_,event -> if(event==Lifecycle.Event.ON_STOP)model.pause() else if(event==Lifecycle.Event.ON_RESUME)model.refresh() }
        lifecycle.lifecycle.addObserver(observer);onDispose {lifecycle.lifecycle.removeObserver(observer);model.pause()}
    }
    Scaffold(topBar={NativeAppBar("Notifications",onBack=onBack)}) { insets ->
        LazyColumn(Modifier.fillMaxSize().padding(insets).padding(16.dp),verticalArrangement=Arrangement.spacedBy(spacing)) {
            item { Text("${page.items.count {!it.read}} unread in ${page.loadedCount} loaded notifications")
                Row(Modifier.horizontalScroll(rememberScrollState()),horizontalArrangement=Arrangement.spacedBy(8.dp)) {OutlinedButton(onClick={model.refresh()},enabled=!page.busy && !model.marking){Text("Refresh")};TextButton(onClick={model.mark()},enabled=!page.busy && !model.marking){Text("Mark all read")}}
                if(page.busy || model.marking)LinearProgressIndicator(Modifier.fillMaxWidth())
                (model.message?:page.error)?.let {Text(it,color=MaterialTheme.colorScheme.error)}
                if(page.started && page.items.isEmpty() && !page.hasMore)Text("No notifications.") }
            items(page.items,key={requireNotNull(it.id)}) { item ->
                OutlinedCard(Modifier.fillMaxWidth()) { Column(Modifier.padding(16.dp)) {
                    Text("${if(item.read)"Read" else "Unread"} · ${item.title?:"Notification"}",style=MaterialTheme.typography.titleMedium)
                    Text(item.message.orEmpty());item.timestamp?.let {Text(it,style=MaterialTheme.typography.bodySmall)}
                    if(!item.read)TextButton(onClick={model.mark(item.id)},enabled=!model.marking){Text("Mark read")}
                    val destination=notificationDestination(item,role)
                    if(destination!=null)TextButton(onClick={model.mark(item.id){if(store.snapshot().generation==scope.generation && store.getUserId()==owner)onNavigate(destination)}},enabled=!model.marking){Text("Open related records")}
                    else if(!item.href.isNullOrBlank())Text("This record is available in your authorized web portal. Native record readers are still being completed.")
                } }
            }
            if(page.hasMore || page.error!=null)item {OutlinedButton(onClick={model.more()},enabled=!page.busy && !model.marking){Text(if(page.error!=null)"Retry page" else "Load more")}}
        }
    }
}
