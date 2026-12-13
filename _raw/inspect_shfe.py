import json
import collections
from pathlib import Path

p = Path(r"E:\KimiData\fee-play-cursor\_raw")
js = json.loads((p / "shfe_js_20261211.dat").read_text(encoding="utf-8"))
print("report", js.get("report_date"), "update", js.get("update_date"), "code", js.get("o_code"))
by = collections.OrderedDict()
for x in js["o_cursor"]:
    by.setdefault(x["PRODUCTID"], []).append(x)
print("products", len(by), "rows", len(js["o_cursor"]))
for pid, rows in by.items():
    r = rows[0]
    keys = ("TRADEFEERATIO", "TRADEFEEUNIT", "TTRADEFEERATIO", "TTRADEFEEUNIT", "SPECLONGMARGINRATIO", "SPECSHORTMARGINRATIO")
    base = tuple(r[k] for k in keys)
    diffs = []
    for a in rows:
        cur = tuple(a[k] for k in keys)
        if cur != base:
            diffs.append((a["INSTRUMENTID"], cur))
    print(
        f"{pid:6} {r.get('PRODUCTNAME')} n={len(rows):3} "
        f"feeR={r['TRADEFEERATIO']} feeU={r['TRADEFEEUNIT']} "
        f"tR={r['TTRADEFEERATIO']} tU={r['TTRADEFEEUNIT']} "
        f"mL={r['SPECLONGMARGINRATIO']} mS={r['SPECSHORTMARGINRATIO']} "
        f"delivR={r.get('COMMODITYDELIVFEERATIO')} delivU={r.get('COMMODITYDELIVFEEUNIT')} "
        f"diffs={len(diffs)}"
    )
    for d in diffs[:8]:
        print("   ", d)

opt = (p / "shfe_opt_js_20261211.dat").read_text(encoding="utf-8")[:2500]
print("--- OPT HEAD ---")
print(opt[:2500])
