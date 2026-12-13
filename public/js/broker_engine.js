/** 券商加价 / 客户分层验算 */

export const STAMP_SELL = 0.0005;
export const TRANSFER = 0.00001;

export function money(n) {
  if (!Number.isFinite(n)) return "—";
  return n.toLocaleString("zh-CN", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 4,
  });
}

export function rateLabel(r) {
  if (!Number.isFinite(r)) return "—";
  return `万 ${(r * 10000).toFixed(2).replace(/\.?0+$/, "") || "0"}`;
}

export function calcSpotCommission(amount, r, minFee, waiveMin) {
  const A = Number(amount) || 0;
  const rate = Number(r) || 0;
  const floor = Number(minFee) || 0;
  const raw = A * rate;
  const commission = waiveMin ? raw : Math.max(raw, floor);
  return {
    amount: A,
    r: rate,
    raw,
    commission,
    effective_r: A > 0 ? commission / A : 0,
    hit_min: !waiveMin && floor > 0 && raw < floor,
  };
}

export function calcSpotTrade({
  amount,
  side = "buy",
  r,
  minFee = 5,
  waiveMin = false,
  includeStamp = true,
  includeTransfer = true,
}) {
  const c = calcSpotCommission(amount, r, minFee, waiveMin);
  const stamp =
    side === "sell" && includeStamp ? c.amount * STAMP_SELL : 0;
  const transfer = includeTransfer ? c.amount * TRANSFER : 0;
  const total = c.commission + stamp + transfer;
  return {
    ...c,
    side,
    stamp,
    transfer,
    total,
    lines: [
      { key: "佣金", value: c.commission, note: c.hit_min ? "触及起点" : rateLabel(c.r) },
      ...(stamp ? [{ key: "印花税", value: stamp, note: "卖出" }] : []),
      ...(transfer ? [{ key: "过户费", value: transfer, note: "中登" }] : []),
    ],
  };
}

export function calcFuturesFee({
  fExchange,
  mode = "multiple",
  multiple = 1,
  addon = 0,
  schedule = null,
  rebateShare = 0,
  programExcluded = false,
  exchangeRebatePerLot = 0,
}) {
  const F = Number(fExchange) || 0;
  let gross;
  if (mode === "schedule" && schedule != null) {
    gross = Number(schedule);
  } else if (mode === "addon") {
    gross = F + Number(addon || 0);
  } else {
    gross = F * Number(multiple || 1);
  }
  const share = Number(rebateShare) || 0;
  const exRebate = Number(exchangeRebatePerLot) || 0;
  const rebate =
    programExcluded || share <= 0 || exRebate <= 0 ? 0 : exRebate * share;
  const net = Math.max(0, gross - rebate);
  return {
    f_exchange: F,
    mode,
    multiple: Number(multiple) || 1,
    addon: Number(addon) || 0,
    gross,
    rebate,
    net,
    program_excluded: !!programExcluded,
    implied_multiple: F > 0 ? gross / F : null,
  };
}

export function compareSpotTiers(tiers, amount, side = "buy") {
  return (tiers || []).map((t) => ({
    tier: t,
    result: calcSpotTrade({
      amount,
      side,
      r: t.spot_r,
      minFee: t.spot_min_fee ?? 5,
      waiveMin: !!t.spot_waive_min_fee,
    }),
  }));
}

export function compareFuturesTiers(tiers, fExchange, exchangeRebatePerLot = 0) {
  return (tiers || []).map((t) => {
    const mode = Number(t.futures_addon) > 0 ? "addon" : "multiple";
    return {
      tier: t,
      result: calcFuturesFee({
        fExchange,
        mode,
        multiple: t.futures_multiple ?? 1,
        addon: t.futures_addon ?? 0,
        rebateShare: Number(t.futures_rebate_share) || 0,
        programExcluded: !!t.program_trading_excluded,
        exchangeRebatePerLot,
      }),
    };
  });
}
