[app]

# Application identity
title = Melo
package.name = melo
package.domain = org.melo

# Sources
source.dir = .
source.include_exts = py,png,jpg,jpeg,kv,atlas,json,ttf
source.exclude_dirs = tests,docs,_scratch,.git,.github,build,bin,.kivy-test,.tmp,.venv
source.exclude_patterns = *.md,*.spec,*.toml,*.yml,*.yaml

# Version and requirements
version = 0.1.0
android.numeric_version = 1
requirements = python3,kivy==2.3.1,pyjnius

# Android manifest
orientation = portrait
fullscreen = 0
android.permissions = READ_MEDIA_AUDIO,READ_EXTERNAL_STORAGE,WAKE_LOCK
android.api = 34
android.minapi = 24
android.ndk_api = 24
android.archs = arm64-v8a, armeabi-v7a
android.allow_backup = True
android.accept_sdk_license = True

# Presentation
android.presplash_color = #0E0E13
icon.filename = %(source.dir)s/assets/icon.png

# p4a
# (left at the buildozer default; pin p4a.branch here if a rebuild breaks)

[buildozer]
log_level = 2
warn_on_root = 1
