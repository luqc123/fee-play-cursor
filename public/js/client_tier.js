/** Shared client-tier presets for futures / spot simulators. */

export const TIER_PRESETS = {
  exchange: {
    id: "exchange",
    label: "仅交易所",
    futures: { mode: "multiple", multiple: 1, addon: 0 },
    spot: { r: null, waiveMin: false, note: "不改佣金率，用品种默认" },
  },
  retail: {
    id: "retail",
    label: "散户示例",
    futures: { mode: "multiple", multiple: 3, addon: 0 },
    spot: { r: 0.00025, waiveMin: false, note: "万2.5 + 起点5" },
  },
  quant_pb: {
    id: "quant_pb",
    label: "量化示例",
    futures: { mode: "multiple", multiple: 1.1, addon: 0 },
    spot: { r: 0.00012, waiveMin: true, note: "万1.2 免（媒体基准）" },
  },
  institution: {
    id: "institution",
    label: "机构示例",
    futures: { mode: "addon", multiple: 1, addon: 1 },
    spot: { r: 0.0003, waiveMin: false, note: "按协议；公募未必更低" },
  },
};

export function tierOptionsHtml(selected = "exchange") {
  return Object.values(TIER_PRESETS)
    .map(
      (t) =>
        `<option value="${t.id}" ${t.id === selected ? "selected" : ""}>${t.label}</option>`
    )
    .join("");
}

export function getTier(id) {
  return TIER_PRESETS[id] || TIER_PRESETS.exchange;
}
