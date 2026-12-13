/** Simplified declaration-fee (流量费/申报费) estimator */

const PRESETS = {
  // 中金所发〔2026〕23号：股指期货自 2026-06-01；OTR>2 免费档仅到 2000
  CFFEX_IF: {
    label: "中金所·股指期货（2026-06-01起）",
    tiers: [
      { upto: 2000, le2: 0, gt2: 0 },
      { upto: 4000, le2: 0, gt2: 2 },
      { upto: 8000, le2: 4, gt2: 6 },
      { upto: Infinity, le2: 6, gt2: 8 },
    ],
  },
  // 中金所发〔2024〕29号：国债期货
  CFFEX_T: {
    label: "中金所·国债期货（2024-07-01起）",
    tiers: [
      { upto: 4000, le2: 0, gt2: 0 },
      { upto: 8000, le2: 0, gt2: 1 },
      { upto: 12000, le2: 10, gt2: 20 },
      { upto: Infinity, le2: 20, gt2: 50 },
    ],
  },
  CZCE_MAIN: {
    label: "郑商所·主流品种（示意：超8000为7.5/15）",
    tiers: [
      { upto: 4000, le2: 0, gt2: 0 },
      { upto: 8000, le2: 0, gt2: 0 },
      { upto: Infinity, le2: 7.5, gt2: 15 },
    ],
  },
  DCE_MAIN: {
    label: "大商所·活跃工业品（示意：超8000为6/15）",
    tiers: [
      { upto: 4000, le2: 0, gt2: 0 },
      { upto: 8000, le2: 0, gt2: 0 },
      { upto: Infinity, le2: 6, gt2: 15 },
    ],
  },
  SHFE_A: {
    label: "上期所·A组期货（示意）",
    tiers: [
      { upto: 4000, le2: 0, gt2: 0 },
      { upto: 8000, le2: 1.5, gt2: 3 },
      { upto: 40000, le2: 7.5, gt2: 15 },
      { upto: Infinity, le2: 25, gt2: 50 },
    ],
  },
  GFEX_SI: {
    label: "广期所·工业硅等（示意：超8000为2/5）",
    tiers: [
      { upto: 4000, le2: 0, gt2: 0 },
      { upto: 8000, le2: 0, gt2: 0 },
      { upto: Infinity, le2: 2, gt2: 5 },
    ],
  },
};

export function calcOTR(infoVolume, filledOrders) {
  const info = Math.max(0, Number(infoVolume) || 0);
  const filled = Math.max(0, Number(filledOrders) || 0);
  if (info === 0) return { otr: 0, note: "无信息量" };
  if (filled === 0) {
    return { otr: Infinity, note: "无成交：大商所/郑商所/广期所视为OTR>2；上期所/中金所按有成交=1估算" };
  }
  return { otr: info / filled - 1, note: "OTR=(信息量/有成交报单)-1" };
}

export function estimateDeclarationFee(presetKey, infoVolume, filledOrders, zeroFillAsGt2 = true) {
  const preset = PRESETS[presetKey];
  if (!preset) return { fee: 0, detail: "未知档位" };
  const info = Math.max(0, Math.floor(Number(infoVolume) || 0));
  const filled = Math.max(0, Math.floor(Number(filledOrders) || 0));
  let otr;
  if (info === 0) return { fee: 0, otr: 0, detail: "信息量为0" };
  if (filled === 0) {
    otr = zeroFillAsGt2 ? 3 : info / 1 - 1;
  } else {
    otr = info / filled - 1;
  }
  const useGt2 = otr > 2;
  let remaining = info;
  let prev = 0;
  let fee = 0;
  const parts = [];
  for (const tier of preset.tiers) {
    const span = Math.min(remaining, tier.upto - prev);
    if (span > 0) {
      const rate = useGt2 ? tier.gt2 : tier.le2;
      const part = span * rate;
      fee += part;
      if (rate > 0) parts.push(`${span}笔×${rate}=${part}`);
      remaining -= span;
    }
    prev = tier.upto;
    if (remaining <= 0) break;
  }
  return {
    fee,
    otr: Number.isFinite(otr) ? Number(otr.toFixed(4)) : "∞",
    detail: `${preset.label}；OTR=${Number.isFinite(otr) ? otr.toFixed(4) : "∞"}（${useGt2 ? ">2" : "≤2"}）；` + (parts.join(" + ") || "全免费档"),
  };
}

export function bindDeclarationFeeUI() {
  const root = document.getElementById("declFeeBox");
  if (!root) return;
  root.innerHTML = `
    <div class="trade-form" style="grid-template-columns:repeat(2,1fr)">
      <label>档位模板
        <select id="declPreset">
          ${Object.entries(PRESETS).map(([k, v]) => `<option value="${k}">${v.label}</option>`).join("")}
        </select>
      </label>
      <label>无成交时按OTR>2（大商/郑商/广期）
        <select id="declZeroMode"><option value="1">是</option><option value="0">否(按有成交=1)</option></select>
      </label>
      <label>当日信息量(报+撤[+询价])
        <input id="declInfo" type="number" value="9000" min="0" />
      </label>
      <label>有成交报单笔数
        <input id="declFilled" type="number" value="1000" min="0" />
      </label>
    </div>
    <button class="btn" id="declCalc" type="button">估算申报费</button>
    <div id="declResult" class="result">输入信息量后点击估算。精确分档以交易所最新通知为准。</div>
  `;
  const run = () => {
    const r = estimateDeclarationFee(
      document.getElementById("declPreset").value,
      document.getElementById("declInfo").value,
      document.getElementById("declFilled").value,
      document.getElementById("declZeroMode").value === "1",
    );
    const el = document.getElementById("declResult");
    el.className = "result ok";
    el.textContent = `估算申报费 ${r.fee.toFixed(2)} 元\n${r.detail}`;
  };
  document.getElementById("declCalc").addEventListener("click", run);
}
