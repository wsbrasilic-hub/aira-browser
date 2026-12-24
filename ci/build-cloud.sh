#!/usr/bin/env bash
# Inside the MozillaBuild shell on a disposable Windows GitHub runner.
set -euo pipefail
# Mozilla's taskgraph rejects MOZ_AUTOMATION without a real Taskcluster TASK_ID.
unset MOZ_AUTOMATION
: "${AIRA_SRC:?}" "${AIRA_KIT:?}"
src="$(cygpath -u "$AIRA_SRC")"
kit="$(cygpath -u "$AIRA_KIT")"
cd "$src"
# Bootstrap the full browser, not artifact mode. No antivirus exclusions requested.
./mach --no-interactive bootstrap --application-choice=browser --no-system-changes --no-agentic-tools 2>&1 | tee "$kit/ci/aira-bootstrap.log"
# bootstrap may create a mozconfig in the checkout. Preserve it outside source
# before preparing the overlay; no cleanup of arbitrary user files.
if [[ -f mozconfig ]] && ! git ls-files --error-unmatch mozconfig >/dev/null 2>&1; then
  mv mozconfig "$kit/ci/bootstrap-generated-mozconfig.txt"
fi
python3 "$kit/prepare.py" "$src" --edition clean --check
python3 "$kit/prepare.py" "$src" --edition clean
bash "$kit/build-windows.sh" "$src"
