package com.example.ehrnexus.ui.screens.account

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.compose.viewModel
import com.example.ehrnexus.data.api.*
import com.example.ehrnexus.data.local.SessionManager
import com.example.ehrnexus.data.model.*
import kotlinx.coroutines.*

class RecoveryViewModel(private val api: EhrApiService): ViewModel() {
    var email by mutableStateOf("");var message by mutableStateOf<String?>(null);private set
    var busy by mutableStateOf(false);private set
    val cooldown=RecoveryCooldown()
    fun send() {
        if(busy || !AccountInput.email(email) || !cooldown.reserve())return
        busy=true;message=null;val submitted=email.trim()
        viewModelScope.launch {
            try {
                api.requestPasswordReset(mapOf("email" to submitted)).requiredBody().confirmed()
                message="If this email has an account, a reset link has been requested. Check inbox and spam. Delivery is not guaranteed; completing the reset does not sign this app in."
            } catch(e: CancellationException) {throw e} catch(e: Exception) {
                message=if(e is SafeApiException && e.status==429)"Too many requests. Wait before requesting another link." else "Delivery could not be confirmed. Check your inbox before requesting another link."
            } finally {busy=false}
        }
    }
    override fun onCleared() {email="";message=null}
}

@Composable fun RecoveryDialog(onDismiss: ()->Unit) {
    val context=LocalContext.current;val store=remember{SessionManager(context)}
    val model: RecoveryViewModel=viewModel(key="recovery:${store.getBaseUrl()}:${store.snapshot().generation}",factory=object:ViewModelProvider.Factory {
        @Suppress("UNCHECKED_CAST") override fun <T:ViewModel> create(modelClass:Class<T>):T=RecoveryViewModel(RetrofitClient.getInstance(context).getPublicApiService()) as T
    })
    var seconds by remember{mutableStateOf(model.cooldown.remainingSeconds())}
    LaunchedEffect(model) {while(true){seconds=model.cooldown.remainingSeconds();delay(500)}}
    AlertDialog(onDismissRequest={if(!model.busy)onDismiss()},title={Text("Reset your password")},text={Column(verticalArrangement=Arrangement.spacedBy(12.dp)) {
        Text("Use your account email. Set your password through the private email link, then return here to sign in.")
        OutlinedTextField(model.email,{if(it.length<=254)model.email=it},label={Text("Email address")},singleLine=true,enabled=!model.busy,
            keyboardOptions=KeyboardOptions(keyboardType=KeyboardType.Email),isError=model.email.isNotBlank() && !AccountInput.email(model.email),
            supportingText={if(model.email.isNotBlank() && !AccountInput.email(model.email))Text("Enter a valid email address.")})
        model.message?.let{Text(it)}
        if(model.busy)LinearProgressIndicator(Modifier.fillMaxWidth())
        if(seconds>0)Text("You can request another link in $seconds seconds.")
    }},confirmButton={TextButton(onClick={model.send();seconds=model.cooldown.remainingSeconds()},enabled=!model.busy && seconds==0L && AccountInput.email(model.email)){Text("Request reset link")}},dismissButton={TextButton(onClick=onDismiss,enabled=!model.busy){Text("Back to sign in")}})
}

@Composable fun ReauthenticationDialog(onDismiss: ()->Unit,onLogout: ()->Unit) {
    val context=LocalContext.current;val store=remember{SessionManager(context)}
    val expected=remember{store.snapshot()};val owner=remember{store.getUserId()};val role=remember{store.getUserRole()};val email=remember{store.getUserEmail().orEmpty()}
    var password by remember{mutableStateOf("")};var busy by remember{mutableStateOf(false)};var error by remember{mutableStateOf<String?>(null)}
    val scope=rememberCoroutineScope()
    AlertDialog(onDismissRequest={if(!busy)onDismiss()},title={Text("Confirm your sign-in")},text={Column(verticalArrangement=Arrangement.spacedBy(12.dp)) {
        Text("Confirm $email to keep this workspace open. No failed action will be repeated automatically.")
        OutlinedTextField(password,{if(it.length<=4096)password=it},label={Text("Password")},visualTransformation=PasswordVisualTransformation(),keyboardOptions=KeyboardOptions(keyboardType=KeyboardType.Password),enabled=!busy,singleLine=true)
        error?.let{Text(it,color=MaterialTheme.colorScheme.error)}
        if(busy)LinearProgressIndicator(Modifier.fillMaxWidth())
    }},confirmButton={TextButton(enabled=!busy && password.isNotEmpty(),onClick={
        busy=true;error=null
        scope.launch {
            try {
                check(store.snapshot().generation==expected.generation && store.snapshot().sessionKey==expected.sessionKey && store.getUserId()==owner)
                val client=RetrofitClient.getInstance(context)
                val auth=client.firebaseAuthService.signInWithEmailPassword(client.firebaseApiKey,FirebaseLoginRequest(email,password)).requiredBody()
                check(auth.localId==owner && auth.idToken.isNotBlank() && auth.refreshToken.isNotBlank())
                val key=java.util.UUID.randomUUID().toString()
                val staged=client.getPublicApiService(auth.idToken,key)
                staged.registerMobileSession(mapOf("sessionKey" to key)).requiredBody().confirmed()
                val profile=staged.getProfile().requiredBody()
                verifyReauthentication(owner,role,auth,profile)
                check(store.reauthenticateIfCurrent(expected,requireNotNull(owner),role,auth.email,RefreshedTokens(auth.idToken,auth.refreshToken),key))
                ApplicationSessionAttention.reset();ApiReadStatus.reset(expected.generation);password="";onDismiss()
            } catch(e:CancellationException){throw e} catch(_:Exception){error="Sign-in could not be confirmed for this account. Check your password or contact your clinic. Your open inputs are retained."}
            finally{password="";busy=false}
        }
    }){Text("Confirm sign-in")}},dismissButton={TextButton(onClick=onLogout,enabled=!busy){Text("Sign out")}})
}
