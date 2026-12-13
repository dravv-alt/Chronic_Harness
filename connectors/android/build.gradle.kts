plugins {
    id("com.android.application") version "8.10.1"
    kotlin("android") version "2.1.21"
}
android {
    namespace = "org.chronic.preview"
    compileSdk = 36
    defaultConfig { minSdk = 28; targetSdk = 36; applicationId = "org.chronic.preview" }
}
dependencies {
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.9.0")
    implementation("androidx.health.connect:connect-client:1.1.0")
    implementation("androidx.activity:activity:1.10.1")
}
