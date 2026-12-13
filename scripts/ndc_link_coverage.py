"""How much of the dispensing panel links to the FDA product listing, by year.

The panel joins Medicaid dispensing records to FDA's drug listing on the national drug
code. The listing is a current-state resource, so a product withdrawn years ago may no
longer appear in it, and this study is about labelers leaving markets: if departed products
were disproportionately missing from the join, the cohort would be selected on the outcome.
The possibility cannot be eliminated without an archived listing for every quarter, but it
can be bounded, which is what this stage does. It reports, per year, the dispensing records
and prescriptions present in the panel, how many join the listing, and how many are dropped
for having no listing entry at all.

A link rate that is high and flat across the panel leaves little room for the bias. A rate
that falls away in the early years would be evidence of it.

Writes results/ndc_link_coverage.{json,csv}.
"""
import os, sys, glob, json, csv
import duckdb

_ROOT = os.environ.get("PSDR_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_DATA = os.environ.get("RESEARCH_ROOT") or os.path.dirname(_ROOT)
_PARTS = os.environ.get("SDUD_PARTS") or (_DATA + "/sdud_parts/*.parquet")
R = f"{_ROOT}/results"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _stable_json import stable

px = sorted(glob.glob(_PARTS))
if not px:
    sys.exit(f"no panel parts at {_PARTS}")
XW = "/tmp/xw_route.parquet"
if not os.path.exists(XW):
    sys.exit(f"{XW} is missing; run rebuild_xw_route.py first")

con = duckdb.connect(); con.execute("SET memory_limit='2000MB'")
rows = con.execute(f"""
  SELECT n.yr AS year,
         COUNT(*)                                            AS records,
         SUM(n.rx)                                           AS prescriptions,
         COUNT(*) FILTER (WHERE xw.generic IS NOT NULL)      AS records_linked,
         SUM(n.rx) FILTER (WHERE xw.generic IS NOT NULL)     AS prescriptions_linked,
         COUNT(*) FILTER (WHERE xw.generic IS NULL)          AS records_unlinked,
         SUM(n.rx) FILTER (WHERE xw.generic IS NULL)         AS prescriptions_unlinked
  FROM read_parquet({px!r}) n
  LEFT JOIN read_parquet('{XW}') xw
    ON xw.lab = lpad(n.lab,5,'0') AND xw.pcode = lpad(n.pcode,4,'0')
  WHERE n.rx IS NOT NULL
  GROUP BY 1 ORDER BY 1""").fetchall()

out, worst, first, last = [], None, None, None
for (yr, rec, rx, recl, rxl, recu, rxu) in rows:
    rec, rx = rec or 0, float(rx or 0)
    recl, rxl = recl or 0, float(rxl or 0)
    r_rec = 100 * recl / rec if rec else 0.0
    r_rx = 100 * rxl / rx if rx else 0.0
    out.append(dict(year=yr, records=rec, records_linked=recl,
                    records_unlinked=recu or 0,
                    record_link_pct=round(r_rec, 2),
                    prescriptions=round(rx, 1), prescriptions_linked=round(rxl, 1),
                    prescriptions_unlinked=round(float(rxu or 0), 1),
                    volume_link_pct=round(r_rx, 2)))
    worst = r_rx if worst is None else min(worst, r_rx)
    if first is None: first = r_rx
    last = r_rx

# where the analysed events sit, since that is what the coverage gradient bears on
_ev = f"{R}/near_sole_event_flow.csv"
_cohort_yrs, _cov_at_cohort = [], None
if os.path.exists(_ev):
    _obs = [r for r in csv.DictReader(open(_ev)) if r["stage"] == "observed"]
    _cohort_yrs = sorted({int(r["event_quarter"][:4]) for r in _obs})
    _by_yr = {o["year"]: o["volume_link_pct"] for o in out}
    _cov_at_cohort = min(_by_yr.get(y, 0) for y in _cohort_yrs) if _cohort_yrs else None

res = {"years": len(out), "volume_link_pct_min": round(worst or 0, 2),
       "cohort_event_years": _cohort_yrs,
       "volume_link_pct_min_in_cohort_years": _cov_at_cohort,
       "volume_link_pct_first_year": round(first or 0, 2),
       "volume_link_pct_last_year": round(last or 0, 2),
       "volume_link_pct_range": round((max(o["volume_link_pct"] for o in out)
                                       - min(o["volume_link_pct"] for o in out)), 2),
       "record_link_pct_min": round(min(o["record_link_pct"] for o in out), 2),
       "note": ("Per-year link rate of dispensing records to the FDA product listing. The "
                "listing is current-state, so a product long off the market may be absent "
                "from it; this bounds how much dispensing that could affect. It does not "
                "identify which absent products were discontinued, which would need an "
                "archived listing per quarter.")}
json.dump(stable(res), open(f"{R}/ndc_link_coverage.json", "w"), indent=1, sort_keys=True)
with open(f"{R}/ndc_link_coverage.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(out[0].keys())); w.writeheader(); w.writerows(out)

print(f"{'year':6}{'records':>12}{'linked %':>10}{'prescriptions':>16}{'linked %':>10}")
for o in out:
    print(f"{o['year']:<6}{o['records']:>12,}{o['record_link_pct']:>10.2f}"
          f"{o['prescriptions']:>16,.0f}{o['volume_link_pct']:>10.2f}")
print(f"\nvolume link rate: {res['volume_link_pct_min']} percent at worst, "
      f"range {res['volume_link_pct_range']} points across {res['years']} years")
print("wrote results/ndc_link_coverage.{json,csv}")
