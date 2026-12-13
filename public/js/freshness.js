/** Shared helpers for showing curated data age. */

export function normalizeAsOf(value) {
  const raw = String(value || "").replaceAll("-", "");
  if (raw.length < 8 || !/^\d{8}/.test(raw)) return null;
  return `${raw.slice(0, 4)}-${raw.slice(4, 6)}-${raw.slice(6, 8)}`;
}

export function isStaleAsOf(value, days = 14) {
  const day = normalizeAsOf(value);
  if (!day) return false;
  const age = (Date.now() - Date.parse(day + "T00:00:00")) / 86400000;
  return age > days;
}

export function maxAsOf(items) {
  let best = null;
  for (const row of items || []) {
    const day = normalizeAsOf(row?.as_of);
    if (!day) continue;
    if (!best || day > best) best = day;
  }
  return best;
}

export function formatFreshness({ generatedOn, maxAsOf: maxDay, count, stale }) {
  const bits = [];
  if (count != null) bits.push(`${count} 个品种`);
  if (generatedOn) bits.push(`生成 ${generatedOn}`);
  if (maxDay) bits.push(`参数截至 ${maxDay}`);
  if (stale) bits.push("偏旧·建议刷新");
  return bits.join(" · ") || "已加载";
}

export async function loadFreshnessFile() {
  try {
    const res = await fetch("../data/freshness.json", { cache: "no-store" });
    if (!res.ok) return null;
    return await res.json();
  } catch {
    return null;
  }
}
