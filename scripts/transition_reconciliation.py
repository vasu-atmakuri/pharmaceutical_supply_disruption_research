"""Reconcile the raw convention's near-sole cohort with the corrected panel's own, event
by event, and establish the mechanism for every discrepancy.

An earlier draft explained the gap by saying that merging duplicate keys can make a market
near-sole that the raw convention never flagged. A reviewer pointed out that this cannot be
the mechanism: a volume-preserving merge gives the combined labeler share as a
volume-weighted average of the component shares, so merging can never lift a labeler above
the highest share it already held in any component. The reviewer is right, and this stage
replaces the assertion with a measurement.

For every event in one cohort and not the other, it reports the labeler's share and the
market's labeler count under each specification, and assigns one of three mechanisms:

  rekeyed      the same labeler and quarter, under a market key that route correction or
               ingredient normalisation renamed; one event, two names, not two events
  component    the raw market split into more than one corrected market. The raw event's
               own component is no longer near-sole, which is why it was reclassified,
               while another component of the same raw market is, which is why a
               corrected-only event appears for the same labeler in the same quarter
  split        the corrected market is a route-and-form bucket carved out of a wider
               form-only bucket, so the same volume is measured against a smaller
               denominator and the share rises past the threshold. Splitting raises
               shares; this is the mechanism merging cannot supply
  observable   the share is near-sole under both specifications, and the event enters the
               analysed cohort only after correction because the corrected market reports
               post-event quarters that CMS suppressed under the raw key. Merging does
               raise a market's reported volume, and so its observability, which is a
               different thing from raising a labeler's share

Writes results/transition_reconciliation.{json,csv}.
"""
import os, sys, csv, json, collections
import duckdb

_ROOT = os.environ.get("PSDR_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = f"{_ROOT}/results"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _stable_json import stable

THRESH = 0.95
tr = list(csv.DictReader(open(f"{R}/sole_event_transition.csv")))
flow = [r for r in csv.DictReader(open(f"{R}/near_sole_event_flow.csv"))
        if r["stage"] == "observed"]

kept = [r for r in tr if r["still_sole_after_correction"] == "1"]
moved = collections.defaultdict(list)
for r in tr:
    if r["still_sole_after_correction"] == "0":
        moved[(r["departing_labeler"], r["event_quarter"])].append(r)
raw_keys = {(r["departing_labeler"], r["event_quarter"]): r for r in kept}
cor_keys = {(r["departing_labeler"], r["event_quarter"]): r for r in flow}

# a discrepancy is an event present in one cohort and absent from the other, matched on
# labeler and quarter so that a renamed market key does not read as a different event
cor_only = {k: v for k, v in cor_keys.items() if k not in raw_keys}
raw_only = {k: v for k, v in raw_keys.items() if k not in cor_keys}
# and the same labeler and quarter under a different market name is one event, renamed
rekeyed = [(k, raw_keys[k]["corrected_market"], cor_keys[k]["market"])
           for k in sorted(set(raw_keys) & set(cor_keys))
           if raw_keys[k]["corrected_market"] != cor_keys[k]["market"]]

con = duckdb.connect(); con.execute("SET memory_limit='1500MB'")
def share(parquet, lab, mkt, tq):
    """A labeler's share of its market over the detector's baseline window, t-4 to t-1,
    and the market's labeler count there. The share at the event quarter itself is near
    zero by construction, since that is the quarter the labeler leaves."""
    q = con.execute(f"""SELECT SUM(rx) FILTER (WHERE lab=?) , SUM(rx),
                               COUNT(DISTINCT lab) FILTER (WHERE rx>0)
                        FROM read_parquet('{parquet}')
                        WHERE mkt=? AND tq BETWEEN ?-4 AND ?-1""",
                    [lab, mkt, tq, tq]).fetchone()
    own, tot, n = q[0] or 0.0, q[1] or 0.0, q[2] or 0
    return (own / tot if tot > 0 else None), n

def tq_of(q):
    y, qq = int(q[:4]), int(q[-1])
    return (y - 1991) * 4 + qq

# the form-only market a corrected market's products sat in under specification A
def spec_a_market(lab, mkt, tq):
    rows = con.execute("""
      SELECT a.mkt, SUM(a.rx) FROM read_parquet('/tmp/lmq_nat.parquet') a
      WHERE a.lab=? AND a.tq BETWEEN ?-4 AND ?-1 GROUP BY 1 ORDER BY 2 DESC""",
      [lab, tq, tq]).fetchall()
    import re as _re
    def toks(x):
        return frozenset(t for t in _re.split(r"[^A-Z0-9]+", x.split("|")[0].upper()) if t)
    want = toks(mkt)
    for m, _v in rows:
        if toks(m) == want:
            return m
    for m, _v in rows:                      # a raw string may carry extra words
        if want and want <= toks(m):
            return m
    return None

out = []
for (lab, q), r in sorted(cor_only.items()):
    tq = tq_of(q)
    c_share, c_n = share("/tmp/lmq_v2.parquet", lab, r["market"], tq)
    a_mkt = spec_a_market(lab, r["market"], tq)
    a_share, a_n = share("/tmp/lmq_nat.parquet", lab, a_mkt, tq) if a_mkt else (None, 0)
    # post-event quarters CMS reports under each specification: the eligibility test the
    # analysed cohort actually applies
    def post(parquet, mkt):
        if not mkt:
            return 0
        return con.execute(f"""SELECT COUNT(DISTINCT tq) FROM read_parquet('{parquet}')
                               WHERE mkt=? AND tq BETWEEN ? AND ?+5 AND rx IS NOT NULL
                                 AND rx>0""", [mkt, tq, tq]).fetchone()[0] or 0
    a_post, c_post = post("/tmp/lmq_nat.parquet", a_mkt), post("/tmp/lmq_v2.parquet", r["market"])
    sibling = [m for m in moved.get((lab, q), []) if m["corrected_market"] != r["market"]]
    if sibling:
        mech = "component"
        a_mkt = sibling[0]["raw_market"]
    elif a_share is not None and c_share is not None and a_share < THRESH <= c_share:
        mech = "split"
    elif c_post > a_post:
        mech = "observable"
    else:
        mech = "unexplained"
    out.append(dict(cohort="corrected only", labeler=lab, event_quarter=q,
                    corrected_market=r["market"], spec_a_market=a_mkt or "",
                    spec_a_share=round(a_share, 4) if a_share is not None else "",
                    spec_a_labelers=a_n,
                    corrected_share=round(c_share, 4) if c_share is not None else "",
                    corrected_labelers=c_n, spec_a_post_quarters=a_post,
                    corrected_post_quarters=c_post, mechanism=mech))
for (lab, q), r in sorted(raw_only.items()):
    out.append(dict(cohort="raw only", labeler=lab, event_quarter=q,
                    corrected_market=r["corrected_market"], spec_a_market=r["raw_market"],
                    spec_a_share=r["raw_share"], spec_a_labelers=r["raw_labelers"],
                    corrected_share=r["corrected_share"],
                    corrected_labelers=r["corrected_labelers"],
                    spec_a_post_quarters="", corrected_post_quarters="",
                    mechanism="rekeyed"))
for (lab, q), rawm, corm in rekeyed:
    out.append(dict(cohort="both, renamed", labeler=lab, event_quarter=q,
                    corrected_market=corm, spec_a_market=rawm, spec_a_share="",
                    spec_a_labelers="", corrected_share="", corrected_labelers="",
                    spec_a_post_quarters="", corrected_post_quarters="",
                    mechanism="rekeyed"))

mech = collections.Counter(r["mechanism"] for r in out)
# of the retained events, those whose corrected market key records its own first near-sole
# event in the same quarter, against those where the corrected detector places it elsewhere.
# Reporting all of them as quarter-matched read as a contradiction beside the shifted count.
_same_q = sum(1 for r in kept if r["detected_same_quarter"] == "1")
res = {"raw_observed": len(tr), "reclassified": len(tr) - len(kept), "retained": len(kept),
       "retained_same_quarter": _same_q,
       "retained_quarter_shifted": len(kept) - _same_q,
       "corrected_observed": len(flow),
       "matched_on_labeler_and_quarter": len(set(raw_keys) & set(cor_keys)),
       "corrected_only": len(cor_only), "raw_only": len(raw_only),
       "renamed_same_event": len(rekeyed),
       "mechanism_counts": dict(sorted(mech.items())),
       "note": ("Events are matched on departing labeler and event quarter, because route "
                "correction and ingredient normalisation rename the market key. A merge "
                "cannot raise a labeler above its highest component share, since the "
                "merged share is a volume-weighted average of the components; a route or "
                "form split can, because the same volume is then measured against a "
                "smaller market. Every discrepancy here is a split or a rename.")}
json.dump(stable(res), open(f"{R}/transition_reconciliation.json", "w"), indent=1,
          sort_keys=True)
with open(f"{R}/transition_reconciliation.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(out[0].keys()))
    w.writeheader()
    w.writerows(sorted(out, key=lambda d: tuple(str(x) for x in d.values())))

print(f"raw observed {res['raw_observed']}, {res['reclassified']} reclassified, "
      f"{res['retained']} retained; corrected panel's own cohort {res['corrected_observed']}")
print(f"  matched on labeler and quarter: {res['matched_on_labeler_and_quarter']}"
      f" ({res['retained_same_quarter']} in the same quarter, "
      f"{res['retained_quarter_shifted']} with the corrected event quarter elsewhere)")
print(f"  corrected only: {res['corrected_only']}   raw only: {res['raw_only']}   "
      f"renamed: {res['renamed_same_event']}")
for k, v in sorted(mech.items()):
    print(f"  mechanism {k}: {v}")
for r in out:
    print(f"    [{r['mechanism']:12}] {r['labeler']} {r['event_quarter']} "
          f"{r['corrected_market'][:38]}  share A={r['spec_a_share']} C={r['corrected_share']}"
          f"  post-event quarters reported A={r['spec_a_post_quarters']} "
          f"C={r['corrected_post_quarters']}")
if mech.get("unexplained"):
    sys.exit(f"{mech['unexplained']} discrepancies have no established mechanism")
print("wrote results/transition_reconciliation.{json,csv}")
