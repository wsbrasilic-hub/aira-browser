/* Áira profile-local preferences. No passwords, cookies, history or browser APIs. */
import { validateAiraState, encodeAiraState } from "resource:///actors/AiraHomeState.sys.mjs";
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
      Services.prefs.setStringPref(PREF, JSON.stringify(state));
      return { ok: true };
    }
    throw new Error("Aira home actor: unknown operation");
  }
}

