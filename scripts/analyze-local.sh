#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
if [[ $# != 1 ]]; then echo "Usage: $0 /path/to/original/gta_sa.exe" >&2; exit 2; fi
exe="$(realpath "$1")"
mkdir -p "$root/local"
python3 "$root/scripts/audit_pe.py" "$exe" > "$root/local/pe-audit.json" || { echo "PE audit rejected input; inspect local/pe-audit.json" >&2; exit 3; }
git -C "$root" submodule update --init upstream
python3 "$root/scripts/apply-runtime.py"
cmake -S "$root/upstream" -B "$root/build" -DCARS_FETCH_DEPS=ON -DCMAKE_BUILD_TYPE=Release
cmake --build "$root/build" --target carsrecomp --parallel 2
"$root/build/carsrecomp" "$exe" "$root/configs/gtasa.toml" "$root/local/analysis.json"
