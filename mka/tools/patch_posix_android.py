#!/usr/bin/env python3
"""Apply a minimal Android compatibility overlay to the pinned 0diax runtime."""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "xboxrecomp/src/platform/win32_compat.c"
s = p.read_text(encoding="utf-8")

def replace(old, new):
    global s
    if s.count(old) != 1:
        raise SystemExit("Unexpected upstream source: " + old[:80])
    s = s.replace(old, new)

replace("LPVOID VirtualAlloc(LPVOID address, SIZE_T size, DWORD allocationType, DWORD protect)",
        "void view_register(void *addr, size_t len);\nsize_t view_take(const void *addr);\n\nLPVOID VirtualAlloc(LPVOID address, SIZE_T size, DWORD allocationType, DWORD protect)")
replace("    pthread_cancel(o->thread);",
        """#if defined(__ANDROID__)
    /* Bionic cannot cancel an arbitrary pthread. Report failure rather than
     * marking a live thread as exited. Cooperative shutdown is still needed. */
    (void)exitCode;
    SetLastError(120); /* ERROR_CALL_NOT_IMPLEMENTED */
    return FALSE;
#else
    pthread_cancel(o->thread);
#endif""")
replace("    explicit_bzero(ptr, cnt);",
        """#if defined(__ANDROID__)
    volatile unsigned char *p = (volatile unsigned char *)ptr;
    while (cnt--) *p++ = 0;
#else
    explicit_bzero(ptr, cnt);
#endif""")
p.write_text(s, encoding="utf-8")
