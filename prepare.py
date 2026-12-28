#!/usr/bin/env python3
"""Generate Áira's native source modifications in a dedicated Firefox clone.
No installed browser, process, registry or profile is read or modified."""
import argparse, json, re, shutil, subprocess, sys, hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
ID = "{eb8d92e2-8799-4916-9c83-972ee80dac4e}"
MARK = "AIRA_NATIVE_8"
class Incompatible(RuntimeError): pass

def unique_replace(s, old, new, name):
    count = s.count(old)
    if count != 1:
        raise Incompatible(f"{name}: expected 1 marker, found {count}. No changes applied.")
    return s.replace(old, new, 1)

def regex_one(s, pat, new, name):
    out, n = re.subn(pat, new, s, flags=re.M)
    if n != 1:
        raise Incompatible(f"{name}: expected 1 marker, found {n}. No changes applied.")
    return out

def native_html(s):
    # Explicit packaged resource URLs, since the document URL is about:aira.
    s = re.sub(r'(?<=["\'])((?:aira\.png|style\.css|app\.mjs))(?=["\'])',r'chrome://browser/content/aira/\1',s)
    return unique_replace(s,'href="./index.html"','href="about:aira"',"home link")

def changes(src, edition):
    edits = {}
    def edit(rel, function):
        p = src / rel
        if not p.is_file():
            raise Incompatible(f"Required file unavailable: {rel}.")
        edits[rel] = function(p.read_text(encoding="utf-8")).encode("utf-8")
    def add(rel, data):
        if (src/rel).exists(): raise Incompatible(f"Already exists: {rel}.")
        edits[rel] = data

    # Identity separation: vendor, app ID and (mozconfig) app name.
    def config(s):
        s=regex_one(s,r'(?m)^([ \t]*imply_option\("MOZ_APP_VENDOR",\s*)"Mozilla"(\))',r'\g<1>"WS Brasil IC"\2',"vendor")
        s=regex_one(s,r'(?m)^([ \t]*imply_option\("MOZ_APP_ID",\s*)"\{ec8030f7-c20a-464f-9b0e-13a3a9e97384\}"(\))',lambda m:m[1]+'"'+ID+'"'+m[2],"App ID")
        # project_flag permits only implied origin, not environment/mozconfig.
        # Gecko uses this standard UA token with the compiled engine version.
        if "MOZ_APP_UA_NAME" in s:
            raise Incompatible("Unexpected pre-existing Gecko UA product declaration")
        return unique_replace(s,
            'imply_option("MOZ_APP_VENDOR", "WS Brasil IC")',
            'imply_option("MOZ_APP_VENDOR", "WS Brasil IC")\n'
            'imply_option("MOZ_APP_UA_NAME", "Firefox")',
            "Gecko compatibility project option")
    edit("browser/moz.configure",config)
    # The desktop startup manifest must match our application identity. Without
    # BrowserGlue, the actor registry, session store and other native services
    # never initialize. Keep the Android registration intact.
    def desktop_startup(s):
        pat = r"(?m)^(category app-startup nsBrowserGlue @mozilla\.org/browser/browserglue;1 application=)\{ec8030f7-c20a-464f-9b0e-13a3a9e97384\}( application=\{aa3c5121-dab2-40e2-81ca-7ea25febc110\})$"
        return regex_one(s,pat,lambda m:m[1]+ID+m[2],"desktop startup application registration")
    edit("browser/components/BrowserComponents.manifest",desktop_startup)
    # Internal WebDriver/Marionette desktop product-family recognition only.
    # Do not change the network identity, user-agent, or web authentication.
    edit("remote/shared/AppInfo.sys.mjs",lambda s:unique_replace(s,
        "return Services.appinfo.ID == ID_FIREFOX;",
        'return Services.appinfo.ID == ID_FIREFOX || Services.appinfo.ID == "'+ID+'";',
        "desktop automation product recognition"))
    # Preserve the about page's unprivileged principal. A dedicated top-level
    # actor exposes only a validated, profile-local preferences record.
    actor_entry = """let JSWINDOWACTORS = {
  AiraHome: {
    parent: { esModuleURI: "resource:///actors/AiraHomeParent.sys.mjs" },
    child: {
      esModuleURI: "resource:///actors/AiraHomeChild.sys.mjs",
      events: { AiraHomeRequest: { capture: true, wantUntrusted: true } },
    },
    matches: ["about:aira"],
    allFrames: false,
    safeForUntrustedWebProcess: true,
  },"""
    edit("browser/components/DesktopActorRegistry.sys.mjs", lambda s:unique_replace(
        s,"let JSWINDOWACTORS = {",actor_entry,"Aira actor registry"))
    actor_files = ("AiraHomeParent.sys.mjs","AiraHomeChild.sys.mjs","AiraHomeState.sys.mjs")
    def actor_build(s):
        # mozbuild enforces alphabetically sorted lists, including pre-existing entries.
        before = '    "AboutTabCrashedParent.sys.mjs",\n    "BlockedSiteChild.sys.mjs",'
        inserted = '\n'.join('    "'+n+'",' for n in sorted(actor_files))
        return unique_replace(s,before,
            '    "AboutTabCrashedParent.sys.mjs",\n'+inserted+'\n    "BlockedSiteChild.sys.mjs",',
            "sorted Aira actors packaging")
    edit("browser/actors/moz.build",actor_build)
    for n in actor_files:
        add("browser/actors/"+n,(HERE/"native"/n).read_bytes())

    # Register a separate unprivileged about page using Firefox's own redirector.
    # No bridges to credentials, extension APIs, or browser chrome privileges.
    entry = """static const RedirEntry kRedirMap[] = {
    // AIRA_NATIVE_8: ordinary content process, no chrome/system principal.
    {"aira", "chrome://browser/content/aira/index.html",
     nsIAboutModule::URI_SAFE_FOR_UNTRUSTED_CONTENT |
     nsIAboutModule::URI_MUST_LOAD_IN_CHILD | nsIAboutModule::ALLOW_SCRIPT},"""
    edit("browser/components/about/AboutRedirector.cpp",
         lambda s:unique_replace(s,"static const RedirEntry kRedirMap[] = {",entry,"about redirect"))
    edit("browser/components/about/components.conf",
         lambda s:regex_one(s,r"(?m)^(pages\s*=\s*\[)\s*$",r"\1\n    'aira',","about registration"))
    def jar(s):
        entries="\n".join(f"  content/browser/aira/{n} (content/aira/{n})" for n in ("index.html","style.css","app.mjs","model.mjs","edition.mjs","aira.png"))
        entries += "\n  content/browser/aira-chrome.css (content/aira-chrome.css)"
        entries += "\n  content/browser/aira-idle-lock.sys.mjs (content/aira-idle-lock.sys.mjs)"
        return regex_one(s,r"(?m)^(browser\.jar:)\s*$",lambda m:m[1]+"\n"+entries+"\n","jar packaging")
    edit("browser/base/jar.mn",jar)
    # A packaged native browser stylesheet, separate from the unprivileged home.
    # Native chrome commands and identity/permission controls are untouched.
    edit("browser/base/content/browser.xhtml",lambda s:unique_replace(s,
        "</head>", '  <link rel="stylesheet" href="chrome://browser/content/aira-chrome.css" />\n</head>',
        "native chrome stylesheet"))
    add("browser/base/content/aira-chrome.css",(HERE/"assets/native/aira-chrome.css").read_bytes())
    add("browser/base/content/aira-idle-lock.sys.mjs",(HERE/"native/AiraIdleLock.sys.mjs").read_bytes())
    for n in ("index.html","style.css","app.mjs","model.mjs","aira.png"):
        data=(HERE/"home"/n).read_bytes()
        if n=="index.html": data=native_html(data.decode()).encode()
        add("browser/base/content/aira/"+n,data)
    add("browser/base/content/aira/edition.mjs",(HERE/"assets"/f"edition-{edition}.mjs").read_bytes())
    # Keep original AboutNewTab logic, only change the default URL returned when
    # the user has not explicitly overridden it. Preserve original reset/notify.
    # This targets current Firefox's verified getter; other revisions stop.
    def newtab(s):
        pattern=r"(?m)^(\s*get newTabURL\(\)\s*\{)\s*return this\._newTabURL;\s*\},"
        return regex_one(s,pattern,lambda m:m[1]+'\n    // AIRA_NATIVE_8: preserve explicit overrides and blank tabs.\n    if (!this._newTabURLOverridden && this._newTabURL === ABOUT_URL && Services.prefs.getBoolPref("browser.newtabpage.enabled", true)) {\n      return "about:aira";\n    }\n    return this._newTabURL;\n  },',"new tab getter")
    edit("browser/modules/AboutNewTab.sys.mjs",newtab)
    # Treat our internal page exactly like Firefox's other initial pages.
    # Keep address bar state stable on startup, explicit home visits and
    # when leaving the page. Do not grant chrome privileges to about:aira.
    edit("browser/base/content/browser.js",lambda s:unique_replace(s,
        'var gInitialPages = [\n  "about:blank",',
        'var gInitialPages = [\n  "about:aira",\n  "about:blank",',
        "initial page recognition")+
        '\nwindow.addEventListener("load", () => {\n'
        '  ChromeUtils.importESModule("chrome://browser/content/aira-idle-lock.sys.mjs").startAiraIdleLock();\n'
        '} , { once: true });\n')
    def prefs(s):
        s=regex_one(s,r'^(\s*pref\("browser\.startup\.homepage",\s*)"about:home"(\);)',r'\g<1>"about:aira"\2',"homepage")
        return unique_replace(s,'pref("browser.newtab.preload", true);',
            'pref("browser.newtab.preload", false);\n'
            'pref("dom.ipc.processPrelaunch.fission.number", 1);', "economy defaults")
    edit("browser/app/profile/firefox.js",prefs)
    # Native process names and internal-page brand are outside the ordinary
    # branding bundle so translated upstream strings cannot overwrite these.
    # Identity indicators, certificate checks, PID and process measurements stay unchanged.
    edit("toolkit/components/aboutprocesses/content/aboutProcesses.js",lambda s:unique_replace(s,
        "    document.l10n.setAttributes(processNameElement, fluentName, fluentArgs);",
        "    if (data.type === \"browser\") {\n"
        "      processNameElement.removeAttribute(\"data-l10n-id\");\n"
        "      processNameElement.removeAttribute(\"data-l10n-args\");\n"
        "      processNameElement.textContent = `Áira Browser (${data.pid})`;\n"
        "    } else {\n"
        "      document.l10n.setAttributes(processNameElement, fluentName, fluentArgs);\n"
        "    }", "main process label"))
    edit("browser/base/content/browser-siteIdentity.js",lambda s:unique_replace(s,
        '      let brandBundle = document.getElementById("bundle_brand");\n      icon_label = brandBundle.getString("brandShorterName");',
        '      icon_label = "Áira";',"internal page identity brand"))
    # Gate the parent process after DPI and the DLL blocklist are initialized,
    # before the skeleton UI, XPCOM, profile selection and session restoration.
    # The native child-process branch remains untouched; no sandbox changes.
    def bootstrap(s):
        s=unique_replace(s,'#  include "LauncherProcessWin.h"','#  include "LauncherProcessWin.h"\n#  include "AiraAccess.h"',"access header")
        s=unique_replace(s,'L"Firefox",','L"Áira Browser",',"startup error title")
        return unique_replace(s,
             '  mozilla::CreateAndStorePreXULSkeletonUI(GetModuleHandle(nullptr), argc, argv);',
             '  int airaAccessResult = AiraAccessBeforeBrowser(argc, argv);\n'
             '  if (airaAccessResult >= 0) return airaAccessResult;\n'
             '  mozilla::CreateAndStorePreXULSkeletonUI(GetModuleHandle(nullptr), argc, argv);',"pre-XUL native access gate")
    edit("browser/app/nsBrowserApp.cpp",bootstrap)
    def access_build(s):
        return unique_replace(s,'    RCINCLUDE = "splash.rc"',
            '    RCINCLUDE = "splash.rc"\n'
            '    SOURCES += ["AiraAccess.cpp"]\n'
            '    OS_LIBS += ["bcrypt", "credui", "ole32", "user32"]\n'
            '    DELAYLOAD_DLLS += ["bcrypt.dll", "credui.dll"]',"native access build")
    edit("browser/app/moz.build",access_build)
    for name in ("AiraAccess.h","AiraAccess.cpp"):
        add("browser/app/"+name,(HERE/"native"/name).read_bytes())
    # Require setup on the first launch of an installed copy. No default
    # credentials. Retain the upstream installer and existing profile.
    def installer_access(s):
        anchor='  ; Register DLLs\n'
        return unique_replace(s,anchor,
            '  ; Aira: require native access enrollment in installed copies.\n'
            '  ClearErrors\n'
            '  FileOpen $0 "$INSTDIR\\aira-access-required" w\n'
            '  ${If} ${Errors}\n'
            '    MessageBox MB_OK|MB_ICONSTOP "Nao foi possivel configurar a protecao de acesso do Aira." /SD IDOK\n'
            '    Abort\n'
            '  ${EndIf}\n'
            '  FileClose $0\n'
            '  ${LogUninstall} "File: \\aira-access-required"\n\n'+anchor,"installed access marker")
    edit("browser/installer/windows/nsis/installer.nsi",installer_access)
    # Native account commands, never exposed to the about:aira web-content actor.
    access_commands=(("aira-add-user","Cadastrar colaborador","aira-adicionar-usuario"),
                     ("aira-reset-user","Redefinir senha de colaborador","aira-redefinir-usuario"),
                     ("aira-change-password","Alterar minha senha","aira-alterar-senha"))
    def app_menu(s):
        anchor='      <toolbarbutton id="appMenu-quit-button2"'
        buttons=''.join(f'      <toolbarbutton id="{key}" class="subviewbutton" label="{label}" command="cmd_{key}"/>\n' for key,label,flag in access_commands)
        s=unique_replace(s,anchor,'#ifdef XP_WIN\n'+buttons+'#endif\n'+anchor,"native access menu")
        return unique_replace(s,'                     data-l10n-id="appmenuitem-exit2"',
            '                     label="Sair e bloquear Áira"',"exit and lock label")
    edit("browser/base/content/appmenu-viewcache.inc.xhtml",app_menu)
    edit("browser/base/content/browser-sets.inc.xhtml",lambda s:unique_replace(s,
        '    <command id="cmd_quitApplication" />',
        '    <command id="cmd_quitApplication" />\n'+ '\n'.join(f'    <command id="cmd_{key}" />' for key,label,flag in access_commands),"access commands"))
    def command_handler(s):
        cases=''.join(f'          case "cmd_{key}": {{\n'
            '            const exe = Services.dirsvc.get("XREExeF", Ci.nsIFile);\n'
            '            const proc = Cc["@mozilla.org/process/util;1"].createInstance(Ci.nsIProcess);\n'
            '            proc.init(exe);\n'
            f'            proc.run(false, ["-{flag}"], 1);\n'
            '            break;\n          }\n' for key,label,flag in access_commands)
        return unique_replace(s,'          case "cmd_quitApplication":',cases+'          case "cmd_quitApplication":',"access command handlers")
    edit("browser/base/content/browser-sets.js",command_handler)
    # Copy the upstream unofficial branding build scaffolding. All content is
    # derived from the source clone; copyright/license notices are preserved.
    branding=src/"browser/branding/unofficial"
    if not branding.is_dir() or (src/"browser/branding/aira").exists():
        raise Incompatible("Cannot create a fresh custom branding directory.")
    brand_files={p.relative_to(branding).as_posix():p.read_bytes() for p in branding.rglob("*") if p.is_file()}
    for rel in ("configure.sh","branding.nsi","locales/en-US/brand.ftl","locales/en-US/brand.properties"):
        if rel not in brand_files: raise Incompatible(f"Missing branding file: {rel}")
    def brand(rel,fn):brand_files[rel]=fn(brand_files[rel].decode("utf-8")).encode("utf-8")
    brand("configure.sh",lambda s:regex_one(s,r"^MOZ_APP_DISPLAYNAME=.*$", 'MOZ_APP_DISPLAYNAME="Aira Browser"',"display name"))
    def ftl(s):
        terms={"brand-shorter-name":"Áira","brand-short-name":"Áira","brand-shortcut-name":"Áira Browser","brand-full-name":"Áira Browser","brand-product-name":"Áira Browser","vendor-short-name":"WS Brasil IC"}
        for k,v in terms.items():s=regex_one(s,rf"^-{k}\s*=.*$",f"-{k} = {v}",k)
        return s
    brand("locales/en-US/brand.ftl",ftl)
    def properties(s):
        terms={"brandShortName":"Aira","brandFullName":"Aira Browser","vendorShortName":"WS Brasil IC","brandShorterName":"Aira"}
        for k,v in terms.items():
            if re.search(rf"^{k}\s*=",s,re.M):s=regex_one(s,rf"^{k}\s*=.*$",f"{k}={v}",k)
        return s
    brand("locales/en-US/brand.properties",properties)
    def nsis(s):
        for k,v in {"BrandFullNameInternal":"Aira Browser","BrandFullName":"Aira Browser","CompanyName":"WS Brasil IC","URLInfoAbout":"https://wsbrasilic.com.br","HelpLink":"https://wsbrasilic.com.br","Channel":"aira-dev"}.items():
            s=regex_one(s,rf"^!define {k}\s+.*$",f'!define {k} "{v}"',k)
        return s
    brand("branding.nsi",nsis)
    # Replace known visible Windows branding resources; leave upstream
    # platform-specific scaffolding/credits alone.
    for p in (HERE/"assets/branding").rglob("*"):
        if p.is_file():
            n=p.relative_to(HERE/"assets/branding").as_posix()
            if n in brand_files:brand_files[n]=p.read_bytes()
    for rel,data in brand_files.items():add("browser/branding/aira/"+rel,data)
    # Do not use Mozilla update service or maintenance tasks for a different
    # product. This developer-only build MUST NOT be a production release
    # before our own signed update chain exists.
    cfg = """# AIRA_NATIVE_8 — full native Windows build (not artifact mode)
mk_add_options MOZ_OBJDIR=@TOPSRCDIR@/obj-aira
ac_add_options --enable-application=browser
# Explicitly request Mozilla's revision-matched toolchains in release/CI builds.
ac_add_options --enable-bootstrap
ac_add_options --enable-stl-hardening
ac_add_options --with-branding=browser/branding/aira
ac_add_options --with-app-name=aira
ac_add_options --with-app-basename=Aira
ac_add_options --disable-updater
ac_add_options --disable-maintenance-service
ac_add_options --disable-default-browser-agent
ac_add_options --enable-update-channel=aira-dev
export MOZ_APP_REMOTINGNAME=aira
"""
    add("mozconfig.aira",cfg.encode())
    return edits

def apply(src,edition,dry=False):
    src=src.resolve()
    if not (src/"mach").is_file():raise Incompatible("Select a separate official Firefox source checkout, not an installed browser.")
    git=subprocess.run(["git","-C",str(src),"rev-parse","--show-toplevel"],capture_output=True,text=True,check=True)
    if Path(git.stdout.strip()).resolve()!=src:raise Incompatible("Select the exact root of a separate Git clone.")
    status=subprocess.check_output(["git","-C",str(src),"status","--porcelain"],text=True)
    if status.strip():raise Incompatible("Source tree is not clean. Use a dedicated fresh clone; nothing was modified.")
    rev=subprocess.check_output(["git","-C",str(src),"rev-parse","HEAD"],text=True).strip()
    edits=changes(src,edition)
    print(f"Revision {rev}; edition {edition}; {len(edits)} source files prepared")
    if dry:return
    originals={}
    try:
        for rel,data in edits.items():
            p=src/rel; originals[p]=p.read_bytes() if p.is_file() else None
            p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
        report={"revision":rev,"edition":edition,"files":{k:hashlib.sha256(v).hexdigest() for k,v in edits.items()}}
        (src/"aira-build-manifest.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    except BaseException:
        for p,b in reversed(list(originals.items())):
            if b is None:p.unlink(missing_ok=True)
            else:p.write_bytes(b)
        raise
    print("Native source overlay applied. Review 'git diff' and follow build instructions. No binary created.")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source",type=Path);p.add_argument("--edition",choices=["clean"],default="clean");p.add_argument("--check",action="store_true")
    a=p.parse_args()
    try:apply(a.source,a.edition,a.check)
    except (Incompatible,subprocess.CalledProcessError,OSError) as e:sys.exit(str(e))

