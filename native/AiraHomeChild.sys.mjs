/* A narrow bridge, only for the packaged about:aira document. */
export class AiraHomeChild extends JSWindowActorChild {
  async handleEvent(event) {
    if (event.type !== "AiraHomeRequest" ||
        this.document?.documentURI !== "about:aira" ||
        this.browsingContext.parent || typeof event.detail !== "string" ||
        event.detail.length > 600000) {
      return;
    }
    let request;
    try { request = JSON.parse(event.detail); } catch { return; }
    if (!Number.isSafeInteger(request?.id) ||
        !["load", "save"].includes(request.operation)) return;
    let response;
    try {
      response = await this.sendQuery(
        request.operation === "load" ? "AiraHome:Load" : "AiraHome:Save",
        request.operation === "save" ? { state: request.state } : {}
      );
    } catch {
      response = { ok: false };
    }
    if (this.document?.documentURI !== "about:aira") return;
    const win = this.contentWindow;
    if (!win) return;
    this.document.dispatchEvent(new win.CustomEvent("AiraHomeResponse", {
      detail: JSON.stringify({ id: request.id, ...response }),
    }));
  }
}
