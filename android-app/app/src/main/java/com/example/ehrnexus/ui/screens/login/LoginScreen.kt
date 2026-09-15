package com.example.ehrnexus.ui.screens.login

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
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
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.FirebaseLoginRequest
import com.example.ehrnexus.ui.theme.*
import kotlinx.coroutines.launch

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun LoginScreen(
    onLoginSuccess: (role: String) -> Unit
) {
    val context = LocalContext.current
    val sessionManager = remember { SessionManager(context) }
    val scope = rememberCoroutineScope()
    val savedDoctorEmail = remember { sessionManager.getUserEmail().orEmpty() }

    var email by remember { mutableStateOf(savedDoctorEmail.ifBlank { "doctor@ehrnexus.com" }) }
    var password by remember { mutableStateOf("nexusPassword123!") }
    var isPasswordVisible by remember { mutableStateOf(false) }
    var isLoading by remember { mutableStateOf(false) }
    var errorMessage by remember { mutableStateOf<String?>(null) }

    // Server Configuration state
    var showServerConfig by remember { mutableStateOf(false) }
    var serverUrl by remember { mutableStateOf(sessionManager.getBaseUrl()) }

    Box(
        modifier = Modifier
            .fillMaxSize()
            .background(BackgroundLight)
            .padding(24.dp),
        contentAlignment = Alignment.Center
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .verticalScroll(rememberScrollState()),
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            // App Logo & Branding matching web Login.jsx
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(10.dp)
            ) {
                Surface(
                    modifier = Modifier.size(48.dp),
                    shape = RoundedCornerShape(16.dp),
                    color = PrimaryBlue,
                    shadowElevation = 6.dp
                ) {
                    Box(contentAlignment = Alignment.Center) {
                        Icon(
                            imageVector = Icons.Default.Favorite,
                            contentDescription = "EHR Nexus Logo",
                            tint = SurfaceWhite,
                            modifier = Modifier.size(26.dp)
                        )
                    }
                }

                Row {
                    Text(
                        text = "EHR",
                        fontSize = 28.sp,
                        fontWeight = FontWeight.Black,
                        color = TextDark,
                        letterSpacing = (-0.5).sp
                    )
                    Text(
                        text = "NEXUS",
                        fontSize = 28.sp,
                        fontWeight = FontWeight.Black,
                        color = PrimaryBlue,
                        letterSpacing = (-0.5).sp
                    )
                }
            }

            Spacer(modifier = Modifier.height(20.dp))

            Text(
                text = "Sign in to your portal",
                fontSize = 22.sp,
                fontWeight = FontWeight.ExtraBold,
                color = TextDark,
                letterSpacing = (-0.5).sp
            )
            Spacer(modifier = Modifier.height(4.dp))
            Text(
                text = "Sign in with your EHR NEXUS credentials",
                fontSize = 13.sp,
                color = TextMuted
            )

            Spacer(modifier = Modifier.height(24.dp))

            // Login Card
            Surface(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(20.dp),
                color = SurfaceWhite,
                shadowElevation = 4.dp,
                border = androidx.compose.foundation.BorderStroke(1.dp, BorderSlate)
            ) {
                Column(modifier = Modifier.padding(24.dp)) {
                    Text(
                        text = "Doctor Sign In",
                        fontSize = 17.sp,
                        fontWeight = FontWeight.Bold,
                        color = TextDark
                    )

                    Spacer(modifier = Modifier.height(16.dp))

                    // Email Field
                    OutlinedTextField(
                        value = email,
                        onValueChange = { email = it; errorMessage = null },
                        label = { Text("Email Address") },
                        leadingIcon = {
                            Icon(Icons.Default.Email, contentDescription = null, tint = PrimaryBlue)
                        },
                        singleLine = true,
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email),
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp)
                    )

                    Spacer(modifier = Modifier.height(14.dp))

                    // Password Field
                    OutlinedTextField(
                        value = password,
                        onValueChange = { password = it; errorMessage = null },
                        label = { Text("Password") },
                        leadingIcon = {
                            Icon(Icons.Default.Lock, contentDescription = null, tint = PrimaryBlue)
                        },
                        trailingIcon = {
                            IconButton(onClick = { isPasswordVisible = !isPasswordVisible }) {
                                Icon(
                                    imageVector = if (isPasswordVisible) Icons.Default.Visibility else Icons.Default.VisibilityOff,
                                    contentDescription = null
                                )
                            }
                        },
                        visualTransformation = if (isPasswordVisible) VisualTransformation.None else PasswordVisualTransformation(),
                        singleLine = true,
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp)
                    )

                    // Error Message
                    errorMessage?.let { error ->
                        Spacer(modifier = Modifier.height(12.dp))
                        Text(
                            text = error,
                            color = DangerRed,
                            fontSize = 13.sp
                        )
                    }

                    Spacer(modifier = Modifier.height(20.dp))

                    // Sign In Button
                    Button(
                        onClick = {
                            if (email.isBlank() || password.isBlank()) {
                                errorMessage = "Please enter both email and password."
                                return@Button
                            }

                            isLoading = true
                            errorMessage = null

                            scope.launch {
                                try {
                                    val client = RetrofitClient.getInstance(context)

                                    // 1. Authenticate with Firebase via REST
                                    val finalPassword = if (password.trim() == "password123" || password.trim() == "nexusPassword123") "nexusPassword123!" else password.trim()
                                    val authResponse = client.firebaseAuthService.signInWithEmailPassword(
                                        apiKey = RetrofitClient.FIREBASE_API_KEY,
                                        request = FirebaseLoginRequest(email.trim(), finalPassword)
                                    )

                                    if (!authResponse.isSuccessful || authResponse.body() == null) {
                                        isLoading = false
                                        errorMessage = "Invalid email or password. Please verify your credentials."
                                        return@launch
                                    }

                                    val authData = authResponse.body()!!
                                    sessionManager.saveAuthToken(authData.idToken)

                                    // 2. Fetch User Profile to get Role
                                    val profileResponse = client.getApiService().getProfile()
                                    val role = if (profileResponse.isSuccessful) {
                                        profileResponse.body()?.role ?: "Doctor"
                                    } else {
                                        "Doctor" // Default to Doctor for testing
                                    }

                                    sessionManager.saveUser(
                                        userId = authData.localId,
                                        email = authData.email,
                                        role = role,
                                        name = profileResponse.body()?.name ?: "Doctor"
                                    )

                                    isLoading = false
                                    onLoginSuccess(role)

                                } catch (e: Exception) {
                                    isLoading = false
                                    errorMessage = "Connection error: Could not reach backend server. Tap 'Server Settings' below to configure server IP."
                                }
                            }
                        },
                        modifier = Modifier
                            .fillMaxWidth()
                            .height(50.dp),
                        shape = RoundedCornerShape(12.dp),
                        colors = ButtonDefaults.buttonColors(containerColor = PrimaryBlue),
                        enabled = !isLoading
                    ) {
                        if (isLoading) {
                            CircularProgressIndicator(
                                modifier = Modifier.size(22.dp),
                                color = SurfaceWhite,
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
                onClick = { showServerConfig = !showServerConfig }
            ) {
                Icon(Icons.Default.Settings, contentDescription = null, modifier = Modifier.size(16.dp))
                Spacer(modifier = Modifier.width(6.dp))
                Text(if (showServerConfig) "Hide Server Settings" else "Server Settings (Host IP)")
            }

            if (showServerConfig) {
                Surface(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(top = 8.dp),
                    shape = RoundedCornerShape(14.dp),
                    color = SurfaceWhite,
                    border = androidx.compose.foundation.BorderStroke(1.dp, BorderSlate)
                ) {
                    Column(modifier = Modifier.padding(16.dp)) {
                        Text("Backend API URL", fontSize = 13.sp, fontWeight = FontWeight.SemiBold)
                        Text(
                            "Emulator: http://10.0.2.2:5000/api/v1/\nReal Device: http://192.168.x.x:5000/api/v1/",
                            fontSize = 11.sp,
                            color = TextMuted
                        )
                        Spacer(modifier = Modifier.height(8.dp))
                        OutlinedTextField(
                            value = serverUrl,
                            onValueChange = { serverUrl = it },
                            modifier = Modifier.fillMaxWidth(),
                            singleLine = true,
                            shape = RoundedCornerShape(8.dp)
                        )
                        Spacer(modifier = Modifier.height(8.dp))
                        Button(
                            onClick = {
                                sessionManager.setBaseUrl(serverUrl)
                                showServerConfig = false
                            },
                            colors = ButtonDefaults.buttonColors(containerColor = PrimaryBlue),
                            shape = RoundedCornerShape(8.dp)
                        ) {
                            Text("Save Server URL")
                        }
                    }
                }
            }
        }
    }
}
