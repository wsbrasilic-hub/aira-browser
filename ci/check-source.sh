#!/usr/bin/env bash
set -euo pipefail
kit="$(cd "$(dirname "$0")/.." && pwd)"
src="$1"
test ! -e "$src"
# Download only the files needed to check the overlay, without the huge source tree.
git clone --depth=1 --filter=blob:none --no-checkout --branch release https://github.com/mozilla-firefox/firefox.git "$src"
git -C "$src" sparse-checkout set --no-cone \
  /mach /browser/moz.configure /browser/components/about/AboutRedirector.cpp \
  /browser/components/about/components.conf /browser/base/jar.mn /browser/base/content/browser.js \
  /browser/components/BrowserComponents.manifest /browser/components/DesktopActorRegistry.sys.mjs \
  /browser/actors/moz.build /remote/shared/AppInfo.sys.mjs \
  /browser/modules/AboutNewTab.sys.mjs /browser/app/profile/firefox.js \
  /browser/branding/unofficial/
git -C "$src" checkout
python3 "$kit/prepare.py" "$src" --edition clean --check
python3 "$kit/prepare.py" "$src" --edition clean
git -C "$src" rev-parse HEAD
