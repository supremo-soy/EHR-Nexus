import java.net.URI
import java.net.NetworkInterface
import java.net.Inet4Address
import groovy.json.JsonSlurper
import java.security.MessageDigest
plugins {
    alias(libs.plugins.androidApplication)
    alias(libs.plugins.jetbrainsKotlinAndroid)
    alias(libs.plugins.composeCompiler)
    id("com.google.gms.google-services")
}

// Secrets are read only from the operator's environment. No default release key.
val clinicVersionCode=providers.gradleProperty("EHR_VERSION_CODE").orNull
val clinicVersionName=providers.gradleProperty("EHR_VERSION_NAME").orNull
val clinicKeystore=providers.environmentVariable("EHR_ANDROID_KEYSTORE").orNull
val clinicStorePassword=providers.environmentVariable("EHR_ANDROID_STORE_PASSWORD").orNull
val clinicKeyAlias=providers.environmentVariable("EHR_ANDROID_KEY_ALIAS").orNull
val clinicKeyPassword=providers.environmentVariable("EHR_ANDROID_KEY_PASSWORD").orNull
val clinicSigningConfigured=listOf(clinicKeystore,clinicStorePassword,clinicKeyAlias,clinicKeyPassword).all {!it.isNullOrBlank()}
val clinicFirebaseProject=providers.gradleProperty("EHR_FIREBASE_PROJECT_ID").orNull
val clinicSourceDigest=providers.gradleProperty("EHR_SOURCE_DIGEST").orNull
val clinicFirebaseConfigSha=providers.gradleProperty("EHR_FIREBASE_CONFIG_SHA256").orNull
val releaseEvidenceAssets=layout.buildDirectory.dir("generated/clinicReleaseAssets")

fun resolveDevHostIp(): String {
    return runCatching {
        val interfaces = NetworkInterface.getNetworkInterfaces()
        val preferred = mutableListOf<String>()
        val fallback = mutableListOf<String>()
        while (interfaces.hasMoreElements()) {
            val iface = interfaces.nextElement()
            if (iface.isLoopback || !iface.isUp) continue
            val addrs = iface.inetAddresses
            while (addrs.hasMoreElements()) {
                val addr = addrs.nextElement()
                if (addr is Inet4Address && !addr.isLoopbackAddress) {
                    val host = addr.hostAddress
                    if (host.startsWith("192.168.56.")) {
                        fallback.add(host)
                    } else if (host.startsWith("192.168.") || host.startsWith("10.") || host.startsWith("172.")) {
                        preferred.add(host)
                    } else {
                        fallback.add(host)
                    }
                }
            }
        }
        preferred.firstOrNull() ?: fallback.firstOrNull() ?: "10.0.2.2"
    }.getOrDefault("10.0.2.2")
}

android {
    namespace = "com.example.ehrnexus"
    compileSdk = 36

    defaultConfig {
        applicationId = "com.example.ehrnexus"
        minSdk = 26
        targetSdk = 36
        versionCode = clinicVersionCode?.toIntOrNull()?.also {require(it in 1..2100000000)} ?: 1
        versionName = clinicVersionName ?: "1.0-dev"
        val webUrl=providers.gradleProperty("EHR_WEB_BASE_URL").orElse("").get()
        require(webUrl.isEmpty() || runCatching { val u=URI(webUrl); u.scheme=="https" && !u.host.isNullOrBlank() && u.userInfo==null && u.query==null && u.fragment==null && u.path in listOf("","/") }.getOrDefault(false)) { "EHR_WEB_BASE_URL requires an HTTPS origin" }
        buildConfigField("String","WEB_BASE_URL","\"$webUrl\"")

        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
        vectorDrawables {
            useSupportLibrary = true
        }
    }

    signingConfigs {
        if(clinicSigningConfigured)create("clinicRelease") {
            val external=file(requireNotNull(clinicKeystore)).canonicalFile
            require(!external.toPath().startsWith(rootProject.projectDir.parentFile.canonicalFile.toPath())) {"Release keystore must stay outside the workspace"}
            storeFile=external;storePassword=clinicStorePassword;keyAlias=clinicKeyAlias;keyPassword=clinicKeyPassword
        }
    }
    buildTypes {
        debug {
            val devIp = providers.gradleProperty("EHR_DEV_HOST_IP").orElse(resolveDevHostIp()).get()
            buildConfigField("String", "DEV_HOST_IP", "\"$devIp\"")
            val defaultApi = providers.gradleProperty("EHR_API_BASE_URL").orElse("https://gulf-galleria-frown.ngrok-free.dev/api/v1/").get()
            buildConfigField("String", "API_BASE_URL", "\"$defaultApi\"")
        }
        release {
            if(clinicSigningConfigured)signingConfig=signingConfigs.getByName("clinicRelease")
            val apiUrl = providers.gradleProperty("EHR_API_BASE_URL").orElse("https://gulf-galleria-frown.ngrok-free.dev/api/v1/").get()
            require(apiUrl.isEmpty() || runCatching {
                val uri=URI(apiUrl)
                uri.scheme=="https" && !uri.host.isNullOrBlank() && uri.userInfo==null && uri.query==null && uri.fragment==null && uri.path.trimEnd('/')=="/api/v1"
            }.getOrDefault(false)) { "EHR_API_BASE_URL requires an HTTPS API origin and /api/v1/ path without credentials or query parameters" }
            buildConfigField("String", "DEV_HOST_IP", "\"\"")
            buildConfigField("String", "API_BASE_URL", "\"$apiUrl\"")
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
        }
        // Phone APK shared through GitHub: same server settings as debug, but shrunk by R8 and not debuggable.
        create("phone") {
            initWith(getByName("debug"))
            buildConfigField("String", "DEV_HOST_IP", "\"\"")
            isDebuggable = false
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
            // Permanent EHR Nexus key when the signing environment is provided (GitHub release
            // workflow); otherwise the local debug key so developer builds still install.
            signingConfig = signingConfigs.getByName(if (clinicSigningConfigured) "clinicRelease" else "debug")
            matchingFallbacks += listOf("debug")
        }
        // Debuggable twin of "phone" so the full emulator suite runs against the R8-shrunk code.
        create("phoneCheck") {
            initWith(getByName("phone"))
            isDebuggable = true
            signingConfig = signingConfigs.getByName("debug")  // test tooling installs with the debug key
            proguardFile("proguard-test-twin.pro")
        }
    }
    testBuildType = providers.gradleProperty("EHR_TEST_BUILD_TYPE").orElse("debug").get()
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    buildFeatures {
        buildConfig = true
        compose = true
    }
    sourceSets.getByName("release").assets.srcDir(releaseEvidenceAssets)
    packaging {
        resources {
            excludes += "/META-INF/{AL2.0,LGPL2.1}"
        }
    }
}

kotlin {
    compilerOptions { jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17) }
}

val validateClinicRelease=tasks.register("validateClinicRelease") {
    group="verification"
    description="Refuse unconfigured or unsigned clinic releases; never generates a key or contacts a provider."
    doLast {
        require(clinicVersionCode?.toIntOrNull()?.let {it in 1..2100000000}==true) {"Set an explicit EHR_VERSION_CODE"}
        require(clinicVersionName?.matches(Regex("[0-9]+\\.[0-9]+\\.[0-9]+(?:-[A-Za-z0-9.-]+)?"))==true) {"Set an explicit EHR_VERSION_NAME"}
        require(clinicSigningConfigured && file(requireNotNull(clinicKeystore)).isFile) {"An operator-owned external release key and signing environment are required"}
        fun https(value:String?,api:Boolean):Boolean=runCatching {val u=URI(value?:"");u.scheme=="https" && !u.host.isNullOrBlank() && u.userInfo==null && u.query==null && u.fragment==null && (if(api)u.path=="/api/v1/" else u.path in listOf("","/"))}.getOrDefault(false)
        require(https(providers.gradleProperty("EHR_API_BASE_URL").orNull,true) && https(providers.gradleProperty("EHR_WEB_BASE_URL").orNull,false)) {"Release requires explicit HTTPS API and web origins"}
        require(!clinicFirebaseProject.isNullOrBlank()) {"Set the reviewed EHR_FIREBASE_PROJECT_ID"}
        require(clinicSourceDigest?.matches(Regex("[a-f0-9]{64}"))==true && clinicFirebaseConfigSha?.matches(Regex("[a-f0-9]{64}"))==true) {"Build through the source-bound release runner"}
        val config=JsonSlurper().parse(file("google-services.json")) as Map<*,*>
        require((config["project_info"] as? Map<*,*>)?.get("project_id")==clinicFirebaseProject) {"Packaged Firebase project does not match the reviewed release project"}
        val clients=config["client"] as? List<*> ?: error("Firebase client configuration missing")
        fun configuredClient(entry:Any?):Boolean {
            val client=entry as? Map<*,*> ?: return false
            val info=client["client_info"] as? Map<*,*> ?: return false
            val androidInfo=info["android_client_info"] as? Map<*,*> ?: return false
            val keys=client["api_key"] as? List<*> ?: return false
            return androidInfo["package_name"]=="com.example.ehrnexus" && keys.any {key->!((key as? Map<*,*>)?.get("current_key") as? String).isNullOrBlank()}
        }
        require(clients.any {configuredClient(it)}) {"Firebase Android package/API configuration missing"}
        require(fileTree("src"){include("**/google-services.json")}.isEmpty) {"Variant Firebase configuration requires an explicit release review; use the reviewed app/google-services.json"}
    }
}
val prepareClinicReleaseInputs=tasks.register("prepareClinicReleaseInputs") {
    dependsOn(validateClinicRelease)
    outputs.dir(releaseEvidenceAssets)
    // Always rebind to the reviewed invocation, never reuse a previous candidate receipt.
    outputs.upToDateWhen {false}
    doLast {
        val configFile=file("google-services.json")
        val actual=MessageDigest.getInstance("SHA-256").digest(configFile.readBytes()).joinToString(""){"%02x".format(it)}
        require(actual==clinicFirebaseConfigSha) {"Firebase configuration changed during release preparation"}
        val directory=releaseEvidenceAssets.get().asFile.apply {mkdirs()}
        directory.resolve("ehr-release-inputs.json").writeText(groovy.json.JsonOutput.toJson(mapOf(
            "sourceDigest" to clinicSourceDigest,"firebaseConfigSha256" to actual,"firebaseProjectId" to clinicFirebaseProject,
            "apiOrigin" to providers.gradleProperty("EHR_API_BASE_URL").get(),"webOrigin" to providers.gradleProperty("EHR_WEB_BASE_URL").get(),
            "versionCode" to clinicVersionCode!!.toInt(),"versionName" to clinicVersionName)))
    }
}
tasks.configureEach {
    if(name=="preReleaseBuild" || name=="validateSigningRelease" || name=="packageRelease" || name=="bundleRelease")dependsOn(validateClinicRelease)
    if(name=="mergeReleaseAssets")dependsOn(prepareClinicReleaseInputs)
}

dependencies {
    // AndroidX Core & Lifecycle
    implementation(libs.androidx.core.ktx)
    implementation(libs.material)
    implementation("androidx.lifecycle:lifecycle-runtime-ktx:2.7.0")
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.7.0")
    implementation("androidx.activity:activity-compose:1.12.0")
    implementation("androidx.core:core-splashscreen:1.2.0")

    // Jetpack Compose
    val composeBom = platform("androidx.compose:compose-bom:2026.06.01")
    implementation(composeBom)
    androidTestImplementation(composeBom)
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.ui:ui-graphics")
    implementation("androidx.compose.ui:ui-tooling-preview")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.material:material-icons-extended")

    // Navigation Compose
    implementation("androidx.navigation:navigation-compose:2.9.0")

    // Networking (Retrofit, Gson, OkHttp)
    implementation("com.squareup.retrofit2:retrofit:2.9.0")
    implementation("com.squareup.retrofit2:converter-gson:2.9.0")
    // Keep app and instrumentation JSON APIs aligned; transitive test dependencies include older Gson.
    implementation("com.google.code.gson:gson:2.10.1")
    implementation("com.squareup.okhttp3:okhttp:4.12.0")
    implementation("com.squareup.okhttp3:logging-interceptor:4.12.0")

    // Firebase Android SDK
    val firebaseBom = platform("com.google.firebase:firebase-bom:32.8.0")
    implementation(firebaseBom)
    implementation("com.google.firebase:firebase-auth")
    implementation("com.google.firebase:firebase-firestore")

    // Coroutines
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.7.3")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-play-services:1.7.3")

    // ML Kit Text Recognition (Bundled on-device OCR - works offline on all emulators and devices)
    implementation("com.google.mlkit:text-recognition:16.0.0")

    // Testing & Debug
    testImplementation(libs.junit)
    androidTestImplementation(libs.androidx.junit)
    androidTestImplementation(libs.androidx.espresso.core)
    androidTestImplementation("androidx.compose.ui:ui-test-junit4")
    debugImplementation("androidx.compose.ui:ui-tooling")
    debugImplementation("androidx.compose.ui:ui-test-manifest")
    add("phoneCheckImplementation", "androidx.compose.ui:ui-test-manifest")
}
