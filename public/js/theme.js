/** Light / dark theme toggle shared by all pages. */
import { renderSiteNav } from "./site_nav.js?v=20261213n1";

const KEY = "feeplay-theme";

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
  applyTheme(getTheme());
  const navId = document.body?.dataset?.nav;
  if (navId) renderSiteNav(navId);
  const btn = document.getElementById("themeToggle");
  if (!btn || btn.dataset.bound) return;
  btn.dataset.bound = "1";
  btn.addEventListener("click", () => {
    applyTheme(getTheme() === "light" ? "dark" : "light");
  });
}

initTheme();
