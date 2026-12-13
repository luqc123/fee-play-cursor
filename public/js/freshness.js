/** Shared helpers for showing curated data age. */

export function maxAsOf(items) {
  let best = null;
  for (const row of items || []) {
    const raw = String(row?.as_of || "").replaceAll("-", "");
    if (raw.length < 8 || !/^\d{8}/.test(raw)) continue;
    const day = `${raw.slice(0, 4)}-${raw.slice(4, 6)}-${raw.slice(6, 8)}`;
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
