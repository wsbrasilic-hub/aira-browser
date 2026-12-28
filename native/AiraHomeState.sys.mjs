/* Validate both the size and exact data types of untrusted messages. */
export const PERFORMANCE_MODES = Object.freeze({
  economy: Object.freeze({preload: false, preallocated: 1}),
  balanced: Object.freeze({preload: false, preallocated: 2}),
  performance: Object.freeze({preload: true, preallocated: 3}),
});
export function performanceMode(value) {
  if (!Object.hasOwn(PERFORMANCE_MODES, value)) throw Error("Invalid performance mode");
  return PERFORMANCE_MODES[value];
}
const KEYS = ["work", "exata", "personal"];
const COLORS = ["purple", "blue", "green", "orange", "red", "grey"];
function str(value, limit) {
  if (typeof value !== "string" || value.length > limit) throw Error("Invalid preference text");
  return value;
}
function choice(value, options) {
  if (!options.includes(value)) throw Error("Invalid preference value");
  return value;
}
export function validateAiraState(raw) {
  if (typeof raw !== "string" || raw.length > 550000) throw Error("Invalid preference data");
  const input = JSON.parse(raw);
  if (!input || typeof input !== "object" || !Array.isArray(input.spaces) ||
      input.spaces.length !== 3 || !input.shortcuts || typeof input.shortcuts !== "object") {
    throw Error("Invalid preference shape");
  }
  const result = {
    name: str(input.name, 40),
    theme: choice(input.theme, ["light", "dark", "violet", "system"]) === "dark" && input.palette === "violet" ? "violet" : input.theme,
    panel: input.panel === undefined ? "shown" : choice(input.panel, ["shown", "hidden"]),
    performance: input.performance === undefined ? "economy" : choice(input.performance, Object.keys(PERFORMANCE_MODES)),
    idleLock: input.idleLock === undefined ? "0" : choice(input.idleLock, ["0", "15", "30", "60"]),
    density: choice(input.density, ["compact", "cards"]),
    engine: choice(input.engine, ["google", "duckduckgo", "bing"]),
    space: choice(input.space, KEYS),
    spaces: [], shortcuts: {},
  };
  for (const id of KEYS) {
    const s = input.spaces.find(x => x?.id === id);
    const items = input.shortcuts[id];
    if (!s || !Array.isArray(items) || items.length > 32) throw Error("Invalid space");
    result.spaces.push({id, label: str(s.label, 24), color: choice(s.color, COLORS)});
    result.shortcuts[id] = items.map(item => {
      if (!item || typeof item !== "object") throw Error("Invalid shortcut");
      const url = new URL(str(item.url, 4096));
      if (!["http:", "https:"].includes(url.protocol) || !url.hostname || url.username || url.password) {
        throw Error("Invalid shortcut URL");
      }
      return { name: str(item.name, 50), url: url.href,
        symbol: str(item.symbol, 3), color: choice(item.color, COLORS) };
    });
  }
  return result;
}


/* Store violet as a compatible dark theme plus an optional palette. This lets
 * the 8.2.2 validator read all existing shortcuts after a rollback. */
export function encodeAiraState(raw) {
  const state = validateAiraState(raw);
  if (state.theme === "violet") return {...state, theme: "dark", palette: "violet"};
  return state;
}
