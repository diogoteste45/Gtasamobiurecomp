# MKA Android

Experimental separate port of Mortal Kombat: Armageddon (original Xbox) to Android ARM64. No game files included. The existing GTA Windows PE32 runtime is not directly compatible with Xbox XBE.

Candidate upstream: https://github.com/0diax/diax-mkarmageddon (verify license and source before importing), https://github.com/TGP482/XboxXBERecomp, https://github.com/libsdl-org/SDL.

## Recovered baseline (2026-12-16)

The previously assembled local APK `MKA-Android-0.0.33-Motor-Labels.apk` was recovered from the project owner's file library. The APK ZIP passed a full CRC check; its binary manifest and native-library entries were inspected. This is a recovery checkpoint, not a new build or a gameplay validation.

- Application ID: `org.mka.androidport`
- Version code: `33`
- Version name: `0.0.33-stable`
- Size: `83685328` bytes
- SHA-256: `8a11645976a87a045c41f06cd1fedc0974404069128d030c0de2fcf3d194ffe7`
- Native libraries: `lib/arm64-v8a/libmain.so`, `libSDL3.so`, `libc++_shared.so`

Keep the original package identity and signing certificate for in-place updates; increment the version code for the next release. Keep private signing material, original game data, and generated game code out of this public repository. The APK is not committed here.

## Build and recovery status

The `mka-android` branch contains XBE auditing, Vulkan/shader probes, upstream runtime integration, and local APK packaging tools. The GitHub Actions pipeline builds tools and a Java APK template, not a complete playable game. The exact native source and private generated objects used for 0.0.33 are not present in this branch; the original signing key is also required for any replacement APK. The recovered binary is not a substitute for those build inputs. No new playable APK has been built from this checkpoint.

## Next development targets

- Recover the precise native host changes and generated build inputs locally; verify the signing identity against the installed baseline.
- Preserve working audio and profile cutscene frame pacing on Adreno 610; offer render scaling and 30/60 FPS presentation without changing simulation timing.
- Preserve touchscreen menu interaction and add reliable automatic switching between combat and Motor Kombat controls, with accurate English action labels.
- Rebuild locally, verify the package and signature, and test updates and gameplay on device before distributing another APK.

Use legally obtained original game assets locally.
