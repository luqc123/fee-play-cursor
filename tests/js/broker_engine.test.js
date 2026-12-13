import assert from "node:assert/strict";
import { describe, it } from "node:test";
import {
  calcFuturesFee,
  calcSpotTrade,
  compareSpotTiers,
} from "../../public/js/broker_engine.js";

describe("broker_engine spot", () => {
  it("applies 5-yuan floor for retail", () => {
    const r = calcSpotTrade({
      amount: 10000,
      side: "buy",
      r: 0.00025,
      minFee: 5,
      waiveMin: false,
    });
    assert.equal(r.commission, 5);
    assert.equal(r.hit_min, true);
    assert.ok(Math.abs(r.transfer - 0.1) < 1e-9);
  });

  it("waives floor for quant-style protocol", () => {
    const r = calcSpotTrade({
      amount: 10000,
      side: "buy",
      r: 0.00012,
      minFee: 5,
      waiveMin: true,
    });
    assert.equal(r.commission, 1.2);
    assert.equal(r.hit_min, false);
  });

  it("adds stamp on sell", () => {
    const r = calcSpotTrade({
      amount: 10000,
      side: "sell",
      r: 0.00012,
      waiveMin: true,
    });
    assert.equal(r.stamp, 5);
    assert.ok(r.total > r.commission);
  });
});

describe("broker_engine futures", () => {
  it("multiplies exchange fee", () => {
    const r = calcFuturesFee({ fExchange: 10, mode: "multiple", multiple: 3 });
    assert.equal(r.gross, 30);
    assert.equal(r.net, 30);
  });

  it("excludes rebate for program trading", () => {
    const r = calcFuturesFee({
      fExchange: 10,
      mode: "multiple",
      multiple: 1.1,
      rebateShare: 0.5,
      exchangeRebatePerLot: 2,
      programExcluded: true,
    });
    assert.equal(r.gross, 11);
    assert.equal(r.rebate, 0);
    assert.equal(r.net, 11);
  });

  it("passes rebate when not excluded", () => {
    const r = calcFuturesFee({
      fExchange: 10,
      mode: "addon",
      addon: 1,
      rebateShare: 0.5,
      exchangeRebatePerLot: 2,
      programExcluded: false,
    });
    assert.equal(r.gross, 11);
    assert.equal(r.rebate, 1);
    assert.equal(r.net, 10);
  });
});

describe("compareSpotTiers", () => {
  it("ranks retail above quant on small tickets", () => {
    const tiers = [
      { id: "retail", name: "r", spot_r: 0.00025, spot_min_fee: 5, spot_waive_min_fee: false },
      { id: "quant_pb", name: "q", spot_r: 0.00012, spot_min_fee: 5, spot_waive_min_fee: true },
    ];
    const rows = compareSpotTiers(tiers, 10000, "buy");
    assert.ok(rows[0].result.total > rows[1].result.total);
  });
});
