import assert from "node:assert/strict";
import { describe, it } from "node:test";
import {
  applyFuturesMarkup,
  applyTrade,
  calcOneSideFee,
  canTrade,
  emptyState,
  formatFee,
  pickCloseFee,
  qualityLabel,
  qualityTone,
} from "../../public/js/engine.js";

const sample = {
  id: "DCE:i:futures",
  exchange: "DCE",
  product_code: "i",
  multiplier: 100,
  fee_open: { type: "rate", value: 0.0001 },
  fee_close: { type: "rate", value: 0.0001 },
  fee_close_today: { type: "rate", value: 0.0002 },
  tradable: true,
};

describe("engine fee math", () => {
  it("formats fixed and rate fees", () => {
    assert.match(formatFee({ type: "fixed", value: 3 }), /3\.00/);
    assert.match(formatFee({ type: "rate", value: 0.0001 }), /1\.0000/);
  });

  it("calculates fixed and rate notional fees", () => {
    const fixed = calcOneSideFee({ type: "fixed", value: 2.5 }, 800, 2, 100);
    assert.equal(fixed.amount, 5);
    const rate = calcOneSideFee({ type: "rate", value: 0.0001 }, 800, 1, 100);
    assert.equal(rate.amount, 8);
  });

  it("picks close-today fee when flagged", () => {
    assert.equal(pickCloseFee(sample, true), sample.fee_close_today);
    assert.equal(pickCloseFee(sample, false), sample.fee_close);
  });
});

describe("engine trades", () => {
  it("blocks close without position", () => {
    const check = canTrade(sample, "sell_close", emptyState().positions);
    assert.equal(check.ok, false);
  });

  it("opens long and closes with today priority", () => {
    let st = emptyState();
    const open = applyTrade(sample, "buy_open", 800, 2, st);
    assert.equal(open.ok, true);
    assert.equal(open.state.positions.long, 2);
    assert.equal(open.state.positions.todayLong, 2);
    const close = applyTrade(sample, "sell_close", 800, 1, open.state);
    assert.equal(close.ok, true);
    assert.equal(close.entry.closeTodayLots, 1);
    assert.ok(close.fee > 0);
  });
});

describe("qualityLabel", () => {
  it("maps known qualities", () => {
    assert.equal(qualityLabel("official"), "官方");
    assert.equal(qualityLabel("broker_proxy"), "公示交叉");
    assert.equal(qualityTone("official"), "ok");
    assert.equal(qualityTone("broker_proxy"), "warn");
  });
});

describe("applyFuturesMarkup", () => {
  it("keeps exchange-only fee", () => {
    const r = applyFuturesMarkup(10, { mode: "multiple", multiple: 1 });
    assert.equal(r.customer, 10);
    assert.equal(r.markupAmount, 0);
  });

  it("applies multiple and addon", () => {
    assert.equal(applyFuturesMarkup(10, { mode: "multiple", multiple: 3 }).customer, 30);
    assert.equal(applyFuturesMarkup(10, { mode: "addon", addon: 1 }).customer, 11);
  });
});

