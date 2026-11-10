package com.example.ehrnexus.ui.screens.account

import com.example.ehrnexus.ui.components.NativeAppBar
import com.example.ehrnexus.ui.components.DoctorCard
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material.icons.automirrored.filled.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.unit.sp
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
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.foundation.BorderStroke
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
@Composable private fun StoredImage(value: String?, label: String, modifier: Modifier = Modifier.size(96.dp)) {
    val bitmap = remember(value) { runCatching {
        if (value == null || value.length > 400000 || !value.startsWith("data:image/")) null else {
            val bytes = Base64.decode(value.substringAfter("base64,"), Base64.DEFAULT)
            val options = BitmapFactory.Options().apply { inJustDecodeBounds = true }; BitmapFactory.decodeByteArray(bytes, 0, bytes.size, options)
            if (options.outWidth !in 1..2048 || options.outHeight !in 1..2048) null else BitmapFactory.decodeByteArray(bytes, 0, bytes.size)
        }
    }.getOrNull() }
    if (bitmap != null) Image(bitmap.asImageBitmap(), label, modifier, contentScale = ContentScale.Crop) else Text("$label: not recorded", fontSize = 11.sp)
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable private fun SettingDropdown(
    label: String,
    selectedValue: String,
    options: List<Pair<String, String>>,
    enabled: Boolean,
    onSelect: (String) -> Unit
) {
    var expanded by remember { mutableStateOf(false) }
    val displayLabel = options.find { it.first == selectedValue }?.second ?: selectedValue

    Column(verticalArrangement = Arrangement.spacedBy(6.dp), modifier = Modifier.fillMaxWidth()) {
        Text(
            text = label,
            fontSize = 13.sp,
            fontWeight = FontWeight.SemiBold,
            color = MaterialTheme.colorScheme.onSurface
        )
        ExposedDropdownMenuBox(
            expanded = expanded,
            onExpandedChange = { if (enabled) expanded = !expanded }
        ) {
            OutlinedTextField(
                value = displayLabel,
                onValueChange = {},
                readOnly = true,
                enabled = enabled,
                trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = expanded) },
                shape = RoundedCornerShape(12.dp),
                colors = OutlinedTextFieldDefaults.colors(
                    focusedContainerColor = MaterialTheme.colorScheme.surface,
                    unfocusedContainerColor = MaterialTheme.colorScheme.surface
                ),
                modifier = Modifier
                    .menuAnchor()
                    .fillMaxWidth()
            )
            ExposedDropdownMenu(
                expanded = expanded,
                onDismissRequest = { expanded = false }
            ) {
                options.forEach { (valKey, textLabel) ->
                    DropdownMenuItem(
                        text = {
                            Text(
                                text = textLabel,
                                fontSize = 13.sp,
                                fontWeight = if (valKey == selectedValue) FontWeight.Bold else FontWeight.Normal,
                                color = if (valKey == selectedValue) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurface
                            )
                        },
                        onClick = {
                            onSelect(valKey)
                            expanded = false
                        },
                        trailingIcon = if (valKey == selectedValue) {
                            { Icon(Icons.Default.Check, contentDescription = null, tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(16.dp)) }
                        } else null
                    )
                }
            }
        }
    }
}

@Composable private fun SettingsChoiceCard(
    title: String,
    description: String,
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    iconTint: Color = Color(0xFF64748B),
    iconBg: Color = Color(0xFFF1F5F9),
    onClick: () -> Unit
) {
    Surface(
        onClick = onClick,
        shape = RoundedCornerShape(16.dp),
        color = MaterialTheme.colorScheme.surface,
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.5f)),
        shadowElevation = 0.5.dp,
        modifier = Modifier.fillMaxWidth()
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 16.dp, vertical = 14.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(14.dp)
        ) {
            Box(
                modifier = Modifier
                    .size(42.dp)
                    .clip(RoundedCornerShape(12.dp))
                    .background(iconBg),
                contentAlignment = Alignment.Center
            ) {
                Icon(
                    imageVector = icon,
                    contentDescription = null,
                    tint = iconTint,
                    modifier = Modifier.size(22.dp)
                )
            }
            Column(
                modifier = Modifier.weight(1f),
                verticalArrangement = Arrangement.spacedBy(2.dp)
            ) {
                Text(
                    text = title,
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.SemiBold,
                    color = MaterialTheme.colorScheme.onSurface
                )
                Text(
                    text = description,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
            Icon(
                imageVector = Icons.AutoMirrored.Filled.ArrowForward,
                contentDescription = null,
                tint = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.5f),
                modifier = Modifier.size(18.dp)
            )
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable fun AccountScreen(onBack: ()->Unit,onNavigate: (String)->Unit = {},onLogout: ()->Unit,onReauthenticate: ()->Unit = {}) {
    val context=LocalContext.current;val store=remember { SessionManager(context) }
    if(!store.isLoggedIn() || store.getUserRole() !in listOf("Doctor","Patient"))return
    val client = remember { RetrofitClient.getInstance(context) }
    val model = ownedModel(store, "account") {
        AccountViewModel(
            store = store,
            api = client.getApiService(),
            firebaseAuth = client.firebaseAuthService,
            firebaseApiKey = client.firebaseApiKey
        )
    }
    var showPasswordSuccessDialog by rememberSaveable { mutableStateOf(false) }
    if(!model.current())return
    var selectedSection by rememberSaveable { mutableStateOf<String?>(null) }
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
    LaunchedEffect(selectedSection,model.busy) { if(selectedSection=="Security")model.startSessions() }
    val enabled=!model.busy && !model.requiresReload
    val spacing=if(NativeAppearance.preferences.collectAsState().value.density=="compact")8.dp else 16.dp

    if (selectedSection == null) {
        Scaffold(topBar = { NativeAppBar("Settings", onBack = onBack) }) { insets ->
            LazyColumn(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(insets)
                    .padding(horizontal = 16.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                item {
                    Spacer(Modifier.height(4.dp))
                    if (model.busy) LinearProgressIndicator(Modifier.fillMaxWidth())
                    model.message?.let {
                        Text(
                            it,
                            modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite },
                            color = MaterialTheme.colorScheme.onSurface
                        )
                    }
                }

                // 1. Appearance
                item {
                    SettingsChoiceCard(
                        title = "Appearance",
                        description = "Theme, text size, and layout density",
                        icon = Icons.Default.Palette,
                        onClick = { selectedSection = "Appearance" }
                    )
                }

                // 2. Profile
                item {
                    SettingsChoiceCard(
                        title = "Profile",
                        description = if (model.role == "Doctor") {
                            "Personal info, practice registration and affiliations"
                        } else {
                            "Personal info and emergency contacts"
                        },
                        icon = Icons.Default.AccountCircle,
                        onClick = { selectedSection = "Profile" }
                    )
                }

                // 3. Notifications
                item {
                    SettingsChoiceCard(
                        title = "Notifications",
                        description = "Document, appointment, and system alerts",
                        icon = Icons.Default.Notifications,
                        onClick = { selectedSection = "Notifications" }
                    )
                }

                // 4. Security
                item {
                    SettingsChoiceCard(
                        title = "Security",
                        description = "Screen timeout, password, and active sessions",
                        icon = Icons.Default.Shield,
                        onClick = { selectedSection = "Security" }
                    )
                }

                // 5. Help
                item {
                    SettingsChoiceCard(
                        title = "Help",
                        description = "Report a problem and system assistance",
                        icon = Icons.AutoMirrored.Filled.HelpOutline,
                        onClick = { selectedSection = "Help" }
                    )
                }

                // 6. Workspace tools (Doctor only)
                if (model.role == "Doctor") {
                    item {
                        SettingsChoiceCard(
                            title = "Workspace tools",
                            description = "Staff management and AI feedback review",
                            icon = Icons.Default.People,
                            onClick = { selectedSection = "Workspace tools" }
                        )
                    }
                }

                item { Spacer(Modifier.height(24.dp)) }
            }
        }
    } else {
        BackHandler { selectedSection = null }
        val tab = selectedSection
        Scaffold(topBar = {
            NativeAppBar(
                title = selectedSection ?: "Settings",
                onBack = { selectedSection = null }
            )
        }) { insets ->
            LazyColumn(
                Modifier
                    .fillMaxSize()
                    .padding(insets)
                    .padding(horizontal = 16.dp),
                verticalArrangement = Arrangement.spacedBy(spacing)
            ) {
                item {
                    if (model.busy) LinearProgressIndicator(Modifier.fillMaxWidth())
                    model.message?.let {
                        Text(
                            it,
                            modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite },
                            color = MaterialTheme.colorScheme.onSurface
                        )
                    }
                }
            if(tab=="Profile") {
                item {
                    Surface(
                        shape = RoundedCornerShape(16.dp),
                        color = Color(0xFFF0FDFA),
                        border = BorderStroke(1.dp, Color(0xFFCCFBF1)),
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Column {
                            Row(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .padding(16.dp),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(14.dp)
                            ) {
                                Surface(
                                    shape = RoundedCornerShape(16.dp),
                                    color = Color(0xFFCCFBF1),
                                    border = BorderStroke(3.dp, Color.White),
                                    shadowElevation = 1.dp,
                                    modifier = Modifier.size(72.dp)
                                ) {
                                    val hasPhoto = !model.account?.photoDataUrl.isNullOrBlank()
                                    if (hasPhoto) {
                                        StoredImage(model.account?.photoDataUrl, "Profile photo", modifier = Modifier.fillMaxSize())
                                    } else {
                                        val initials = (model.name.ifBlank { "User" })
                                            .split("\\s+".toRegex())
                                            .take(2)
                                            .mapNotNull { it.firstOrNull()?.uppercase() }
                                            .joinToString("")
                                            .ifBlank { "U" }
                                        Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                                            Text(
                                                text = initials,
                                                fontSize = 24.sp,
                                                fontWeight = FontWeight.Bold,
                                                color = Color(0xFF0F766E)
                                            )
                                        }
                                    }
                                }

                                Column(
                                    modifier = Modifier.weight(1f),
                                    verticalArrangement = Arrangement.spacedBy(4.dp)
                                ) {
                                    Text(
                                        text = model.name.ifBlank { "Account Profile" },
                                        style = MaterialTheme.typography.titleMedium,
                                        fontWeight = FontWeight.Bold,
                                        color = Color(0xFF0F172A)
                                    )
                                    Surface(
                                        shape = RoundedCornerShape(50),
                                        color = Color.White,
                                        border = BorderStroke(1.dp, Color(0xFFCCFBF1))
                                    ) {
                                        Row(
                                            modifier = Modifier.padding(horizontal = 8.dp, vertical = 3.dp),
                                            verticalAlignment = Alignment.CenterVertically,
                                            horizontalArrangement = Arrangement.spacedBy(4.dp)
                                        ) {
                                            Icon(
                                                imageVector = Icons.Default.Person,
                                                contentDescription = null,
                                                tint = Color(0xFF0F766E),
                                                modifier = Modifier.size(12.dp)
                                            )
                                            Text(
                                                text = if (model.role == "Doctor") "Doctor" else "${model.role} account",
                                                fontSize = 11.sp,
                                                fontWeight = FontWeight.SemiBold,
                                                color = Color(0xFF0F766E)
                                            )
                                        }
                                    }
                                }
                            }

                            HorizontalDivider(color = Color(0xFFCCFBF1), thickness = 1.dp)

                            Column(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .padding(horizontal = 16.dp, vertical = 12.dp),
                                verticalArrangement = Arrangement.spacedBy(8.dp)
                            ) {
                                Row(
                                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                                    verticalAlignment = Alignment.CenterVertically
                                ) {
                                    val hasPhoto = !model.account?.photoDataUrl.isNullOrBlank()
                                    OutlinedButton(
                                        onClick = { signaturePicker = false; picker.launch("image/*") },
                                        enabled = enabled && model.account != null,
                                        shape = RoundedCornerShape(10.dp),
                                        colors = ButtonDefaults.outlinedButtonColors(containerColor = Color.White),
                                        border = BorderStroke(1.dp, Color(0xFFCBD5E1)),
                                        contentPadding = PaddingValues(horizontal = 12.dp, vertical = 8.dp)
                                    ) {
                                        Icon(
                                            imageVector = Icons.Default.CameraAlt,
                                            contentDescription = null,
                                            tint = Color(0xFF334155),
                                            modifier = Modifier.size(15.dp)
                                        )
                                        Spacer(Modifier.width(6.dp))
                                        Text(
                                            if (hasPhoto) "Replace photo" else "Add profile photo",
                                            fontSize = 12.sp,
                                            fontWeight = FontWeight.SemiBold,
                                            color = Color(0xFF334155)
                                        )
                                    }

                                    if (hasPhoto) {
                                        OutlinedButton(
                                            onClick = { model.removePhoto() },
                                            enabled = enabled,
                                            shape = RoundedCornerShape(10.dp),
                                            colors = ButtonDefaults.outlinedButtonColors(containerColor = Color.White),
                                            border = BorderStroke(1.dp, Color(0xFFFECACA)),
                                            contentPadding = PaddingValues(horizontal = 12.dp, vertical = 8.dp)
                                        ) {
                                            Text("Remove photo", fontSize = 12.sp, fontWeight = FontWeight.SemiBold, color = Color(0xFFDC2626))
                                        }
                                    }
                                }

                                Text(
                                    "PNG, JPEG or WebP, up to 2 MB. Photo changes save immediately.",
                                    fontSize = 11.sp,
                                    color = Color(0xFF64748B),
                                    lineHeight = 15.sp
                                )
                            }
                        }
                    }
                }

                item {
                    DoctorCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
                            Text(
                                text = if (model.role == "Patient") "Account details" else "Personal details",
                                style = MaterialTheme.typography.titleMedium,
                                fontWeight = FontWeight.Bold
                            )

                            Field(
                                label = "Display name",
                                value = model.name,
                                change = { model.name = it },
                                enabled = enabled,
                                maximum = 150,
                                valid = AccountInput.text(model.name, 150, true),
                                hint = if (model.role == "Patient") "Shown in your portal header. Your registered name and patient details are shown below." else "Shown in your portal header and profile."
                            )

                            Field(
                                label = "Contact number",
                                value = model.phone,
                                change = { model.phone = it },
                                enabled = enabled,
                                maximum = 40,
                                valid = AccountInput.phone(model.phone),
                                phone = true,
                                hint = "Your contact number"
                            )

                            Surface(
                                shape = RoundedCornerShape(12.dp),
                                color = Color(0xFFF8FAFC),
                                border = BorderStroke(1.dp, Color(0xFFE2E8F0)),
                                modifier = Modifier.fillMaxWidth()
                            ) {
                                Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                    Row(
                                        modifier = Modifier.fillMaxWidth(),
                                        horizontalArrangement = Arrangement.SpaceBetween,
                                        verticalAlignment = Alignment.CenterVertically
                                    ) {
                                        Row(
                                            verticalAlignment = Alignment.CenterVertically,
                                            horizontalArrangement = Arrangement.spacedBy(6.dp)
                                        ) {
                                            Icon(
                                                imageVector = Icons.Default.Email,
                                                contentDescription = null,
                                                tint = Color(0xFF64748B),
                                                modifier = Modifier.size(14.dp)
                                            )
                                            Text(
                                                "Sign-in email",
                                                fontSize = 11.sp,
                                                fontWeight = FontWeight.Medium,
                                                color = Color(0xFF64748B)
                                            )
                                        }
                                        Surface(
                                            shape = RoundedCornerShape(4.dp),
                                            color = Color(0xFFF1F5F9)
                                        ) {
                                            Text(
                                                "Read only",
                                                fontSize = 9.sp,
                                                fontWeight = FontWeight.SemiBold,
                                                color = Color(0xFF64748B),
                                                modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp)
                                            )
                                        }
                                    }
                                    Text(
                                        text = store.getUserEmail().orEmpty().ifBlank { "Not recorded" },
                                        fontSize = 13.sp,
                                        fontWeight = FontWeight.Medium,
                                        color = Color(0xFF334155)
                                    )
                                }
                            }

                            val isDirty = model.name != (model.account?.name ?: "") || model.phone != (model.account?.phone ?: "")
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Text(
                                    text = if (isDirty) "You have unsaved profile changes." else "Your saved account details.",
                                    fontSize = 11.sp,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                    modifier = Modifier.weight(1f).padding(end = 8.dp)
                                )
                                Button(
                                    onClick = { model.save() },
                                    enabled = enabled && model.account != null && isDirty && AccountInput.text(model.name, 150, true) && AccountInput.phone(model.phone),
                                    shape = RoundedCornerShape(10.dp),
                                    colors = ButtonDefaults.buttonColors(containerColor = Color(0xFF2563EB))
                                ) {
                                    Text("Save profile", fontWeight = FontWeight.SemiBold)
                                }
                            }
                        }
                    }
                }
            }
            if(tab=="Appearance") item {
                DoctorCard(Modifier.fillMaxWidth()) {
                    Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
                        Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                            Text("Appearance", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                            Text(
                                "Preview changes here, then save them to your account.",
                                fontSize = 12.sp,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }

                        // Theme 3-card grid matching Web Photo 4
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            val currentTheme = model.preferences.theme.ifBlank { "system" }
                            val themeOptions = listOf(
                                Triple("light", "Light", Icons.Default.WbSunny),
                                Triple("dark", "Dark", Icons.Default.NightlightRound),
                                Triple("system", "Follow device", Icons.Default.Devices)
                            )

                            themeOptions.forEach { (valKey, title, icon) ->
                                val isSelected = currentTheme == valKey
                                Surface(
                                    onClick = { if (enabled) model.preferences = model.preferences.copy(theme = valKey) },
                                    shape = RoundedCornerShape(12.dp),
                                    color = if (isSelected) Color(0xFFEFF6FF) else MaterialTheme.colorScheme.surface,
                                    border = if (isSelected) BorderStroke(2.dp, Color(0xFF2563EB)) else BorderStroke(1.dp, Color(0xFFE2E8F0)),
                                    modifier = Modifier
                                        .weight(1f)
                                        .height(88.dp)
                                ) {
                                    Column(
                                        modifier = Modifier
                                            .fillMaxSize()
                                            .padding(8.dp),
                                        horizontalAlignment = Alignment.CenterHorizontally,
                                        verticalArrangement = Arrangement.Center
                                    ) {
                                        Icon(
                                            imageVector = icon,
                                            contentDescription = null,
                                            tint = if (isSelected) Color(0xFF1D4ED8) else Color(0xFF64748B),
                                            modifier = Modifier.size(22.dp)
                                        )
                                        Spacer(Modifier.height(6.dp))
                                        Text(
                                            text = title,
                                            fontSize = 11.sp,
                                            fontWeight = if (isSelected) FontWeight.Bold else FontWeight.Medium,
                                            color = if (isSelected) Color(0xFF1D4ED8) else Color(0xFF334155),
                                            textAlign = TextAlign.Center,
                                            maxLines = 1
                                        )
                                        if (isSelected) {
                                            Spacer(Modifier.height(3.dp))
                                            Icon(
                                                imageVector = Icons.Default.Check,
                                                contentDescription = "Selected",
                                                tint = Color(0xFF1D4ED8),
                                                modifier = Modifier.size(13.dp)
                                            )
                                        }
                                    }
                                }
                            }
                        }

                        // Dropdown menus for Text size and Layout density
                        SettingDropdown(
                            label = "Text size",
                            selectedValue = model.preferences.textSize.ifBlank { "normal" },
                            options = listOf(
                                "normal" to "Standard",
                                "large" to "Large",
                                "larger" to "Extra large"
                            ),
                            enabled = enabled,
                            onSelect = { model.preferences = model.preferences.copy(textSize = it) }
                        )

                        SettingDropdown(
                            label = "Layout density",
                            selectedValue = model.preferences.density.ifBlank { "comfortable" },
                            options = listOf(
                                "comfortable" to "Comfortable",
                                "compact" to "Compact tables and navigation"
                            ),
                            enabled = enabled,
                            onSelect = { model.preferences = model.preferences.copy(density = it) }
                        )

                        // Preview text
                        Surface(
                            color = Color(0xFFF8FAFC),
                            shape = RoundedCornerShape(12.dp),
                            border = BorderStroke(1.dp, Color(0xFFF1F5F9)),
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Column(Modifier.padding(14.dp)) {
                                Text("Preview text", fontWeight = FontWeight.Bold, fontSize = 13.sp, color = Color(0xFF0F172A))
                                Spacer(Modifier.height(4.dp))
                                Text(
                                    "Patient and document information should feel comfortable to read.",
                                    fontSize = when (model.preferences.textSize) {
                                        "large" -> 14.sp
                                        "larger" -> 16.sp
                                        else -> 12.sp
                                    },
                                    color = Color(0xFF64748B)
                                )
                            }
                        }

                        Button(
                            onClick = { model.savePreferences() },
                            enabled = enabled && model.account != null,
                            shape = RoundedCornerShape(10.dp),
                            colors = ButtonDefaults.buttonColors(containerColor = Color(0xFF2563EB)),
                            modifier = Modifier.align(Alignment.End)
                        ) {
                            Text("Save preferences", fontWeight = FontWeight.SemiBold)
                        }
                    }
                }
            }
            if(tab=="Notifications") item {
                DoctorCard(Modifier.fillMaxWidth()) {
                    Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                        Text("Notification preferences", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                        Text("Choose the updates shown in your notification bell. Document and appointment records remain available in their pages.", fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

                        val notificationItems = listOf(
                            "documents" to Pair("Document updates", "Requests, review progress, and released documents."),
                            "appointments" to Pair("Appointment updates", "Booking and schedule changes."),
                            "system" to Pair("General system updates", "Routine account and workspace notices."),
                            "reminders" to Pair("Reminder notifications", "Show reminder updates when the service sends them.")
                        )

                        notificationItems.forEach { (name, info) ->
                            val prefs = model.preferences
                            val checked = when (name) {
                                "documents" -> prefs.documents
                                "appointments" -> prefs.appointments
                                "system" -> prefs.system
                                else -> prefs.reminders
                            }
                            Row(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .padding(vertical = 4.dp),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Column(Modifier.weight(1f)) {
                                    Text(info.first, fontSize = 13.sp, fontWeight = FontWeight.SemiBold)
                                    Text(info.second, fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                }
                                Switch(
                                    checked = checked,
                                    onCheckedChange = { value ->
                                        model.preferences = when (name) {
                                            "documents" -> prefs.copy(documents = value)
                                            "appointments" -> prefs.copy(appointments = value)
                                            "system" -> prefs.copy(system = value)
                                            else -> prefs.copy(reminders = value)
                                        }
                                    },
                                    enabled = enabled
                                )
                            }
                        }

                        Text("Critical notices and notices requiring action are always shown.", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

                        Button(
                            onClick = { model.savePreferences() },
                            enabled = enabled && model.account != null,
                            modifier = Modifier.align(Alignment.End)
                        ) {
                            Text("Save preferences")
                        }
                    }
                }
            }
            if((tab=="Profile" || tab=="Details") && model.role=="Doctor" && model.doctor!=null) item {
                Column(verticalArrangement = Arrangement.spacedBy(14.dp)) {
                    DoctorCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                            Text("Practice & registration", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                            model.professional.forEach { (key, value) ->
                                Field(
                                    when (key) {
                                        "prcNumber" -> "PRC number"
                                        "ptrNumber" -> "PTR number"
                                        else -> key.replaceFirstChar { it.uppercase() }
                                    },
                                    value,
                                    { model.professional = model.professional + (key to it) },
                                    enabled,
                                    if (key == "specialty") 150 else 60,
                                    AccountInput.text(value, if (key == "specialty") 150 else 60)
                                )
                            }
                        }
                    }

                    DoctorCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                            Text("Document signature", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                            StoredImage(model.doctor?.signatureUrl, "Signature")
                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                OutlinedButton(onClick = { signaturePicker = true; picker.launch("image/*") }, enabled = enabled) {
                                    Text("Choose signature image", fontSize = 12.sp)
                                }
                                if (!model.doctor?.signatureUrl.isNullOrBlank()) {
                                    TextButton(onClick = { model.saveDetails("") }, enabled = enabled) {
                                        Text("Remove signature", fontSize = 12.sp, color = MaterialTheme.colorScheme.error)
                                    }
                                }
                            }
                            Text("Signature changes save immediately. Existing signed documents stay unchanged.", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }

                    DoctorCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Text("Clinic affiliations", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                                OutlinedButton(
                                    onClick = { model.affiliations = model.affiliations + Affiliation() },
                                    enabled = enabled && model.affiliations.size < 20
                                ) {
                                    Text("Add affiliation", fontSize = 12.sp)
                                }
                            }

                            if (model.affiliations.isEmpty()) {
                                Text("No affiliations added. Add a practice location when needed.", fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            } else {
                                model.affiliations.forEachIndexed { index, aff ->
                                    fun update(value: Affiliation) {
                                        model.affiliations = model.affiliations.toMutableList().also { it[index] = value }
                                    }
                                    Column(
                                        modifier = Modifier
                                            .fillMaxWidth()
                                            .clip(RoundedCornerShape(8.dp))
                                            .background(MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.3f))
                                            .padding(10.dp),
                                        verticalArrangement = Arrangement.spacedBy(8.dp)
                                    ) {
                                        Row(
                                            modifier = Modifier.fillMaxWidth(),
                                            horizontalArrangement = Arrangement.SpaceBetween,
                                            verticalAlignment = Alignment.CenterVertically
                                        ) {
                                            Text("Location ${index + 1}", fontWeight = FontWeight.SemiBold, fontSize = 12.sp)
                                            IconButton(
                                                onClick = { model.affiliations = model.affiliations.filterIndexed { i, _ -> i != index } },
                                                enabled = enabled,
                                                modifier = Modifier.size(28.dp)
                                            ) {
                                                Icon(Icons.Default.Delete, contentDescription = "Remove", tint = MaterialTheme.colorScheme.error, modifier = Modifier.size(16.dp))
                                            }
                                        }
                                        Field("Clinic / hospital name", aff.name, { update(aff.copy(name = it)) }, enabled, 150, AccountInput.text(aff.name, 150, true))
                                        Choices("Affiliation type", aff.type, listOf("Clinic", "Hospital"), enabled) { update(aff.copy(type = it)) }
                                        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                            Box(Modifier.weight(1f)) {
                                                Field("Start time (HH:mm)", aff.startTime, { update(aff.copy(startTime = it)) }, enabled, 5)
                                            }
                                            Box(Modifier.weight(1f)) {
                                                Field("End time (HH:mm)", aff.endTime, { update(aff.copy(endTime = it)) }, enabled, 5)
                                            }
                                        }
                                    }
                                }
                            }

                            if (!AccountInput.affiliations(model.affiliations)) {
                                Text("Add an affiliation name and valid hours, with start before end.", color = MaterialTheme.colorScheme.error, fontSize = 12.sp)
                            }

                            Button(
                                onClick = { model.saveDetails() },
                                enabled = enabled && AccountInput.affiliations(model.affiliations) && model.professional.all { AccountInput.text(it.value, if (it.key == "specialty") 150 else 60) },
                                modifier = Modifier.align(Alignment.End)
                            ) {
                                Text("Save professional details")
                            }
                        }
                    }
                }
            }
            if((tab=="Profile" || tab=="Details") && model.role=="Patient" && model.patient!=null) item {
                DoctorCard(Modifier.fillMaxWidth()) {
                    Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                        Text("Patient details", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                        Text("Registered name: ${model.patient?.registeredName.orEmpty()}", fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        Field("Date of birth (YYYY-MM-DD)", model.dob, { model.dob = it }, enabled, 10, AccountInput.date(model.dob), "Leave blank if unknown.")
                        Choices("Sex at birth", model.sex, listOf("unknown", "female", "male", "other"), enabled) { model.sex = it }
                        Field("Address", model.address, { model.address = it }, enabled, 500, AccountInput.text(model.address, 500))
                        Field("Emergency contact name", model.contact.name, { model.contact = model.contact.copy(name = it) }, enabled, 150, AccountInput.text(model.contact.name, 150))
                        Field("Emergency contact number", model.contact.phone, { model.contact = model.contact.copy(phone = it) }, enabled, 40, AccountInput.phone(model.contact.phone), phone = true)
                        Field("Relationship", model.contact.relationship, { model.contact = model.contact.copy(relationship = it) }, enabled, 60, AccountInput.text(model.contact.relationship, 60))
                        val valid = AccountInput.date(model.dob) && AccountInput.text(model.address, 500) && AccountInput.text(model.contact.name, 150) && AccountInput.text(model.contact.relationship, 60) && AccountInput.phone(model.contact.phone) && (model.contact.name.isBlank() == model.contact.phone.isBlank())
                        if (!valid) Text("Review the date and add both emergency contact name and number, or leave both blank.", color = MaterialTheme.colorScheme.error, fontSize = 12.sp)
                        Button(onClick = { model.saveDetails() }, enabled = enabled && valid, modifier = Modifier.align(Alignment.End)) { Text("Save patient details") }
                        Text("Recorded health summary (read only)", style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                        Text("Guardian: ${model.patient?.guardianName?.takeIf { it.isNotBlank() } ?: "Not recorded"}", fontSize = 12.sp)
                        model.patient?.health?.entrySet()?.forEach { (key, value) -> Text("$key: ${if (value.isJsonNull) "Not recorded" else value.toString()}", fontSize = 12.sp) }
                        Text("Ask your clinic to correct clinical facts or your registered name.", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
            }
            if(tab=="Security") {
                item {
                    DoctorCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                Icon(Icons.Default.Timer, contentDescription = null, tint = MaterialTheme.colorScheme.primary)
                                Text("Screen timeout", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                            }
                            Text(
                                "Choose when inactivity locks this screen. A warning appears one minute beforehand. Confirm your password to unlock; unsaved work stays open.",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )

                            val timeoutOptions = listOf(
                                5 to "5 minutes",
                                10 to "10 minutes",
                                15 to "15 minutes (default)",
                                30 to "30 minutes — unavailable: server limit is 15 minutes",
                                60 to "60 minutes — unavailable: server limit is 15 minutes",
                                0 to "Disable screen and server session timeouts"
                            )

                            timeoutOptions.forEach { (mins, label) ->
                                val isAvailable = mins <= 15
                                val isSelected = model.preferences.screenTimeoutMinutes == mins
                                Row(
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .clip(RoundedCornerShape(8.dp))
                                        .clickable(enabled = enabled && isAvailable) {
                                            model.preferences = model.preferences.copy(screenTimeoutMinutes = mins)
                                        }
                                        .padding(vertical = 4.dp, horizontal = 4.dp),
                                    verticalAlignment = Alignment.CenterVertically
                                ) {
                                    RadioButton(
                                        selected = isSelected,
                                        onClick = { if (isAvailable) model.preferences = model.preferences.copy(screenTimeoutMinutes = mins) },
                                        enabled = enabled && isAvailable
                                    )
                                    Spacer(Modifier.width(8.dp))
                                    Text(
                                        text = label,
                                        fontSize = 12.sp,
                                        color = if (isAvailable) {
                                            if (isSelected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurface
                                        } else MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.5f),
                                        fontWeight = if (isSelected) FontWeight.Bold else FontWeight.Normal
                                    )
                                }
                            }

                            Text(
                                "Timed choices keep a 15-minute server idle limit and an eight-hour sign-in limit. Disabled removes both time limits for your active sessions. Sign-out, revoked access and password confirmation for sensitive actions still apply. Choose a timed option to restore automatic expiration.",
                                fontSize = 11.sp,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )

                            Button(
                                onClick = { model.savePreferences() },
                                enabled = enabled && model.account != null,
                                modifier = Modifier.align(Alignment.End)
                            ) {
                                Text("Save timeout setting")
                            }
                        }
                    }
                }

                item {
                    DoctorCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                            Row(
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(8.dp)
                            ) {
                                Icon(Icons.Default.VpnKey, contentDescription = null, tint = MaterialTheme.colorScheme.primary)
                                Text("Change password", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                            }
                            Text(
                                "Passwords are verified through your sign-in service. After updating your password, sign in again with the new password.",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )

                            model.passwordMessage?.let { msg ->
                                Surface(
                                    color = if (model.passwordError) MaterialTheme.colorScheme.errorContainer.copy(alpha = 0.8f) else Color(0xFFDCFCE7),
                                    shape = RoundedCornerShape(10.dp),
                                    border = BorderStroke(1.dp, if (model.passwordError) MaterialTheme.colorScheme.error.copy(alpha = 0.3f) else Color(0xFF86EFAC)),
                                    modifier = Modifier.fillMaxWidth()
                                ) {
                                    Row(
                                        modifier = Modifier.padding(12.dp),
                                        verticalAlignment = Alignment.Top,
                                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                                    ) {
                                        Icon(
                                            if (model.passwordError) Icons.Default.ErrorOutline else Icons.Default.CheckCircle,
                                            contentDescription = null,
                                            tint = if (model.passwordError) MaterialTheme.colorScheme.error else Color(0xFF15803D),
                                            modifier = Modifier.size(18.dp)
                                        )
                                        Text(
                                            msg,
                                            fontSize = 12.sp,
                                            color = if (model.passwordError) MaterialTheme.colorScheme.onErrorContainer else Color(0xFF166534),
                                            lineHeight = 16.sp,
                                            modifier = Modifier.weight(1f)
                                        )
                                    }
                                }
                            }

                            var currentPassword by rememberSaveable { mutableStateOf("") }
                            var showCurrentPassword by rememberSaveable { mutableStateOf(false) }

                            OutlinedTextField(
                                value = currentPassword,
                                onValueChange = {
                                    if (it.length <= 4096) currentPassword = it
                                    if (model.passwordMessage != null) model.clearPasswordMessage()
                                },
                                label = { Text("Current password") },
                                visualTransformation = if (showCurrentPassword) VisualTransformation.None else PasswordVisualTransformation(),
                                trailingIcon = {
                                    IconButton(onClick = { showCurrentPassword = !showCurrentPassword }) {
                                        Icon(
                                            if (showCurrentPassword) Icons.Default.VisibilityOff else Icons.Default.Visibility,
                                            contentDescription = if (showCurrentPassword) "Hide password" else "Show password"
                                        )
                                    }
                                },
                                singleLine = true,
                                enabled = !model.passwordBusy && enabled,
                                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
                                modifier = Modifier.fillMaxWidth()
                            )

                            var newPassword by rememberSaveable { mutableStateOf("") }
                            var showNewPassword by rememberSaveable { mutableStateOf(false) }

                            OutlinedTextField(
                                value = newPassword,
                                onValueChange = {
                                    if (it.length <= 4096) newPassword = it
                                    if (model.passwordMessage != null) model.clearPasswordMessage()
                                },
                                label = { Text("New password") },
                                visualTransformation = if (showNewPassword) VisualTransformation.None else PasswordVisualTransformation(),
                                trailingIcon = {
                                    IconButton(onClick = { showNewPassword = !showNewPassword }) {
                                        Icon(
                                            if (showNewPassword) Icons.Default.VisibilityOff else Icons.Default.Visibility,
                                            contentDescription = if (showNewPassword) "Hide password" else "Show password"
                                        )
                                    }
                                },
                                supportingText = {
                                    if (newPassword.isNotEmpty() && newPassword.length < 8) {
                                        Text("Password must be at least 8 characters.", color = MaterialTheme.colorScheme.error)
                                    } else {
                                        Text("At least 8 characters.")
                                    }
                                },
                                isError = newPassword.isNotEmpty() && newPassword.length < 8,
                                singleLine = true,
                                enabled = !model.passwordBusy && enabled,
                                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
                                modifier = Modifier.fillMaxWidth()
                            )

                            var confirmPassword by rememberSaveable { mutableStateOf("") }
                            var showConfirmPassword by rememberSaveable { mutableStateOf(false) }

                            OutlinedTextField(
                                value = confirmPassword,
                                onValueChange = {
                                    if (it.length <= 4096) confirmPassword = it
                                    if (model.passwordMessage != null) model.clearPasswordMessage()
                                },
                                label = { Text("Confirm new password") },
                                visualTransformation = if (showConfirmPassword) VisualTransformation.None else PasswordVisualTransformation(),
                                trailingIcon = {
                                    IconButton(onClick = { showConfirmPassword = !showConfirmPassword }) {
                                        Icon(
                                            if (showConfirmPassword) Icons.Default.VisibilityOff else Icons.Default.Visibility,
                                            contentDescription = if (showConfirmPassword) "Hide password" else "Show password"
                                        )
                                    }
                                },
                                supportingText = {
                                    if (confirmPassword.isNotEmpty() && newPassword != confirmPassword) {
                                        Text("The new passwords do not match.", color = MaterialTheme.colorScheme.error)
                                    }
                                },
                                isError = confirmPassword.isNotEmpty() && newPassword != confirmPassword,
                                singleLine = true,
                                enabled = !model.passwordBusy && enabled,
                                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
                                modifier = Modifier.fillMaxWidth()
                            )

                            val canSubmit = currentPassword.isNotBlank() &&
                                    newPassword.length >= 8 &&
                                    newPassword == confirmPassword &&
                                    !model.passwordBusy &&
                                    enabled

                            Button(
                                onClick = {
                                    model.changePassword(
                                        currentPass = currentPassword,
                                        newPass = newPassword,
                                        confirmPass = confirmPassword,
                                        onSuccess = {
                                            currentPassword = ""
                                            newPassword = ""
                                            confirmPassword = ""
                                            showPasswordSuccessDialog = true
                                        }
                                    )
                                },
                                enabled = canSubmit,
                                colors = ButtonDefaults.buttonColors(containerColor = Color(0xFF0D9488)),
                                modifier = Modifier.align(Alignment.End)
                            ) {
                                if (model.passwordBusy) {
                                    CircularProgressIndicator(
                                        modifier = Modifier.size(16.dp),
                                        color = Color.White,
                                        strokeWidth = 2.dp
                                    )
                                    Spacer(Modifier.width(8.dp))
                                    Text("Updating...")
                                } else {
                                    Text("Update password")
                                }
                            }

                            TextButton(
                                onClick = { model.sendPasswordReset() },
                                enabled = !model.passwordBusy && enabled && !store.getUserEmail().isNullOrBlank(),
                                contentPadding = PaddingValues(0.dp)
                            ) {
                                Text(
                                    "Send a password-reset link instead",
                                    fontSize = 12.sp,
                                    fontWeight = FontWeight.SemiBold,
                                    color = MaterialTheme.colorScheme.primary
                                )
                            }
                        }
                    }
                }

                item {
                    DoctorCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    Icon(Icons.Default.Devices, contentDescription = null, tint = MaterialTheme.colorScheme.primary)
                                    Text("Active sessions", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                                }
                                OutlinedButton(onClick = { model.loadSessions() }, enabled = !model.busy) {
                                    Text("Refresh", fontSize = 12.sp)
                                }
                            }
                            Text(
                                "Revoking a session may also invalidate sessions from the same sign-in.",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )

                            if (model.sessions.isEmpty()) {
                                Text("No confirmed sessions. Try refreshing.", fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            } else {
                                model.sessions.forEach { session ->
                                    Row(
                                        modifier = Modifier
                                            .fillMaxWidth()
                                            .clip(RoundedCornerShape(8.dp))
                                            .background(MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.3f))
                                            .padding(10.dp),
                                        horizontalArrangement = Arrangement.SpaceBetween,
                                        verticalAlignment = Alignment.CenterVertically
                                    ) {
                                        Column(Modifier.weight(1f)) {
                                            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                                Text(session.label ?: "Device", fontWeight = FontWeight.SemiBold, fontSize = 13.sp)
                                                if (session.current == true) {
                                                    Surface(color = MaterialTheme.colorScheme.primaryContainer, shape = RoundedCornerShape(4.dp)) {
                                                        Text("This session", fontSize = 10.sp, color = MaterialTheme.colorScheme.onPrimaryContainer, modifier = Modifier.padding(horizontal = 4.dp, vertical = 2.dp))
                                                    }
                                                }
                                            }
                                            Text("Last seen: ${session.lastSeenAt ?: "Not recorded"}", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                        }
                                        if (session.current == false) {
                                            OutlinedButton(onClick = { revoke = session }, enabled = enabled) {
                                                Text("Revoke", fontSize = 12.sp)
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                item {
                    DoctorCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                            Text("Account actions", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                OutlinedButton(onClick = onReauthenticate, enabled = !model.busy) {
                                    Text("Confirm sign-in")
                                }
                                Button(
                                    onClick = onLogout,
                                    enabled = !model.busy,
                                    colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.error)
                                ) {
                                    Text("Sign out of this device")
                                }
                            }
                        }
                    }
                }
            }
            if(tab=="Workspace tools" && model.role=="Doctor") item {
                Column(verticalArrangement = Arrangement.spacedBy(14.dp)) {
                    DoctorCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            Text("Workspace tools", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                            Text(
                                "Tools available for your account role.",
                                fontSize = 12.sp,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                    }

                    // Staff Management tool card
                    DoctorCard(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clip(RoundedCornerShape(12.dp))
                            .clickable { onNavigate("staff") }
                    ) {
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(16.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(14.dp)
                        ) {
                            Box(
                                modifier = Modifier
                                    .size(44.dp)
                                    .clip(RoundedCornerShape(12.dp))
                                    .background(Color(0xFFCCFBF1)),
                                contentAlignment = Alignment.Center
                            ) {
                                Icon(
                                    imageVector = Icons.Default.People,
                                    contentDescription = null,
                                    tint = Color(0xFF0F766E),
                                    modifier = Modifier.size(22.dp)
                                )
                            }
                            Column(
                                modifier = Modifier.weight(1f),
                                verticalArrangement = Arrangement.spacedBy(2.dp)
                            ) {
                                Text(
                                    "Staff Management",
                                    style = MaterialTheme.typography.titleSmall,
                                    fontWeight = FontWeight.Bold,
                                    color = MaterialTheme.colorScheme.onSurface
                                )
                                Text(
                                    "Add front-desk staff and manage your team.",
                                    fontSize = 12.sp,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            }
                            Icon(
                                imageVector = Icons.AutoMirrored.Filled.ArrowForward,
                                contentDescription = "Open Staff Management",
                                tint = MaterialTheme.colorScheme.onSurfaceVariant,
                                modifier = Modifier.size(18.dp)
                            )
                        }
                    }

                    // AI Feedback Review tool card
                    DoctorCard(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clip(RoundedCornerShape(12.dp))
                            .clickable { onNavigate("feedback") }
                    ) {
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(16.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(14.dp)
                        ) {
                            Box(
                                modifier = Modifier
                                    .size(44.dp)
                                    .clip(RoundedCornerShape(12.dp))
                                    .background(Color(0xFFEDE9FE)),
                                contentAlignment = Alignment.Center
                            ) {
                                Icon(
                                    imageVector = Icons.Default.RateReview,
                                    contentDescription = null,
                                    tint = Color(0xFF7C3AED),
                                    modifier = Modifier.size(22.dp)
                                )
                            }
                            Column(
                                modifier = Modifier.weight(1f),
                                verticalArrangement = Arrangement.spacedBy(2.dp)
                            ) {
                                Text(
                                    "AI Feedback Review",
                                    style = MaterialTheme.typography.titleSmall,
                                    fontWeight = FontWeight.Bold,
                                    color = MaterialTheme.colorScheme.onSurface
                                )
                                Text(
                                    "Review AI suggestions and clinician feedback.",
                                    fontSize = 12.sp,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            }
                            Icon(
                                imageVector = Icons.AutoMirrored.Filled.ArrowForward,
                                contentDescription = "Open AI Feedback Review",
                                tint = MaterialTheme.colorScheme.onSurfaceVariant,
                                modifier = Modifier.size(18.dp)
                            )
                        }
                    }
                }
            }
            if(tab=="Help") item {
                DoctorCard(Modifier.fillMaxWidth()) {
                    Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                        Text("Report a problem", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                        Text("Do not include passwords, private links or patient clinical details. This report goes to system administrators.", fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        Choices("Category", model.category, listOf("Interface", "Loading", "Account", "Other"), enabled) { model.category = it }
                        Field("Problem description", model.description, { model.description = it }, enabled, 2000)
                        Button(
                            onClick = { model.report() },
                            enabled = enabled && model.description.trim().isNotEmpty(),
                            modifier = Modifier.align(Alignment.End)
                        ) {
                            Text("Send problem report")
                        }
                    }
                }
            }
            item { Spacer(Modifier.height(24.dp)) }
        }
    }
}
    revoke?.let { value -> AlertDialog(onDismissRequest={revoke=null},title={Text("Revoke this session?")},text={Text(value.label?:"Device")},confirmButton={TextButton(onClick={revoke=null;model.revoke(value.id)}){Text("Revoke")}},dismissButton={TextButton(onClick={revoke=null}){Text("Cancel")}}) }
    if (showPasswordSuccessDialog) {
        AlertDialog(
            onDismissRequest = {
                showPasswordSuccessDialog = false
                onLogout()
            },
            icon = { Icon(Icons.Default.CheckCircle, contentDescription = null, tint = Color(0xFF10B981)) },
            title = { Text("Password updated") },
            text = { Text("Your password has been updated successfully. Please sign in again with your new password.") },
            confirmButton = {
                Button(
                    onClick = {
                        showPasswordSuccessDialog = false
                        onLogout()
                    },
                    colors = ButtonDefaults.buttonColors(containerColor = Color(0xFF0D9488))
                ) {
                    Text("Sign in again")
                }
            }
        )
    }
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
