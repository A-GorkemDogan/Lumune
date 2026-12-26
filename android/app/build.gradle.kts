import java.util.Properties

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.plugin.compose")
}

// İmza anahtarı bu klasörde durmaz; yeri local.properties içindeki "imza" satırında yazar. Satır yoksa imzasız derlenir.
fun properties(path: Any) = Properties().apply { file(path).takeIf { it.exists() }?.reader()?.use(::load) }
val signature = properties(rootProject.file("local.properties")).getProperty("imza")?.let { properties(it) }

android {
    namespace = "lumune.android"
    compileSdk { version = release(37) { minorApiLevel = 2 } }
    defaultConfig {
        applicationId = "lumune.android"
        minSdk = 26
        targetSdk = 37
        versionCode = 6
        versionName = "1.12.0"
    }
    signingConfigs {
        if (signature?.getProperty("dosya") != null) create("release") {
            storeFile = file(signature.getProperty("dosya"))
            storePassword = signature.getProperty("sifre")
            keyAlias = signature.getProperty("ad")
            keyPassword = signature.getProperty("sifre")
        }
    }
    buildTypes {
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"))
            signingConfig = signingConfigs.findByName("release")
        }
    }
    dependenciesInfo { includeInApk = false }
    buildFeatures { compose = true }
    testOptions { unitTests.all { it.maxParallelForks = 3; it.maxHeapSize = "256m" } }
    androidResources { localeFilters += listOf("en", "tr") }
}

dependencies {
    implementation(platform("androidx.compose:compose-bom:2026.12.00"))
    implementation("androidx.compose.foundation:foundation")
    implementation("androidx.activity:activity-compose:1.13.1")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.11.1")
    testImplementation("junit:junit:4.13.2")
}
