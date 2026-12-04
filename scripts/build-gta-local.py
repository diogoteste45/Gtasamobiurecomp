#!/usr/bin/env python3
"""Build a local GTA SA PC AOT APK. Never upload the game, generated code or APK."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

from audit_pe import audit

ROOT = Path(__file__).resolve().parents[1]
UP = ROOT / "upstream"

def child(parent, name, directory=False):
    matches = [p for p in parent.iterdir() if p.name.casefold() == name.casefold()
               and (p.is_dir() if directory else p.is_file())]
    if len(matches) != 1:
        raise ValueError(f"Missing or ambiguous {'directory' if directory else 'file'}: {parent / name}")
    p = matches[0].resolve()
    if not p.is_relative_to(parent.resolve()):
        raise ValueError(f"Path escapes game directory: {p}")
    return p

def preflight(folder):
    folder = folder.resolve(strict=True)
    exe = child(folder, "gta_sa.exe")
    report = audit(exe.read_bytes())
    missing = []
    for name in ("anim", "audio", "data", "models", "text"):
        try:
            child(folder, name, True)
        except (ValueError, OSError) as e:
            missing.append(str(e))
    for path in (("data", "gta.dat"), ("models", "gta3.img"), ("data", "script", "main.scm")):
        try:
            p = folder
            for part in path[:-1]:
                p = child(p, part, True)
            f = child(p, path[-1])
            if not f.stat().st_size:
                raise ValueError(f"Empty file: {f}")
        except (ValueError, OSError) as e:
            missing.append(str(e))
    return exe, report, missing

def run(*args):
    subprocess.run([str(a) for a in args], check=True)

def patch(path, changes, marker):
    s = path.read_text()
    if marker in s:
        return
    for old, new in changes:
        if s.count(old) != 1:
            raise RuntimeError(f"Unexpected pinned upstream source: {path}: {old[:120]}")
        s = s.replace(old, new)
    path.write_text(s)

def prepare_game():
    run(sys.executable, ROOT / "scripts/apply-runtime.py")
    probe = UP / "android/cars-probe"
    build = probe / "build.py"
    s = build.read_text()
    if "# GTA_LOCAL_BUILD" not in s:
        start = s.index("    if a.private_game:\n")
        end = s.index("    if bool(a.legacy_dxvk)", start)
        s = s[:start] + '''    # GTA_LOCAL_BUILD: original executable only, no hosted CI or public game output.
    if not a.private_game or not a.config:
        p.error("GTA local build requires --private-game and --config")
    if __import__("os").environ.get("GITHUB_ACTIONS") == "true":
        p.error("Private game builds are not allowed in hosted CI")
    import sys
    sys.path.insert(0, str(root.parent / "scripts"))
    from audit_pe import audit
    result = audit(exe.read_bytes())
    if not result["eligible_for_initial_analysis"]:
        p.error("Executable rejected by AOT audit: " + "; ".join(result["issues"]))
    if exe == root.parent or root.parent in exe.parents or out == root.parent or root.parent in out.parents:
        p.error("Game input and private output must be outside GTA repository")
''' + s[end:]
        s = s.replace("    if a.private_game:\n        extra += ['--writes-audit', a.writes_audit.resolve(),\n                  '--dynamic-generations', a.dynamic_generations.resolve()]\n", "")
        s = s.replace("    if a.private_game:\n        shutil.copyfile(a.dynamic_generations, payload / 'assets/cars-dynamic.tsv')\n", "")
        s = s.replace("str(a.private_game).lower()", "'false'")
        s = s.replace("    p.add_argument('--ffmpeg-dir'", "    p.add_argument('--vorbis-dir', type=Path, required=True)\n    p.add_argument('--ffmpeg-dir'")
        s = s.replace("'-DCARS_FFMPEG_DIR=' + str(ffmpeg.resolve()),", "'-DCARS_FFMPEG_DIR=' + str(ffmpeg.resolve()),\n        '-DCARS_GTA_VORBIS_ROOT=' + str(a.vorbis_dir.resolve()),")
        s = s.replace("    notices.mkdir(parents=True, exist_ok=True)\n", "    notices.mkdir(parents=True, exist_ok=True)\n    shutil.copytree(a.vorbis_dir / 'licenses', notices / 'xiph', dirs_exist_ok=True)\n")
        s = s.replace("CarsRecomp-AOT-ARM64.apk", "GTA-SA-AOT-ARM64-private.apk")
        if "a.dynamic_generations.resolve()" in s or "shutil.copyfile(a.dynamic_generations" in s:
            raise RuntimeError("unexpected dynamic analysis path in GTA static-only builder")
        compile(s, str(build), "exec")
        build.write_text(s)
    cmake = probe / "CMakeLists.txt"
    s = cmake.read_text()
    if "CARS_GTA_VORBIS_ROOT" not in s:
        s += '''
if(NOT CARS_GTA_VORBIS_ROOT)
    message(FATAL_ERROR "GTA requires the ARM64 Vorbis SDK")
endif()
target_include_directories(cars_cars_probe PRIVATE "\${CARS_GTA_VORBIS_ROOT}/include")
foreach(lib vorbisfile vorbis ogg)
    set(archive "\${CARS_GTA_VORBIS_ROOT}/lib/lib\${lib}.a")
    if(NOT EXISTS "\${archive}")
        message(FATAL_ERROR "Missing ARM64 audio archive: \${archive}")
    endif()
    target_link_libraries(cars_cars_probe PRIVATE "\${archive}")
endforeach()
target_compile_definitions(cars_cars_probe PRIVATE CARS_GTA_VORBIS=1)
'''.replace("\\$", "$")
        cmake.write_text(s)
    manifest = probe / "AndroidManifest.xml"
    patch(manifest, [
        ('package="org.contatg.carsrecomp.carsprobe"', 'package="org.contatg.gtasa.aot"'),
        ('android:label="Cars Android"', 'android:label="GTA San Andreas AOT"'),
        ('android:name=".MainActivity"', 'android:name="org.contatg.carsrecomp.carsprobe.MainActivity"'),
        ('android:name=".ProbeActivity"', 'android:name="org.contatg.carsrecomp.carsprobe.ProbeActivity"'),
        ('<uses-permission android:name="android.permission.MANAGE_EXTERNAL_STORAGE"/>',
         '<uses-permission android:name="android.permission.MANAGE_EXTERNAL_STORAGE"/>\n  <uses-permission android:name="android.permission.INTERNET"/>'),
    ], 'package="org.contatg.gtasa.aot"')
    main = probe / "MainActivity.java"
    s = main.read_text()
    if "gta-sa-startup.txt" not in s:
        s = s.replace("Cars.exe", "gta_sa.exe").replace("/Download/Cars", "/Download/GTA San Andreas")
        s = s.replace("Cars • ", "GTA San Andreas • ").replace("cars-startup.txt", "gta-sa-startup.txt")
        s = s.replace("                getPreferences(0).edit().putString(\"folder\",dir.getAbsolutePath()).apply();",
'''                for(String required:new String[]{"anim","audio","data","models","text"}){
                    boolean found=false;
                    for(File entry:children)if(entry.isDirectory()&&entry.getName().equalsIgnoreCase(required)){found=true;break;}
                    if(!found)throw new IOException("Pasta obrigatória ausente: "+required);
                }
                getPreferences(0).edit().putString("folder",dir.getAbsolutePath()).apply();''')
        s = s.replace('boolean mali=lower.contains("mali")||lower.contains("immortalis");',
'''boolean mali=lower.contains("mali")||lower.contains("immortalis");
        try(InputStream panvk=getAssets().open("drivers/panvk/libvulkan_panfrost.so")){}catch(IOException missing){mali=false;}''')
        main.write_text(s)
    activity = probe / "ProbeActivity.java"
    s = activity.read_text()
    if "gta-sa-startup.txt" not in s:
        activity.write_text(s.replace("cars-startup.txt", "gta-sa-startup.txt")
            .replace("Cars Android", "GTA San Andreas AOT")
            .replace("início do Cars", "início do GTA")
            .replace("Feche o Cars", "Feche o GTA"))

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("game_folder", type=Path)
    p.add_argument("--preflight-only", action="store_true")
    p.add_argument("--exe-only", action="store_true", help="Compile the original PE now; validate game assets on the phone before launching")
    p.add_argument("--out", type=Path)
    p.add_argument("--ndk", type=Path)
    p.add_argument("--sdk", type=Path)
    p.add_argument("--graphics-sdk", type=Path, help="Extracted Cars graphics SDK directory")
    p.add_argument("--vorbis-dir", type=Path, help="Installed ARM64 Xiph SDK directory")
    p.add_argument("--recompiler", type=Path, help="Existing host-native carsrecomp; otherwise build it")
    p.add_argument("--config", type=Path, default=ROOT / "configs/gtasa.toml")
    p.add_argument("--native-toolchain", type=Path)
    p.add_argument("--ecj", type=Path)
    p.add_argument("--jobs", type=int, default=2)
    a = p.parse_args()
    if os.environ.get("GITHUB_ACTIONS") == "true":
        p.error("Private game builds must not run in hosted CI")
    try:
        exe, report, missing = preflight(a.game_folder)
    except (OSError, ValueError) as e:
        p.error(str(e))
    print(json.dumps({"exe": str(exe), "pe": report, "missing_game_data": missing}, indent=2), flush=True)
    if a.preflight_only:
        if missing and not a.exe_only:
            p.exit(3, "Game data missing; see report above.\n")
        if not report["eligible_for_static_aot"]:
            print("Layout inspection completed. Static AOT remains blocked pending a verified mutable-code strategy.", file=sys.stderr)
        return
    if (missing and not a.exe_only) or not report["eligible_for_static_aot"]:
        p.exit(3, "Game data or static AOT not ready; see report above.\n")
    for name in ("out", "ndk", "sdk", "graphics_sdk"):
        if getattr(a, name) is None:
            p.error("--" + name.replace("_","-") + " is required for APK build")
    out = a.out.resolve()
    if exe.is_relative_to(ROOT) or out.is_relative_to(ROOT):
        p.error("Game executable and private APK output must be outside repository")
    if a.jobs < 1:
        p.error("--jobs must be positive")
    graphics = a.graphics_sdk.resolve()
    if a.vorbis_dir is None:
        a.vorbis_dir = graphics / "vorbis"
    for item in ("dxvk/include/native/directx/d3d9.h", "payload/lib/arm64-v8a/libdxvk_d3d9.so", "ffmpeg/include/libavformat/avformat.h"):
        if not (graphics / item).is_file():
            p.error("Graphics SDK missing: " + item)
    for item in ("include/vorbis/vorbisfile.h", "lib/libvorbisfile.a", "lib/libvorbis.a", "lib/libogg.a", "licenses"):
        if not (a.vorbis_dir / item).exists():
            p.error("ARM64 audio SDK missing: " + item)
    run("git", "-C", ROOT, "submodule", "update", "--init", "upstream")
    prepare_game()
    if a.recompiler:
        recomp = a.recompiler.resolve()
    else:
        host = out / "host"
        run("cmake", "-S", UP, "-B", host, "-DCARS_FETCH_DEPS=ON", "-DCMAKE_BUILD_TYPE=Release")
        run("cmake", "--build", host, "--target", "carsrecomp", "--parallel", a.jobs)
        recomp = host / "carsrecomp"
    bt = a.sdk / "build-tools/35.0.0"
    jar = a.sdk / "platforms/android-35/android.jar"
    args = [sys.executable, UP / "android/cars-probe/build.py", "--private-game", "--exe", exe,
            "--config", a.config.resolve(), "--recompiler", recomp, "--ndk", a.ndk.resolve(),
            "--build-tools", bt.resolve(), "--android-jar", jar.resolve(), "--out", out / "apk",
            "--dxvk-source", graphics / "dxvk", "--graphics-payload", graphics / "payload",
            "--graphics-assets", graphics / "assets", "--ffmpeg-dir", graphics / "ffmpeg",
            "--vorbis-dir", a.vorbis_dir.resolve(), "--jobs", a.jobs]
    legacy = graphics / "payload/lib/arm64-v8a/libdxvk_d3d9_legacy.so"
    license = graphics / "assets/LICENSE-DXVK-LEGACY.txt"
    if legacy.is_file() and license.is_file():
        args += ["--legacy-dxvk", legacy, "--legacy-license", license]
    if a.native_toolchain:
        args += ["--native-toolchain", a.native_toolchain.resolve()]
    if a.ecj:
        args += ["--ecj", a.ecj.resolve()]
    run(*args)
    print("Private APK: " + str(out / "apk/GTA-SA-AOT-ARM64-private.apk"))
    print("Inspect report.json and gen/instrucoes_nao_suportadas.txt; build is not gameplay validation.")
    if missing:
        print("Game assets must be supplied on the phone before launching.", file=sys.stderr)

if __name__ == "__main__":
    main()
