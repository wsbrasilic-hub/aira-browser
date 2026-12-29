"""Real packaged Gecko smoke diagnostic; disposable CI profiles and local test data only."""
import hashlib
import http.server
import html
import re
from ua_compat import validate_engine_ua
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request

OUT = Path(sys.argv[2]).resolve()
OUT.mkdir(parents=True, exist_ok=True)
BINARY = Path(sys.argv[1]).resolve()
if not BINARY.is_file() or BINARY.name.lower() != "aira.exe":
    raise RuntimeError("Expected packaged aira.exe, not Firefox or Chrome")
RESULTS = {}
def result(name, value):
    RESULTS[name] = value
    print(name + ": " + json.dumps(value, ensure_ascii=True), flush=True)
    (OUT / "native-smoke.json").write_text(json.dumps(RESULTS, indent=2), encoding="utf-8")

class Fixture(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        agent = html.escape(self.headers.get("User-Agent", ""), quote=True)
        body = ('<!doctype html><meta charset=utf-8><title>Aira CI fixture</title>'
                '<body data-agent="' + agent + '"><p id="ok">Native test</p>'
                '<script>document.body.dataset.js="ok"</script>').encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def log_message(self, *args):
        pass

def available_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]

def wait_for(proc, base):
    for _ in range(90):
        if proc.poll() is not None:
            raise RuntimeError("geckodriver stopped")
        try:
            request(base, "GET", "/status")
            return
        except Exception:
            time.sleep(1)
    raise RuntimeError("geckodriver unavailable")

OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
def request(base, method, route, data=None):
    req = urllib.request.Request(base + route, method=method,
        data=None if data is None else json.dumps(data).encode("utf-8"),
        headers={"Content-Type": "application/json;charset=UTF-8"})
    try:
        with OPENER.open(req, timeout=100) as resp:
            return json.load(resp).get("value")
    except urllib.error.HTTPError as exc:
        raise RuntimeError(exc.read().decode(errors="replace")[:2000]) from exc

class Browser:
    def __init__(self, base):
        self.base, self.session = base, None
    def start(self):
        caps = {"acceptInsecureCerts": False,
            "moz:firefoxOptions": {"binary": str(BINARY), "args": ["-no-remote"]}}
        response = request(self.base, "POST", "/session", {"capabilities": {"alwaysMatch": caps}})
        self.session = response["sessionId"]
        capabilities = response["capabilities"]
        result("session", {k: capabilities.get(k) for k in ["browserName", "browserVersion", "platformName", "moz:headless"]})
    def cmd(self, method, action, data=None):
        return request(self.base, method, "/session/" + self.session + action, data)
    def url(self, url):
        return self.cmd("POST", "/url", {"url": url})
    def script(self, js, args=None):
        return self.cmd("POST", "/execute/sync", {"script": js, "args": args or []})
    def context(self, ctx):
        return self.cmd("POST", "/moz/context", {"context": ctx})
    def screenshot(self, name):
        import base64
        data = self.cmd("GET", "/screenshot")
        (OUT / name).write_bytes(base64.b64decode(data))
    def close(self):
        if self.session:
            try: self.cmd("DELETE", "")
            except Exception: pass
            self.session = None

WEB = r"""
let store;
try { localStorage.setItem("aira-ci", "ok"); store={ok:localStorage.getItem("aira-ci")==="ok"}; localStorage.removeItem("aira-ci"); }
catch (e) {store={ok:false,name:e.name,message:e.message};}
return {href: location.href, origin: location.origin, title: document.title,
        js: document.body?.dataset.js || null, storage: store, userAgent: navigator.userAgent,
        headerUserAgent: document.body?.dataset.agent || null};
"""
INTERNAL = r"""
const b = window.gBrowser.selectedBrowser, u = window.gURLBar;
let fixup;
try { const i = Services.uriFixup.getFixupURIInfo(arguments[0], 0);
  fixup = {preferred: i.preferredURI?.spec, fixed:i.fixedURI?.spec}; }
catch(e) { fixup={name:e.name,message:e.message}; }
return {uri:b.currentURI.spec, urlbar:u.value, principal:b.contentPrincipal?.origin,
        inputValue:u.inputField?.value, focused:document.activeElement===u.inputField,
        activeElement:document.activeElement?.id, tabCount:window.gBrowser.tabs.length,
        userTypedValue:b.userTypedValue, appName:Services.appinfo.name, appID:Services.appinfo.ID,
        locale:Services.locale.appLocaleAsBCP47, fixup};
"""
def check(browser, name, fn):
    try:
        result(name, fn())
    except Exception as exc:
        result(name, {"error": str(exc)})
        try: browser.context("content")
        except Exception: pass

def main():
    fixture = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Fixture)
    threading.Thread(target=fixture.serve_forever, daemon=True).start()
    page = "http://127.0.0.1:" + str(fixture.server_port) + "/direct"
    driver = Path(os.environ.get("GECKOWEBDRIVER", "")) / "geckodriver.exe"
    if not driver.is_file():
        raise RuntimeError("Missing hosted runner geckodriver: " + str(driver))
    helptext = subprocess.check_output([str(driver), "--help"], text=True, errors="replace")
    if "--allow-system-access" not in helptext:
        raise RuntimeError("geckodriver lacks chrome test support")
    port = available_port()
    base = "http://127.0.0.1:" + str(port)
    with (OUT / "geckodriver.log").open("wb") as log:
        proc = subprocess.Popen([str(driver), "--host", "127.0.0.1", "--port", str(port),
            "--allow-system-access", "--log", "info"], stdout=log, stderr=subprocess.STDOUT)
        browser = Browser(base)
        try:
            wait_for(proc, base)
            browser.start()
            browser.cmd("POST", "/timeouts", {"pageLoad": 25000, "script": 15000, "implicit": 0})
            def home():
                browser.context("content"); browser.url("about:aira")
                web = browser.script(WEB)
                for _ in range(20):
                    status = browser.script('return document.documentElement.dataset.storage || ""')
                    if status != "loading": break
                    time.sleep(.5)
                web["homeStorage"] = status
                web["notice"] = browser.script('return document.getElementById("notice")?.textContent || ""')
                if status == "ready":
                    browser.script('let e=document.getElementById("name");e.value="Aira CI";e.dispatchEvent(new Event("change",{bubbles:true}));')
                    for _ in range(20):
                        status = browser.script('return document.documentElement.dataset.storage || ""')
                        if status != "saving": break
                        time.sleep(.5)
                    browser.cmd("POST", "/refresh", {})
                    for _ in range(20):
                        status = browser.script('return document.documentElement.dataset.storage || ""')
                        if status != "loading": break
                        time.sleep(.5)
                    web["persistence"] = browser.script('return document.documentElement.dataset.storage==="ready" && document.getElementById("greeting").textContent.includes("Aira CI")')
                else:
                    web["persistence"] = False
                browser.context("chrome")
                web["browser"] = browser.script(INTERNAL, [page])
                browser.context("content")
                return web
            check(browser, "home", home)
            def appearance():
                browser.context("chrome")
                chrome = browser.script("""
                    const root = document.documentElement;
                    const css = getComputedStyle(root);
                    const menu = document.getElementById("PanelUI-menu-button");
                    const glyph = menu?.querySelector(".toolbarbutton-icon");
                    return {
                        marker: css.getPropertyValue("--aira-brand-revision").trim(),
                        menuImage: menu ? getComputedStyle(menu).listStyleImage : null,
                        menuGlyph: glyph ? getComputedStyle(glyph).listStyleImage : null,
                        nativeMenu: !!menu && !!document.getElementById("appMenu-popup"),
                        source: !!document.querySelector('link[href="chrome://browser/content/aira-chrome.css"]'),
                        violet: css.getPropertyValue("--aira-violet").trim(),
                        addressBar: !!window.gURLBar?.inputField,
                        securityIndicator: !!document.getElementById("identity-box"),
                        overridePref: Services.prefs.prefHasUserValue("general.useragent.override")
                    };
                """)
                browser.context("content")
                browser.url("about:aira")
                for _ in range(24):
                    if browser.script('return document.documentElement.dataset.storage') == "ready": break
                    time.sleep(.25)
                def theme(value):
                    browser.script('let e=document.getElementById("theme");e.value=arguments[0];e.dispatchEvent(new Event("change",{bubbles:true}));', [value])
                    for _ in range(24):
                        if browser.script('return document.documentElement.dataset.storage') == "ready": break
                        time.sleep(.25)
                    return browser.script("""
                        return {theme: document.documentElement.dataset.theme,
                            background: getComputedStyle(document.body).backgroundColor,
                            fits: document.documentElement.scrollWidth <= innerWidth,
                            heading: document.getElementById("greeting").textContent,
                            button: getComputedStyle(document.querySelector(".primary")).backgroundColor};
                    """)
                chrome["light"] = theme("light")
                browser.screenshot("aira-home-light.png")
                chrome["dark"] = theme("dark")
                browser.screenshot("aira-home-dark.png")
                chrome["violet"] = theme("violet")
                browser.screenshot("aira-home-violet.png")
                chrome["restored"] = theme("light")
                browser.script('document.getElementById("sidebarToggle").click()')
                for _ in range(24):
                    if browser.script('return document.documentElement.dataset.storage') == "ready": break
                    time.sleep(.25)
                browser.cmd("POST", "/refresh", {})
                for _ in range(24):
                    if browser.script('return document.documentElement.dataset.storage') == "ready": break
                    time.sleep(.25)
                chrome["panelPersisted"] = browser.script('return document.getElementById("sidebar").hidden && document.documentElement.dataset.panel === "hidden"')
                browser.script('document.getElementById("sidebarToggle").click()')
                browser.script('document.getElementById("updates").click()')
                chrome["manualUpdates"] = browser.script('return document.getElementById("updateCenter").open && document.querySelector("#updateCenter a").href === "https://github.com/wsbrasilic-hub/aira-browser/actions"')
                browser.script('document.getElementById("updateCenter").close()')
                return chrome
            check(browser, "appearance", appearance)
            def performance_and_identity():
                browser.context("chrome")
                values = browser.script("""
                    const d=Services.prefs.getDefaultBranch("");
                    return {defaultPreload:d.getBoolPref("browser.newtab.preload"),
                      defaultReserve:d.getIntPref("dom.ipc.processPrelaunch.fission.number")};
                """)
                # Upstream appmenu-viewcache.inc.xhtml is an HTML template.
                # The native view is lazily inserted by PanelMultiView; looking
                # up buttons in the document before showing it gives null.
                # Exercise the real menu, not the inert template or a static
                # surrogate. Verify actual command bindings without executing
                # any account or quit action in the test session.
                menu_button = browser.cmd("POST", "/element", {"using":"css selector","value":"#PanelUI-menu-button"})
                browser.cmd("POST", "/element/" + menu_button["element-6066-11e4-a52e-4f735466cecf"] + "/click", {})
                try:
                    for _ in range(60):
                        menu = browser.script("""
                            const panel=document.getElementById("appMenu-popup");
                            if(panel.state!=="open") return {popupState:panel.state,menu:false,lockLabel:null};
                            const view=document.getElementById("appMenu-mainView");
                            if(!view?.isConnected) return {popupState:panel.state,menu:false,lockLabel:null};
                            const ids=["aira-add-user","aira-change-password","aira-reset-user"];
                            const actions=ids.map(id=>{
                              const el=view.querySelector("#"+id);
                              const command=el?.getAttribute("command");
                              return {id,command:command||null,live:!!el?.isConnected,
                                available:!!el && el.getClientRects().length>0 &&
                                  getComputedStyle(el).visibility==="visible" &&
                                  !el.disabled && !el.hidden,
                                commandExists:command==="cmd_"+id && !!document.getElementById(command)};
                            });
                            const lock=view.querySelector("#appMenu-quit-button2");
                            return {popupState:panel.state,actions,
                              menu:actions.every(a=>a.live && a.available && a.commandExists),
                              lockLabel:lock?.isConnected && lock.getClientRects().length>0 &&
                                !lock.hidden && !lock.disabled && lock.getAttribute("command")==="cmd_quitApplication" &&
                                !!document.getElementById("cmd_quitApplication") ? lock.getAttribute("label") : null};
                        """)
                        values.update(menu)
                        if values.get("menu") and values.get("lockLabel"): break
                        time.sleep(.25)
                finally:
                    browser.script('document.getElementById("appMenu-popup").hidePopup();')
                    for _ in range(40):
                        if browser.script('return document.getElementById("appMenu-popup").state')=="closed": break
                        time.sleep(.1)
                browser.context("content");browser.url("about:aira")
                for _ in range(24):
                    if browser.script('return document.documentElement.dataset.storage') == "ready": break
                    time.sleep(.25)
                for mode in ("balanced", "performance", "economy"):
                    browser.script('let e=document.getElementById("performance");e.value=arguments[0];e.dispatchEvent(new Event("change",{bubbles:true}));',[mode])
                    for _ in range(24):
                        if browser.script('return document.documentElement.dataset.storage') == "ready": break
                        time.sleep(.25)
                    browser.context("chrome")
                    values[mode]=browser.script('return [Services.prefs.getBoolPref("browser.newtab.preload"),Services.prefs.getIntPref("dom.ipc.processPrelaunch.fission.number")]')
                    browser.context("content")
                browser.url("about:processes")
                for _ in range(24):
                    values["processBrand"]=browser.script('return /Áira Browser \\([0-9.,]+\\)/.test(document.body.innerText)')
                    if values["processBrand"]:break
                    time.sleep(.5)
                return values
            check(browser, "performance_identity", performance_and_identity)
            def direct():
                browser.context("content"); browser.url(page)
                web = browser.script(WEB)
                browser.context("chrome")
                web["browser"] = browser.script(INTERNAL, [page])
                browser.context("content")
                return web
            check(browser, "direct", direct)
            def addressbar(start_url, suffix):
                browser.context("content"); browser.url(start_url)
                target = page + "?via=" + suffix
                browser.context("chrome")
                deadline = time.monotonic() + 20
                while time.monotonic() < deadline:
                    before = browser.script(INTERNAL, [target])
                    if before["uri"] == start_url: break
                    time.sleep(.25)
                else: raise RuntimeError("selected browser did not reach " + start_url)
                browser.script("window.focus(); window.gURLBar.focus(); window.gURLBar.select();")
                data = browser.cmd("POST", "/element", {"using":"css selector","value":"#urlbar-input"})
                element_id = data["element-6066-11e4-a52e-4f735466cecf"]
                endpoint = "/element/" + element_id + "/value"
                # Do not combine Ctrl+A, NULL, text and Return in one command:
                # focus the native input, select existing text, type, then
                # verify the typed value before sending the real Return key.
                browser.cmd("POST", endpoint, {"text": target})
                typed = browser.script(INTERNAL, [target])
                if typed.get("inputValue") != target or not typed.get("focused"):
                    browser.context("content")
                    return {"expected":target, "before":before, "typed":typed,
                            "error":"native address bar did not receive typed URL"}
                browser.cmd("POST", endpoint, {"text": "\ue007"})
                deadline = time.monotonic() + 20
                snapshot = {}
                while time.monotonic() < deadline:
                    snapshot = browser.script(INTERNAL, [target])
                    if snapshot["uri"] == target: break
                    time.sleep(.25)
                browser.context("content")
                web = browser.script(WEB)
                deadline = time.monotonic() + 10
                while time.monotonic() < deadline and (web.get("href") != target or web.get("js") != "ok"):
                    time.sleep(.25)
                    web = browser.script(WEB)
                return {"expected":target,"before":before,"typed":typed,
                        "browser":snapshot,"page":web}
            check(browser, "addressbar_home", lambda: addressbar("about:aira", "home"))
            check(browser, "addressbar_web", lambda: addressbar(page, "web"))
            def https():
                browser.context("content"); browser.url("https://example.com/")
                web = browser.script(WEB)
                browser.context("chrome")
                web["browser"] = browser.script(INTERNAL, ["https://example.com/"])
                browser.context("content")
                return web
            check(browser, "https", https)
            # Public login entry page only; never use a real account or capture
            # a QR code. Network/site challenges are reported as inconclusive.
            def whatsapp():
                browser.context("content")
                try:
                    browser.url("https://web.whatsapp.com/")
                except Exception as exc:
                    return {"status": "inconclusive", "reason": str(exc)[:400]}
                for _ in range(15):
                    snapshot = browser.script("""
                        const text=(document.body?.innerText || "").toLowerCase();
                        return {href: location.href, title: document.title,
                          unsupported: /browser not supported|unsupported browser|navegador não (é )?(compatível|suportado)|whatsapp works (with|on)|whatsapp funciona no|update (your |mozilla )?firefox|atualize o firefox/.test(text),
                          login: /link with phone number|log in with phone number|entrar com número de telefone|conectar com (o )?número de telefone|log in to whatsapp|scan the qr code|escaneie o código qr|conectar um aparelho|use o whatsapp no seu computador|log in with a qr code/.test(text)};
                    """)
                    if snapshot["unsupported"]:
                        return {"status": "unsupported", "title": snapshot["title"]}
                    if snapshot["login"]:
                        return {"status": "login_entry", "title": snapshot["title"]}
                    time.sleep(1)
                return {"status":"inconclusive", "title":snapshot["title"]}
            check(browser, "whatsapp_public_entry", whatsapp)
        finally:
            browser.close()
            proc.terminate()
            try: proc.wait(timeout=10)
            except subprocess.TimeoutExpired: proc.kill()
            fixture.shutdown()

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        result("harness_error", {"error": str(exc)})
        raise
    # A diagnostic never claims functional acceptance merely because it ran.
    failures = []
    home = RESULTS.get("home", {})
    direct = RESULTS.get("direct", {})
    bars = [RESULTS.get(name, {}) for name in ("addressbar_home", "addressbar_web")]
    secure = RESULTS.get("https", {})
    if RESULTS.get("session", {}).get("moz:headless") is not False: failures.append("visible Windows session")
    if not home.get("persistence"): failures.append("home profile persistence")
    if direct.get("js") != "ok" or not direct.get("storage", {}).get("ok"): failures.append("web JavaScript/storage")
    if "127.0.0.1:" not in direct.get("browser", {}).get("urlbar", ""): failures.append("visible address bar")
    for name, bar in zip(("home", "web"), bars):
        expected = bar.get("expected")
        if (not expected or bar.get("typed", {}).get("inputValue") != expected or
                not bar.get("typed", {}).get("focused") or
                bar.get("browser", {}).get("uri") != expected or
                bar.get("page", {}).get("href") != expected or
                bar.get("page", {}).get("js") != "ok"):
            failures.append("address bar navigation (" + name + ")")
    if not secure.get("href", "").startswith("https://example.com/"): failures.append("HTTPS navigation")
    appearance = RESULTS.get("appearance", {})
    if (appearance.get("marker") != "8.4" or not appearance.get("source") or
        not appearance.get("addressBar") or not appearance.get("securityIndicator") or
        not appearance.get("nativeMenu") or
        "aira/aira.png" not in ((appearance.get("menuGlyph") or "") + (appearance.get("menuImage") or "")) or
        not appearance.get("panelPersisted") or not appearance.get("manualUpdates") or
        appearance.get("violet", {}).get("background") != "rgb(36, 25, 54)" or
        appearance.get("overridePref") is not False or not appearance.get("violet") or
        appearance.get("light", {}).get("background") != "rgb(255, 255, 255)" or
        appearance.get("dark", {}).get("background") != "rgb(23, 20, 31)" or
        not appearance.get("light", {}).get("fits") or not appearance.get("dark", {}).get("fits")):
        failures.append("native appearance and basic theme validation")
    modes = RESULTS.get("performance_identity", {})
    if (modes.get("defaultPreload") is not False or modes.get("defaultReserve") != 1 or
        modes.get("balanced") != [False,2] or modes.get("performance") != [True,3] or
        modes.get("economy") != [False,1] or not modes.get("processBrand") or not modes.get("menu") or
        "bloquear" not in (modes.get("lockLabel") or "")):
        failures.append("8.4 performance defaults, live modes and native access/identity menu")
    identity = direct.get("browser", {})
    if (identity.get("appName", "").lower() != "aira" or
            identity.get("appID") != "{eb8d92e2-8799-4916-9c83-972ee80dac4e}"):
        failures.append("independent Áira application identity")
    ua = validate_engine_ua(direct.get("userAgent", ""), direct.get("headerUserAgent"),
                            RESULTS.get("session", {}).get("browserVersion", ""))
    result("engine_ua", ua)
    if not ua["passed"]:
        failures.append("standard Gecko UA and actual compiled version: " + ua["reason"])
    if RESULTS.get("whatsapp_public_entry", {}).get("status") != "login_entry":
        failures.append("WhatsApp public entry not confirmed: " + str(RESULTS.get("whatsapp_public_entry", {}).get("status")))
    result("acceptance", {"passed": not failures, "failures": failures})
    if failures: sys.exit(1)

