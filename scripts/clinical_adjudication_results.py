"""What an independent clinical reading says about the merges, and how far the rules agree.

Every adjudication in this paper up to here is made by rules we wrote: a lexical test over
product names and FDA structured substances, checked against RxNorm's ingredient
hierarchy. RxNorm is an outside authority on ingredient identity and not on market
substitutability, which is the question the market definition actually asks. A reviewer
pressed that distinction through several rounds and was right to.

This stage reads the completed clinical adjudication. A co-author with clinical training,
working from the product names, the route-and-form bucket and the dispensing volume, and
not from the pipeline's verdict, judged each merge group: one market, not one market, or
unsure. The sheet was blinded, in that the normalised key and the rule's own
classification were held back in a separate key file and joined only here.

Two things come out of it. An agreement rate between the merges this paper performs and a
clinician's reading of them, which is the external check on substitutability that RxNorm
cannot provide. And a cross-tabulation against the rule's own tiers, which says whether a
lexical test predicts a clinical reading or merely correlates with one. Cohen's kappa is
reported for the second, with the caveat that one rater is an algorithm.

Writes results/clinical_adjudication_results.{json,csv}.
"""
import os, sys, csv, json, collections

R = os.environ.get("PSDR_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{R}/scripts")
from _stable_json import stable

# The adjudication came back as a workbook, because that is what a person fills in, but
# the released artifact and the stage's input are the CSV exported from it: a stage that
# needs a spreadsheet library to reproduce a published number is a stage that will not
# reproduce on a clean checkout.
SHEET_CSV = f"{R}/results/clinical_adjudication_completed.csv"
SHEET_XLSX = f"{R}/results/clinical_adjudication_completed.xlsx"
KEY = f"{R}/results/clinical_adjudication_key.csv"
AUD = f"{R}/results/spec_c_merge_audit.csv"
for p in (KEY, AUD):
    if not os.path.exists(p):
        sys.exit(f"missing {p}")

verdict = {}
if os.path.exists(SHEET_CSV):
    for row in csv.DictReader(open(SHEET_CSV)):
        mid = (row.get("merge_id") or "").strip()
        if not mid:
            continue
        verdict[mid] = dict(
            same_market=(row.get("same_market") or "").strip().lower(),
            confidence=(row.get("confidence") or "").strip().lower(),
            why=(row.get("why") or "").strip(),
            names=(row.get("product_names_as_reported") or "").strip(),
            bucket=(row.get("route_and_form") or "").strip())
elif os.path.exists(SHEET_XLSX):
    from openpyxl import load_workbook          # only needed to re-export the CSV
    ws = load_workbook(SHEET_XLSX, data_only=True).active
    hdr = {str(ws.cell(2, c).value): c for c in range(1, ws.max_column + 1)}
    for need in ("merge_id", "same_market", "confidence", "why"):
        if need not in hdr:
            sys.exit(f"the returned sheet has no {need} column; got {sorted(hdr)}")
    for r in range(3, ws.max_row + 1):
        mid = ("" if ws.cell(r, hdr["merge_id"]).value is None
               else str(ws.cell(r, hdr["merge_id"]).value)).strip()
        if not mid:
            continue
        g = lambda name: ("" if ws.cell(r, hdr[name]).value is None
                          else str(ws.cell(r, hdr[name]).value)).strip()
        verdict[mid] = dict(same_market=g("same_market").lower(),
                            confidence=g("confidence").lower(), why=g("why"),
                            names=g("product_names_as_reported"),
                            bucket=g("route_and_form"))
else:
    sys.exit(f"missing {SHEET_CSV}")
if not verdict:
    sys.exit("the returned adjudication has no rows")

key = {r["merge_id"]: r for r in csv.DictReader(open(KEY))}
missing = sorted(set(verdict) - set(key))
if missing:
    sys.exit(f"{len(missing)} returned merge_ids are not in the key file, e.g. {missing[:3]}")
unanswered = sorted(k for k in key if k not in verdict)

# the rule's own tier for each normalised key, from the specification C merge audit
DUP = ("naming_duplicate", "source_typo")
CONFIRMED = ("precise_ingredient", "biologic_product")
tier = {}
for r in csv.DictReader(open(AUD)):
    f, c = r["normalised_key"], r["adjudication"]
    if c in CONFIRMED:
        tier[f] = "confirmed difference"
    elif c not in DUP and tier.get(f) != "confirmed difference":
        tier[f] = "uncertain"
    else:
        tier.setdefault(f, "clean")

rows, xt = [], collections.Counter()
conf_by_verdict = collections.Counter()
for mid, v in sorted(verdict.items()):
    nk = key[mid]["normalised_key"]
    t = tier.get(nk, "clean")
    rows.append({"merge_id": mid, "normalised_key": nk,
                 "n_raw_keys": key[mid]["n_raw_keys"],
                 "route_and_form": v["bucket"],
                 "product_names": v["names"],
                 "clinical_verdict": v["same_market"],
                 "clinical_confidence": v["confidence"],
                 "clinical_reason": v["why"],
                 "rule_tier": t})
    xt[(v["same_market"], t)] += 1
    conf_by_verdict[(v["same_market"], v["confidence"])] += 1

n = len(rows)
yes = sum(1 for r in rows if r["clinical_verdict"] == "yes")
no = sum(1 for r in rows if r["clinical_verdict"] == "no")
unsure = sum(1 for r in rows if r["clinical_verdict"] == "unsure")
decided = yes + no
agree = yes / decided if decided else 0.0

# Cohen's kappa between the clinical verdict and the rule, on decided rows only, with the
# rule read as a binary: clean means the rule calls the group one market.
a = b = c_ = d = 0
for r in rows:
    if r["clinical_verdict"] not in ("yes", "no"):
        continue
    rule_yes = r["rule_tier"] == "clean"
    cl_yes = r["clinical_verdict"] == "yes"
    if cl_yes and rule_yes:
        a += 1
    elif cl_yes and not rule_yes:
        b += 1
    elif not cl_yes and rule_yes:
        c_ += 1
    else:
        d += 1
tot = a + b + c_ + d
po = (a + d) / tot if tot else 0.0
pe = (((a + b) * (a + c_) + (c_ + d) * (b + d)) / (tot * tot)) if tot else 0.0
kappa = (po - pe) / (1 - pe) if pe < 1 else 0.0

with open(f"{R}/results/clinical_adjudication_results.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)

print(f"{n} merge groups adjudicated by a clinical reader"
      + (f"; {len(unanswered)} left unanswered" if unanswered else ""))
print(f"  one market            {yes}")
print(f"  not one market        {no}")
print(f"  unsure                {unsure}")
print(f"\nagreement with the merges this paper performs: {yes}/{decided} = {agree:.3f}")
print(f"\ncross-tabulation against the rule's own tier:")
tiers = ["clean", "uncertain", "confirmed difference"]
print(f"  {'clinical':10}" + "".join(f"{t:>22}" for t in tiers))
for cv in ("yes", "no", "unsure"):
    print(f"  {cv:10}" + "".join(f"{xt[(cv,t)]:>22}" for t in tiers))
print(f"\nCohen's kappa, clinical against rule, decided rows only: {kappa:.3f} "
      f"(agreement {po:.3f}, chance {pe:.3f}, n={tot})")
print(f"  the rule calls one market and the clinician does not: {c_}")
print(f"  the clinician calls one market and the rule does not:  {b}")

print("\nthe groups the clinician rejects:")
for r in rows:
    if r["clinical_verdict"] == "no":
        print(f"  [{r['rule_tier']:20}] {r['product_names'][:78]}")
        if r["clinical_reason"]:
            print(f"       reason: {r['clinical_reason'][:100]}")

# Does the clinical reading touch the reported cohort? A rejected group whose market
# carries an analysed event or a reported reclassification matters far more than one in a
# market the paper never reports on.
_coh = set()
_cm = f"{R}/results/event_level_cohort_manifest.csv"
if os.path.exists(_cm):
    _coh = {r["market"] for r in csv.DictReader(open(_cm))}
_rec = set()
_tr = f"{R}/results/transition_robustness.csv"
if os.path.exists(_tr):
    _rec = {r["corrected_market"] for r in csv.DictReader(open(_tr))}
rejected = {r["normalised_key"] for r in rows if r["clinical_verdict"] == "no"}
unsure_k = {r["normalised_key"] for r in rows if r["clinical_verdict"] == "unsure"}
hit_coh = sorted(rejected & _coh)
hit_rec = sorted(rejected & _rec)
print(f"\nof the {len(rejected)} rejected groups, {len(hit_coh)} carry a market in the "
      f"analysed event cohort and {len(hit_rec)} carry a reported reclassification")
for h in hit_coh:
    print("    cohort market rejected:", h[:70])
for h in hit_rec:
    print("    reclassification market rejected:", h[:70])

# the national effect of accepting the clinical reading
import duckdb, numpy as np
# Scratch intermediates live in /tmp, written by the panel stages under that exact
# name. The path is deliberately not configurable: an earlier version read it from
# PSDR_LMQ_RT while the stage that writes it hardcoded /tmp, so setting the variable
# stopped the pipeline a dozen stages later with a missing-file error.
LMQ_B = "/tmp/lmq_rt.parquet"
clin = {}
if os.path.exists(LMQ_B):
    nmap = json.load(open(f"{R}/results/market_key_normalization_map.json"))
    con = duckdb.connect(); con.execute("SET memory_limit='2000MB'")
    brows = con.execute(f"SELECT lab,mkt,tq,rx FROM read_parquet('{LMQ_B}') ORDER BY mkt, tq, lab, rx").fetchall()
    rev = collections.defaultdict(list)
    for raw, fin in nmap.items():
        rev[fin].append(raw)
    rej_raw = {k for f in rejected for k in rev.get(f, [])}
    uns_raw = {k for f in (rejected | unsure_k) for k in rev.get(f, [])}

    def conc(remap):
        d = collections.defaultdict(dict)
        for lab, m, t, rx in brows:
            if not rx: continue
            mm = remap(m)
            d[(mm, t)][lab] = d[(mm, t)].get(lab, 0) + rx
        o = {}
        for k, v in d.items():
            tot = sum(v.values())
            if tot <= 0: continue
            sh = sorted((x / tot for x in v.values()), reverse=True)
            o[k] = dict(n=len(v), top=sh[0], rx=tot)
        return o

    def sole_vol(X):
        tot = sum(v["rx"] for v in X.values())
        return sum(v["rx"] for v in X.values() if v["top"] >= .95) / tot

    C = sole_vol(conc(lambda m: nmap.get(m, m)))
    Cr = sole_vol(conc(lambda m: m if m in rej_raw else nmap.get(m, m)))
    Cu = sole_vol(conc(lambda m: m if m in uns_raw else nmap.get(m, m)))
    A = json.load(open(f"{R}/results/concentration_abc.json"))["A"]["sole_vol"]
    clin = {"sole_vol_C": C, "sole_vol_clinical": Cr, "sole_vol_clinical_with_unsure": Cu,
            "share_of_fall_surviving_clinical": 100*(Cr-A)/(C-A),
            "share_of_fall_surviving_clinical_with_unsure": 100*(Cu-A)/(C-A)}
    print(f"\nnear-sole dispensing share")
    print(f"  specification A, raw                        {100*A:.2f}")
    print(f"  specification C, published                  {100*C:.2f}")
    print(f"  C with the clinically rejected groups split {100*Cr:.2f}  "
          f"({100*(Cr-A)/(C-A):.1f} percent of the fall survives)")
    print(f"  and the unsure ones split as well           {100*Cu:.2f}  "
          f"({100*(Cu-A)/(C-A):.1f} percent)")

# Construct check. The market being validated is ingredient, route and form aggregated
# over strength and package size, which is not the same construct as interchangeability at
# the point of dispensing: two strengths of one product belong to one market and are not
# interchangeable in a single prescription. The sheet asked for a market verdict, but the
# only way to show which construct the adjudicator actually applied is her own written
# reasons, so they are classified here against the two constructs. A verdict of one market
# whose reason states that members are not interchangeable is direct evidence that the two
# were kept apart. A rejection resting on strength or dose alone, with no distinct product
# named, would be evidence that the stricter construct had been applied instead.
import re as _re
_INTERCH = _re.compile(r"interchang|substitut|AB[- ]rated", _re.I)
_STRENGTH = _re.compile(r"strength|potenc|\bdose|\bdosing|\bmg\b|\bmcg\b|\d+\s*%", _re.I)
# a reason names a distinct product when it names a release characteristic, a device or
# presentation, a formulation, a regimen, or a brand (a capitalised word that is not a
# sentence opener and not an ingredient word already in the group's names)
_DISTINCT = _re.compile(r"\bER\b|\bIR\b|\bXR\b|extended[- ]release|immediate[- ]release|"
                        r"liposom|prodrug|depot|patch|ointment|jelly|emulsion|solution|"
                        r"suspension|film|inhaler|nebuli[sz]|MDI|DPI|soft[- ]mist|ODT|"
                        r"buccal|sublingual|sprinkle|macrocrystal|monohydrate|regimen|"
                        r"EE[- ]only|bioavailab|formulation|kit|powder|ready[- ]to[- ]use", _re.I)
_yes_rows = [r for r in rows if r["clinical_verdict"] == "yes" and r["clinical_reason"]]
_nonyes = [r for r in rows if r["clinical_verdict"] in ("no", "unsure") and r["clinical_reason"]]
_yes_interch = [r for r in _yes_rows if _INTERCH.search(r["clinical_reason"])]
# a reason also names a distinct product when it names a word the group's own reported
# names do not contain and that is not an English word of the reason: in practice a brand.
def _names_a_brand(r):
    own = set(_re.findall(r"[A-Za-z]+", r["product_names"].upper()))
    caps = _re.findall(r"\b[A-Z][a-z]{3,}\b", r["clinical_reason"])
    return any(w.upper() not in own for w in caps[1:] if w.upper() not in _COMMON)
_COMMON = {"UNSALTED", "INCLUDES", "SULFATE", "SAME", "NAMES", "DIFFERENT", "WHICH",
           "THESE", "THEIR", "WITH", "NOT", "AND", "THE", "TYPE", "LIKELY", "MAY"}
_strength_only = [r for r in _nonyes
                  if _STRENGTH.search(r["clinical_reason"])
                  and not _DISTINCT.search(r["clinical_reason"])
                  and not _names_a_brand(r)]
_nonyes_distinct = [r for r in _nonyes if _DISTINCT.search(r["clinical_reason"])]
construct = {"yes_with_reason": len(_yes_rows),
             "yes_reason_flags_noninterchangeable": len(_yes_interch),
             "nonyes_with_reason": len(_nonyes),
             "nonyes_reason_names_distinct_product": len(_nonyes_distinct),
             "nonyes_reason_strength_only": len(_strength_only),
             "nonyes_reason_names_distinct_product_or_brand":
                 len([r for r in _nonyes if _DISTINCT.search(r["clinical_reason"])
                      or _names_a_brand(r)]),
             "strength_only_ids": sorted(r["merge_id"] for r in _strength_only)}
print("\nconstruct check")
print(f"  verdicts of one market whose reason notes non-interchangeability  "
      f"{len(_yes_interch)} of {len(_yes_rows)} reasoned acceptances")
print(f"  rejections and unsures naming a distinct product                  "
      f"{len(_nonyes_distinct)} of {len(_nonyes)}")
print(f"  rejections and unsures resting on strength or dose alone          "
      f"{len(_strength_only)}")

out = {"groups_adjudicated": n,
       "rejected_in_event_cohort": len(hit_coh),
       "rejected_in_reclassifications": len(hit_rec),
       **clin, **{f"construct_{k}": v for k, v in construct.items()},
       "unanswered": len(unanswered),
       "clinical_yes": yes, "clinical_no": no, "clinical_unsure": unsure,
       "decided": decided, "clinical_agreement": agree,
       "kappa": kappa, "kappa_po": po, "kappa_pe": pe, "kappa_n": tot,
       "rule_yes_clinician_no": c_, "clinician_yes_rule_no": b,
       "high_confidence": sum(1 for r in rows if r["clinical_confidence"] == "high"),
       "with_reason": sum(1 for r in rows if r["clinical_reason"]),
       **{f"xt_{cv}_{t.replace(' ','_')}": xt[(cv, t)]
          for cv in ("yes", "no", "unsure") for t in tiers},
       "note": ("A co-author with clinical training judged each merge group from the product "
                "names, the route-and-form bucket and the dispensing volume, without the "
                "normalised key or the rule's classification, which were held in a separate "
                "key file and joined only in this stage. Agreement is computed on groups "
                "given a verdict; unsure is reported and not scored either way. Cohen's "
                "kappa compares the clinical verdict with the rule read as a binary, where "
                "clean means the rule calls the group one market; one rater is an algorithm, "
                "so kappa measures how far a lexical test reproduces a clinical reading "
                "rather than agreement between two independent clinicians.")}
json.dump(stable(out), open(f"{R}/results/clinical_adjudication_results.json", "w"),
          indent=1, sort_keys=True)
print("\nwrote results/clinical_adjudication_results.{json,csv}")
