#!/usr/bin/env python3
"""Combine a Java-only template with the locally built engine, then align and sign.
Does not upload or distribute any part of the user's game.
"""
import argparse
from pathlib import Path
import subprocess
import tempfile
import zipfile

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--template",type=Path,required=True)
    p.add_argument("--main",type=Path,required=True,help="strictly linked local libmain.so")
    p.add_argument("--sdl",type=Path,required=True)
    p.add_argument("--cxx",type=Path,required=True)
    p.add_argument("--tools",type=Path,required=True,help="directory with zipalign and apksigner.jar")
    p.add_argument("--keystore",type=Path,required=True)
    p.add_argument("--alias",required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    if any((parent/".git").exists() for parent in a.output.resolve().parents):
        p.error("keep the private APK outside the repository")
    if a.output.exists():
        p.error("refusing to overwrite existing APK")
    libs={"libmain.so":a.main,"libSDL3.so":a.sdl,"libc++_shared.so":a.cxx}
    for name,path in libs.items():
        with path.open("rb") as f:
            h=f.read(20)
        if h[:5]!=b"\x7fELF\x02" or h[5]!=1 or int.from_bytes(h[18:20],"little")!=183 or int.from_bytes(h[16:18],"little")!=3:
            p.error(f"{name} is not an AArch64 ELF shared object")
    a.output.resolve().parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        raw, aligned=Path(tmp)/"raw.apk",Path(tmp)/"aligned.apk"
        with zipfile.ZipFile(a.template) as src, zipfile.ZipFile(raw,"w") as dst:
            names=set(src.namelist())
            if not {"AndroidManifest.xml","classes.dex"}.issubset(names):
                p.error("invalid Android template")
            if any(name.startswith("lib/") for name in names):
                p.error("template must not contain native libraries")
            for item in src.infolist():
                if not item.filename.startswith("META-INF/"):
                    dst.writestr(item,src.read(item))
            for name,path in libs.items():
                dst.write(path,"lib/arm64-v8a/"+name,compress_type=zipfile.ZIP_STORED)
        zipalign=a.tools.resolve()/"zipalign"
        subprocess.run([str(zipalign),"-P","16","-f","4",str(raw),str(aligned)],check=True)
        # apksigner obtains the keystore password interactively. Never record it.
        subprocess.run(["java","-jar",str(a.tools.resolve()/"apksigner.jar"),"sign","--ks",str(a.keystore.resolve()),
                        "--ks-key-alias",a.alias,"--out",str(a.output.resolve()),str(aligned)],check=True)
        subprocess.run(["java","-jar",str(a.tools.resolve()/"apksigner.jar"),"verify","--verbose",str(a.output.resolve())],check=True)
        subprocess.run([str(zipalign),"-c","-P","16","4",str(a.output.resolve())],check=True)
    print("APK assembled and signature checked. Gameplay remains untested.")
if __name__=="__main__":
    main()
