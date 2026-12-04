# Integration
The upstream gitlink is the Cars motor/GPU branch, not the old main branch. Do not change upstream for GTA-specific addresses. No proprietary inputs or outputs go into Git or public CI.
 
Local analysis: `bash scripts/analyze-local.sh /path/to/gta_sa.exe`. The audit is conservative and not proof of authenticity. A nonzero result blocks automatic analysis; do not bypass the check by patching executable headers.

Reuse: x86 decoder/codegen, x87/SSE, guest memory, dispatch, runtime Win32, graphics backend and Android infrastructure. Audit GTA's normal and delay imports against the runtime before implementing missing APIs. Prioritize window/message loop, file streaming, timers/threads, D3D9 state and surfaces, DirectInput, DirectSound/EAX and Vorbis. Do not claim HLE support from a symbol name alone. Build a per-version address profile only from verified analysis of an unmodified executable, and do not reuse Cars function addresses.

CI only verifies the generic base; it is not proof of GTA boot. Next milestones: verified analysis, local AOT output, host boot and first frame, Android ARM64 boot, menu, gameplay, graphics/audio regression and FPS. Never distribute the proprietary output.
