/** Fee & trade simulation engine */

export function formatFee(fee) {
  if (!fee || fee.value == null) return "—";
  if (fee.type === "fixed") return `${Number(fee.value).toFixed(2)} 元/手`;
  if (fee.type === "rate") return `成交金额 × ${(fee.value * 10000).toFixed(4)}‱`;
  return String(fee.value);
}

export function calcOneSideFee(fee, price, lots, multiplier) {
  if (!fee || fee.value == null) return { amount: 0, detail: "无费率数据" };
  const n = Number(lots) || 0;
  const p = Number(price) || 0;
  const m = Number(multiplier) || 1;
  if (fee.type === "fixed") {
    const amount = fee.value * n;
    return { amount, detail: `${fee.value} × ${n} 手` };
  }
  if (fee.type === "rate") {
    const notional = p * m * n;
    const amount = notional * fee.value;
    return {
      amount,
      detail: `${p} × ${m} × ${n} × ${(fee.value * 10000).toFixed(4)}‱ = ${amount.toFixed(2)}`,
    };
  }
  return { amount: 0, detail: "未知计费类型" };
}

export function pickCloseFee(product, isCloseToday) {
  if (isCloseToday) return product.fee_close_today || product.fee_close || product.fee_open;
  return product.fee_close || product.fee_open;
}

/** 大商所：当日先开后平，开仓腿常按日内标准；开仓时先按非日内计，平今时补差。 */
function dceIntradayOpenAdjustment(product, price, lots) {
  const intra = product.fee_open_intraday;
  const open = product.fee_open;
  if (!intra || !open || intra.value == null || open.value == null) return null;
  if (intra.type === open.type && Number(intra.value) === Number(open.value)) return null;
  const charged = calcOneSideFee(open, price, lots, product.multiplier);
  const should = calcOneSideFee(intra, price, lots, product.multiplier);
  const delta = should.amount - charged.amount;
  if (Math.abs(delta) < 1e-9) return null;
  return {
    amount: delta,
    detail: `大商所日内开仓补差 ${delta.toFixed(2)}（开仓腿由非日内改按日内标准）`,
  };
}

export function canTrade(product, action, positions) {
  if (!product) return { ok: false, reason: "未选择品种" };
  if (product.tradable === false) return { ok: false, reason: "该品种当前标记为不可交易" };
  if (!product.fee_open || product.fee_open.value == null) {
    return { ok: false, reason: "缺少手续费参数，无法计价" };
  }
  // 仅按成交额收费时需要乘数；固定元/手可不强制
  if (product.fee_open.type === "rate" && !product.multiplier) {
    return { ok: false, reason: "缺少合约乘数，无法计算按金额收费品种" };
  }

  const long = positions.long || 0;
  const short = positions.short || 0;
  const todayLong = positions.todayLong || 0;
  const todayShort = positions.todayShort || 0;

  if (action === "buy_open" || action === "sell_open") {
    return { ok: true, reason: "开仓允许（未接入交易所限仓实时校验，仅按本地持仓模拟）" };
  }
  if (action === "sell_close") {
    if (long <= 0) return { ok: false, reason: "无多头持仓，不能卖平" };
    return { ok: true, reason: todayLong > 0 ? "将优先平今多仓" : "将平昨多仓" };
  }
  if (action === "buy_close") {
    if (short <= 0) return { ok: false, reason: "无空头持仓，不能买平" };
    return { ok: true, reason: todayShort > 0 ? "将优先平今空仓" : "将平昨空仓" };
  }
  return { ok: false, reason: "未知动作" };
}

/**
 * Simulate a trade against local positions.
 * Close priority: close-today first (交易所实务常见优先平今).
 */
export function applyTrade(product, action, price, lots, state) {
  const check = canTrade(product, action, state.positions);
  if (!check.ok) {
    return { ok: false, message: check.reason, state };
  }

  const n = Math.max(1, Math.floor(Number(lots) || 1));
  const p = Number(price);
  if (!(p > 0)) return { ok: false, message: "价格必须大于 0", state };

  const pos = { ...state.positions };
  let closeTodayLots = 0;
  let closeYdLots = 0;
  let feeTotal = 0;
  let details = [];

  if (action === "buy_open") {
    const fee = calcOneSideFee(product.fee_open, p, n, product.multiplier);
    feeTotal += fee.amount;
    pos.long += n;
    pos.todayLong += n;
    const tip = product.dce_intraday_rule
      ? "；若当日平仓，大商所可能对开仓腿也按短线/平今档重计，以结算单为准"
      : "";
    details.push(`买开 ${n} 手 @${p}；手续费 ${fee.amount.toFixed(2)}（${fee.detail}${tip}）`);
  } else if (action === "sell_open") {
    const fee = calcOneSideFee(product.fee_open, p, n, product.multiplier);
    feeTotal += fee.amount;
    pos.short += n;
    pos.todayShort += n;
    const tip = product.dce_intraday_rule
      ? "；若当日平仓，大商所可能对开仓腿也按短线/平今档重计，以结算单为准"
      : "";
    details.push(`卖开 ${n} 手 @${p}；手续费 ${fee.amount.toFixed(2)}（${fee.detail}${tip}）`);
  } else if (action === "sell_close") {
    if (n > pos.long) return { ok: false, message: `多头仅 ${pos.long} 手，不能卖平 ${n} 手`, state };
    closeTodayLots = Math.min(n, pos.todayLong);
    closeYdLots = n - closeTodayLots;
    if (closeTodayLots) {
      const fee = calcOneSideFee(pickCloseFee(product, true), p, closeTodayLots, product.multiplier);
      feeTotal += fee.amount;
      details.push(`卖平今 ${closeTodayLots} 手；手续费 ${fee.amount.toFixed(2)}（${fee.detail}）`);
      const adj = dceIntradayOpenAdjustment(product, p, closeTodayLots);
      if (adj) {
        feeTotal += adj.amount;
        details.push(adj.detail);
      }
    }
    if (closeYdLots) {
      const fee = calcOneSideFee(pickCloseFee(product, false), p, closeYdLots, product.multiplier);
      feeTotal += fee.amount;
      details.push(`卖平昨 ${closeYdLots} 手；手续费 ${fee.amount.toFixed(2)}（${fee.detail}）`);
    }
    pos.long -= n;
    pos.todayLong -= closeTodayLots;
  } else if (action === "buy_close") {
    if (n > pos.short) return { ok: false, message: `空头仅 ${pos.short} 手，不能买平 ${n} 手`, state };
    closeTodayLots = Math.min(n, pos.todayShort);
    closeYdLots = n - closeTodayLots;
    if (closeTodayLots) {
      const fee = calcOneSideFee(pickCloseFee(product, true), p, closeTodayLots, product.multiplier);
      feeTotal += fee.amount;
      details.push(`买平今 ${closeTodayLots} 手；手续费 ${fee.amount.toFixed(2)}（${fee.detail}）`);
      const adj = dceIntradayOpenAdjustment(product, p, closeTodayLots);
      if (adj) {
        feeTotal += adj.amount;
        details.push(adj.detail);
      }
    }
    if (closeYdLots) {
      const fee = calcOneSideFee(pickCloseFee(product, false), p, closeYdLots, product.multiplier);
      feeTotal += fee.amount;
      details.push(`买平昨 ${closeYdLots} 手；手续费 ${fee.amount.toFixed(2)}（${fee.detail}）`);
    }
    pos.short -= n;
    pos.todayShort -= closeTodayLots;
  }

  const marginRate = product.margin_long || product.margin_short || 0;
  const marginApprox = p * product.multiplier * n * marginRate;

  const entry = {
    ts: new Date().toLocaleTimeString(),
    action,
    productId: product.id,
    price: p,
    lots: n,
    fee: feeTotal,
    details: details.join("；"),
    closeTodayLots,
    closeYdLots,
  };

  return {
    ok: true,
    message: details.join("\n") + `\n合计手续费(交易所口径估) ${feeTotal.toFixed(2)} 元` +
      (marginRate ? `\n开仓/持仓保证金粗估(本笔手数) ${marginApprox.toFixed(2)} 元 @${(marginRate * 100).toFixed(1)}%` : ""),
    fee: feeTotal,
    entry,
    state: {
      ...state,
      positions: pos,
      feesPaid: (state.feesPaid || 0) + feeTotal,
      ledger: [entry, ...(state.ledger || [])].slice(0, 100),
    },
  };
}

export function emptyState() {
  return {
    positions: { long: 0, short: 0, todayLong: 0, todayShort: 0 },
    feesPaid: 0,
    ledger: [],
  };
}

export function qualityLabel(q) {
  if (q === "official") return "官方";
  if (q === "broker_proxy") return "公示交叉";
  if (q === "mixed") return "混合";
  if (q === "broker_cap") return "券商上限";
  if (q === "official+broker_example") return "官方+示例";
  return q || "未知";
}

export function qualityTone(q) {
  if (q === "official") return "ok";
  if (q === "broker_proxy" || q === "mixed" || q === "broker_cap") return "warn";
  return "warn";
}

/** Map exchange-side fee to customer payable under a broker markup model. */
export function applyFuturesMarkup(exchangeFee, markup = null) {
  const base = Number(exchangeFee) || 0;
  if (!markup) {
    return { exchange: base, customer: base, markupAmount: 0, mode: "exchange" };
  }
  const mode =
    markup.mode === "addon" || (markup.mode !== "multiple" && Number(markup.addon) > 0)
      ? "addon"
      : "multiple";
  if (mode === "addon") {
    const add = Number(markup.addon) || 0;
    return { exchange: base, customer: base + add, markupAmount: add, mode };
  }
  const n = Number(markup.multiple) || 1;
  if (n === 1) {
    return { exchange: base, customer: base, markupAmount: 0, mode: "exchange", multiple: 1 };
  }
  const customer = base * n;
  return { exchange: base, customer, markupAmount: customer - base, mode, multiple: n };
}
