#!/usr/bin/env bash
set -euo pipefail
kit="$(cd "$(dirname "$0")/.." && pwd)"
src="$1"
test ! -e "$src"
# Download only the files needed to check the overlay, without the huge source tree.
# Reproduce the successfully tested 8.1 Gecko revision for this visual pilot.
revision=e23cd165345170b3e6c355b50937a8b0247c94d6
git clone --depth=1 --filter=blob:none --no-checkout --branch release https://github.com/mozilla-firefox/firefox.git "$src"
git -C "$src" sparse-checkout set --no-cone \
  /mach /browser/moz.configure /browser/components/about/AboutRedirector.cpp \
  /browser/components/about/components.conf /browser/base/jar.mn /browser/base/content/browser.js /browser/base/content/browser.xhtml \
  /browser/components/BrowserComponents.manifest /browser/components/DesktopActorRegistry.sys.mjs \
  /browser/actors/moz.build /remote/shared/AppInfo.sys.mjs \
  /browser/modules/AboutNewTab.sys.mjs /browser/app/profile/firefox.js \
  /browser/branding/unofficial/
git -C "$src" fetch --depth=1 origin "$revision"
git -C "$src" checkout --detach FETCH_HEAD
test "$(git -C "$src" rev-parse HEAD)" = "$revision"
python3 "$kit/prepare.py" "$src" --edition clean --check
python3 "$kit/prepare.py" "$src" --edition clean
git -C "$src" rev-parse HEAD

