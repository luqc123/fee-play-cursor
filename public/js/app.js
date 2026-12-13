import {
  applyFuturesMarkup,
  applyTrade,
  canTrade,
  emptyState,
  formatFee,
  qualityLabel,
  qualityTone,
} from "./engine.js?v=20261213d3";
import {
  formatFreshness,
  isStaleAsOf,
  loadFreshnessFile,
  maxAsOf,
  normalizeAsOf,
} from "./freshness.js?v=20261213f2";
import { getTier, tierOptionsHtml } from "./client_tier.js?v=20261213c1";
import {
  readShareState,
  shareUrlFromState,
  writeShareState,
} from "./share_state.js?v=20261213s1";
import { FUTURES_EXAMPLES, renderExampleStrip } from "./examples.js?v=20261213e1";
import {
  isFavorite,
  loadFavorites,
  toggleFavorite,
} from "./favorites.js?v=20261213fav1";

let clientTierId = "exchange";
let markupN = 1;
let markupAdd = 0;
let onlyFavorites = false;
let favorites = loadFavorites();

function syncShare() {
  writeShareState({
    ex: selected?.exchange || "",
    code: selected?.product_code || "",
    type: selected?.instrument_type || "",
    tier: clientTierId === "exchange" ? "" : clientTierId,
    n: markupN === 1 ? "" : markupN,
    add: markupAdd === 0 ? "" : markupAdd,
    id: "",
    side: "",
    amount: "",
  });
}

const EX_LABEL = {
  CFFEX: "中金所",
  CZCE: "郑商所",
  DCE: "大商所",
  SHFE: "上期所",
  INE: "上期能源",
  GFEX: "广期所",
};

const stateByProduct = new Map();
let products = [];
let selected = null;

const $ = (id) => document.getElementById(id);

function normalizeProducts(payload) {
  const rows = Array.isArray(payload)
    ? payload
    : Array.isArray(payload?.items)
      ? payload.items
      : Array.isArray(payload?.products)
        ? payload.products
        : [];
  return rows
    .filter((p) => p && p.exchange && p.product_code)
    .map((p) => {
      const name = String(p.product_name || "");
      let instrument_type = p.instrument_type || "futures";
      // 重建脚本有时把期权系列误标成 futures，按名称纠正
      if (/期权/.test(name) || instrument_type === "option") {
        instrument_type = "options";
      }
      const id = p.id || `${p.exchange}:${p.product_code}:${instrument_type}`;
      return {
        ...p,
        id,
        instrument_type,
        ref_symbol: p.ref_symbol || p.benchmark_contract || p.product_code,
        tradable: p.tradable !== false,
        dce_intraday_rule:
          p.dce_intraday_rule ||
          p.dce_intraday_open_charged_as_close_today ||
          (p.exchange === "DCE" && instrument_type === "futures"),
      };
    });
}

async function loadData() {
  const status = $("loadStatus");
  status.textContent = "正在加载手续费与交易参数…";
  try {
    const res = await fetch("../data/fees.json", { cache: "no-store" });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const payload = await res.json();
    products = normalizeProducts(payload);
    if (!products.length) throw new Error("fees.json 无可用品种（需要数组或 items 字段）");
    const freshFile = await loadFreshnessFile();
    const generatedOn = freshFile?.generated_on || payload.generated_on || null;
    const maxDay = freshFile?.max_as_of || maxAsOf(products);
    const stale =
      freshFile?.stale ??
      (maxDay
        ? (Date.now() - Date.parse(maxDay + "T00:00:00")) / 86400000 > 14
        : false);
    status.textContent = formatFreshness({
      generatedOn,
      maxAsOf: maxDay,
      count: products.length,
      stale,
    });
    status.title = stale
      ? "部分交易所参数可能超过两周，可用 Actions「Refresh fee data」手动刷新"
      : "数据来自仓库 curated fees.json";
    if (stale) status.classList.add("status-stale");
    else status.classList.remove("status-stale");
    fillFilters();
    const share = readShareState();
    if (share.tier && getTier(share.tier)) {
      clientTierId = share.tier;
      markupN = share.n != null ? share.n : getTier(share.tier).futures.multiple;
      markupAdd = share.add != null ? share.add : getTier(share.tier).futures.addon;
    } else if (share.n != null || share.add != null) {
      if (share.n != null) markupN = share.n;
      if (share.add != null) markupAdd = share.add;
    }
    let boot = null;
    if (share.code) {
      boot = products.find(
        (p) =>
          String(p.product_code).toLowerCase() === String(share.code).toLowerCase() &&
          (!share.ex || p.exchange === share.ex) &&
          (!share.type || p.instrument_type === share.type)
      );
    }
    renderList();
    if (boot) selectProduct(boot.id);
    else syncShare();
  } catch (e) {
    status.textContent = `加载失败：${e.message}。请用本地 HTTP 服务打开（python -m http.server）。`;
  }
}

function formatNotes(p) {
  const notes = Array.isArray(p.notes) ? p.notes.join("；") : p.notes;
  if (notes) return notes;
  if (p.close_today_charge_ratio != null) {
    return `平今相对开仓收取比例 ${p.close_today_charge_ratio}；手续费为交易所口径估算，不含公司加收与交返。`;
  }
  if (p.close_today_rate_pct != null) {
    return `平今仓收取率 ${p.close_today_rate_pct}%；手续费为交易所口径估算，不含公司加收与交返。`;
  }
  return "手续费为交易所口径估算；期货公司加收与交返未自动计入。";
}

function fillFilters() {
  const ex = $("filterExchange");
  const exchanges = [...new Set(products.map((p) => p.exchange).filter(Boolean))].sort();
  ex.innerHTML = `<option value="">全部交易所</option>` +
    exchanges.map((c) => `<option value="${c}">${EX_LABEL[c] || c}</option>`).join("");
}

function filtered() {
  const ex = $("filterExchange").value;
  const typ = $("filterType").value;
  const q = ($("filterQuery").value || "").trim().toLowerCase();
  return products.filter((p) => {
    if (onlyFavorites && !isFavorite(p.id, favorites)) return false;
    if (ex && p.exchange !== ex) return false;
    if (typ && p.instrument_type !== typ) return false;
    if (!q) return true;
    return (
      String(p.product_code).toLowerCase().includes(q) ||
      String(p.product_name).toLowerCase().includes(q) ||
      String(p.ref_symbol || "").toLowerCase().includes(q)
    );
  });
}

function renderList() {
  const list = $("productList");
  const rows = filtered();
  if (!rows.length) {
    list.innerHTML = `<div class="loading">没有匹配品种</div>`;
    return;
  }
  list.innerHTML = rows
    .map((p) => {
      const active = selected && selected.id === p.id ? "active" : "";
      const q = qualityLabel(p.data_quality);
      const badgeClass = qualityTone(p.data_quality);
      const asOf = normalizeAsOf(p.as_of) || p.as_of || "—";
      const stale = isStaleAsOf(p.as_of);
      const fav = isFavorite(p.id, favorites);
      return `<button class="product ${active}" data-id="${p.id}">
        <div>
          <strong>${p.product_name}</strong>
          <div class="meta">${EX_LABEL[p.exchange] || p.exchange} · ${p.product_code} · ${p.instrument_type === "options" ? "期权" : "期货"} · 截至 ${asOf}${stale ? " · 偏旧" : ""}</div>
        </div>
        <span class="product-side">
          <span class="fav-btn ${fav ? "on" : ""}" data-fav="${p.id}" title="收藏">${fav ? "★" : "☆"}</span>
          <span class="badge ${badgeClass}">${q}${stale ? "·旧" : ""}</span>
        </span>
      </button>`;
    })
    .join("");
}

function getState(id) {
  if (!stateByProduct.has(id)) stateByProduct.set(id, emptyState());
  return stateByProduct.get(id);
}

function selectProduct(id) {
  selected = products.find((p) => p.id === id) || null;
  renderList();
  renderDetail();
  syncShare();
}

function renderDetail() {
  const box = $("detail");
  if (!selected) {
    box.innerHTML = `<div class="loading">选择左侧品种后开始模拟</div>`;
    return;
  }
  const p = selected;
  const st = getState(p.id);
  const openCheck = canTrade(p, "buy_open", st.positions);

  box.innerHTML = `
    <div class="kv">
      <div class="cell"><span>交易所 / 品种</span><b>${EX_LABEL[p.exchange] || p.exchange} ${p.product_code}</b></div>
      <div class="cell"><span>类型 / 乘数</span><b>${p.instrument_type === "options" ? "期权" : "期货"} / ${p.multiplier ?? "—"}</b></div>
      <div class="cell"><span>数据质量</span><b>${qualityLabel(p.data_quality)}${isStaleAsOf(p.as_of) ? " · 参数偏旧" : ""}</b></div>
      <div class="cell"><span>参数截至</span><b>${normalizeAsOf(p.as_of) || p.as_of || "—"}</b></div>
      <div class="cell"><span>开仓手续费</span><b>${formatFee(p.fee_open)}</b></div>
      <div class="cell"><span>平仓手续费</span><b>${formatFee(p.fee_close)}</b></div>
      <div class="cell"><span>平今手续费</span><b>${formatFee(p.fee_close_today)}</b></div>
      <div class="cell"><span>${p.fee_open_intraday ? "日内开仓" : "保证金(多)"}</span><b>${p.fee_open_intraday ? formatFee(p.fee_open_intraday) : (p.margin_long != null ? (p.margin_long * 100).toFixed(2) + "%" : "—")}</b></div>
    </div>
    <p class="note">${formatNotes(p)}</p>
    <div class="evidence">${(p.source_urls || []).slice(0, 4).map((u) => {
      let host = u;
      try { host = new URL(u).hostname.replace(/^www\\./, ""); } catch (_) {}
      return `<a href="${u}" target="_blank" rel="noopener">${host}</a>`;
    }).join("") || '<span class="evidence-plain">暂无源链接</span>'}</div>
    <div class="trade-form">
      <label>客户档
        <select id="clientTier">${tierOptionsHtml(clientTierId)}</select>
      </label>
      <label>期货倍数 N<input id="markupN" type="number" min="1" step="0.1" value="${markupN}" /></label>
      <label>或加收（元）<input id="markupAdd" type="number" min="0" step="0.1" value="${markupAdd}" /></label>
      <label>价格<input id="price" type="number" step="any" value="${guessPrice(p)}" /></label>
      <label>手数<input id="lots" type="number" min="1" step="1" value="1" /></label>
      <label>可交易性<input value="${openCheck.ok ? "可交易(模拟)" : openCheck.reason}" disabled /></label>
    </div>
    <div class="actions">
      <button class="btn" data-act="buy_open">买开</button>
      <button class="btn danger" data-act="sell_open">卖开</button>
      <button class="btn ghost" data-act="sell_close">卖平</button>
      <button class="btn ghost" data-act="buy_close">买平</button>
      <button class="btn ghost" type="button" id="btnShare">复制分享链接</button>
    </div>
    <div id="tradeResult" class="result">等待下单…</div>
    <div class="positions">
      <div class="pos"><span>多头 <b class="side-long">${st.positions.long}</b>（今 ${st.positions.todayLong}）</span><span>累计手续费 <b>${st.feesPaid.toFixed(2)}</b></span></div>
      <div class="pos"><span>空头 <b class="side-short">${st.positions.short}</b>（今 ${st.positions.todayShort}）</span>
        <button class="btn ghost" id="resetPos" style="padding:0.35rem 0.7rem;font-size:0.8rem">重置持仓</button>
      </div>
    </div>
    <div class="ledger">${(st.ledger || []).map((x) => `<div>${x.ts} ${x.action} ${x.lots}手 @${x.price} 费${x.fee.toFixed(2)} — ${x.details}</div>`).join("") || "<div>暂无成交记录</div>"}</div>
  `;

  box.querySelectorAll("[data-act]").forEach((btn) => {
    btn.addEventListener("click", () => doTrade(btn.getAttribute("data-act")));
  });
  $("clientTier")?.addEventListener("change", () => {
    clientTierId = $("clientTier").value;
    const t = getTier(clientTierId);
    markupN = t.futures.multiple;
    markupAdd = t.futures.addon;
    if ($("markupN")) $("markupN").value = String(markupN);
    if ($("markupAdd")) $("markupAdd").value = String(markupAdd);
    syncShare();
  });
  $("markupN")?.addEventListener("change", () => {
    markupN = Number($("markupN").value) || 1;
    syncShare();
  });
  $("markupAdd")?.addEventListener("change", () => {
    markupAdd = Number($("markupAdd").value) || 0;
    syncShare();
  });
  $("btnShare")?.addEventListener("click", async () => {
    syncShare();
    const url = shareUrlFromState({
      ex: selected?.exchange,
      code: selected?.product_code,
      type: selected?.instrument_type,
      tier: clientTierId,
      n: markupN,
      add: markupAdd,
    });
    try {
      await navigator.clipboard.writeText(url);
      const el = $("tradeResult");
      if (el) {
        el.className = "result ok";
        el.textContent = `已复制分享链接：${url}`;
      }
    } catch {
      prompt("复制分享链接", url);
    }
  });
  $("resetPos")?.addEventListener("click", () => {
    stateByProduct.set(p.id, emptyState());
    renderDetail();
  });
}

function currentMarkup() {
  const add = Number($("markupAdd")?.value ?? markupAdd) || 0;
  const n = Number($("markupN")?.value ?? markupN) || 1;
  markupAdd = add;
  markupN = n;
  if (add > 0) return { mode: "addon", addon: add, multiple: 1 };
  return { mode: "multiple", multiple: n, addon: 0 };
}

function guessPrice(p) {
  // rough placeholders for demo UX
  const map = {
    IF: 4000, IH: 2800, IC: 6000, IM: 6500, T: 108, TF: 105, TS: 101, TL: 110,
    AP: 6500, CF: 15500, MA: 2500, SA: 1400, FG: 1200, SR: 6200, TA: 5200, RM: 2500,
    m: 3000, i: 800, j: 1800, jm: 1200, p: 8000, y: 8000, lh: 14000, rb: 3200, cu: 78000,
    au: 620, ag: 7800, sc: 520, si: 10000, lc: 80000, ps: 40000,
  };
  return map[p.product_code] || map[String(p.product_code).toLowerCase()] || 3000;
}

function doTrade(action) {
  if (!selected) return;
  const price = Number($("price").value);
  const lots = Number($("lots").value);
  const prev = getState(selected.id);
  const result = applyTrade(selected, action, price, lots, prev);
  const el = $("tradeResult");
  if (!result.ok) {
    el.className = "result bad";
    el.textContent = result.message;
    return;
  }
  stateByProduct.set(selected.id, result.state);
  const marked = applyFuturesMarkup(result.fee, currentMarkup());
  let msg = result.message;
  if (marked.markupAmount > 1e-9) {
    msg += `\n客户应付(含加价) ${marked.customer.toFixed(2)} 元（加价 ${marked.markupAmount.toFixed(2)}；模式 ${marked.mode}${marked.multiple ? " N=" + marked.multiple : ""}）`;
  } else {
    msg += `\n客户应付 = 交易所口径 ${marked.customer.toFixed(2)} 元（未加价）`;
  }
  el.className = "result ok";
  el.textContent = msg;
  renderDetail();
  const el2 = $("tradeResult");
  if (el2) {
    el2.className = "result ok";
    el2.textContent = msg;
  }
}

function bind() {
  $("filterExchange").addEventListener("change", renderList);
  $("filterType").addEventListener("change", renderList);
  $("filterQuery").addEventListener("input", renderList);
  $("filterFavOnly")?.addEventListener("change", () => {
    onlyFavorites = !!$("filterFavOnly").checked;
    renderList();
  });
  $("productList").addEventListener("click", (e) => {
    const star = e.target.closest("[data-fav]");
    if (star) {
      e.preventDefault();
      e.stopPropagation();
      favorites = toggleFavorite(star.getAttribute("data-fav"));
      renderList();
      return;
    }
    const btn = e.target.closest(".product");
    if (!btn) return;
    selectProduct(btn.dataset.id);
  });
}

renderExampleStrip(FUTURES_EXAMPLES);
bind();
loadData();
