/** Local favorites for futures / spot product ids. */

const KEY = "feeplay-favorites";

export function loadFavorites() {
  try {
    const raw = localStorage.getItem(KEY);
    const arr = raw ? JSON.parse(raw) : [];
    return Array.isArray(arr) ? arr.map(String) : [];
  } catch {
    return [];
  }
}

export function saveFavorites(ids) {
  const uniq = [...new Set((ids || []).map(String))];
  localStorage.setItem(KEY, JSON.stringify(uniq));
  return uniq;
}

export function isFavorite(id, list = loadFavorites()) {
  return list.includes(String(id));
}

export function toggleFavorite(id) {
  const key = String(id);
  const cur = loadFavorites();
  const next = cur.includes(key) ? cur.filter((x) => x !== key) : [...cur, key];
  return saveFavorites(next);
}
