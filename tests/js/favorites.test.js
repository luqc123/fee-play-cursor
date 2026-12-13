import assert from "node:assert/strict";
import { describe, it, beforeEach } from "node:test";
import { isFavorite, loadFavorites, saveFavorites, toggleFavorite } from "../../public/js/favorites.js";

describe("favorites", () => {
  beforeEach(() => {
    globalThis.localStorage = {
      _data: {},
      getItem(k) {
        return Object.prototype.hasOwnProperty.call(this._data, k) ? this._data[k] : null;
      },
      setItem(k, v) {
        this._data[k] = String(v);
      },
    };
  });

  it("toggles ids in localStorage", () => {
    assert.deepEqual(loadFavorites(), []);
    let next = toggleFavorite("DCE:i:futures");
    assert.deepEqual(next, ["DCE:i:futures"]);
    assert.equal(isFavorite("DCE:i:futures"), true);
    next = toggleFavorite("DCE:i:futures");
    assert.deepEqual(next, []);
    saveFavorites(["a", "a", "b"]);
    assert.deepEqual(loadFavorites(), ["a", "b"]);
  });
});
