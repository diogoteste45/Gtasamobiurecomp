#!/usr/bin/env python3
"""Build the native game library locally. Keep all generated game code private."""
import argparse
import concurrent.futures
import hashlib
import os
from pathlib import Path
import subprocess

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--host", type=Path, required=True, help="staged MKA Android host")
    p.add_argument("--generated", type=Path, required=True)
    p.add_argument("--xbe", type=Path, required=True)
    p.add_argument("--sysroot", type=Path, required=True)
    p.add_argument("--deps", type=Path, required=True, help="extracted mka-link-deps")
    p.add_argument("--unwind", type=Path, required=True, help="matching NDK libunwind.a")
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--clang", default="clang++")
    p.add_argument("--linker", default="ld.lld")
    p.add_argument("--jobs", type=int, default=4)
    a = p.parse_args()
    host, gen, xbe, sysroot, deps, unwind, out = (
        q.resolve() for q in (a.host,a.generated,a.xbe,a.sysroot,a.deps,a.unwind,a.output))
    if hashlib.sha256(xbe.read_bytes()).hexdigest() != "78f99fca447fddc5c5116c09d27e6f1c04af8572dace94f559966588c6f5e393":
        p.error("wrong XBE revision")
    if any((x/".git").exists() for x in (out,*out.parents)):
        p.error("output must be outside Git")
    if not (gen/"x86_func_mapping.cpp").is_file() or not (host/"src/game/mka_host.cpp").is_file():
        p.error("run the generation and staging scripts first")
    out.mkdir(parents=True, exist_ok=True)
    objdir = out/"obj"
    objdir.mkdir(exist_ok=True)
    rt = host/"sdk/runtime"
    imgui = deps/"src/imgui"
    libs = deps/"lib"
    android_libs = sysroot/"usr/lib/aarch64-linux-android"
    build_info = out/"build_info.h"
    build_info.write_text('#define BUILD_COMMIT "mka-experimental"\n')
    image_hash = out/"image_sha1.cpp"
    image_hash.write_text('extern const char kImageSha1[] = "' + hashlib.sha1(xbe.read_bytes()).hexdigest() + '";\n')
    generated = sorted(gen.glob("x86_recomp.*.cpp"))+[gen/"x86_func_mapping.cpp"]
    core = [rt/"cpu/dispatch.cpp", *sorted((rt/"kernel").glob("*.cpp")), rt/"core/log.cpp",
            *[rt/"xdk"/n for n in ("crt_math.cpp","xapi.cpp","xnet.cpp","bink.cpp")],
            *[rt/"gpu"/n for n in ("shaders.cpp","texture.cpp","vertex.cpp")]]
    native = sorted((host/"native").glob("*.cpp")) + sorted((host/"src").glob("*/*.cpp"))
    native = [f for f in native if f.name not in ("vk_shader.cpp","vulkan.cpp")]
    ui = [imgui/n for n in ("imgui.cpp","imgui_draw.cpp","imgui_tables.cpp","imgui_widgets.cpp","backends/imgui_impl_vulkan.cpp")]
    files = generated + core + native + ui + [image_hash]
    common = [a.clang,"--target=aarch64-linux-android29",f"--sysroot={sysroot}","-std=c++20",
              "-O1","-fPIC","-fno-strict-aliasing","-fsigned-char",
              *["-I"+str(x) for x in (host/"native/compat",host/"sdk/harness/compat",host/"native",
                                      host/"src",rt,gen,out,deps/"include",imgui)]]
    # Rebuild every translation unit: do not silently reuse an object compiled
    # against another game configuration or toolchain.
    def compile_one(item):
        i, source = item
        target = objdir / f"{i:04d}-{source.stem}.o"
        flags = ["-w"] if source in generated else ["-DNDEBUG","-include",str(host/"native/compat/crt.h")]
        subprocess.run(common+flags+["-c",str(source),"-o",str(target)],check=True)
        return target
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1,a.jobs)) as pool:
        objects=list(pool.map(compile_one, enumerate(files)))
    archives = [libs/n for n in ("libmka-vulkan-backend.a","libmka_shader.a","libglslang.a",
                               "libglslang-default-resource-limits.a")] + [unwind,libs/"libclang_rt.builtins-aarch64-android.a"]
    result = out/"libmain.so"
    subprocess.run([a.linker,"-shared","--no-undefined","-z","max-page-size=16384","-soname","libmain.so",
        "-o",str(result),str(android_libs/"29/crtbegin_so.o"),*map(str,objects),
        "--start-group",*map(str,archives),"--end-group",
        "-L"+str(libs),"-L"+str(android_libs/"29"),"-L"+str(android_libs),
        "-lSDL3","-l:libc++_shared.so","-landroid","-llog","-lvulkan","-lm","-ldl","-lc",
        str(android_libs/"29/crtend_so.o")],check=True)
    print("Native link completed:",result)
    print("Link success is not a gameplay test.")

if __name__=="__main__":
    main()
