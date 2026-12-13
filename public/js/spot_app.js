import {
  calcSpotTrade,
  commissionCapRate,
  money,
  pct,
  qualityLabel,
  resolveCommissionRate,
} from "./spot_engine.js?v=20261213p124";
import { initTheme } from "./theme.js?v=20261213t6";
import { getTier, tierOptionsHtml } from "./client_tier.js?v=20261213c1";
import { isStaleAsOf } from "./freshness.js?v=20261213f2";
import {
  readShareState,
  shareUrlFromState,
  writeShareState,
} from "./share_state.js?v=20261213s1";
import { SPOT_EXAMPLES, renderExampleStrip } from "./examples.js?v=20261213e1";
import {
  isFavorite,
  loadFavorites,
  toggleFavorite,
} from "./favorites.js?v=20261213fav1";

initTheme();

let spotTierId = "exchange";
let onlyFavorites = false;
let favorites = loadFavorites();

function syncShare() {
  writeShareState({
    id: selected?.id || "",
    tier: spotTierId === "exchange" ? "" : spotTierId,
    side: $("side")?.value || "",
    amount: $("amount")?.value || "",
    ex: "",
    code: "",
    type: "",
    n: "",
    add: "",
  });
}

const MARKET_LABEL = {
  SSE: "上交所",
  SZSE: "深交所",
  BSE: "北交所",
  SSE_HK: "沪港通",
  SZSE_HK: "深港通",
  HKEX: "港交所本地",
};

const CLASS_LABEL = {
  equity: "股票",
  etf_trade: "基金买卖",
  bond: "债券现券",
  convertible: "可转债",
  repo: "逆回购",
  hk_connect: "港股通",
  etf_primary: "ETF申赎",
  option: "期权",
  stock_pledge_repo: "股票质押",
  hk_local: "港股本地",
  margin: "融资融券",
};

let products = [];
let selected = null;
let meta = null;

const $ = (id) => document.getElementById(id);

async function loadData() {
  const status = $("loadStatus");
  status.textContent = "正在加载现货费率…";
  try {
    const res = await fetch("../data/spot_fees.json", { cache: "no-store" });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const payload = await res.json();
    meta = payload;
    products = Array.isArray(payload.products) ? payload.products : [];
    if (!products.length) throw new Error("spot_fees.json 无产品");
    status.textContent = `已加载 ${products.length} 个品种大类 · ${payload.as_of || ""}`;
    fillFilters();
    bindFilters();
    renderList();
    const share = readShareState();
    if (share.tier && getTier(share.tier)) spotTierId = share.tier;
    selected =
      (share.id && products.find((p) => p.id === share.id)) ||
      products[0];
    renderDetail();
    if (share.side && $("side")) $("side").value = share.side;
    if (share.amount != null && $("amount")) $("amount").value = String(share.amount);
    if (share.side || share.amount != null) runCalc();
    syncShare();
  } catch (e) {
    status.textContent = `加载失败：${e.message}`;
  }
}

function fillFilters() {
  const markets = [...new Set(products.map((p) => p.market))];
  $("filterMarket").innerHTML =
    `<option value="">全部市场</option>` +
    markets.map((m) => `<option value="${m}">${MARKET_LABEL[m] || m}</option>`).join("");

  const classes = [...new Set(products.map((p) => p.asset_class))];
  $("filterClass").innerHTML =
    `<option value="">全部类型</option>` +
    classes.map((c) => `<option value="${c}">${CLASS_LABEL[c] || c}</option>`).join("");

  if ($("filterPhase")) {
    $("filterPhase").innerHTML = `
      <option value="">全部分期</option>
      <option value="P0">P0 基础</option>
      <option value="P1">P1 申赎</option>
      <option value="P2">P2 期权/质押/港股本地</option>
      <option value="P3">P3 融资融券</option>`;
  }
}

function bindFilters() {
  for (const id of ["filterMarket", "filterClass", "filterQuery", "filterPhase", "filterFavOnly"]) {
    const el = $(id);
    if (!el || el.dataset.bound) continue;
    el.dataset.bound = "1";
    el.addEventListener("input", renderList);
    el.addEventListener("change", () => {
      if (id === "filterFavOnly") onlyFavorites = !!el.checked;
      renderList();
    });
  }
}

function productPhase(p) {
  return p.phase || "P0";
}

function filtered() {
  const m = $("filterMarket")?.value || "";
  const c = $("filterClass")?.value || "";
  const ph = $("filterPhase")?.value || "";
  const q = ($("filterQuery")?.value || "").trim().toLowerCase();
  return products.filter((p) => {
    if (onlyFavorites && !isFavorite(p.id, favorites)) return false;
    if (m && p.market !== m) return false;
    if (c && p.asset_class !== c) return false;
    if (ph && productPhase(p) !== ph) return false;
    if (!q) return true;
    const blob = `${p.name} ${p.code} ${(p.sample_symbols || []).join(" ")} ${productPhase(p)}`.toLowerCase();
    return blob.includes(q);
  });
}

function renderList() {
  const box = $("productList");
  const rows = filtered();
  if (!rows.length) {
    box.innerHTML = `<div class="loading">无匹配品种大类</div>`;
    return;
  }
  box.innerHTML = rows
    .map((p) => {
      const active = selected && selected.id === p.id ? " active" : "";
      const stale = isStaleAsOf(p.as_of || meta?.as_of);
      const fav = isFavorite(p.id, favorites);
      return `<button type="button" class="product${active}" data-id="${p.id}">
        <div>
          <strong>${p.name}</strong>
          <div class="meta">${MARKET_LABEL[p.market] || p.market} · ${CLASS_LABEL[p.asset_class] || p.asset_class}
            · ${productPhase(p)}
            · 截至 ${p.as_of || meta?.as_of || "—"}
            ${p.sample_symbols?.length ? ` · 例 ${p.sample_symbols.slice(0, 2).join("/")}` : ""}</div>
        </div>
        <span class="product-side">
          <span class="fav-btn ${fav ? "on" : ""}" data-fav="${p.id}" title="收藏">${fav ? "★" : "☆"}</span>
          <span class="tag">${qualityLabel(p.data_quality)}${stale ? "·旧" : ""}</span>
        </span>
      </button>`;
    })
    .join("");

  box.querySelectorAll(".product").forEach((btn) => {
    btn.addEventListener("click", (e) => {
      const star = e.target.closest("[data-fav]");
      if (star) {
        e.preventDefault();
        e.stopPropagation();
        favorites = toggleFavorite(star.getAttribute("data-fav"));
        renderList();
        return;
      }
      selected = products.find((p) => p.id === btn.dataset.id);
      renderList();
      renderDetail();
      syncShare();
    });
  });
}

function sideLabel(p, side) {
  return p.side_labels?.[side] || ({
    buy: "买入",
    sell: "卖出",
    create: "申购",
    redeem: "赎回",
  }[side] || side);
}

function feePreviewHtml(p) {
  if (p.pricing_mode === "contracts") {
    return (p.contract_fees || [])
      .map((f) => `<div class="cell"><span>${f.label}</span><b>${f.per_contract != null ? f.per_contract + "元/张" : "面值比例"}</b></div>`)
      .join("");
  }
  if (p.pricing_mode === "maintenance") {
    const r = p.margin_rule || {};
    return `
      <div class="cell"><span>提取线</span><b>${((r.extract_line || 3) * 100).toFixed(0)}%</b></div>
      <div class="cell"><span>警戒线(例)</span><b>${((r.warn_line || 1.5) * 100).toFixed(0)}%</b></div>
      <div class="cell"><span>平仓线(例)</span><b>${((r.close_line || 1.3) * 100).toFixed(0)}%</b></div>`;
  }
  if (p.pricing_mode === "margin") {
    const r = p.margin_rule || {};
    return `
      <div class="cell"><span>保证金下限</span><b>${pct(r.min_margin_ratio)}</b></div>
      <div class="cell"><span>年利率示例</span><b>${pct(r.default_annual_rate)}</b></div>`;
  }
  return (p.fees || [])
    .map((f) => {
      const st = f.status === "waived" ? "暂免" : f.status === "suspended" ? "暂不征" : (f.rate != null ? pct(f.rate) : (f.rate_on_face != null ? pct(f.rate_on_face) : "—"));
      return `<div class="cell"><span>${f.label}</span><b>${st}</b></div>`;
    })
    .join("");
}

function formFields(p) {
  const mode = p.pricing_mode || "amount";
  const isHk = p.currency === "HKD";
  const isRepo = p.asset_class === "repo";

  if (mode === "etf_primary") {
    return `
      <label>方向<select id="side">${p.sides.map((s) => `<option value="${s}">${sideLabel(p, s)}</option>`).join("")}</select></label>
      <label>份额市值（元）<input id="shareValue" type="number" min="0" step="any" value="1000000" /></label>
      <label>现金差额（元，可负）<input id="cashDiff" type="number" step="any" value="0" /></label>
      <label>代理佣金率<input id="commissionRate" type="number" min="0" step="any" value="${p.commission?.default_rate ?? 0.005}" /></label>`;
  }

  if (mode === "contracts") {
    return `
      <label>方向<select id="side">${p.sides.map((s) => `<option value="${s}">${sideLabel(p, s)}</option>`).join("")}</select></label>
      <label>张数<input id="contracts" type="number" min="1" step="1" value="10" /></label>
      <label>佣金（元/张）<input id="commissionPerContract" type="number" min="0" step="any" value="${p.commission?.default_per_contract ?? 2}" /></label>
      <label>行权过户面值（元，仅行权个股）<input id="faceValue" type="number" min="0" step="any" value="10000" /></label>
      <label class="check"><input id="includeMember" type="checkbox" />计入会员侧经手费</label>`;
  }

  if (mode === "pledge") {
    if (p.market === "SZSE") {
      return `
        <label>质押标的面值（元）<input id="faceValue" type="number" min="0" step="any" value="1000000" /></label>
        <input type="hidden" id="side" value="initial" />
        <input type="hidden" id="amount" value="0" />`;
    }
    return `
      <label>初始交易金额（元）<input id="amount" type="number" min="0" step="any" value="1000000" /></label>
      <input type="hidden" id="side" value="initial" />`;
  }

  if (mode === "margin") {
    const r = p.margin_rule || {};
    return `
      <input type="hidden" id="side" value="${p.sides[0]}" />
      <label>${r.type === "financing" ? "融资金额（元）" : "融券市值（元）"}
        <input id="amount" type="number" min="0" step="any" value="100000" /></label>
      <label>占用天数<input id="days" type="number" min="0" step="1" value="${r.default_days ?? 30}" /></label>
      <label>年利率/费率<input id="annualRate" type="number" min="0" step="any" value="${r.default_annual_rate ?? 0.0835}" /></label>
      <label>保证金比例<input id="marginRatio" type="number" min="0" step="any" value="${r.min_margin_ratio ?? 1}" /></label>
      <label>标的佣金率<input id="commissionRate" type="number" min="0" step="any" value="0.00025" /></label>
      <label class="check"><input id="includeMember" type="checkbox" />计入会员侧经手费/证管费</label>`;
  }

  if (mode === "maintenance") {
    const r = p.margin_rule || {};
    return `
      <input type="hidden" id="side" value="check" />
      <label>现金<input id="cash" type="number" step="any" value="50000" /></label>
      <label>信用账户证券市值<input id="securities" type="number" step="any" value="200000" /></label>
      <label>其他担保物<input id="otherCollateral" type="number" step="any" value="0" /></label>
      <label>融资买入金额<input id="financingDebt" type="number" step="any" value="100000" /></label>
      <label>融券卖出证券市值<input id="lendingMv" type="number" step="any" value="0" /></label>
      <label>利息及费用<input id="interestFees" type="number" step="any" value="500" /></label>
      <label>警戒线<input id="warnLine" type="number" step="any" value="${r.warn_line ?? 1.5}" /></label>
      <label>平仓线<input id="closeLine" type="number" step="any" value="${r.close_line ?? 1.3}" /></label>`;
  }

  const tier = getTier(spotTierId);
  const defaultR =
    tier.spot.r != null ? tier.spot.r : resolveCommissionRate(p, { tenor: p.tenors?.[0] });
  // amount mode
  return `
    <label>客户档<select id="clientTier">${tierOptionsHtml(spotTierId)}</select></label>
    <label>方向<select id="side">${p.sides.map((s) => `<option value="${s}">${sideLabel(p, s)}</option>`).join("")}</select></label>
    <label>${isHk ? "成交金额（港币）" : "成交金额（元）"}
      <input id="amount" type="number" min="0" step="any" value="100000" /></label>
    ${isRepo ? `<label>期限（天）<select id="tenor">${(p.tenors || [1]).map((t) => `<option value="${t}">${t}天</option>`).join("")}</select></label>` : ""}
    <label>佣金率（小数）
      <input id="commissionRate" type="number" min="0" step="any" value="${defaultR}" /></label>
    <label class="check"><input id="waiveMinFee" type="checkbox" ${tier.spot.waiveMin ? "checked" : ""} />免五（协议不执行起点）</label>
    <label class="check"><input id="includeMember" type="checkbox" />成本分解计入会员侧经手费/证管费</label>
    <label class="check"><input id="estFlow" type="checkbox" />估算会员流量费</label>
    <label>申报笔数<input id="orderCount" type="number" min="0" step="1" value="2" /></label>`;
}

function renderDetail() {
  const box = $("detail");
  const p = selected;
  if (!p) {
    box.innerHTML = `<div class="loading">选择左侧品种大类后开始模拟</div>`;
    return;
  }

  const cap = commissionCapRate(p, p.tenors?.[0]);
  const perCap = p.commission?.cap_per_contract;

  box.innerHTML = `
    <div class="detail-head">
      <div>
        <h3 style="margin:0 0 .35rem;font-family:var(--font-display)">${p.name}</h3>
        <div class="meta">${MARKET_LABEL[p.market] || p.market} · ${productPhase(p)} · ${p.id}</div>
      </div>
      <span class="tag">${qualityLabel(p.data_quality)}</span>
    </div>
    <div class="grid-fees">${feePreviewHtml(p)}
      ${p.commission?.default_rate != null ? `<div class="cell"><span>佣金默认</span><b>${pct(p.commission.default_rate)}</b></div>` : ""}
      ${cap != null ? `<div class="cell"><span>佣金上限</span><b>${pct(cap)}</b></div>` : ""}
      ${perCap != null ? `<div class="cell"><span>佣金上限</span><b>${perCap}元/张</b></div>` : ""}
    </div>
    <p class="note">${p.notes || meta?.disclaimer || ""}</p>
    ${p.evidence?.length ? `<p class="note evidence-links">证据：${p.evidence.map((u) => `<a href="${u}" target="_blank" rel="noopener">${u}</a>`).join("<br/>")}</p>` : ""}
    <div class="trade-form">${formFields(p)}
      <button type="button" class="btn" id="btnCalc">试算费用</button>
      <button type="button" class="btn ghost" id="btnShare">复制分享链接</button>
    </div>
    <div id="result" class="result"></div>
  `;

  $("tenor")?.addEventListener("change", () => {
    if ($("commissionRate") && spotTierId === "exchange") {
      $("commissionRate").value = resolveCommissionRate(p, { tenor: Number($("tenor").value) });
    }
    runCalc();
  });

  $("clientTier")?.addEventListener("change", () => {
    spotTierId = $("clientTier").value;
    const t = getTier(spotTierId);
    if ($("commissionRate")) {
      $("commissionRate").value = String(
        t.spot.r != null ? t.spot.r : resolveCommissionRate(p, { tenor: Number($("tenor")?.value) })
      );
    }
    if ($("waiveMinFee")) $("waiveMinFee").checked = !!t.spot.waiveMin;
    syncShare();
    runCalc();
  });

  box.querySelectorAll("input, select").forEach((el) => {
    if (el.id === "btnCalc" || el.id === "btnShare") return;
    el.addEventListener("change", () => {
      syncShare();
      runCalc();
    });
    el.addEventListener("input", () => {
      if (el.type === "number" || el.tagName === "SELECT") {
        window.clearTimeout(el._t);
        el._t = window.setTimeout(() => {
          syncShare();
          runCalc();
        }, 180);
      }
    });
  });
  $("btnCalc")?.addEventListener("click", runCalc);
  $("btnShare")?.addEventListener("click", async () => {
    syncShare();
    const url = shareUrlFromState({
      id: selected?.id,
      tier: spotTierId,
      side: $("side")?.value,
      amount: $("amount")?.value,
    });
    try {
      await navigator.clipboard.writeText(url);
      const out = $("result");
      if (out) {
        out.className = "result ok";
        out.textContent = `已复制分享链接：${url}`;
      }
    } catch {
      prompt("复制分享链接", url);
    }
  });
  runCalc();
}

function collectOpts(p) {
  const mode = p.pricing_mode || "amount";
  const base = {
    side: $("side")?.value || p.sides?.[0],
    includeMemberFees: $("includeMember")?.checked,
    orderCount: $("estFlow")?.checked ? Number($("orderCount")?.value || 0) : 0,
    flowFeePerOrder: meta?.flow_fee?.szse?.trade_order_cny ?? 0.1,
  };

  if (mode === "etf_primary") {
    return {
      ...base,
      shareValue: Number($("shareValue")?.value),
      cashDiff: Number($("cashDiff")?.value || 0),
      commissionRate: Number($("commissionRate")?.value),
    };
  }
  if (mode === "contracts") {
    return {
      ...base,
      contracts: Number($("contracts")?.value),
      commissionPerContract: Number($("commissionPerContract")?.value),
      faceValue: Number($("faceValue")?.value || 0),
    };
  }
  if (mode === "pledge") {
    return {
      ...base,
      amount: Number($("amount")?.value || 0),
      faceValue: Number($("faceValue")?.value || 0),
    };
  }
  if (mode === "margin") {
    return {
      ...base,
      amount: Number($("amount")?.value),
      days: Number($("days")?.value),
      annualRate: Number($("annualRate")?.value),
      marginRatio: Number($("marginRatio")?.value),
      commissionRate: Number($("commissionRate")?.value),
    };
  }
  if (mode === "maintenance") {
    return {
      ...base,
      cash: Number($("cash")?.value),
      securities: Number($("securities")?.value),
      otherCollateral: Number($("otherCollateral")?.value),
      financingDebt: Number($("financingDebt")?.value),
      lendingMv: Number($("lendingMv")?.value),
      interestFees: Number($("interestFees")?.value),
      warnLine: Number($("warnLine")?.value),
      closeLine: Number($("closeLine")?.value),
    };
  }
  return {
    ...base,
    amount: Number($("amount")?.value),
    commissionRate: Number($("commissionRate")?.value),
    waiveMinFee: !!$("waiveMinFee")?.checked,
    tenor: $("tenor") ? Number($("tenor").value) : undefined,
  };
}

function runCalc() {
  const p = selected;
  const out = $("result");
  if (!p || !out) return;

  const res = calcSpotTrade(p, collectOpts(p), products);
  if (!res.ok) {
    out.innerHTML = `<p class="note" style="color:var(--danger)">${res.reason}</p>`;
    out.className = "result bad";
    return;
  }
  out.className = "result ok";

  if (res.maintenance) {
    const m = res.maintenance;
    out.innerHTML = `
      <div class="result-sum">
        <div><span>维保比例</span><b>${(m.ratio * 100).toFixed(2)}%</b></div>
        <div><span>状态</span><b style="color:var(--${m.tone === "bad" ? "danger" : m.tone === "warn" ? "warn" : "ok"})">${m.status}</b></div>
        <div><span>参考线</span><b>提取${(m.extract * 100).toFixed(0)}% / 警戒${(m.warn * 100).toFixed(0)}% / 平仓${(m.close * 100).toFixed(0)}%</b></div>
      </div>
      <p class="note">${res.currencyNote || ""}</p>`;
    return;
  }

  const rows = res.lines
    .map((l) => {
      const tone = l.waived || l.infoOnly ? "var(--muted)" : l.who === "member" ? "var(--warn)" : "var(--text)";
      const amt = l.isPercentDisplay ? `${Number(l.amount).toFixed(2)}%` : money(l.amount);
      return `<tr>
        <td>${l.label}${l.who === "member" ? " <small style='color:var(--muted)'>会员</small>" : ""}${l.infoOnly ? " <small style='color:var(--muted)'>示意</small>" : ""}</td>
        <td style="color:${tone}">${amt}</td>
        <td class="meta">${l.detail || ""}</td>
      </tr>`;
    })
    .join("");

  out.innerHTML = `
    <div class="result-sum">
      <div><span>投资者侧合计</span><b>${money(res.investorTotal)}</b></div>
      <div><span>会员侧合计</span><b>${money(res.memberTotal)}</b></div>
      <div><span>${res.includeMemberFees ? "对照总成本" : "客户账单口径"}</span><b>${money(res.clientBill)}</b></div>
    </div>
    <div class="table-wrap"><table>
      <thead><tr><th>项目</th><th>金额</th><th>说明</th></tr></thead>
      <tbody>${rows}</tbody>
    </table></div>
    ${res.currencyNote ? `<p class="note">${res.currencyNote}</p>` : ""}
    <p class="note">默认客户账单不含会员流量费；经手费是否已含在佣金中取决于券商约定。</p>
  `;
}

renderExampleStrip(SPOT_EXAMPLES);
loadData();
