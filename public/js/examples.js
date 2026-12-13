/** Curated “common path” demos that deep-link into simulators. */

export const FUTURES_EXAMPLES = [
  {
    id: "if_intraday",
    title: "股指日内",
    blurb: "IF 买开 → 卖平今，对照交易所费与散户 3 倍加价。",
    href: "./index.html?ex=CFFEX&code=IF&type=futures&tier=retail&n=3",
  },
  {
    id: "i_close_today",
    title: "铁矿平今",
    blurb: "大商所 i：开仓后再平今，观察平今费率与日内规则提示。",
    href: "./index.html?ex=DCE&code=i&type=futures&tier=exchange",
  },
  {
    id: "quant_rb",
    title: "螺纹量化档",
    blurb: "rb + 量化示例倍数，看客户应付相对交易所口径的加价。",
    href: "./index.html?ex=SHFE&code=rb&type=futures&tier=quant_pb&n=1.1",
  },
];

export const SPOT_EXAMPLES = [
  {
    id: "a_share_waive",
    title: "A 股免五对比",
    blurb: "小额成交下散户起点 vs 量化免五；可在客户档间切换。",
    href: "./spot.html?id=SSE:A_EQUITY&tier=quant_pb&side=buy&amount=10000",
  },
  {
    id: "a_share_retail",
    title: "A 股散户小单",
    blurb: "1 万元买入，看佣金是否被 5 元起点抬高。",
    href: "./spot.html?id=SSE:A_EQUITY&tier=retail&side=buy&amount=10000",
  },
  {
    id: "hk_connect",
    title: "港股通卖出",
    blurb: "港股通规费 + 佣金结构试算（金额可改）。",
    href: "./spot.html?id=SSE_HK:HK_EQUITY&tier=retail&side=sell&amount=100000",
  },
];

export const BROKER_EXAMPLES = [
  {
    id: "tier_compare",
    title: "三档佣金对照",
    blurb: "散户 / 量化 / 机构在同一成交额下的现货与期货净成本。",
    href: "./broker.html",
  },
];

export function renderExampleStrip(examples, rootId = "exampleStrip") {
  const root = document.getElementById(rootId);
  if (!root || !examples?.length) return;
  root.innerHTML = `
    <div class="panel-h" style="padding:0 0 0.55rem;border:0">
      <h2>常见路径</h2>
    </div>
    <div class="example-grid">
      ${examples
        .map(
          (ex) => `<a class="example-card" href="${ex.href}">
            <strong>${ex.title}</strong>
            <span>${ex.blurb}</span>
          </a>`
        )
        .join("")}
    </div>`;
}
