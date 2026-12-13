import { bindDeclarationFeeUI } from "./declaration_fee.js";

const EX_LABEL = {
  CFFEX: "中金所",
  CZCE: "郑商所",
  DCE: "大商所",
  SHFE: "上期所",
  GFEX: "广期所",
};

function links(urls = []) {
  return (urls || [])
    .map((u, i) => `<a href="${u}" target="_blank" rel="noopener">证据 ${i + 1}</a>`)
    .join("");
}

function list(items = []) {
  return `<ul>${items.map((x) => `<li>${x}</li>`).join("")}</ul>`;
}

async function main() {
  const root = document.getElementById("rulesRoot");
  try {
    const res = await fetch("../research/fee_rules.json", { cache: "no-store" });
    const data = await res.json();
    const q = data.quant_cost_model || {};
    const rebate = data.fee_rebate || {};
    const decl = data.declaration_fee || {};
    const comparison = data.comparison || [];

    const rows = comparison
      .map((ex) => `<tr>
        <td><b>${EX_LABEL[ex.exchange] || ex.exchange}</b></td>
        <td>${ex.fee_units || ""}</td>
        <td>${ex.close_today || ""}</td>
        <td>${ex.rebate || ""}</td>
        <td><b>${ex.message_fee_name || "申报费"}</b>：${ex.message_fee_highlight || ""}</td>
      </tr>`)
      .join("");

    const cards = comparison
      .map((ex, i) => `<article class="rule-card" style="animation-delay:${i * 0.05}s">
        <h3>${EX_LABEL[ex.exchange] || ex.exchange} · ${ex.name || ""}</h3>
        <ul>
          <li><b>手续费</b>：${ex.fee_units}</li>
          <li><b>平今</b>：${ex.close_today}</li>
          <li><b>交返/减收</b>：${ex.rebate}</li>
          <li><b>申报费</b>（官网不叫流量费）：${ex.message_fee_highlight}</li>
        </ul>
        <div class="evidence">${links(ex.evidence_urls)}</div>
      </article>`)
      .join("");

    const closeExamples = (data.close_today_examples || [])
      .map((x) => `<li>${x.exchange} ${x.effective} ${x.contract || x.product || (x.products || []).join("、")}：平今 ${x.close_today}${x.open ? `（开仓 ${x.open}）` : ""}</li>`)
      .join("");

    root.innerHTML = `
      <article class="rule-card">
        <h3>量化成本公式</h3>
        <p>${data.payment_chain?.statement || ""}</p>
        <p><code>${q.formula || ""}</code></p>
        ${list([
          `交易手续费：${q.broker_trade_fee || ""}`,
          `公司加收：${q.broker_markup || ""}`,
          `返还为零的情形：${(q.rebate_received_is_zero_when || []).join("；")}`,
          q.do_not_use_member_reduction_as_client_rebate || "",
          `股指日内来回：${q.intraday_round_turn_trade_fee?.equity_index || ""}`,
          `国债日内来回：${q.intraday_round_turn_trade_fee?.treasury || ""}`,
          `期权注意：${q.options_versus_futures?.options_sensitive_to || ""}；大商所期权 ${q.options_versus_futures?.dce_options_special || ""}`,
        ].filter(Boolean))}
        <div class="table-wrap">
          <table>
            <thead>
              <tr><th>交易所</th><th>手续费</th><th>平今</th><th>交返/减收</th><th>申报费</th></tr>
            </thead>
            <tbody>${rows}</tbody>
          </table>
        </div>
        <div class="evidence">${links(q.evidence_urls)}</div>
      </article>

      <article class="rule-card">
        <h3>交返（手续费减收）</h3>
        <p>${rebate.who_pays_whom || ""}</p>
        <p><b>高频禁返</b>：${rebate.hft_prohibition?.rule || ""}（结算规则自 ${rebate.hft_prohibition?.in_settlement_rules_since || "—"}）</p>
        <p>${rebate.programmatic_is_not_automatically_hft?.statement || ""}</p>
        <p>2026 公开减免：上期所交割暂免+套保减半；广期所交割相关免收+套保减半；中金所减半交割与股指期权行权费。均排除高频交易者。公开文本未给出 2025–2026 成交减收百分比。</p>
        <div class="evidence">${links([
          ...(rebate.hft_prohibition?.evidence_urls || []).slice(0, 3),
          ...(rebate.schemes_2025_2026_public?.SHFE_2026?.evidence_urls || []),
          ...(rebate.schemes_2025_2026_public?.GFEX_2026?.evidence_urls || []),
          ...(rebate.schemes_2025_2026_public?.CFFEX_2026?.evidence_urls || []),
        ])}</div>
      </article>

      <article class="rule-card">
        <h3>申报费（流量费）估算器</h3>
        <p>交易所正式名称：${(decl.official_names || ["申报费"]).join(" / ")}。${decl.flow_fee_note || ""}</p>
        <p>${decl.common_formula?.fee || ""} OTR：${decl.common_formula?.otr || ""}</p>
        <div id="declFeeBox"></div>
        <div class="evidence">${links(decl.common_formula?.evidence_urls)}</div>
      </article>

      ${cards}

      <article class="rule-card">
        <h3>平今调节实例（上期所等）</h3>
        <ul>${closeExamples || "<li>见长文</li>"}</ul>
        <p class="note">未核实项：${(data.unverified || []).join("；")}</p>
        <p>完整长文见 <a href="../research/fee_rebate_flow_fees.md">research/fee_rebate_flow_fees.md</a></p>
      </article>
    `;
    bindDeclarationFeeUI();
  } catch (e) {
    root.innerHTML = `<div class="loading">规则加载失败：${e.message}</div>`;
  }
}

main();
