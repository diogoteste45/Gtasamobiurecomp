#!/usr/bin/env bash
set -euo pipefail
# Build a Java/resources-only template; the private engine is linked elsewhere.
root="$(realpath "$1")"
out="$(realpath -m "$2")"
sdk="${ANDROID_SDK_ROOT:-${ANDROID_HOME:?Android SDK missing}}"
bt="$(find "$sdk/build-tools" -mindepth 1 -maxdepth 1 -type d | sort -V | tail -1)"
platform="$sdk/platforms/android-34/android.jar"
test -f "$platform"
mkdir -p "$out"/{r,classes,dex}
manifest="$root/app/src/main/AndroidManifest.xml"
# Gradle normally supplies package/version/SDK attributes. Add them explicitly.
python3 - "$manifest" "$out/AndroidManifest.xml" <<'PY'
import sys
from xml.etree import ElementTree as ET
ns="http://schemas.android.com/apk/res/android"
ET.register_namespace("android",ns)
tree=ET.parse(sys.argv[1])
root=tree.getroot()
root.set("package","org.mka.armageddon")
root.set("{"+ns+"}versionCode","1")
root.set("{"+ns+"}versionName","0.0.1-experimental")
sdk=ET.Element("uses-sdk",{"{"+ns+"}minSdkVersion":"29","{"+ns+"}targetSdkVersion":"34"})
root.insert(0,sdk)
tree.write(sys.argv[2],encoding="utf-8",xml_declaration=True)
PY
# Only the app's neutral text/resources; do not package inherited game art.
res="$out/res"
mkdir -p "$res/values"
cp "$root/app/src/main/res/values/strings.xml" "$res/values/"
"$bt/aapt2" compile --dir "$res" -o "$out/resources.zip"
"$bt/aapt2" link -I "$platform" --manifest "$out/AndroidManifest.xml" --java "$out/r" -o "$out/template-unsigned.apk" "$out/resources.zip"
find "$root/app/src/main/java" "$root/third_party/SDL/android-project/app/src/main/java" "$out/r" -name '*.java' -print > "$out/sources.txt"
javac --release 17 -classpath "$platform" -d "$out/classes" @"$out/sources.txt"
jar --create --file "$out/classes.jar" -C "$out/classes" .
"$bt/d8" --release --min-api 29 --lib "$platform" --output "$out/dex" "$out/classes.jar"
python3 - "$out" <<'PY'
import pathlib,sys,zipfile
out=pathlib.Path(sys.argv[1])
with zipfile.ZipFile(out/"template-unsigned.apk","a",compression=zipfile.ZIP_DEFLATED) as z:
    for dex in sorted((out/"dex").glob("classes*.dex")):
        z.write(dex,dex.name)
with zipfile.ZipFile(out/"template-unsigned.apk") as z:
    assert "classes.dex" in z.namelist()
    assert not any(n.startswith("lib/") for n in z.namelist())
    assert z.testzip() is None
PY
cp "$bt/zipalign" "$out/"
cp "$bt/lib/apksigner.jar" "$out/"
echo "Direct Android packaging template compiled successfully"
