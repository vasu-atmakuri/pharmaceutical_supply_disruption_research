"""The most adverse specification the existing evidence supports.

The clinical and rule-based sensitivities are reported separately, and they do not nest:
groups the rule-based audit calls clean are among those the clinical assessment rejects.
Separating either alone therefore understates how much of the national correction depends
on a merge that some piece of evidence doubts. This stage separates the union of every
doubted group:

  clinically rejected      the assessment judged them not one market
  clinically unsure        the assessment declined to judge
  rule-flagged             the audit found a named product difference, or a difference it
                           could not name, inside the group
  RxNorm-discordant        the members do not share one base-ingredient signature

and recomputes the national near-sole dispensing share with all of them unmerged. The
result is not a bound on the true classification error, because no reference standard
establishes which merges are wrong; it is the figure that survives when every merge any
instrument used here doubts is undone.

Writes results/combined_conservative_sensitivity.json.
"""
import os, sys, json, csv, collections
import duckdb

_ROOT = os.environ.get("PSDR_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = f"{_ROOT}/results"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _stable_json import stable

LMQ_B = "/tmp/lmq_rt.parquet"          # specification B panel, as the other stages read it
if not os.path.exists(LMQ_B):
    sys.exit(f"{LMQ_B} is missing; run natpanel_route.py first")

nmap = json.load(open(f"{R}/market_key_normalization_map.json"))
rev = collections.defaultdict(list)
for raw, fin in nmap.items():
    rev[fin].append(raw)
merged = {f for f, ks in rev.items() if len(ks) > 1}

# ---- the four doubt sets, each as a set of normalised keys ----
clin = {r["normalised_key"]: r["clinical_verdict"]
        for r in csv.DictReader(open(f"{R}/clinical_adjudication_results.csv"))}
rejected = {k for k, v in clin.items() if v == "no"}
unsure = {k for k, v in clin.items() if v == "unsure"}

tiers = collections.defaultdict(set)
for r in csv.DictReader(open(f"{R}/spec_c_merge_audit.csv")):
    tiers[r["normalised_key"]].add(r["tier"])
flagged = {k for k, t in tiers.items() if t - {"duplicate"}}

# RxNorm contradicts a group when its members do not share one base-ingredient concept
# set. The group-level stage records that verdict per normalised key, so it is read rather
# than reconstructed.
discordant = set()
_rx = f"{R}/rxnorm_market_equivalence.csv"
if os.path.exists(_rx):
    _rows = list(csv.DictReader(open(_rx)))
    if _rows and "verdict" not in _rows[0]:
        sys.exit("rxnorm_market_equivalence.csv has no verdict column; this stage reads it")
    discordant = {r["normalised_key"] for r in _rows if r["verdict"] == "contradicted"}
    _n = json.load(open(f"{R}/rxnorm_market_equivalence.json"))["groups_contradicted"]
    if len(discordant) != _n:
        sys.exit(f"found {len(discordant)} contradicted groups in the csv against {_n} "
                 "in the json; the two must agree")

union = (rejected | unsure | flagged | discordant) & merged
print(f"merge groups: {len(merged)}")
for name, s in (("clinically rejected", rejected), ("clinically unsure", unsure),
                ("rule-flagged", flagged), ("RxNorm-discordant", discordant)):
    print(f"  {name:22} {len(s & merged)}")
print(f"  {'union':22} {len(union)}")

con = duckdb.connect(); con.execute("SET memory_limit='2000MB'")
brows = con.execute(f"SELECT lab,mkt,tq,rx FROM read_parquet('{LMQ_B}') "
                    "ORDER BY mkt, tq, lab, rx").fetchall()
def conc(remap):
    d = collections.defaultdict(dict)
    for lab, m, t, rx in brows:
        if not rx: continue
        mm = remap(m)
        d[(mm, t)][lab] = d[(mm, t)].get(lab, 0) + rx
    o = {}
    for k in sorted(d):
        v = d[k]
        tot = sum(v[l] for l in sorted(v))
        if tot <= 0: continue
        sh = sorted((v[l] / tot for l in sorted(v)), reverse=True)
        o[k] = dict(top=sh[0], rx=tot)
    return o
def sole_vol(X):
    tot = sum(v["rx"] for v in X.values())
    return sum(v["rx"] for v in X.values() if v["top"] >= .95) / tot

union_raw = {k for f in union for k in rev.get(f, [])}
C = sole_vol(conc(lambda m: nmap.get(m, m)))
U = sole_vol(conc(lambda m: m if m in union_raw else nmap.get(m, m)))
A = json.load(open(f"{R}/concentration_abc.json"))["A"]["sole_vol"]

out = {"merge_groups": len(merged),
       "clinically_rejected": len(rejected & merged),
       "clinically_unsure": len(unsure & merged),
       "rule_flagged": len(flagged & merged),
       "rxnorm_discordant": len(discordant),
       "union_groups": len(union),
       "union_raw_keys": len(union_raw),
       "sole_vol_A": A, "sole_vol_C": C, "sole_vol_combined": U,
       "share_of_fall_surviving_combined": 100 * (U - A) / (C - A),
       "note": ("The union of every merge group that the clinical assessment rejected or "
                "left unsure, that the rule-based audit flagged, or whose members RxNorm "
                "does not place under one base ingredient, separated together. The four "
                "sets overlap, so the union is smaller than their sum. This is the most "
                "adverse specification the evidence collected here supports, and it is "
                "not a bound on the true classification error: no reference standard "
                "establishes which merges are wrong.")}
json.dump(stable(out), open(f"{R}/combined_conservative_sensitivity.json", "w"),
          indent=1, sort_keys=True)
print(f"\nnear-sole dispensing share")
print(f"  specification A, raw                      {100*A:.2f}")
print(f"  specification C, published                {100*C:.2f}")
print(f"  C with every doubted group separated      {100*U:.2f}  "
      f"({100*(U-A)/(C-A):.1f} percent of the fall survives)")
print("wrote results/combined_conservative_sensitivity.json")
