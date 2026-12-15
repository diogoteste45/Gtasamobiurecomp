#!/usr/bin/env python3
"""Prepare only the Android Java/resources packaging template.
This contains no guest image or translated code; do not install or ship as a game.
"""
from pathlib import Path
import sys
from patch_direct_folder import patch

root = Path(sys.argv[1]).resolve()
patch(root)
for file in (root / "app").rglob("*"):
    if not file.is_file() or file.suffix not in (".java", ".xml", ".gradle"):
        continue
    s = file.read_text(encoding="utf-8")
    s = (s.replace('static final String REPO = "RanggaCasper/ShaolinMonks-Android";',
                   'static final String REPO = "";')
           .replace('if (REPO.isEmpty()) return;', 'if (REPO.isEmpty()) { listener.onResult(null, false); return; }')
           .replace("com.racas.shaolinmonks", "org.mka.armageddon")
           .replace("ShaolinMonks", "MKArmageddon")
           .replace("Shaolin Monks", "Armageddon"))
    file.write_text(s, encoding="utf-8")
java = root / "app/src/main/java"
old, new = java / "com/racas/shaolinmonks", java / "org/mka/armageddon"
new.parent.mkdir(parents=True, exist_ok=True)
old.rename(new)
(new / "ShaolinMonksActivity.java").rename(new / "MKArmageddonActivity.java")
(new / "GameImporter.java").unlink()
# Replace game branding artwork with a neutral Android icon in the packaging template.
manifest = root / "app/src/main/AndroidManifest.xml"
s = manifest.read_text(encoding="utf-8").replace("@mipmap/ic_launcher", "@android:drawable/ic_media_play")
manifest.write_text(s, encoding="utf-8")
# The packaging template is deliberately built without native code. The local
# build inserts the real, strictly linked libmain.so and dependencies later.
(root / "app/build.gradle").write_text('''
plugins { id "com.android.application" }
def sdlDir = file("../third_party/SDL")
android {
    namespace "org.mka.armageddon"
    compileSdk 34
    defaultConfig {
        applicationId "org.mka.armageddon"
        minSdk 29
        targetSdk 34
        versionCode 1
        versionName "0.0.1-experimental"
        ndk { abiFilters "arm64-v8a" }
    }
    buildTypes { release { minifyEnabled false } }
    packaging { jniLibs { useLegacyPackaging = false } }
    sourceSets {
        main { java.srcDirs += new File(sdlDir, "android-project/app/src/main/java") }
    }
    compileOptions {
        sourceCompatibility JavaVersion.VERSION_17
        targetCompatibility JavaVersion.VERSION_17
    }
}
''', encoding="utf-8")
print("Prepared Java-only packaging template; no game library.")
