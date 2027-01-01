plugins {
    alias(libs.plugins.android)
    alias(libs.plugins.compose)
    alias(libs.plugins.serialization)
    alias(libs.plugins.google) // reads google-services.json, which is not in git
}

android {
    namespace = "metrobloom"
    compileSdk { version = release(37) { minorApiLevel = 2 } }
    defaultConfig {
        applicationId = "in.metrobloom.app"
        minSdk = 26
        targetSdk = 37
        versionCode = 1
        versionName = "0.1"
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }
    buildTypes {
        debug {
            // A phone reaches this computer after: adb reverse tcp:8000 tcp:8000
            buildConfigField("String", "SITE", "\"${providers.gradleProperty("site").getOrElse("http://127.0.0.1:8000")}\"")
        }
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "keep.pro")
            buildConfigField("String", "SITE", "\"https://metrobloom.in\"")
        }
    }
    buildFeatures {
        compose = true
        buildConfig = true
    }
}

kotlin {
    compilerOptions {
        optIn.addAll("androidx.compose.material3.ExperimentalMaterial3Api", "androidx.compose.animation.ExperimentalSharedTransitionApi", "androidx.lifecycle.viewmodel.compose.SavedStateHandleSaveableApi")
    }
}

dependencies {
    implementation(platform(libs.compose.bom))
    implementation(libs.compose.material3)
    implementation(libs.navigation)
    implementation(libs.okhttp)
    implementation(libs.json)
    implementation(libs.coil)
    implementation(libs.coil.okhttp)
    implementation(libs.own.number)
    implementation(platform(libs.firebase.bom))
    implementation(libs.firebase.messaging)
    debugImplementation(libs.compose.test.manifest)
    debugImplementation(libs.futures) // the versions the phone tests need
    debugImplementation(libs.annotations)
    testImplementation(libs.junit)
    testImplementation(libs.mockwebserver)
    androidTestImplementation(platform(libs.compose.bom))
    androidTestImplementation(libs.compose.test)
    androidTestImplementation(libs.compose.test.accessibility)
}

// The phone tests bring Guava, which already holds the one class of this library.
configurations.named("androidTestImplementation") { exclude("com.google.guava", "listenablefuture") }
