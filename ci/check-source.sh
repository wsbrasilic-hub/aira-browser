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
  /mach /toolkit/moz.configure /build/moz.configure/util.configure /netwerk/protocol/http/moz.build /netwerk/protocol/http/nsHttpHandler.cpp /browser/moz.configure /browser/components/about/AboutRedirector.cpp \
  /browser/components/about/components.conf /browser/base/jar.mn /browser/base/content/browser.js /browser/base/content/browser.xhtml /browser/base/content/navigator-toolbox.inc.xhtml \
  /browser/app/nsBrowserApp.cpp /browser/app/moz.build /browser/installer/windows/nsis/installer.nsi \
  /toolkit/components/aboutprocesses/content/aboutProcesses.js /browser/base/content/browser-siteIdentity.js \
  /browser/base/content/appmenu-viewcache.inc.xhtml /browser/base/content/browser-sets.inc.xhtml /browser/base/content/browser-sets.js \
  /browser/components/BrowserComponents.manifest /browser/components/DesktopActorRegistry.sys.mjs \
  /browser/actors/moz.build /remote/shared/AppInfo.sys.mjs \
  /browser/modules/AboutNewTab.sys.mjs /browser/app/profile/firefox.js \
  /browser/branding/unofficial/
git -C "$src" fetch --depth=1 origin "$revision"
git -C "$src" checkout --detach FETCH_HEAD
test "$(git -C "$src" rev-parse HEAD)" = "$revision"
# Confirm this exact upstream revision still implements the dedicated UA
# product-name build option, with the browser version derived by Gecko.
grep -Fq 'env="MOZ_APP_UA_NAME"' "$src/toolkit/moz.configure"
grep -Fq 'possible_origins=("implied",)' "$src/build/moz.configure/util.configure"
grep -Fq 'DEFINES["MOZ_APP_UA_NAME"]' "$src/netwerk/protocol/http/moz.build"
grep -Fq 'mAppName.AssignLiteral(MOZ_APP_UA_NAME);' "$src/netwerk/protocol/http/nsHttpHandler.cpp"
grep -Fq 'mCompatFirefox.AssignLiteral("Firefox/" MOZILLA_UAVERSION);' "$src/netwerk/protocol/http/nsHttpHandler.cpp"
grep -Fq 'bool isFirefox = mAppName.EqualsLiteral("Firefox");' "$src/netwerk/protocol/http/nsHttpHandler.cpp"
grep -Fq 'if (!isFirefox) {' "$src/netwerk/protocol/http/nsHttpHandler.cpp"
grep -Fq 'id="PanelUI-menu-button"' "$src/browser/base/content/navigator-toolbox.inc.xhtml"
grep -Fq '{"unloads", "chrome://browser/content/tabunloader/aboutUnloads.html"' "$src/browser/components/about/AboutRedirector.cpp"
python3 "$kit/prepare.py" "$src" --edition clean --check
python3 "$kit/prepare.py" "$src" --edition clean
grep -Fq 'imply_option("MOZ_APP_UA_NAME", "Firefox")' "$src/browser/moz.configure"
if grep -Fq 'MOZ_APP_UA_NAME' "$src/mozconfig.aira"; then
  echo "Invalid UA option origin: mozconfig must not set project_flag"; exit 1
fi
git -C "$src" rev-parse HEAD

