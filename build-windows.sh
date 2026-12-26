#!/usr/bin/env bash
# Launch in MozillaBuild shell, not from the end user's browser.
set -euo pipefail
KIT="$(cd "$(dirname "$0")" && pwd)"
[[ $# == 1 ]] || { echo "Usage: bash build-windows.sh /c/path/to/dedicated-firefox-source"; exit 1; }
src="$(cd "$1" && pwd)"
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) ;; *) echo "Use the MozillaBuild shell on Windows x64."; exit 1;; esac
cd "$src"
[[ -f mozconfig.aira && -f aira-build-manifest.json ]] || { echo "Run prepare.py first."; exit 1; }
[[ ! -d obj-aira ]] || { echo "Use a fresh obj-aira directory (move the old one aside after saving logs)."; exit 1; }
python3 - <<'PY'
import json,hashlib,pathlib,subprocess
r=json.load(open("aira-build-manifest.json",encoding="utf-8"))
assert subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()==r["revision"],"Source revision changed"
for rel,digest in r["files"].items():
 assert hashlib.sha256(pathlib.Path(rel).read_bytes()).hexdigest()==digest,"Overlay changed: "+rel
PY
export MOZCONFIG="$(cygpath -w "$src/mozconfig.aira")"
# A full compile is required for our own native executable and icon.
# Limit native and Cargo parallelism to avoid exhausting the Windows runner's
# memory. Local developer builds may opt into a different positive job count.
jobs="${AIRA_BUILD_JOBS:-2}"
[[ "$jobs" =~ ^[1-9][0-9]*$ ]] || { echo "Invalid AIRA_BUILD_JOBS: $jobs"; exit 1; }
export CARGO_BUILD_JOBS="$jobs"
# Validate the actual Gecko configure output before the expensive compilation.
./mach configure 2>&1 | tee aira-configure.log
python3 - <<'PYCONFIG'
import json, pathlib
cfg=json.loads(pathlib.Path("obj-aira/config.status.json").read_text(encoding="utf-8"))
value=cfg["substs"].get("MOZ_APP_UA_NAME")
if value != "Firefox":
    raise SystemExit("Unexpected configured UA product: "+repr(value))
print("Configured Gecko UA product verified:", value)
PYCONFIG
echo "Compiling with $jobs parallel jobs (native and Cargo)."
./mach build --jobs "$jobs" 2>&1 | tee aira-build.log
./mach package 2>&1 | tee aira-package.log
python3 "$KIT/verify_build.py" "$src"
# Mozilla's full offline installer is generated under obj-aira/dist.
echo "Build identity checked. Windows runtime and compatibility tests still required."
find obj-aira/dist -type f -iname '*installer*.exe' -print
echo "Do not publish: unsigned pilot, no maintained update channel."

