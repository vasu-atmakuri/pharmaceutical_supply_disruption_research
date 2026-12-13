"""Does the correction hold in the years where the product listing covers the dispensing?

The panel joins dispensing records to FDA's current drug listing, and that listing drops
products past their marketing end date, so coverage rises steeply across the panel:
ndc_link_coverage.py reports the gradient. An earlier draft argued that coverage cancels
from the A-against-C comparison because both are computed on the same linked records. That
argument is wrong, and two reviews said so: holding the observed population constant makes
the comparison paired, it does not make it representative. If the unlinked records differ
in fragmentation or naming, the correction measured on the linked ones need not carry to
them.

What can be done without an archived listing for every quarter is to recompute the whole
comparison on progressively later windows, where less of the dispensing is unlinked. If the
near-sole correction is stable as coverage rises from the high fifties to near complete,
the gradient is not driving it. If it shrinks, it is.

Writes results/coverage_window_sensitivity.{json,csv}.
"""
import os, sys, json, csv, collections
import duckdb

_ROOT = os.environ.get("PSDR_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = f"{_ROOT}/results"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _stable_json import stable

A_PANEL, C_PANEL = "/tmp/lmq_nat.parquet", "/tmp/lmq_v2.parquet"
for f in (A_PANEL, C_PANEL):
    if not os.path.exists(f):
        sys.exit(f"{f} is missing; run natpanel.py and build_v2.py first")

YMIN = (2016 - 1991) * 4 + 1          # the panel's first quarter, as the stages index it
WINDOWS = [2016, 2018, 2020, 2022, 2024]

cov = {}
_lc = f"{R}/ndc_link_coverage.csv"
if os.path.exists(_lc):
    cov = {int(r["year"]): float(r["volume_link_pct"])
           for r in csv.DictReader(open(_lc))}

con = duckdb.connect(); con.execute("SET memory_limit='2000MB'")
def rows(p):
    return con.execute(f"SELECT lab,mkt,tq,rx FROM read_parquet('{p}') "
                       "ORDER BY mkt, tq, lab, rx").fetchall()
RA, RC = rows(A_PANEL), rows(C_PANEL)

def sole_vol(data, tq_from):
    d = collections.defaultdict(dict)
    for lab, m, t, rx in data:
        if not rx or t < tq_from: continue
        d[(m, t)][lab] = d[(m, t)].get(lab, 0) + rx
    tot = sole = 0.0
    for k in sorted(d):
        v = d[k]
        s = sum(v[l] for l in sorted(v))
        if s <= 0: continue
        tot += s
        if max(v[l] for l in sorted(v)) / s >= .95: sole += s
    return (sole / tot if tot > 0 else None), tot

out = []
for y in WINDOWS:
    tq = (y - 1991) * 4 + 1
    a, rxa = sole_vol(RA, tq)
    c, rxc = sole_vol(RC, tq)
    if a is None or c is None: continue
    yrs = [yy for yy in cov if yy >= y]
    out.append(dict(window=f"{y}-2026",
                    first_year=y,
                    volume_link_pct_min=round(min(cov[yy] for yy in yrs), 2) if yrs else "",
                    volume_link_pct_mean=round(sum(cov[yy] for yy in yrs) / len(yrs), 2) if yrs else "",
                    prescriptions_A=round(rxa, 1),
                    sole_vol_A=round(100 * a, 2), sole_vol_C=round(100 * c, 2),
                    fall_pp=round(100 * (a - c), 2),
                    relative_reduction_pct=round(100 * (a - c) / a, 2)))

full = out[0]
res = {"windows": out,
       "relative_reduction_full_panel": full["relative_reduction_pct"],
       "relative_reduction_min": min(o["relative_reduction_pct"] for o in out),
       "relative_reduction_max": max(o["relative_reduction_pct"] for o in out),
       "relative_reduction_last_window": out[-1]["relative_reduction_pct"],
       "fall_pp_min": min(o["fall_pp"] for o in out),
       "fall_pp_max": max(o["fall_pp"] for o in out),
       "coverage_min_first_window": full["volume_link_pct_min"],
       "coverage_min_last_window": out[-1]["volume_link_pct_min"],
       "note": ("The A-against-C comparison recomputed on later windows, where less "
                "dispensing is unlinked to the product listing. Coverage is not a control "
                "variable here and this does not identify the unlinked records; it shows "
                "whether the correction depends on the years where coverage is poorest. "
                "Estimates remain conditional on the linked panel.")}
json.dump(stable(res), open(f"{R}/coverage_window_sensitivity.json", "w"), indent=1,
          sort_keys=True)
with open(f"{R}/coverage_window_sensitivity.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(out[0].keys())); w.writeheader(); w.writerows(out)

print(f"{'window':12}{'cov min %':>11}{'A %':>8}{'C %':>8}{'fall pp':>9}{'rel. red. %':>13}")
for o in out:
    print(f"{o['window']:12}{o['volume_link_pct_min']:>11}{o['sole_vol_A']:>8.2f}"
          f"{o['sole_vol_C']:>8.2f}{o['fall_pp']:>9.2f}{o['relative_reduction_pct']:>13.2f}")
print(f"\nrelative reduction across windows: {res['relative_reduction_min']:.2f} to "
      f"{res['relative_reduction_max']:.2f} percent")
print("wrote results/coverage_window_sensitivity.{json,csv}")
