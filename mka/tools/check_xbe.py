#!/usr/bin/env python3
"""Check a locally owned MKA XBE without uploading or modifying game data."""
import argparse
import hashlib
from pathlib import Path
import struct
import tempfile

# Known NTSC-U revision from 0diax/tools_mka/generate.py.
EXPECTED = "78f99fca447fddc5c5116c09d27e6f1c04af8572dace94f559966588c6f5e393"

def inspect(path):
    with path.open("rb") as f:
        header = f.read(0x178)
        if len(header) < 0x178 or header[:4] != b"XBEH":
            raise ValueError("Not an Xbox XBE header")
        base, headers, image = struct.unpack_from("<III", header, 0x104)
        size = path.stat().st_size
        if not base or headers < len(header) or headers > size or image < headers:
            raise ValueError("Invalid XBE header sizes")
        if base + image > 0x100000000:
            raise ValueError("Guest image exceeds 32-bit address space")
        f.seek(0)
        digest = hashlib.sha256()
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return base, image, digest.hexdigest()

def self_test():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "default.xbe"
        data = bytearray(0x200)
        data[:4] = b"XBEH"
        struct.pack_into("<III", data, 0x104, 0x10000, 0x200, 0x1000)
        path.write_bytes(data)
        assert inspect(path)[:2] == (0x10000, 0x1000)
        assert inspect(path)[2] != EXPECTED
        path.write_bytes(b"bad")
        try:
            inspect(path)
        except ValueError:
            pass
        else:
            raise AssertionError("Invalid fixture accepted")
    print("Synthetic XBE tests passed")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("path", nargs="?", type=Path)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return 0
    if args.path is None:
        parser.error("Specify default.xbe or its containing directory")
    path = args.path / "default.xbe" if args.path.is_dir() else args.path
    try:
        base, image, digest = inspect(path)
    except (OSError, ValueError) as exc:
        print(exc)
        return 2
    print(f"base=0x{base:x} image_size=0x{image:x} sha256={digest}")
    if digest != EXPECTED:
        print("Unsupported XBE revision")
        return 1
    print("Supported NTSC-U revision")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
