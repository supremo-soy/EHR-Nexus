import java.net.URI

plugins {
    alias(libs.plugins.androidApplication)
    alias(libs.plugins.jetbrainsKotlinAndroid)
}

/*
 * EHR Nexus Web: a hybrid Android app that shows the EHR Nexus website full-screen.
 * It has its own package name, so it installs beside the native app (com.example.ehrnexus)
 * instead of replacing it. Secrets are read only from the operator's environment.
 */
val shellVersionCode = providers.gradleProperty("EHR_SHELL_VERSION_CODE").orNull
val shellVersionName = providers.gradleProperty("EHR_SHELL_VERSION_NAME").orNull
val shellWebUrl = providers.gradleProperty("EHR_SHELL_WEB_URL").orElse("https://ehr-nexus.vercel.app/").get()
val clinicKeystore = providers.environmentVariable("EHR_ANDROID_KEYSTORE").orNull
val clinicStorePassword = providers.environmentVariable("EHR_ANDROID_STORE_PASSWORD").orNull
val clinicKeyAlias = providers.environmentVariable("EHR_ANDROID_KEY_ALIAS").orNull
val clinicKeyPassword = providers.environmentVariable("EHR_ANDROID_KEY_PASSWORD").orNull
val clinicSigningConfigured = listOf(clinicKeystore, clinicStorePassword, clinicKeyAlias, clinicKeyPassword).all { !it.isNullOrBlank() }

require(runCatching {
    val u = URI(shellWebUrl)
    u.scheme == "https" && !u.host.isNullOrBlank() && u.userInfo == null && u.query == null && u.fragment == null && u.path in listOf("", "/")
}.getOrDefault(false)) { "EHR_SHELL_WEB_URL must be an HTTPS origin such as https://ehr-nexus.vercel.app/" }

android {
    namespace = "com.example.ehrnexus.web"
    compileSdk = 36

    defaultConfig {
        applicationId = "com.example.ehrnexus.web"
        minSdk = 26
        targetSdk = 36
        versionCode = shellVersionCode?.toIntOrNull()?.also { require(it in 1..2100000000) } ?: 1
        versionName = shellVersionName ?: "1.5.0-dev"
        buildConfigField("String", "WEB_URL", "\"${shellWebUrl.trimEnd('/')}/\"")
        // Invitation links for this website open in the app (Android App Links, verified by the site's assetlinks.json).
        manifestPlaceholders["shellHost"] = URI(shellWebUrl).host
    }

    buildFeatures { buildConfig = true }

    signingConfigs {
        if (clinicSigningConfigured) create("clinicRelease") {
            val external = file(requireNotNull(clinicKeystore)).canonicalFile
            require(!external.toPath().startsWith(rootProject.projectDir.parentFile.canonicalFile.toPath())) { "Release keystore must stay outside the workspace" }
            storeFile = external
            storePassword = clinicStorePassword
            keyAlias = clinicKeyAlias
            keyPassword = clinicKeyPassword
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
            // Unsigned unless the permanent key is provided (CI release builds only).
            if (clinicSigningConfigured) signingConfig = signingConfigs.getByName("clinicRelease")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

kotlin {
    compilerOptions { jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17) }
}

dependencies {
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.activity:activity-ktx:1.12.0")
    implementation("androidx.core:core-splashscreen:1.2.0")
    implementation("androidx.webkit:webkit:1.14.0")
    testImplementation("junit:junit:4.13.2")
}
