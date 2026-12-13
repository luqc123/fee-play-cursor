import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { calcSpotTrade } from "../../public/js/spot_engine.js";

const equity = {
  id: "sse_equity",
  pricing_mode: "amount",
  sides: ["buy", "sell"],
  commission: { default_rate: 0.00025, min_fee: 5, cap_rate: 0.003 },
  fees: [
    { id: "stamp", label: "印花税", side: "sell", rate: 0.0005, who: "investor" },
    { id: "transfer", label: "过户费", side: "both", rate: 0.00001, who: "investor" },
  ],
};

describe("spot_engine client tier", () => {
  it("hits min fee by default on small tickets", () => {
    const r = calcSpotTrade(equity, {
      side: "buy",
      amount: 10000,
      commissionRate: 0.00025,
    });
    assert.equal(r.ok, true);
    const commission = r.lines.find((l) => l.id.startsWith("commission"));
    assert.equal(commission.amount, 5);
  });

  it("honors waiveMinFee", () => {
    const r = calcSpotTrade(equity, {
      side: "buy",
      amount: 10000,
      commissionRate: 0.00012,
      waiveMinFee: true,
    });
    assert.equal(r.ok, true);
    const commission = r.lines.find((l) => l.id.startsWith("commission"));
    assert.equal(commission.amount, 1.2);
  });
});
