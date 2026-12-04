#!/usr/bin/env bash
set -euo pipefail
ndk="$(realpath "${1:?Usage: build-vorbis-android.sh NDK_DIR PREFIX}")"
prefix="$(realpath -m "${2:?Specify installation prefix}")"
test -f "$ndk/build/cmake/android.toolchain.cmake"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
cd "$work"
curl -fL --retry 3 https://downloads.xiph.org/releases/ogg/libogg-1.3.5.tar.gz -o ogg.tar.gz
curl -fL --retry 3 https://downloads.xiph.org/releases/vorbis/libvorbis-1.3.7.tar.gz -o vorbis.tar.gz
printf '%s\n' '0eb4b4b9420a0f51db142ba3f9c64b333f826532dc0f48c6410ae51f4799b664  ogg.tar.gz' '0e982409a9c3fc82ee06e08205b1355e5c6aa4c36bca58146ef399621b0ce5ab  vorbis.tar.gz' | sha256sum -c -
tar -xzf ogg.tar.gz
tar -xzf vorbis.tar.gz
common=(-G Ninja -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DCMAKE_TOOLCHAIN_FILE="$ndk/build/cmake/android.toolchain.cmake" -DANDROID_ABI=arm64-v8a -DANDROID_PLATFORM=android-26 -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF -DBUILD_TESTING=OFF -DCMAKE_POSITION_INDEPENDENT_CODE=ON -DCMAKE_INSTALL_PREFIX="$prefix" -DCMAKE_INSTALL_LIBDIR=lib)
cmake -S libogg-1.3.5 -B ogg-build "${common[@]}"
cmake --build ogg-build --parallel 2
cmake --install ogg-build
cmake -S libvorbis-1.3.7 -B vorbis-build "${common[@]}" -DCMAKE_PREFIX_PATH="$prefix" -DCMAKE_FIND_ROOT_PATH="$prefix" -DOgg_DIR="$prefix/lib/cmake/Ogg" -DOGG_INCLUDE_DIR="$prefix/include" -DOGG_LIBRARY="$prefix/lib/libogg.a"
cmake --build vorbis-build --parallel 2
cmake --install vorbis-build
mkdir -p "$prefix/licenses"
cp libogg-1.3.5/COPYING "$prefix/licenses/ogg.txt"
cp libvorbis-1.3.7/COPYING "$prefix/licenses/vorbis.txt"
for lib in ogg vorbis vorbisfile; do test -s "$prefix/lib/lib$lib.a"; done
cat > probe.c <<'EOF'
#include <vorbis/vorbisfile.h>
int gta_vorbis_link_probe(const char *path) {
    OggVorbis_File vf;
    int result = ov_fopen(path, &vf);
    if (result == 0) ov_clear(&vf);
    return result;
}
EOF
toolchain="$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin"
"$toolchain/aarch64-linux-android26-clang" -shared -fPIC -Wl,--no-undefined -I"$prefix/include" probe.c "$prefix/lib/libvorbisfile.a" "$prefix/lib/libvorbis.a" "$prefix/lib/libogg.a" -lm -o "$work/probe.so"
"$toolchain/llvm-readelf" -h "$work/probe.so" | grep -E 'Machine:.*AArch64'
