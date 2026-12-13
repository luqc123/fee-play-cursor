import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { buildQuery, parseQuery, readShareState } from "../../public/js/share_state.js";

describe("share_state", () => {
  it("parses and builds query strings", () => {
    assert.deepEqual(parseQuery("?ex=DCE&code=i"), { ex: "DCE", code: "i" });
    assert.equal(buildQuery({ ex: "DCE", code: "i", tier: "" }), "?ex=DCE&code=i");
  });

  it("reads typed share fields", () => {
    const s = readShareState("?ex=DCE&code=i&tier=quant_pb&n=1.1&amount=10000");
    assert.equal(s.ex, "DCE");
    assert.equal(s.code, "i");
    assert.equal(s.tier, "quant_pb");
    assert.equal(s.n, 1.1);
    assert.equal(s.amount, 10000);
  });
});
