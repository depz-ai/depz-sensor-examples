plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "ai.depz.examples.tof"
    compileSdk = 35
    defaultConfig {
        applicationId = "ai.depz.examples.tof"
        minSdk = 31      // Android 12: the oldest the DEPZ SDK runs on
        targetSdk = 35
        versionCode = 1
        versionName = "1.0"
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
    lint {
        // What a one-file example leaves out on purpose: its texts are English literals in the
        // code (SetTextI18n), it has no icon (MissingApplicationIcon) and no backup rules — it
        // stores only the recordings its user makes (DataExtractionRules). And "a newer version
        // exists" of compileSdk, targetSdk or Gradle is not a finding in the code.
        disable += setOf(
            "SetTextI18n", "MissingApplicationIcon", "DataExtractionRules",
            "GradleDependency", "OldTargetApi", "AndroidGradlePluginVersion",
        )
    }
}

dependencies {
    // The whole dependency list. The SDK brings the DEPZ Java SDK (protocol, drivers, the
    // sensor's firmware image) and kotlinx-coroutines with it.
    implementation("io.github.depz-ai:depz-sensor-sdk-android:1.0.0")
}
