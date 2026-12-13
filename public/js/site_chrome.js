/** Light chrome injector: one place for brand + nav shell (not a full SPA). */

import { renderSiteNav } from "./site_nav.js?v=20261213n3";

const BRAND = {
  futures: { title: "CN Futures", href: "./index.html" },
  spot: { title: "Spot / HK", href: "./spot.html" },
  broker: { title: "Brokers", href: "./broker.html" },
  rules: { title: "Rules", href: "./rules.html" },
  "spot-rules": { title: "Spot Rules", href: "./spot-rules.html" },
  sources: { title: "Sources", href: "./sources.html" },
};

export function renderSiteChrome(activeId) {
  const header = document.querySelector("header.topbar");
  if (!header) {
    renderSiteNav(activeId);
    return;
  }
  const brandMeta = BRAND[activeId] || BRAND.futures;
  header.innerHTML = `
    <div class="brand">Fee <span>Play</span> <small>${brandMeta.title}</small></div>
    <div class="topbar-actions">
      <nav class="nav nav-scroll" aria-label="主导航"></nav>
      <button type="button" class="theme-btn" id="themeToggle">深色</button>
    </div>`;
  renderSiteNav(activeId);
}
