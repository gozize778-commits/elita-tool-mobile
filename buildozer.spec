[app]
title = ELITA TOOL
package.name = elitatool
package.domain = ru.elitapeterburg
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,ttf
version = 1.0
requirements = python3,kivy==2.3.0,pillow
orientation = portrait
fullscreen = 0
icon.filename = %(source.dir)s/logo.png
presplash.filename = %(source.dir)s/logo.png

# Android
android.api = 34
android.minapi = 23
android.archs = arm64-v8a, armeabi-v7a
android.allow_backup = 1
android.accept_sdk_license = True

[buildozer]
log_level = 2
warn_on_root = 0
