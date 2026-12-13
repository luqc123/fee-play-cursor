/** Query-string share state helpers (no DOM required for core API). */

export function parseQuery(search = "") {
  const raw = String(search || "").replace(/^\?/, "");
  const q = new URLSearchParams(raw);
  const out = {};
  for (const [k, v] of q.entries()) out[k] = v;
  return out;
}

export function buildQuery(patch = {}, baseSearch = "") {
  const q = new URLSearchParams(String(baseSearch || "").replace(/^\?/, ""));
  for (const [k, v] of Object.entries(patch)) {
    if (v == null || v === "") q.delete(k);
    else q.set(k, String(v));
  }
  const s = q.toString();
  return s ? `?${s}` : "";
}

export function readShareState(search = typeof location !== "undefined" ? location.search : "") {
  const q = parseQuery(search);
  return {
    ex: q.ex || "",
    code: q.code || "",
    type: q.type || "",
    id: q.id || "",
    tier: q.tier || "",
    n: q.n != null && q.n !== "" ? Number(q.n) : null,
    add: q.add != null && q.add !== "" ? Number(q.add) : null,
    side: q.side || "",
    amount: q.amount != null && q.amount !== "" ? Number(q.amount) : null,
  };
}

export function writeShareState(patch, { replace = true } = {}) {
  if (typeof location === "undefined" || typeof history === "undefined") return "";
  const next = buildQuery(patch, location.search);
  const url = `${location.pathname}${next}${location.hash || ""}`;
  if (replace) history.replaceState(null, "", url);
  else history.pushState(null, "", url);
  return url;
}

export function shareUrlFromState(state) {
  const patch = {};
  if (state.ex) patch.ex = state.ex;
  if (state.code) patch.code = state.code;
  if (state.type) patch.type = state.type;
  if (state.id) patch.id = state.id;
  if (state.tier && state.tier !== "exchange") patch.tier = state.tier;
  if (state.n != null && state.n !== 1) patch.n = state.n;
  if (state.add != null && state.add !== 0) patch.add = state.add;
  if (state.side) patch.side = state.side;
  if (state.amount != null) patch.amount = state.amount;
  const path = typeof location !== "undefined" ? location.pathname : "/public/index.html";
  const origin = typeof location !== "undefined" ? location.origin : "";
  return `${origin}${path}${buildQuery(patch)}`;
}
