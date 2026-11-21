# Only for the "phoneCheck" test twin. The instrumentation tests call library functions the
# app itself never uses (for example kotlin.io walkBottomUp, CompletableJob.complete), which R8
# rightly removes from the shipped APK. Keeping these libraries lets the tests run against the
# otherwise identical shrunk app. Not applied to the published "phone" build.
-keep class kotlin.** { *; }
-keep class kotlinx.coroutines.** { *; }
-keep class okhttp3.** { *; }
-keep class okio.** { *; }
# The Compose UI test library reaches into Compose internals the app does not use.
-keep class androidx.compose.** { *; }
# AndroidX Test and Espresso use AndroidX and Guava classes the app itself does not need.
-keep class androidx.** { *; }
-keep class com.google.common.util.concurrent.** { *; }
