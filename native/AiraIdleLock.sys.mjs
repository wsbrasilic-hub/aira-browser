/* Optional local idle exit. Never force quit or suppress Gecko confirmations. */
const PREF = "browser.aira.access.idleMinutes";
let service, running = false, seconds = 0;
const observer = {
  observe(subject, topic) {
    if (topic === "nsPref:changed") {
      configure();
    } else if (topic === "idle" && seconds > 0) {
      const win = Services.wm.getMostRecentWindow("navigator:browser");
      // Native quit honors beforeunload/download/quit confirmation logic.
      // If a confirmation blocks exit this is not a guaranteed automatic lock.
      if (win && !win.closed) win.goQuitApplication({});
    }
  },
};
function configure() {
  if (seconds) service.removeIdleObserver(observer, seconds);
  const value = Services.prefs.getIntPref(PREF, 0);
  seconds = [15, 30, 60].includes(value) ? value * 60 : 0;
  if (seconds) service.addIdleObserver(observer, seconds);
}
export function startAiraIdleLock() {
  if (running) return;
  service = Cc["@mozilla.org/widget/useridleservice;1"].getService(Ci.nsIUserIdleService);
  running = true;
  Services.prefs.addObserver(PREF, observer);
  configure();
}
