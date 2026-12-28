import ast, importlib.util, pathlib, tempfile, unittest
SPEC=importlib.util.spec_from_file_location("prepare",pathlib.Path(__file__).resolve().parents[1]/"prepare.py")
p=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(p)
class Overlay(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=pathlib.Path(self.tmp.name)
  data={
   "browser/components/BrowserComponents.manifest":"category app-startup nsBrowserGlue @mozilla.org/browser/browserglue;1 application={ec8030f7-c20a-464f-9b0e-13a3a9e97384} application={aa3c5121-dab2-40e2-81ca-7ea25febc110}\n",
   "remote/shared/AppInfo.sys.mjs":"return Services.appinfo.ID == ID_FIREFOX;\n",
   "browser/components/DesktopActorRegistry.sys.mjs":"let JSWINDOWACTORS = {\n};\n",
   "browser/actors/moz.build":'FINAL_TARGET_FILES.actors += [\n    "AboutNewTabChild.sys.mjs",\n    "AboutTabCrashedParent.sys.mjs",\n    "BlockedSiteChild.sys.mjs",\n]\n',
   "browser/moz.configure":'imply_option("MOZ_APP_VENDOR", "Mozilla")\nimply_option("MOZ_APP_ID", "{ec8030f7-c20a-464f-9b0e-13a3a9e97384}")\n',
   "browser/components/about/AboutRedirector.cpp":"static const RedirEntry kRedirMap[] = {\n};\n",
   "browser/components/about/components.conf":"pages = [\n    'downloads',\n]\n",
   "browser/base/content/browser.js":'var gInitialPages = [\n  "about:blank",\n  "about:home",\n];\n',
   "browser/base/content/browser.xhtml":'<html><head></head><body/></html>',
   "browser/base/jar.mn":"browser.jar:\n% content browser %content/browser/ contentaccessible=yes\n",
   "browser/modules/AboutNewTab.sys.mjs":'const ABOUT_URL = "about:newtab";\nexport const AboutNewTab = {\n  get newTabURL() {\n    return this._newTabURL;\n  },\n};\n',
   "browser/app/profile/firefox.js":'pref("browser.startup.homepage", "about:home");\npref("browser.newtab.preload", true);\n',
   "toolkit/components/aboutprocesses/content/aboutProcesses.js":'    document.l10n.setAttributes(processNameElement, fluentName, fluentArgs);',
   "browser/base/content/browser-siteIdentity.js":'      let brandBundle = document.getElementById("bundle_brand");\n      icon_label = brandBundle.getString("brandShorterName");',
   "browser/app/nsBrowserApp.cpp":'#  include "LauncherProcessWin.h"\nmessageBoxW(nullptr, wide_msg, L"Firefox", 0);\n  mozilla::CreateAndStorePreXULSkeletonUI(GetModuleHandle(nullptr), argc, argv);',
   "browser/app/moz.build":'    RCINCLUDE = "splash.rc"',
   "browser/installer/windows/nsis/installer.nsi":'  ; Register DLLs\n',
   "browser/base/content/appmenu-viewcache.inc.xhtml":'      <toolbarbutton id="appMenu-quit-button2"\n                     data-l10n-id="appmenuitem-exit2"',
   "browser/base/content/browser-sets.inc.xhtml":'    <command id="cmd_quitApplication" />',
   "browser/base/content/browser-sets.js":'          case "cmd_quitApplication":',
   "browser/branding/unofficial/configure.sh":"MOZ_APP_DISPLAYNAME=Nightly\n",
   "browser/branding/unofficial/branding.nsi":"\n".join(f'!define {k} "old"' for k in ["BrandFullNameInternal","BrandFullName","CompanyName","URLInfoAbout","HelpLink","Channel"]),
   "browser/branding/unofficial/locales/en-US/brand.ftl":"\n".join(f'-{k} = Old' for k in ["brand-shorter-name","brand-short-name","brand-shortcut-name","brand-full-name","brand-product-name","vendor-short-name"]),
   "browser/branding/unofficial/locales/en-US/brand.properties":"brandShortName=Old\nbrandFullName=Old\nvendorShortName=Old\n",
   "browser/branding/unofficial/firefox.ico":"fixture"}
  for name,value in data.items():
   target=self.root/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_text(value)
 def tearDown(self):self.tmp.cleanup()
 def test_native_no_privilege(self):
  changes=p.changes(self.root,"clean")
  route=changes["browser/components/about/AboutRedirector.cpp"].decode()
  self.assertIn("URI_SAFE_FOR_UNTRUSTED_CONTENT",route);self.assertIn("URI_MUST_LOAD_IN_CHILD",route)
  self.assertNotIn("IS_SECURE_CHROME_UI",route);self.assertNotIn("URI_CAN_LOAD_IN_PRIVILEGEDABOUT_PROCESS",route)
  self.assertIn(b"chrome://browser/content/aira/app.mjs",changes["browser/base/content/aira/index.html"])
  self.assertIn(b"about:aira",changes["browser/app/profile/firefox.js"])
 def test_native_startup_and_actor(self):
  c=p.changes(self.root,"clean")
  startup=c["browser/components/BrowserComponents.manifest"].decode()
  self.assertIn("application="+p.ID,startup)
  self.assertIn("application={aa3c5121-dab2-40e2-81ca-7ea25febc110}",startup)
  self.assertNotIn("application={ec8030f7-c20a-464f-9b0e-13a3a9e97384}",startup)
  self.assertIn(p.ID.encode(),c["remote/shared/AppInfo.sys.mjs"])
  self.assertIn(b'matches: ["about:aira"]',c["browser/components/DesktopActorRegistry.sys.mjs"])
  self.assertIn(b"allFrames: false",c["browser/components/DesktopActorRegistry.sys.mjs"])
  actors=ast.literal_eval(c["browser/actors/moz.build"].decode().split("+=",1)[1].strip())
  self.assertEqual(actors,sorted(actors))
  self.assertIn("AiraHomeParent.sys.mjs",actors)
  self.assertIn("AiraHomeChild.sys.mjs",actors)
  self.assertIn("AiraHomeState.sys.mjs",actors)
  self.assertIn(b"privateBrowsingId",c["browser/actors/AiraHomeParent.sys.mjs"])
 def test_home_recognized_as_initial_page(self):
  c=p.changes(self.root,"clean")
  self.assertIn(b'var gInitialPages = [\n  "about:aira",\n  "about:blank",',c["browser/base/content/browser.js"])
  self.assertIn(b'"about:home"',c["browser/base/content/browser.js"])
 def test_missing_startup_marker_stops(self):
  (self.root/"browser/components/BrowserComponents.manifest").write_text("unexpected")
  with self.assertRaises(p.Incompatible): p.changes(self.root,"clean")
 def test_brand_separate(self):
  c=p.changes(self.root,"clean")
  self.assertIn(b"WS Brasil IC",c["browser/moz.configure"]);self.assertIn(p.ID.encode(),c["browser/moz.configure"])
  self.assertIn(b"--with-app-name=aira",c["mozconfig.aira"])
  self.assertIn(b"--enable-bootstrap",c["mozconfig.aira"])
  self.assertIn(b"--enable-stl-hardening",c["mozconfig.aira"])
  self.assertNotIn(b"--disable-stl-hardening",c["mozconfig.aira"])
  self.assertIn(b"Aira Browser",c["browser/branding/aira/configure.sh"])
  self.assertEqual(c["browser/branding/aira/firefox.ico"][:4],b"\x00\x00\x01\x00")
 def test_clean_has_no_personal_defaults(self):
  c=p.changes(self.root,"clean")["browser/base/content/aira/edition.mjs"]
  self.assertNotIn(b"PRIVATE_TEST_NAME",c);self.assertNotIn(b"private-example.invalid",c)
 def test_reject_unknown_version(self):
  file=self.root/"browser/modules/AboutNewTab.sys.mjs";file.write_text("new architecture")
  with self.assertRaises(p.Incompatible):p.changes(self.root,"clean")
  self.assertFalse((self.root/"browser/base/content/aira").exists())
 def test_native_appearance_and_compatibility(self):
  c=p.changes(self.root,"clean")
  self.assertIn(b'chrome://browser/content/aira-chrome.css', c["browser/base/content/browser.xhtml"])
  self.assertIn(b'content/browser/aira-chrome.css (content/aira-chrome.css)',c["browser/base/jar.mn"])
  self.assertIn(b'--aira-brand-revision: 8.4', c["browser/base/content/aira-chrome.css"])
  self.assertIn(b'forced-colors: none', c["browser/base/content/aira-chrome.css"])
  self.assertIn(b'privatebrowsingmode', c["browser/base/content/aira-chrome.css"])
  self.assertIn(b'#PanelUI-menu-button', c["browser/base/content/aira-chrome.css"])
  self.assertIn(b'chrome://browser/content/aira/aira.png', c["browser/base/content/aira-chrome.css"])
  self.assertIn(b'id="updateCenter"', c["browser/base/content/aira/index.html"])
  self.assertIn(b'--disable-updater', c["mozconfig.aira"])
  prefs=c["browser/app/profile/firefox.js"]
  self.assertIn(b'imply_option("MOZ_APP_UA_NAME", "Firefox")',c["browser/moz.configure"])
  self.assertNotIn(b"MOZ_APP_UA_NAME",c["mozconfig.aira"])
  declarations=ast.parse(c["browser/moz.configure"].decode())
  options=[node for node in ast.walk(declarations) if isinstance(node,ast.Call) and
           isinstance(node.func,ast.Name) and node.func.id=="imply_option" and len(node.args)>=1 and
           isinstance(node.args[0],ast.Constant) and node.args[0].value=="MOZ_APP_UA_NAME"]
  self.assertEqual(len(options),1)
  self.assertEqual(ast.literal_eval(options[0].args[1]),"Firefox")
  self.assertNotIn(b'pref("general.useragent.compatMode.firefox"',prefs)
  self.assertNotIn(b'general.useragent.override',prefs)
 def test_access_and_performance(self):
  c=p.changes(self.root,"clean")
  startup=c["browser/app/nsBrowserApp.cpp"].decode()
  self.assertLess(startup.index("AiraAccessBeforeBrowser(argc, argv)"),startup.index("CreateAndStorePreXULSkeletonUI"))
  self.assertIn(b"aira-access-required",c["browser/installer/windows/nsis/installer.nsi"])
  self.assertIn(b"BCryptDeriveKeyPBKDF2",c["browser/app/AiraAccess.cpp"])
  self.assertIn(b"CREDUI_FLAGS_DO_NOT_PERSIST",c["browser/app/AiraAccess.cpp"])
  self.assertIn(b'pref("browser.newtab.preload", false)',c["browser/app/profile/firefox.js"])
  self.assertIn(b'pref("dom.ipc.processPrelaunch.fission.number", 1)',c["browser/app/profile/firefox.js"])
  self.assertIn("Áira Browser (${data.pid})".encode(),c["toolkit/components/aboutprocesses/content/aboutProcesses.js"])
  self.assertIn(b'cmd_aira-add-user',c["browser/base/content/browser-sets.inc.xhtml"])
 def test_no_extension_flags(self):
  c=p.changes(self.root,"clean")
  self.assertNotIn(b"--disable-sandbox",c["mozconfig.aira"]);self.assertNotIn(b"artifact",c["mozconfig.aira"].split(b"\n",1)[1]);self.assertNotIn(b"load-extension",c["mozconfig.aira"])
 def test_no_overwrite(self):
  (self.root/"mozconfig.aira").write_text("existing")
  with self.assertRaises(p.Incompatible):p.changes(self.root,"clean")
if __name__=="__main__":unittest.main()

