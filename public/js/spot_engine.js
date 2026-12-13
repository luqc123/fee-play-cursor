/** Spot / HK / options / margin fee calculator (rule-level). */

export function money(n, digits = 2) {
  if (n == null || Number.isNaN(n)) return "—";
  return Number(n).toLocaleString("zh-CN", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

export function pct(rate) {
  if (rate == null) return "—";
  if (rate === 0) return "0";
  const bps = rate * 10000;
  if (Math.abs(bps) >= 1) return `${bps.toFixed(2)} ‱`;
  return `${(rate * 100).toFixed(4)}%`;
}

export function qualityLabel(q) {
  if (q === "official") return "官方";
  if (q === "broker_cap") return "券商上限";
  if (q === "official+broker_example") return "官方+示例";
  return q || "整理";
}

function appliesToSide(feeSide, tradeSide) {
  return !feeSide || feeSide === "both" || feeSide === tradeSide;
}

function roundAmount(amount, mode) {
  if (mode === "ceil_hkd_1") return Math.ceil(Math.max(amount, 0) - 1e-12);
  if (mode === "nearest_cent") return Math.round(amount * 100) / 100;
  return amount;
}

export function resolveCommissionRate(product, { commissionRate, tenor } = {}) {
  const c = product.commission || {};
  if (commissionRate != null && commissionRate !== "") return Number(commissionRate);
  if ((product.asset_class === "repo" || c.cap_by_tenor) && c.cap_by_tenor) {
    const key = String(tenor ?? product.tenors?.[0] ?? 1);
    return Number(c.cap_by_tenor[key] ?? c.default_rate ?? 0);
  }
  return Number(c.default_rate ?? 0);
}

export function commissionCapRate(product, tenor) {
  const c = product.commission || {};
  if (c.cap_by_tenor) {
    const key = String(tenor ?? product.tenors?.[0] ?? 1);
    return Number(c.cap_by_tenor[key] ?? 0);
  }
  if (c.cap_rate == null) return null;
  return Number(c.cap_rate);
}

function pushCommission(lines, product, amount, rate, opts = {}) {
  const minFee = Number(product.commission?.min_fee || 0);
  let commission = amount * rate;
  const currency = product.commission?.currency || "CNY";
  if (!opts.waiveMinFee && minFee > 0 && commission > 0 && commission < minFee) {
    lines.push({
      id: "commission_min",
      label: "佣金（已达起点）",
      amount: minFee,
      who: "investor",
      detail: `费率 ${pct(rate)}，不足起点按 ${minFee} ${currency} 计`,
    });
    return minFee;
  }
  if (opts.waiveMinFee && minFee > 0 && commission > 0 && commission < minFee) {
    lines.push({
      id: "commission",
      label: "佣金（协议免五）",
      amount: commission,
      who: "investor",
      detail: `费率 ${pct(rate)}，已按协议不执行 ${minFee} ${currency} 起点`,
    });
    return commission;
  }
  lines.push({
    id: "commission",
    label: opts.label || "佣金",
    amount: commission,
    who: "investor",
    detail: opts.detail || `基数 ${money(amount)} × ${pct(rate)}`,
  });
  return commission;
}

function applyRateFees(product, side, amount, lines, { faceValue } = {}) {
  let investorTotal = 0;
  let memberTotal = 0;
  for (const fee of product.fees || []) {
    if (fee.status === "suspended" || fee.status === "waived") {
      lines.push({
        id: fee.id,
        label: fee.label,
        amount: 0,
        who: fee.who || "investor",
        detail: fee.status === "waived"
          ? `暂免${fee.waiver_until ? `至 ${fee.waiver_until}` : ""}`
          : "暂不征收",
        waived: true,
      });
      continue;
    }
    if (!appliesToSide(fee.side || "both", side)) continue;

    let amt = 0;
    if (fee.rate_on_face != null) {
      const face = Number(faceValue ?? amount);
      amt = face * Number(fee.rate_on_face);
    } else if (fee.rate) {
      amt = amount * Number(fee.rate);
    } else {
      lines.push({
        id: fee.id,
        label: fee.label,
        amount: 0,
        who: fee.who || "investor",
        detail: fee.note || "费率为 0",
      });
      continue;
    }
    if (fee.min_fee != null) amt = Math.max(amt, Number(fee.min_fee));
    if (fee.cap_per_fill != null) amt = Math.min(amt, Number(fee.cap_per_fill));
    amt = roundAmount(amt, fee.round);

    const who = fee.who || "investor";
    lines.push({
      id: fee.id,
      label: fee.label,
      amount: amt,
      who,
      detail: fee.note || (fee.rate_on_face != null
        ? `面值 × ${pct(fee.rate_on_face)}`
        : `成交额 × ${pct(fee.rate)}`),
    });
    if (who === "investor") investorTotal += amt;
    else memberTotal += amt;
  }
  return { investorTotal, memberTotal };
}

function calcAmountMode(product, opts) {
  const side = opts.side;
  const amount = Number(opts.amount);
  if (!amount || amount <= 0) return { ok: false, reason: "成交金额须大于 0" };
  if (!product.sides?.includes(side)) return { ok: false, reason: "该品种不支持此方向" };

  const lines = [];
  const rate = resolveCommissionRate(product, opts);
  const cap = commissionCapRate(product, opts.tenor);
  if (cap != null && cap > 0 && rate > cap + 1e-12) {
    return { ok: false, reason: `佣金率超过公示上限 ${pct(cap)}` };
  }

  let investorTotal = pushCommission(lines, product, amount, rate, {
    waiveMinFee: !!opts.waiveMinFee,
  });
  const feePart = applyRateFees(product, side, amount, lines, { faceValue: opts.faceValue });
  investorTotal += feePart.investorTotal;
  let memberTotal = feePart.memberTotal;

  if (opts.orderCount && opts.orderCount > 0) {
    const per = Number(opts.flowFeePerOrder ?? 0.1);
    const flowAmt = opts.orderCount * per;
    memberTotal += flowAmt;
    lines.push({
      id: "flow_fee",
      label: "流量费（会员侧估算）",
      amount: flowAmt,
      who: "member",
      detail: `${opts.orderCount} 笔 × ${per} 元`,
    });
  }

  const includeMember = !!opts.includeMemberFees;
  return {
    ok: true,
    side,
    amount,
    commissionRate: rate,
    lines,
    investorTotal,
    memberTotal,
    clientBill: includeMember ? investorTotal + memberTotal : investorTotal,
    includeMemberFees: includeMember,
    currencyNote: product.currency === "HKD"
      ? (product.market === "HKEX"
        ? "港股本地账户按港币计；经纪佣金自由议价。"
        : "港股通税费按港币成交额计；佣金起点常见人民币口径。")
      : null,
  };
}

function calcEtfPrimary(product, opts) {
  const side = opts.side;
  const shareValue = Number(opts.shareValue ?? opts.amount);
  const cashDiff = Number(opts.cashDiff || 0);
  if (!shareValue || shareValue <= 0) return { ok: false, reason: "请填写申赎份额市值" };
  if (!product.sides?.includes(side)) return { ok: false, reason: "该品种不支持此方向" };

  const lines = [];
  const rate = resolveCommissionRate(product, opts);
  const cap = commissionCapRate(product, opts.tenor);
  if (cap != null && rate > cap + 1e-12) {
    return { ok: false, reason: `佣金率超过上限 ${pct(cap)}` };
  }

  let investorTotal = pushCommission(lines, product, shareValue, rate, {
    label: "申赎代理佣金",
    detail: `份额市值 × ${pct(rate)}（上限常见 0.5%）`,
  });

  if (cashDiff !== 0) {
    const label = cashDiff > 0
      ? (side === "create" ? "现金差额（需支付）" : "现金差额（获得）")
      : (side === "create" ? "现金差额（获得）" : "现金差额（需支付）");
    const signed = side === "create" ? cashDiff : -cashDiff;
    lines.push({
      id: "cash_diff",
      label,
      amount: Math.abs(cashDiff),
      who: "investor",
      detail: `清单现金差额 ${cashDiff >= 0 ? "+" : ""}${money(cashDiff)}；申购时正数需付、赎回时正数获得（示意）`,
      infoOnly: true,
    });
    // cash diff is settlement of basket vs NAV, not a "fee"; track separately
    void signed;
  }

  lines.push({
    id: "stamp_tax",
    label: "印花税",
    amount: 0,
    who: "investor",
    detail: "ETF 申赎无印花税",
    waived: true,
  });

  return {
    ok: true,
    side,
    amount: shareValue,
    lines,
    investorTotal,
    memberTotal: 0,
    clientBill: investorTotal,
    includeMemberFees: false,
    currencyNote: "现金差额来自当日申赎清单，需手工填写；组合证券交收未计入金额表。",
  };
}

function calcContracts(product, opts) {
  const side = opts.side;
  const contracts = Number(opts.contracts);
  if (!contracts || contracts <= 0) return { ok: false, reason: "合约张数须大于 0" };
  if (!product.sides?.includes(side)) return { ok: false, reason: "该方向不可用" };

  const lines = [];
  const per = opts.commissionPerContract != null && opts.commissionPerContract !== ""
    ? Number(opts.commissionPerContract)
    : Number(product.commission?.default_per_contract || 0);
  const cap = product.commission?.cap_per_contract;
  if (cap != null && per > Number(cap) + 1e-12) {
    return { ok: false, reason: `佣金超过上限 ${cap} 元/张` };
  }

  let investorTotal = 0;
  let memberTotal = 0;
  const commission = per * contracts;
  lines.push({
    id: "commission",
    label: "佣金",
    amount: commission,
    who: "investor",
    detail: `${money(per, 2)} 元/张 × ${contracts} 张`,
  });
  investorTotal += commission;

  for (const fee of product.contract_fees || []) {
    if (fee.only_on && !fee.only_on.includes(side)) continue;
    if (fee.waive_on?.includes(side)) {
      lines.push({
        id: fee.id,
        label: fee.label,
        amount: 0,
        who: fee.who || "investor",
        detail: "本方向暂免",
        waived: true,
      });
      continue;
    }
    let amt = 0;
    if (fee.per_contract != null) amt = Number(fee.per_contract) * contracts;
    if (fee.rate_on_face != null) {
      const face = Number(opts.faceValue || 0);
      if (!face && side === "exercise") {
        return { ok: false, reason: "行权过户费需填写过户股票面值金额" };
      }
      amt = face * Number(fee.rate_on_face);
    }
    const who = fee.who || "investor";
    lines.push({
      id: fee.id,
      label: fee.label,
      amount: amt,
      who,
      detail: fee.note || (fee.per_contract != null ? `${fee.per_contract} 元/张 × ${contracts}` : `面值 × ${pct(fee.rate_on_face)}`),
    });
    if (who === "investor") investorTotal += amt;
    else memberTotal += amt;
  }

  const includeMember = !!opts.includeMemberFees;
  return {
    ok: true,
    side,
    amount: contracts,
    lines,
    investorTotal,
    memberTotal,
    clientBill: includeMember ? investorTotal + memberTotal : investorTotal,
    includeMemberFees: includeMember,
  };
}

function calcPledge(product, opts) {
  const amount = Number(opts.amount);
  const faceValue = Number(opts.faceValue || amount);
  if (product.market === "SZSE") {
    if (!faceValue || faceValue <= 0) return { ok: false, reason: "请填写质押标的面值" };
  } else if (!amount || amount <= 0) {
    return { ok: false, reason: "请填写初始交易金额" };
  }
  const lines = [];
  const { investorTotal, memberTotal } = applyRateFees(
    product,
    "initial",
    amount || faceValue,
    lines,
    { faceValue },
  );
  return {
    ok: true,
    side: "initial",
    amount: amount || faceValue,
    lines,
    investorTotal,
    memberTotal,
    clientBill: investorTotal,
    includeMemberFees: false,
  };
}

function calcMargin(product, opts, catalog) {
  const amount = Number(opts.amount);
  const days = Number(opts.days ?? product.margin_rule?.default_days ?? 30);
  const annual = Number(opts.annualRate ?? product.margin_rule?.default_annual_rate ?? 0);
  const marginRatio = Number(opts.marginRatio ?? product.margin_rule?.min_margin_ratio ?? 1);
  const minRatio = Number(product.margin_rule?.min_margin_ratio ?? 0);

  if (!amount || amount <= 0) return { ok: false, reason: "请填写融资金额或融券市值" };
  if (days < 0) return { ok: false, reason: "天数不能为负" };
  if (marginRatio + 1e-12 < minRatio) {
    return { ok: false, reason: `保证金比例不得低于交易所下限 ${pct(minRatio)}` };
  }

  const underlyingId = product.underlying;
  const underlying = (catalog || []).find((p) => p.id === underlyingId);
  const tradeSide = product.margin_rule?.type === "financing" ? "buy" : "sell";
  const lines = [];

  let investorTotal = 0;
  let memberTotal = 0;
  if (underlying) {
    const trade = calcAmountMode(underlying, {
      side: tradeSide,
      amount,
      commissionRate: opts.commissionRate,
      includeMemberFees: opts.includeMemberFees,
    });
    if (!trade.ok) return trade;
    for (const l of trade.lines) {
      lines.push({ ...l, label: `标的${l.label}` });
    }
    investorTotal += trade.investorTotal;
    memberTotal += trade.memberTotal;
  }

  const interest = amount * annual * (days / 365);
  lines.push({
    id: "margin_interest",
    label: product.margin_rule?.type === "financing" ? "融资利息" : "融券费用",
    amount: interest,
    who: "investor",
    detail: `${money(amount)} × ${pct(annual)} × ${days}/365`,
  });
  investorTotal += interest;

  const marginNeeded = amount * marginRatio;
  lines.push({
    id: "margin_required",
    label: "所需保证金（示意）",
    amount: marginNeeded,
    who: "investor",
    detail: `成交额 × 保证金比例 ${pct(marginRatio)}（可用证券折算充抵，此处按现金口径）`,
    infoOnly: true,
  });

  const includeMember = !!opts.includeMemberFees;
  return {
    ok: true,
    side: opts.side,
    amount,
    lines,
    investorTotal,
    memberTotal,
    clientBill: includeMember ? investorTotal + memberTotal : investorTotal,
    includeMemberFees: includeMember,
    currencyNote: "利息/融券费为券商定价示例；保证金可用余额与折算率未完整模拟。",
  };
}

function calcMaintenance(product, opts) {
  const cash = Number(opts.cash || 0);
  const securities = Number(opts.securities || 0);
  const other = Number(opts.otherCollateral || 0);
  const financing = Number(opts.financingDebt || 0);
  const lendingMv = Number(opts.lendingMv || 0);
  const interest = Number(opts.interestFees || 0);
  const debt = financing + lendingMv + interest;
  if (debt <= 0) return { ok: false, reason: "债务合计须大于 0" };
  const equity = cash + securities + other;
  const ratio = equity / debt;
  const rule = product.margin_rule || {};
  const extract = Number(opts.extractLine ?? rule.extract_line ?? 3);
  const warn = Number(opts.warnLine ?? rule.warn_line ?? 1.5);
  const close = Number(opts.closeLine ?? rule.close_line ?? 1.3);

  let status = "正常";
  let tone = "ok";
  if (ratio < close) {
    status = "低于平仓线（示例）";
    tone = "bad";
  } else if (ratio < warn) {
    status = "低于警戒线（示例）";
    tone = "warn";
  } else if (ratio >= extract) {
    status = "可提取区间（提取后仍须≥提取线）";
    tone = "ok";
  }

  return {
    ok: true,
    side: "check",
    amount: debt,
    lines: [
      { id: "equity", label: "担保物合计", amount: equity, who: "investor", detail: "现金+证券+其他" },
      { id: "debt", label: "债务合计", amount: debt, who: "investor", detail: "融资+融券市值+利息费用" },
      { id: "ratio", label: "维持担保比例", amount: ratio * 100, who: "investor", detail: `${(ratio * 100).toFixed(2)}%`, isPercentDisplay: true },
    ],
    investorTotal: 0,
    memberTotal: 0,
    clientBill: 0,
    maintenance: { ratio, status, tone, extract, warn, close },
    currencyNote: "警戒/平仓线为券商约定示例，提取线常见为交易所规则 300%。",
  };
}

/**
 * @param {object} product
 * @param {object} opts
 * @param {object[]} [catalog]
 */
export function calcSpotTrade(product, opts, catalog = []) {
  if (!product) return { ok: false, reason: "未选择品种大类" };
  const mode = product.pricing_mode || "amount";
  if (mode === "etf_primary") return calcEtfPrimary(product, opts);
  if (mode === "contracts") return calcContracts(product, opts);
  if (mode === "pledge") return calcPledge(product, opts);
  if (mode === "margin") return calcMargin(product, opts, catalog);
  if (mode === "maintenance") return calcMaintenance(product, opts);
  return calcAmountMode(product, opts);
}
