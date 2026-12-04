# Integration
The upstream gitlink is the Cars motor/GPU branch, not the old main branch. Do not change upstream for GTA-specific addresses. No proprietary inputs or outputs go into Git or public CI.
 
Local analysis: `bash scripts/analyze-local.sh /path/to/gta_sa.exe`. The audit is conservative and not proof of authenticity. A nonzero result blocks automatic analysis; do not bypass the check by patching executable headers.

Reuse: x86 decoder/codegen, x87/SSE, guest memory, dispatch, runtime Win32, graphics backend and Android infrastructure. Audit GTA's normal and delay imports against the runtime before implementing missing APIs. Prioritize window/message loop, file streaming, timers/threads, D3D9 state and surfaces, DirectInput, DirectSound/EAX and Vorbis. Do not claim HLE support from a symbol name alone. Build a per-version address profile only from verified analysis of an unmodified executable, and do not reuse Cars function addresses.

CI only verifies the generic base; it is not proof of GTA boot. Next milestones: verified analysis, local AOT output, host boot and first frame, Android ARM64 boot, menu, gameplay, graphics/audio regression and FPS. Never distribute the proprietary output.

## GTA game build (not a Cars graphics fixture)
`python3 scripts/build-gta-local.py /path/to/GTA --preflight-only` checks the actual executable and expected game data with case-insensitive lookup. For local-only AOT APK builds, supply `--out /private/output --ndk /path/to/ndk --sdk /path/to/sdk --graphics-sdk /path/to/extracted/graphics-sdk --vorbis-dir /path/to/arm64-xiph-sdk`. Optionally `--recompiler /path/to/host-native/carsrecomp` and `--native-toolchain /path/to/arm64-host-toolchain.cmake`. The builder reuses the pinned production Cars probe (not the test triangle), compiles all emitted translation units, links DirectSound and Vorbis, loads the chosen GTA folder, checks the exact PE digest, and exports `gta-sa-startup.txt`. The APK and generated code stay outside the public repository. The original PE audit still applies. Actual GTA data, executable compatibility, and boot remain unvalidated. DirectDraw, EAX and real modal dialogs remain incomplete.
