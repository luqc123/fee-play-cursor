/** Light / dark theme toggle shared by all pages. */
import { renderSiteChrome } from "./site_chrome.js?v=20261213ch2";
import { applySeo } from "./seo.js?v=20261213seo1";

const KEY = "feeplay-theme";

const SEO_BY_NAV = {
  futures: {
    title: "Fee Play · 期货期权手续费模拟",
    description: "中国五所期货期权手续费估算：开平今、客户档加价、数据质量与来源可核对。",
  },
  spot: {
    title: "Fee Play · 现货/港股费用模拟",
    description: "A股、基金、债券、港股通与两融费用规则试算，支持客户档佣金与免五假设。",
  },
  broker: {
    title: "Fee Play · 券商加价与客户分层",
    description: "散户与量化大客户收费差异对照，约20家券商加价模型与验算公式。",
  },
  rules: {
    title: "Fee Play · 期货交返与申报费",
    description: "交易所手续费返还与交易申报费（流量费）机制整理与证据链接。",
  },
  "spot-rules": {
    title: "Fee Play · 现货费用机制",
    description: "现货规费、佣金、返佣禁令与流量费会员侧成本说明。",
  },
  sources: {
    title: "Fee Play · 数据来源",
    description: "Fee Play 费率数据的交易所文件、交叉校验与可信度说明。",
  },
};

export function getTheme() {
  const saved = localStorage.getItem(KEY);
  if (saved === "light" || saved === "dark") return saved;
  return "light";
}

export function applyTheme(theme) {
  const t = theme === "dark" ? "dark" : "light";
  document.documentElement.setAttribute("data-theme", t);
  localStorage.setItem(KEY, t);
  const btn = document.getElementById("themeToggle");
  if (btn) {
    btn.textContent = t === "light" ? "深色" : "浅色";
    btn.setAttribute("aria-label", t === "light" ? "切换到深色主题" : "切换到浅色主题");
  }
}

export function initTheme() {
  const navId = document.body?.dataset?.nav;
  if (navId) {
    renderSiteChrome(navId);
    if (SEO_BY_NAV[navId]) applySeo(SEO_BY_NAV[navId]);
  }
  applyTheme(getTheme());
  const btn = document.getElementById("themeToggle");
  if (!btn || btn.dataset.bound) return;
  btn.dataset.bound = "1";
  btn.addEventListener("click", () => {
    applyTheme(getTheme() === "light" ? "dark" : "light");
  });
}

initTheme();
