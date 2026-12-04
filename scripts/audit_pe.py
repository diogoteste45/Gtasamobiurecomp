#!/usr/bin/env python3
"""Read PE metadata only; never execute or modify the input."""
import argparse
import hashlib
import json
import struct
from pathlib import Path

def audit(data):
    def unpack(fmt, offset):
        return struct.unpack_from("<" + fmt, data, offset)
    if data[:2] != b"MZ":
        raise ValueError("not an MZ executable")
    pe, = unpack("I", 0x3c)
    if data[pe:pe+4] != b"PE\0\0":
        raise ValueError("invalid PE signature")
    machine, count, stamp, _, _, opt_size, flags = unpack("HHIIIHH", pe+4)
    opt = pe+24
    if machine != 0x14c or opt_size < 96 or unpack("H", opt)[0] != 0x10b:
        raise ValueError("expected x86 PE32")
    entry, = unpack("I", opt+16)
    base, = unpack("I", opt+28)
    image_size, = unpack("I", opt+56)
    if not count or count > 96:
        raise ValueError("invalid section count")
    sections = []
    for i in range(count):
        p = opt + opt_size + i*40
        name = data[p:p+8].split(b"\0",1)[0].decode("ascii","replace")
        vs, rva, raw_size, raw_offset = unpack("IIII",p+8)
        attrs, = unpack("I",p+36)
        if raw_size and raw_offset+raw_size > len(data):
            raise ValueError("section outside file")
        sections.append(dict(name=name, rva=rva, virtual_size=vs, raw_size=raw_size,
                             executable=bool(attrs & 0x20000000), writable=bool(attrs & 0x80000000)))
    # Section identity is index + RVA, not name; duplicate names are legal PE layout.
    for index, section in enumerate(sections):
        section["index"] = index
        section["va"] = base + section["rva"]
        section["end_va"] = section["va"] + max(section["virtual_size"], section["raw_size"])
        section["classification"] = ("mutable-code" if section["executable"] and section["writable"] else "static-code-candidate" if section["executable"] else "data")
        if section["end_va"] > base + image_size or section["end_va"] > 0x100000000:
            raise ValueError("section outside mapped image")
    spans = sorted((s["va"], s["end_va"]) for s in sections if s["end_va"] > s["va"])
    if any(a[1] > b[0] for a, b in zip(spans, spans[1:])):
        raise ValueError("overlapping virtual sections")
    issues = []
    if len({s["name"] for s in sections}) != len(sections):
        issues.append("duplicate section names: inspect binary provenance")
    if any(s["executable"] and s["writable"] for s in sections):
        issues.append("writable executable section: not accepted for automatic AOT")
    if any(s["name"].upper() == ".HOODLUM" for s in sections):
        issues.append("modified executable marker: use a legitimate unmodified input")
    if not any(s["executable"] and s["rva"] <= entry < s["rva"]+max(s["virtual_size"],s["raw_size"]) for s in sections):
        raise ValueError("entry outside executable sections")
    return dict(sha256=hashlib.sha256(data).hexdigest(), machine="i386",
                image_base=base, entry_va=base+entry, image_size=image_size,
                timestamp=stamp, relocations_stripped=bool(flags&1), sections=sections,
                issues=issues, eligible_for_layout_analysis=True,
                eligible_for_initial_analysis=not issues,
                eligible_for_static_aot=not issues)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("exe",type=Path)
    p.add_argument("--layout-only", action="store_true", help="Accept structurally valid PE for metadata inspection only; never emit or execute code")
    a=p.parse_args()
    try:
        r=audit(a.exe.read_bytes())
    except (ValueError,struct.error,OSError) as e:
        p.exit(2,str(e)+"\n")
    print(json.dumps(r,indent=2))
    return 0 if a.layout_only or r["eligible_for_static_aot"] else 3

if __name__=="__main__":
    raise SystemExit(main())
