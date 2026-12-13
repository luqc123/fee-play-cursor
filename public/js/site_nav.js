/** Shared top navigation: simulators / cost structure / sources. */

const GROUPS = [
  {
    label: "模拟",
    items: [
      { href: "./index.html", id: "futures", label: "期货" },
      { href: "./spot.html", id: "spot", label: "现货/港股" },
    ],
  },
  {
    label: "成本结构",
    items: [
      { href: "./broker.html", id: "broker", label: "券商分层" },
      { href: "./rules.html", id: "rules", label: "期货交返" },
      { href: "./spot-rules.html", id: "spot-rules", label: "现货机制" },
    ],
  },
  {
    label: "来源",
    items: [{ href: "./sources.html", id: "sources", label: "数据来源" }],
  },
];

export function renderSiteNav(activeId) {
  const nav = document.querySelector("nav.nav");
  if (!nav) return;
  nav.classList.add("nav-grouped");
  nav.innerHTML = GROUPS.map((g) => {
    const links = g.items
      .map((item) => {
        const active = item.id === activeId ? "active" : "";
        return `<a class="${active}" href="${item.href}">${item.label}</a>`;
      })
      .join("");
    return `<span class="nav-group"><span class="nav-group-label">${g.label}</span>${links}</span>`;
  }).join("");
}
