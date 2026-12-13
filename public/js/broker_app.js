import {
  calcFuturesFee,
  calcSpotTrade,
  compareFuturesTiers,
  compareSpotTiers,
  money,
  rateLabel,
} from "./broker_engine.js?v=20261213b1";
import { initTheme } from "./theme.js?v=20261213t6";
import { BROKER_EXAMPLES, renderExampleStrip } from "./examples.js?v=20261213e1";

initTheme();
renderExampleStrip(BROKER_EXAMPLES);

const $ = (id) => document.getElementById(id);

let data = null;
let selectedBroker = null;

const TYPE_LABEL = { securities: "证券", futures: "期货" };

function esc(s) {
  return String(s ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
}

function modelLabel(id) {
  return data?.model_labels?.[id] || id || "—";
}

function evidenceHtml(list) {
  if (!Array.isArray(list) || !list.length) return "";
  return `<div class="evidence">${list
    .map((e) => {
      if (/^https?:\/\//i.test(e)) {
        let host = e;
        try {
          host = new URL(e).hostname.replace(/^www\./, "");
        } catch (_) {}
        return `<a href="${esc(e)}" target="_blank" rel="noopener">${esc(host)}</a>`;
      }
      return `<span class="evidence-plain">${esc(e)}</span>`;
    })
    .join("")}</div>`;
}

async function loadData() {
  const status = $("loadStatus");
  status.textContent = "加载中…";
  try {
    const res = await fetch("../data/brokers_fee_models.json", { cache: "no-store" });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    data = await res.json();
    const n = data.brokers?.length || 0;
    status.textContent = `${n} 家 · ${data.as_of || ""}`;
    renderTierCards();
    bindCalc();
    fillBrokerFilters();
    renderBrokerList();
    if (data.brokers?.[0]) {
      selectedBroker = data.brokers[0];
      renderBrokerDetail();
    }
    renderCompare();
  } catch (e) {
    status.textContent = `加载失败：${e.message}`;
  }
}

function renderTierCards() {
  const root = $("tierCards");
  const tiers = data.client_tiers?.tiers || [];
  root.innerHTML = tiers
    .map(
      (t) => `
    <article class="tier-card" data-tier="${esc(t.id)}">
      <div class="tier-card-h">
        <h3>${esc(t.name)}</h3>
        <span class="tag">${esc(t.badge)}</span>
      </div>
      <p>${esc(t.summary)}</p>
      <ul class="tier-meta">
        <li>现货示例 <b>${esc(t.spot_r_label || rateLabel(t.spot_r))}</b>${t.spot_waive_min_fee ? " · 免五" : " · 起点 " + (t.spot_min_fee ?? 5) + " 元"}</li>
        <li>期货示例 <b>${Number(t.futures_addon) > 0 ? "加收 " + t.futures_addon + " 元" : (t.futures_multiple ?? "—") + " 倍"}</b></li>
        <li>交返 <b>${t.program_trading_excluded ? "程序化或排除" : Number(t.futures_rebate_share) > 0 ? "可谈分成" : "通常无"}</b></li>
      </ul>
      ${evidenceHtml(t.evidence)}
    </article>`
    )
    .join("");
}

function bindCalc() {
  ["spotAmount", "spotSide", "futExchange", "futRebate", "customR", "customWaive", "customN", "customAddon", "customProgram"].forEach(
    (id) => {
      const el = $(id);
      if (el) el.addEventListener("input", renderCompare);
      if (el) el.addEventListener("change", renderCompare);
    }
  );
  $("btnApplyRetail")?.addEventListener("click", () => applyTier("retail"));
  $("btnApplyQuant")?.addEventListener("click", () => applyTier("quant_pb"));
  $("btnApplyInst")?.addEventListener("click", () => applyTier("institution"));
}

function findTier(id) {
  return (data.client_tiers?.tiers || []).find((t) => t.id === id);
}

function applyTier(id) {
  const t = findTier(id);
  if (!t) return;
  $("customR").value = String(t.spot_r);
  $("customWaive").checked = !!t.spot_waive_min_fee;
  $("customN").value = String(t.futures_multiple ?? 1);
  $("customAddon").value = String(t.futures_addon ?? 0);
  $("customProgram").checked = !!t.program_trading_excluded;
  renderCompare();
}

function renderCompare() {
  if (!data) return;
  const amount = Number($("spotAmount")?.value) || 10000;
  const side = $("spotSide")?.value || "buy";
  const fEx = Number($("futExchange")?.value) || 10;
  const reb = Number($("futRebate")?.value) || 0;
  const tiers = data.client_tiers?.tiers || [];

  const spotRows = compareSpotTiers(tiers, amount, side);
  $("spotCompare").innerHTML = `
    <div class="table-wrap"><table>
      <thead><tr><th>客户档</th><th>佣金</th><th>有效费率</th><th>规费</th><th>合计</th></tr></thead>
      <tbody>
        ${spotRows
          .map(({ tier, result }) => {
            const fees = result.stamp + result.transfer;
            return `<tr>
              <td><b>${esc(tier.name)}</b><br /><span class="meta">${esc(tier.spot_r_label || "")}${tier.spot_waive_min_fee ? " · 免五" : ""}</span></td>
              <td>${money(result.commission)}${result.hit_min ? ' <span class="tag">起点</span>' : ""}</td>
              <td>${rateLabel(result.effective_r)}</td>
              <td>${money(fees)}</td>
              <td><b>${money(result.total)}</b></td>
            </tr>`;
          })
          .join("")}
      </tbody>
    </table></div>
    <p class="note">规费（印花税/过户费）各档相同；差异只在佣金与是否免五。证券侧禁止向投资者返佣。</p>`;

  const futRows = compareFuturesTiers(tiers, fEx, reb);
  $("futCompare").innerHTML = `
    <div class="table-wrap"><table>
      <thead><tr><th>客户档</th><th>毛手续费</th><th>交返让利</th><th>净成本</th><th>隐含倍数</th></tr></thead>
      <tbody>
        ${futRows
          .map(({ tier, result }) => {
            const excl = result.program_excluded
              ? ' <span class="tag">程序化排除</span>'
              : "";
            return `<tr>
              <td><b>${esc(tier.name)}</b>${excl}</td>
              <td>${money(result.gross)}</td>
              <td>${money(result.rebate)}</td>
              <td><b>${money(result.net)}</b></td>
              <td>${result.implied_multiple != null ? result.implied_multiple.toFixed(2) + "×" : "—"}</td>
            </tr>`;
          })
          .join("")}
      </tbody>
    </table></div>
    <p class="note">交返是交易所对会员减收后再传导；填「交易所减收额」才能看到分成效果。特定程序化报备客户可能被排除。</p>`;

  // custom what-if
  const r = Number($("customR")?.value) || 0;
  const waive = !!$("customWaive")?.checked;
  const n = Number($("customN")?.value) || 1;
  const add = Number($("customAddon")?.value) || 0;
  const prog = !!$("customProgram")?.checked;
  const spot = calcSpotTrade({ amount, side, r, minFee: 5, waiveMin: waive });
  const mode = add > 0 ? "addon" : "multiple";
  const fut = calcFuturesFee({
    fExchange: fEx,
    mode,
    multiple: n,
    addon: add,
    rebateShare: prog ? 0 : 0.5,
    programExcluded: prog,
    exchangeRebatePerLot: reb,
  });
  $("customResult").innerHTML = `
    <div class="result-sum">
      <div><span>自定现货合计</span><b>${money(spot.total)}</b></div>
      <div><span>有效佣金费率</span><b>${rateLabel(spot.effective_r)}</b></div>
      <div><span>自定期货净成本</span><b>${money(fut.net)}</b></div>
    </div>
    <p class="meta" style="color:var(--muted);font-size:0.85rem;margin:0">
      佣金 ${money(spot.commission)}${spot.hit_min ? "（起点）" : ""} ·
      期货毛 ${money(fut.gross)}${fut.rebate ? " − 交返 " + money(fut.rebate) : ""}${prog ? " · 程序化排除交返" : ""}
    </p>`;
}

function fillBrokerFilters() {
  const sel = $("filterType");
  sel.innerHTML = `<option value="">全部类型</option>
    <option value="securities">证券</option>
    <option value="futures">期货</option>`;
  sel.addEventListener("change", renderBrokerList);
  $("filterQuery").addEventListener("input", renderBrokerList);
}

function filteredBrokers() {
  const type = $("filterType")?.value || "";
  const q = ($("filterQuery")?.value || "").trim().toLowerCase();
  return (data.brokers || []).filter((b) => {
    if (type && b.type !== type) return false;
    if (!q) return true;
    return (
      b.name.toLowerCase().includes(q) ||
      b.id.toLowerCase().includes(q) ||
      (b.model || "").toLowerCase().includes(q)
    );
  });
}

function renderBrokerList() {
  const list = $("brokerList");
  const items = filteredBrokers();
  if (!items.length) {
    list.innerHTML = `<div class="loading">无匹配券商</div>`;
    return;
  }
  list.innerHTML = items
    .map(
      (b) => `
    <button type="button" class="product ${selectedBroker?.id === b.id ? "active" : ""}" data-id="${esc(b.id)}">
      <div>
        <strong>${esc(b.name)}</strong>
        <span>${esc(modelLabel(b.model))}</span>
      </div>
      <span class="tag">${esc(TYPE_LABEL[b.type] || b.type)}</span>
    </button>`
    )
    .join("");
  list.querySelectorAll(".product").forEach((btn) => {
    btn.addEventListener("click", () => {
      selectedBroker = (data.brokers || []).find((x) => x.id === btn.dataset.id);
      renderBrokerList();
      renderBrokerDetail();
    });
  });
}

function renderBrokerDetail() {
  const root = $("brokerDetail");
  const b = selectedBroker;
  if (!b) {
    root.innerHTML = `<div class="loading">选择左侧券商</div>`;
    return;
  }
  const spot = b.spot || {};
  const fut = b.futures || {};
  const formula =
    b.type === "securities"
      ? data.formulas?.spot_a_share
      : data.formulas?.[
          b.model === "multiple"
            ? "futures_multiple"
            : b.model === "absolute_schedule"
              ? "futures_schedule"
              : "futures_addon"
        ];

  let body = "";
  if (b.type === "securities") {
    body = `
      <div class="grid-fees">
        <div class="cell"><span>公示佣金上限</span><b>${spot.a_share_commission_cap != null ? rateLabel(spot.a_share_commission_cap) + "（" + (spot.a_share_commission_cap * 100).toFixed(1) + "%）" : "—"}</b></div>
        <div class="cell"><span>起点</span><b>${spot.min_fee != null ? spot.min_fee + " 元" : "—"}</b></div>
        <div class="cell"><span>佣金是否含规费</span><b>${spot.commission_includes?.length ? "含 " + spot.commission_includes.join(" / ") : "见公示"}</b></div>
        <div class="cell"><span>沪市过户费</span><b>${spot.sse_transfer_fee_separate ? "常单独列" : "按交割单"}</b></div>
      </div>
      <p class="note" style="margin-top:0.9rem">上限不是你的账户费率。账户 r 用 APP/交割单；量化大客户常谈万 1–万 1.5，与公示上限无关。</p>`;
  } else {
    const bits = [];
    if (fut.default_trade_multiple != null) bits.push(`默认交易 ${fut.default_trade_multiple} 倍`);
    if (fut.typical_implied_multiple_speculation != null)
      bits.push(`投机隐含约 ${fut.typical_implied_multiple_speculation} 倍`);
    if (fut.example_add_al_cny != null) bits.push(`示例加收（铝）${fut.example_add_al_cny} 元`);
    if (fut.negotiable_addon) bits.push("加收可议");
    if (fut.hedge_often_half_of_speculation) bits.push("套保常约为投机一半");
    if (fut.account_modes) bits.push("模式：" + fut.account_modes.join(" / "));
    body = `
      <div class="grid-fees">
        <div class="cell"><span>加价语言</span><b>${esc(modelLabel(b.model))}</b></div>
        <div class="cell"><span>要点</span><b>${esc(bits.join("；") || "见验算说明")}</b></div>
      </div>
      <p class="note" style="margin-top:0.9rem">产业/机构可谈更低加收与交返；特定程序化报备客户可能不参与减收。</p>`;
  }

  root.innerHTML = `
    <div class="detail-head">
      <div>
        <h3 style="margin:0 0 0.35rem;font-family:var(--font-display)">${esc(b.name)}</h3>
        <p style="margin:0;color:var(--muted);font-size:0.88rem">${esc(TYPE_LABEL[b.type])} · ${esc(modelLabel(b.model))} · ${esc(b.id)}</p>
      </div>
      <span class="tag">${esc(TYPE_LABEL[b.type])}</span>
    </div>
    ${body}
    <div class="rule-card" style="margin-top:1rem;box-shadow:none">
      <h3 style="font-size:1rem">验算公式</h3>
      <p style="margin:0.35rem 0;font-family:var(--font-mono);font-size:0.85rem;color:var(--accent)">${esc(
        formula?.buy || formula?.sell || formula?.expr || "—"
      )}</p>
      ${formula?.warn ? `<p class="note">${esc(formula.warn)}</p>` : ""}
      <p style="margin:0.5rem 0 0;color:var(--muted);font-size:0.88rem"><b>核对：</b>${esc(b.verify || "")}</p>
    </div>
    <div style="margin-top:0.85rem">
      <span style="color:var(--muted);font-size:0.8rem">证据</span>
      ${evidenceHtml(b.evidence)}
    </div>`;
}

loadData();
