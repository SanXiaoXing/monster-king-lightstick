import com.android.build.gradle.internal.api.BaseVariantOutputImpl

plugins {
    id("com.android.application")
    id("kotlin-android")
    // The Flutter Gradle Plugin must be applied after the Android and Kotlin Gradle plugins.
    id("dev.flutter.flutter-gradle-plugin")
}

android {
    namespace = "cn.sanxiaoxing.monster_king"
    compileSdk = flutter.compileSdkVersion
    ndkVersion = flutter.ndkVersion

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    kotlinOptions {
        jvmTarget = JavaVersion.VERSION_17.toString()
    }

    defaultConfig {
        // TODO: Specify your own unique Application ID (https://developer.android.com/studio/build/application-id.html).
        applicationId = "cn.sanxiaoxing.monster_king"
        // You can update the following values to match your application needs.
        // For more information, see: https://flutter.dev/to/review-gradle-config.
        minSdk = flutter.minSdkVersion
        targetSdk = flutter.targetSdkVersion
        versionCode = flutter.versionCode
        versionName = flutter.versionName
    }

    buildTypes {
        release {
            // TODO: Add your own signing config for the release build.
            // Signing with the debug keys for now, so `flutter run --release` works.
            signingConfig = signingConfigs.getByName("debug")
        }
    }

    // 打包输出重命名：名称_版本号_abi.apk（如 宝宝剑_1.1.0_arm64-v8a.apk）
    // 1) 重命名 Gradle 真实产物（build/app/outputs/apk/<mode>/ 下）
    // 2) Flutter 插件会把 APK 复制到 build/app/outputs/flutter-apk/ 并命名为
    //    app-<abi>-<mode>.apk（Flutter 工具依赖此固定名字，不能改），
    //    因此在其复制完成后，再额外复制一份 宝宝剑_<版本号>_<abi>.apk 副本。
    applicationVariants.all {
        val variant = this
        val versionName = variant.versionName ?: "unknown"
        variant.outputs.all {
            val output = this as BaseVariantOutputImpl
            val abi = output.getFilter(com.android.build.OutputFile.ABI) ?: "universal"
            output.outputFileName = "宝宝剑_${versionName}_${abi}.apk"
        }
        // doLast 在 Flutter 插件注册的复制动作之后执行（注册顺序靠后）
        val assembleTask = variant.assembleProvider.get()
        assembleTask.doLast {
            val flutterApkDir = project.layout.buildDirectory.dir("outputs/flutter-apk").get().asFile
            if (!flutterApkDir.isDirectory) return@doLast
            val mode = variant.buildType.name
            val flavor = variant.flavorName?.lowercase() ?: ""
            variant.outputs.forEach { output ->
                val out = output as BaseVariantOutputImpl
                val abi = out.getFilter(com.android.build.OutputFile.ABI) ?: "universal"
                // 与 Flutter 插件一致的 flutter-apk 源文件名：
                // app-<abi>-<flavor?>-<mode>.apk；单包（universal）为 app-<mode>.apk
                val sourceName = buildString {
                    append("app")
                    if (abi != "universal") append("-$abi")
                    if (flavor.isNotEmpty()) append("-$flavor")
                    append("-$mode")
                } + ".apk"
                val source = flutterApkDir.resolve(sourceName)
                if (source.isFile) {
                    source.copyTo(flutterApkDir.resolve("宝宝剑_${versionName}_${abi}.apk"), overwrite = true)
                }
            }
        }
    }
}

flutter {
    source = "../.."
}
