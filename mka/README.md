# MKA Android

Experimental separate port of Mortal Kombat: Armageddon (original Xbox) to Android ARM64. No game files included. The existing GTA Windows PE32 runtime is not directly compatible with Xbox XBE.

Candidate upstream: https://github.com/0diax/diax-mkarmageddon (verify license and source before importing), https://github.com/TGP482/XboxXBERecomp, https://github.com/libsdl-org/SDL.

Milestones: audit XBE runtime and generated code; replace Windows kernel and D3D11 dependencies with Android-compatible runtime and Vulkan renderer; integrate audio, gamepad and touch; compile arm64-v8a; test on device. Target Adreno 610 with optional 360p internal resolution and 30/60 FPS presentation without altering game simulation timing.

Status: planning only; no executable or validated APK yet. Use legally obtained original game assets locally.
