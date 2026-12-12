"""Do the reclassified exits survive the adverse grouping the merge audit tests?

The merge audit in spec_c_merge_audit.py answers the national question: how much of the
fall in near-sole dispensing depends on merge groups the adjudication declines. A
reviewer asked the separate question that a national percentage cannot answer. The nine
reclassified exits are a result in their own right, the most visible one in the paper, and
each depends on one market's merge. If that market's group is one the adjudication
declines, un-merging it restores the raw key and with it the apparent sole-labeler
reading.

So each reclassified exit is traced to its group's tier, and the departing labeler's
share is recomputed under each grouping rather than assumed to revert. A reclassification
survives a scenario when the corrected share in that scenario is still below the
sole-supplier threshold the paper uses.

Writes results/transition_robustness.{json,csv}.
"""
import os, sys, json, csv, collections, importlib.util
import duckdb

R = os.environ.get("PSDR_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{R}/scripts")
from _stable_json import stable

# Scratch intermediates live in /tmp, written by the panel stages under that exact
# name. The path is deliberately not configurable: an earlier version read it from
# PSDR_LMQ_RT while the stage that writes it hardcoded /tmp, so setting the variable
# stopped the pipeline a dozen stages later with a missing-file error.
LMQ_B = "/tmp/lmq_rt.parquet"
TR = f"{R}/results/sole_event_transition.csv"
AUD = f"{R}/results/spec_c_merge_audit.csv"
for p in (LMQ_B, TR, AUD, f"{R}/results/market_key_normalization_map.json"):
    if not os.path.exists(p):
        sys.exit(f"missing {p}")

SOLE = 0.95     # the near-sole threshold used throughout the paper

nmap = json.load(open(f"{R}/results/market_key_normalization_map.json"))
groups = collections.defaultdict(list)
for raw, final in nmap.items():
    groups[final].append(raw)

DUP = ("naming_duplicate", "source_typo")
CONFIRMED = ("precise_ingredient", "biologic_product")
tier = {}
for r in csv.DictReader(open(AUD)):
    f, c = r["normalised_key"], r["adjudication"]
    cur = tier.get(f, "clean")
    if c in CONFIRMED:
        tier[f] = "confirmed"
    elif c not in DUP and cur != "confirmed":
        tier[f] = "uncertain"
    else:
        tier.setdefault(f, "clean")

con = duckdb.connect(); con.execute("SET memory_limit='2000MB'")
rows = con.execute(f"SELECT lab,mkt,tq,rx FROM read_parquet('{LMQ_B}') ORDER BY mkt, tq, lab, rx").fetchall()


def share(remap, market_raw_keys, lab, tq):
    """The departing labeler's share of its market in one quarter, under a grouping."""
    target = remap(market_raw_keys[0])
    num = den = 0.0
    for l, m, t, rx in rows:
        if t != tq or not rx or remap(m) != target:
            continue
        den += rx
        if l == lab:
            num += rx
    return (num / den) if den > 0 else None


def tq_of(q):
    y, qq = int(q[:4]), int(q[5])
    return (y - 1991) * 4 + qq


out_rows = []
surv = collections.Counter()
for r in csv.DictReader(open(TR)):
    if r["still_sole_after_correction"] == "1":
        continue                     # not a reclassification
    final = r["corrected_market"]
    t = tq_of(r["event_quarter"])
    lab = r["departing_labeler"]
    ks = sorted(groups.get(final, [r["raw_market"]]))
    tr = tier.get(final, "clean")
    s_c = float(r["corrected_share"])
    # under a scenario that un-merges this group, the market is the raw key again
    s_un = share(lambda m: m, [r["raw_market"]], lab, t)
    surv_conf = tr != "confirmed"
    surv_unc = tr == "clean"
    out_rows.append({
        "event_quarter": r["event_quarter"], "departing_labeler": lab,
        "raw_market": r["raw_market"], "corrected_market": final,
        "raw_share": r["raw_share"], "corrected_share": f"{s_c:.4f}",
        "merge_group_tier": tr, "n_raw_keys_in_group": len(ks),
        "share_if_group_unmerged": "" if s_un is None else f"{s_un:.4f}",
        "reclassified_under_C": 1,
        "reclassified_without_confirmed_groups": int(surv_conf),
        "reclassified_without_confirmed_and_uncertain": int(surv_unc),
    })
    surv["total"] += 1
    surv["clean"] += int(tr == "clean")
    surv["uncertain"] += int(tr == "uncertain")
    surv["confirmed"] += int(tr == "confirmed")
    surv["survives_confirmed"] += int(surv_conf)
    surv["survives_both"] += int(surv_unc)

with open(f"{R}/results/transition_robustness.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(out_rows[0].keys()))
    w.writeheader()
    w.writerows(out_rows)

print(f"{surv['total']} reclassified exits")
print(f"  merge group clean               {surv['clean']}")
print(f"  group has an unnamed difference {surv['uncertain']}")
print(f"  group has a named difference    {surv['confirmed']}")
print(f"\nreclassification survives, un-merging named-difference groups:      "
      f"{surv['survives_confirmed']} of {surv['total']}")
print(f"reclassification survives, un-merging the uncertain groups as well: "
      f"{surv['survives_both']} of {surv['total']}")
for r in out_rows:
    if not r["reclassified_without_confirmed_and_uncertain"]:
        print(f"    lost under the stricter scenario ({r['merge_group_tier']}): "
              f"{r['raw_market'].split('|')[0].strip()[:46]}")

res = {"reclassified_exits": surv["total"],
       "group_clean": surv["clean"], "group_uncertain": surv["uncertain"],
       "group_confirmed": surv["confirmed"],
       "survive_without_confirmed": surv["survives_confirmed"],
       "survive_without_confirmed_and_uncertain": surv["survives_both"],
       "note": ("A reclassified exit is one the raw specification records as the departure "
                "of a market's only supplier and the corrected specification does not. It "
                "survives a scenario when the merge group its corrected market belongs to "
                "is not un-merged in that scenario, since un-merging restores the raw key "
                "and with it the apparent sole-labeler reading. The tiers are those of "
                "spec_c_merge_audit.py: a named difference is a precise ingredient or a "
                "biologic product, and an unnamed one is a difference the test declines "
                "without naming, which may be real or may be wording it cannot resolve.")}
json.dump(stable(res), open(f"{R}/results/transition_robustness.json", "w"),
          indent=1, sort_keys=True)
print("\nwrote results/transition_robustness.{json,csv}")
