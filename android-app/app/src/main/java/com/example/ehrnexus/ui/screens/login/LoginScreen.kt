package com.example.ehrnexus.ui.screens.login

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.ui.focus.FocusDirection
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.ehrnexus.data.api.RetrofitClient
import com.example.ehrnexus.data.api.requiredBody
import com.example.ehrnexus.data.api.confirmed
import com.example.ehrnexus.BuildConfig
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.FirebaseLoginRequest
import com.example.ehrnexus.ui.theme.*
import com.example.ehrnexus.ui.components.EhrNexusLogo
import kotlinx.coroutines.launch
import com.example.ehrnexus.ui.screens.account.RecoveryDialog
import com.example.ehrnexus.data.model.AccountInput

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun LoginScreen(
    onLoginSuccess: (role: String) -> Unit
) {
    // Sign-in is deliberately light, independent of device or the last account's theme.
    // Account appearance is applied again after sign-in by the app shell.
    EhrNexusTheme(darkTheme=false) { LoginContent(onLoginSuccess) }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun LoginContent(onLoginSuccess:(String)->Unit) {
    val context = LocalContext.current
    val focusManager=LocalFocusManager.current
    val sessionManager = remember { SessionManager(context) }
    val scope = rememberCoroutineScope()
    val savedDoctorEmail = remember { sessionManager.getUserEmail().orEmpty() }

    var email by remember { mutableStateOf(savedDoctorEmail) }
    var password by remember { mutableStateOf("") }
    var isPasswordVisible by remember { mutableStateOf(false) }
    var isLoading by remember { mutableStateOf(false) }
    var errorMessage by remember { mutableStateOf<String?>(null) }
    var showRecovery by remember { mutableStateOf(false) }

    // Server Configuration state
    var showServerConfig by remember { mutableStateOf(false) }
    var serverUrl by remember { mutableStateOf(sessionManager.getBaseUrl()) }
    var serverError by remember { mutableStateOf<String?>(null) }

    Box(
        modifier = Modifier
            .fillMaxSize()
            .statusBarsPadding().navigationBarsPadding().imePadding()
            .background(MaterialTheme.colorScheme.background)
            .padding(horizontal=24.dp,vertical=16.dp),
        contentAlignment = Alignment.TopCenter
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .verticalScroll(rememberScrollState()),
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            Spacer(Modifier.height(32.dp))
            // Native sign-in: one column with reachable fields and keyboard-safe scrolling.
            EhrNexusLogo(modifier = Modifier.width(210.dp))

            Spacer(modifier = Modifier.height(20.dp))

            Text(
                text = "Welcome back",
                fontSize = 22.sp,
                fontWeight = FontWeight.ExtraBold,
                color = MaterialTheme.colorScheme.onSurface,
                letterSpacing = (-0.5).sp
            )
            Spacer(modifier = Modifier.height(4.dp))
            Text(
                text = "Your care workspace, wherever you are",
                fontSize = 13.sp,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )

            Spacer(modifier = Modifier.height(24.dp))

            // Login Card
            Surface(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(20.dp),
                color = MaterialTheme.colorScheme.surface,
                shadowElevation = 0.dp
            ) {
                Column(modifier = Modifier.padding(24.dp)) {
                    Text(
                        text = "Sign in",
                        fontSize = 17.sp,
                        fontWeight = FontWeight.Bold,
                        color = MaterialTheme.colorScheme.onSurface
                    )

                    Spacer(modifier = Modifier.height(16.dp))

                    // Email Field
                    OutlinedTextField(
                        value = email,
                        onValueChange = { if(it.length<=254)email = it; errorMessage = null },
                        enabled = !isLoading,
                        isError = email.isNotBlank() && !AccountInput.email(email),
                        supportingText = { if(email.isNotBlank() && !AccountInput.email(email))Text("Enter a valid email address.") },
                        label = { Text("Email Address") },
                        leadingIcon = {
                            Icon(Icons.Default.Email, contentDescription = null, tint = MaterialTheme.colorScheme.primary)
                        },
                        singleLine = true,
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email,imeAction=ImeAction.Next,autoCorrect=false,capitalization=KeyboardCapitalization.None),
                        keyboardActions=KeyboardActions(onNext={focusManager.moveFocus(FocusDirection.Down)}),
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp)
                    )

                    Spacer(modifier = Modifier.height(14.dp))

                    // Password Field
                    OutlinedTextField(
                        value = password,
                        onValueChange = { if(it.length<=4096)password = it; errorMessage = null },
                        enabled = !isLoading,
                        label = { Text("Password") },
                        leadingIcon = {
                            Icon(Icons.Default.Lock, contentDescription = null, tint = MaterialTheme.colorScheme.primary)
                        },
                        trailingIcon = {
                            IconButton(onClick = { isPasswordVisible = !isPasswordVisible }) {
                                Icon(
                                    imageVector = if (isPasswordVisible) Icons.Default.Visibility else Icons.Default.VisibilityOff,
                                    contentDescription = if (isPasswordVisible) "Hide password" else "Show password"
                                )
                            }
                        },
                        visualTransformation = if (isPasswordVisible) VisualTransformation.None else PasswordVisualTransformation(),
                        singleLine = true,
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password,imeAction=ImeAction.Done,autoCorrect=false),
                        keyboardActions=KeyboardActions(onDone={focusManager.clearFocus()}),
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp)
                    )

                    TextButton(onClick={showRecovery=true},enabled=!isLoading) { Text("Forgot password?") }
                    // Error Message
                    errorMessage?.let { error ->
                        Spacer(modifier = Modifier.height(12.dp))
                        Text(
                            text = error,
                            color = MaterialTheme.colorScheme.error,
                            fontSize = 13.sp
                        )
                    }

                    Spacer(modifier = Modifier.height(20.dp))

                    // Sign In Button
                    Button(
                        onClick = {
                            if (!AccountInput.email(email) || password.isBlank()) {
                                errorMessage = "Please enter a valid email and password."
                                return@Button
                            }

                            focusManager.clearFocus()
                            isLoading = true
                            errorMessage = null

                            scope.launch {
                                var attemptGeneration: Long? = null
                                try {
                                    val client = RetrofitClient.getInstance(context)

                                    // 1. Authenticate with Firebase via REST
                                    val authResponse = client.firebaseAuthService.signInWithEmailPassword(
                                        apiKey = client.firebaseApiKey,
                                        request = FirebaseLoginRequest(email.trim(), password)
                                    )

                                    if (!authResponse.isSuccessful || authResponse.body() == null) {
                                        isLoading = false
                                        errorMessage = "Invalid email or password. Please verify your credentials."
                                        return@launch
                                    }

                                    val authData = authResponse.body()!!
                                    sessionManager.saveAuthSession(authData.idToken, authData.refreshToken)
                                    val generation=sessionManager.snapshot().generation
                                    attemptGeneration=generation

                                    // Register the bounded application session before protected reads.
                                    val api=client.getApiService()
                                    api.registerMobileSession(mapOf("sessionKey" to requireNotNull(sessionManager.pendingSessionKey()))).requiredBody().confirmed()
                                    if(!sessionManager.activateServerSession(generation)) return@launch
                                    val profileResponse = client.getApiService().getProfile()
                                    val role = profileResponse.body()?.role
                                    if (!profileResponse.isSuccessful || role !in listOf("Doctor", "Patient")) {
                                        attemptGeneration?.let { sessionManager.clearIfCurrent(it) }
                                        isLoading = false
                                        errorMessage = "Unable to authorize this account. Check your account status or use the web portal."
                                        return@launch
                                    }

                                    if(!sessionManager.saveUserIfCurrent(generation,
                                        userId = authData.localId,
                                        email = authData.email,
                                        role = requireNotNull(role),
                                        name = profileResponse.body()?.name ?: "User"
                                    )) return@launch

                                    isLoading = false
                                    password = ""
                                    onLoginSuccess(requireNotNull(role))

                                } catch (e: Exception) {
                                    attemptGeneration?.let { sessionManager.clearIfCurrent(it) }
                                    isLoading = false
                                    errorMessage = "Connection error: Could not reach backend server. Tap 'Server Settings' below to configure server IP."
                                }
                            }
                        },
                        modifier = Modifier
                            .fillMaxWidth()
                            .height(50.dp),
                        shape = RoundedCornerShape(12.dp),
                        colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.primary),
                        enabled = !isLoading
                    ) {
                        if (isLoading) {
                            CircularProgressIndicator(
                                modifier = Modifier.size(22.dp),
                                color = MaterialTheme.colorScheme.surface,
                                strokeWidth = 2.dp
                            )
                        } else {
                            Text("Sign In", fontSize = 16.sp, fontWeight = FontWeight.SemiBold)
                        }
                    }
                }
            }

            Spacer(modifier = Modifier.height(16.dp))

            // Server Settings Toggle (Useful for Emulator vs Real Phone testing)
            TextButton(
                onClick = { serverError=null;showServerConfig = !showServerConfig },enabled = !isLoading
            ) {
                Icon(Icons.Default.Settings, contentDescription = null, modifier = Modifier.size(16.dp))
                Spacer(modifier = Modifier.width(6.dp))
                Text(if (showServerConfig) "Hide Server Settings" else "Server Settings (Host IP)")
            }

            if (showServerConfig) {
                ModalBottomSheet(onDismissRequest={showServerConfig=false}) {
                    Column(modifier = Modifier.fillMaxWidth().imePadding().verticalScroll(rememberScrollState()).padding(horizontal=24.dp,vertical=16.dp)) {
                        Text("Connect to your clinic",style=MaterialTheme.typography.titleLarge)
                        Spacer(Modifier.height(16.dp))
                        Text("Backend API URL", fontSize = 13.sp, fontWeight = FontWeight.SemiBold)
                        Text(
                            "Use your clinic's HTTPS API address ending in /api/v1/.",
                            fontSize = 11.sp,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                        Spacer(modifier = Modifier.height(8.dp))
                        OutlinedTextField(
                            value = serverUrl,
                            enabled = !isLoading,
                            onValueChange = { serverUrl = it;serverError=null },
                            label={Text("API address")},
                            isError=serverError!=null,
                            supportingText={serverError?.let {Text(it)}},
                            modifier = Modifier.fillMaxWidth(),
                            keyboardOptions=KeyboardOptions(keyboardType=KeyboardType.Uri,autoCorrect=false,capitalization=KeyboardCapitalization.None),
                            singleLine = true,
                            shape = RoundedCornerShape(12.dp)
                        )
                        Spacer(modifier = Modifier.height(8.dp))
                        Button(
                            enabled = !isLoading,
                            onClick = {
                                try {
                                    sessionManager.setBaseUrl(serverUrl)
                                    errorMessage=null;serverError=null;focusManager.clearFocus()
                                    showServerConfig = false
                                } catch (e: IllegalArgumentException) {
                                    serverError = "Use an HTTPS API URL ending in /api/v1/."
                                }
                            },
                            colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.primary),
                            shape = RoundedCornerShape(8.dp)
                        ) {
                            Text("Save Server URL")
                        }
                    }
                }
            }
        }
    }
    if(showRecovery)RecoveryDialog(onDismiss={showRecovery=false})
}
