/** Apply page SEO / Open Graph tags from a small config object. */

export function applySeo({
  title,
  description,
  path = "./",
  image = "../data/og-card.svg",
} = {}) {
  if (title) document.title = title;

  const ensure = (selector, create) => {
    let el = document.head.querySelector(selector);
    if (!el) {
      el = create();
      document.head.appendChild(el);
    }
    return el;
  };

  if (description) {
    const meta = ensure('meta[name="description"]', () => {
      const m = document.createElement("meta");
      m.setAttribute("name", "description");
      return m;
    });
    meta.setAttribute("content", description);
  }

  const origin = typeof location !== "undefined" ? location.origin : "";
  const pathname = typeof location !== "undefined" ? location.pathname : path;
  const pageUrl = origin + pathname;
  const absImage = image.startsWith("http")
    ? image
    : new URL(image, pageUrl).href;

  const setProp = (property, content) => {
    const el = ensure(`meta[property="${property}"]`, () => {
      const m = document.createElement("meta");
      m.setAttribute("property", property);
      return m;
    });
    el.setAttribute("content", content);
  };

  if (title) {
    setProp("og:title", title);
    setProp("twitter:title", title);
  }
  if (description) {
    setProp("og:description", description);
    setProp("twitter:description", description);
  }
  setProp("og:type", "website");
  setProp("og:url", pageUrl);
  setProp("og:image", absImage);
  setProp("twitter:card", "summary_large_image");
  setProp("twitter:image", absImage);

  const canonical = ensure('link[rel="canonical"]', () => {
    const l = document.createElement("link");
    l.setAttribute("rel", "canonical");
    return l;
  });
  canonical.setAttribute("href", pageUrl);
}
