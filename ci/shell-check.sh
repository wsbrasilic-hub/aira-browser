#!/usr/bin/env bash
set -euo pipefail
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) ;; *) echo "MozillaBuild shell not available"; exit 1;; esac
test -f ci/build-cloud.sh
command -v python3
command -v cygpath
command -v git
python3 --version
echo "MozillaBuild shell e diretório de trabalho verificados."
