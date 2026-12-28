/* Áira profile-local preferences. No passwords, cookies, history or browser APIs. */
import { validateAiraState, encodeAiraState, performanceMode } from "resource:///actors/AiraHomeState.sys.mjs";
const PREF = "browser.aira.home.state.v1";
export class AiraHomeParent extends JSWindowActorParent {
  receiveMessage(message) {
    const w = this.manager;
    const bc = this.browsingContext;
    if (!w || !bc || bc.parent || bc.currentWindowGlobal !== w ||
        w.documentURI?.spec !== "about:aira" || !w.documentPrincipal ||
        w.documentPrincipal.isSystemPrincipal) {
      throw new Error("Aira home actor: invalid document");
    }
    if (w.documentPrincipal.originAttributes.privateBrowsingId) {
      return { ok: false, private: true };
    }
    if (message.name === "AiraHome:Load") {
      const raw = Services.prefs.getStringPref(PREF, "");
      return { ok: true, state: raw ? validateAiraState(raw) : null };
    }
    if (message.name === "AiraHome:Save") {
      const state = encodeAiraState(message.data?.state);
      // Only the three predefined performance presets; no arbitrary preference bridge.
      // Do not reapply when other home preferences are edited, to preserve manual tuning.
      const raw = Services.prefs.getStringPref(PREF, "");
      const prior = raw ? validateAiraState(raw).performance : "economy";
      if (state.performance !== prior) {
        const mode = performanceMode(state.performance);
        Services.prefs.setBoolPref("browser.newtab.preload", mode.preload);
        Services.prefs.setIntPref("dom.ipc.processPrelaunch.fission.number", mode.preallocated);
      }
      const priorIdle = raw ? validateAiraState(raw).idleLock : "0";
      if (state.idleLock !== priorIdle) Services.prefs.setIntPref("browser.aira.access.idleMinutes", Number(state.idleLock));
      Services.prefs.setStringPref(PREF, JSON.stringify(state));
      return { ok: true };
    }
    throw new Error("Aira home actor: unknown operation");
  }
}

