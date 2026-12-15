#!/usr/bin/env python3
"""Prepare an Armageddon-specific configuration using the pinned TGP482 tools.

Run on a local machine with a legally obtained XBE; never on public CI with
the actual game. Output is outside the source tree by default.
"""
import argparse
import hashlib
from pathlib import Path
import subprocess
import sys
import tomllib

EXPECTED = "78f99fca447fddc5c5116c09d27e6f1c04af8572dace94f559966588c6f5e393"

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--xbe", type=Path, required=True)
    p.add_argument("--tools", type=Path, required=True,
                   help="directory containing xbe_symbols and xbe_recomp")
    p.add_argument("--sdk", type=Path, required=True)
    p.add_argument("--work", type=Path, required=True,
                   help="new private work directory outside any repository")
    p.add_argument("--generate", action="store_true",
                   help="after symbol scan, attempt AOT generation locally")
    a = p.parse_args()
    xbe, tools, sdk, work = (q.resolve() for q in (a.xbe, a.tools, a.sdk, a.work))
    if not xbe.is_file() or hashlib.sha256(xbe.read_bytes()).hexdigest() != EXPECTED:
        p.error("expected the verified MKA Xbox NTSC-U revision")
    suffix = ".exe" if sys.platform == "win32" else ""
    scanner, recompiler = (tools / (name + suffix) for name in ("xbe_symbols", "xbe_recomp"))
    if not scanner.is_file() or (a.generate and not recompiler.is_file()):
        p.error("missing compiled TGP482 tools")
    if not (sdk / "xdk/5849/signatures.toml").is_file():
        p.error("SDK lacks XDK 5849 signatures")
    if any((parent / ".git").exists() for parent in (work, *work.parents)):
        p.error("keep generated game material outside Git repositories")
    work.mkdir(parents=True, exist_ok=False)
    (work / "config").mkdir()
    cfg = work / "config" / "game.toml"
    with (work / "symbols.log").open("w", encoding="utf-8") as log:
        subprocess.run([str(scanner), str(xbe), str(sdk / "xdk"), "--out", str(cfg)],
                       cwd=work, stdout=log, stderr=subprocess.STDOUT, check=True)
    data = tomllib.loads(cfg.read_text(encoding="utf-8"))
    image = data.get("xbe", {})
    if image.get("title") != 0x4D570034 or image.get("entry") != 0x002AAC10 or image.get("xdk") != 5849:
        raise SystemExit("Unexpected scanner metadata; inspect symbols.log")
    for name in ("symbols", "data"):
        values = data.get(name, {})
        missing = sorted(k for k, v in values.items() if v == 0)
        print(f"{name}: {len(values)} entries, {len(missing)} unresolved")
        for key in missing:
            print("  unresolved:", key)
    print("Config:", cfg)
    if a.generate:
        output = work / "generated" / "game"
        with (work / "recomp.log").open("w", encoding="utf-8") as log:
            subprocess.run([str(recompiler), str(cfg), str(xbe), str(output), "--xdk", str(sdk / "xdk")],
                           cwd=work, stdout=log, stderr=subprocess.STDOUT, check=True)
        if not (output / "x86_func_mapping.cpp").is_file():
            raise SystemExit("Recompiler did not produce the function mapping")
        print("Generated:", output)
        print("Generation finished; inspect recomp.log. This does not validate gameplay.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
