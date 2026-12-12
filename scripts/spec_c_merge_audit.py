"""Adjudicate the merges specification C performs, and test the national result without them.

The external benchmark asked whether the normalisation merges too little. A reviewer then
asked the sharper question: whether it merges too much. Our own adjudication implies it
might, because among the key pairs RxNorm gives one ingredient signature and the rule
merges, some differ in precise ingredient, vehicle, release characteristic or biologic
product identity. Those are the paper's own merges, inside specification C, which
produces the headline national figure. So they are audited here rather than left to a
reader to worry about.

Every within-group pair of every specification C merge group is classified by
rxnorm_pair_adjudication.py's test, not only the pairs RxNorm happened to resolve to a
shared signature. A group is clean when every pair inside it is a naming duplicate or a
source typographic error, and suspect when any pair is a product difference. Suspect
groups are then un-merged, each raw key becoming its own market again, and the national
concentration measures are recomputed. That is a direct test of whether the headline
comparison depends on merges the adjudication cannot support.

Specification B is the panel keyed by raw ingredient string and route bucket, so mapping
its markets through the normalisation map reproduces specification C exactly, and leaving
the suspect groups unmapped produces the counterfactual. The reproduction is asserted
rather than assumed.

Writes results/spec_c_merge_audit.{json,csv}; the CSV is every within-group pair with its
class, which is the artifact needed to check these classifications independently.
"""
import os, sys, json, csv, collections, importlib.util
import duckdb, numpy as np

R = os.environ.get("PSDR_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{R}/scripts")
from _stable_json import stable

# Scratch intermediates live in /tmp, written by the panel stages under that exact
# name. The path is deliberately not configurable: an earlier version read it from
# PSDR_LMQ_RT while the stage that writes it hardcoded /tmp, so setting the variable
# stopped the pipeline a dozen stages later with a missing-file error.
LMQ_B = "/tmp/lmq_rt.parquet"
for p in (LMQ_B, f"{R}/results/market_key_normalization_map.json",
          f"{R}/results/concentration_abc.json"):
    if not os.path.exists(p):
        sys.exit(f"missing {p}")

spec = importlib.util.spec_from_file_location(
    "adj", f"{R}/scripts/rxnorm_pair_adjudication.py")
adj = importlib.util.module_from_spec(spec)
spec.loader.exec_module(adj)

spec2 = importlib.util.spec_from_file_location(
    "rme", f"{R}/scripts/rxnorm_market_equivalence.py")
rme = importlib.util.module_from_spec(spec2)
spec2.loader.exec_module(rme)

nmap = json.load(open(f"{R}/results/market_key_normalization_map.json"))
raw_subs = rme.raw_key_substances(nmap)
subs = {k: rme.components(v[0]) for k, v in raw_subs.items()}

groups = collections.defaultdict(list)
for raw, final in nmap.items():
    groups[final].append(raw)
merged = {f: sorted(ks) for f, ks in groups.items() if len(ks) > 1}

DUP = ("naming_duplicate", "source_typo")
# A confirmed product difference is one the test can name: a different precise
# ingredient, or a reference biologic against a biosimilar. The rest are uncertain: the
# test declines them because a word is unexplained or names a vehicle, which may be a
# real difference or may be wording the test cannot resolve. Keeping the two apart
# matters, because un-merging an uncertain group is a counterfactual and un-merging a
# confirmed one is a correction.
CONFIRMED = ("precise_ingredient", "biologic_product")
rows, clean = [], {}
bad_conf, bad_unc = {}, {}
cls = collections.Counter()
for final, ks in sorted(merged.items()):
    worst_c, worst_u = None, None
    for i in range(len(ks)):
        for j in range(i + 1, len(ks)):
            c = adj.classify(ks[i], ks[j], subs)
            cls[c] += 1
            rows.append({"normalised_key": final, "key_a": ks[i], "key_b": ks[j],
                         "adjudication": c,
                         "tier": ("duplicate" if c in DUP else
                                  "confirmed" if c in CONFIRMED else "uncertain"),
                         "fda_substances_a": "; ".join(subs.get(ks[i], [])),
                         "fda_substances_b": "; ".join(subs.get(ks[j], []))})
            if c in CONFIRMED and worst_c is None:
                worst_c = (ks[i], ks[j], c)
            elif c not in DUP and worst_u is None:
                worst_u = (ks[i], ks[j], c)
    if worst_c:
        bad_conf[final] = (ks, worst_c)
    elif worst_u:
        bad_unc[final] = (ks, worst_u)
    else:
        clean[final] = (ks, None)
suspect = {**bad_conf, **bad_unc}

with open(f"{R}/results/spec_c_merge_audit.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)

print(f"{len(merged)} specification C merge groups, {len(rows)} within-group pairs")
for k, n in cls.most_common():
    print(f"  {n:5}  {k}")
print(f"\n{len(clean)} groups clean, {len(bad_conf)} with a confirmed product "
      f"difference, {len(bad_unc)} uncertain")
for final, (ks, w_) in list(bad_conf.items())[:5]:
    print(f"    {w_[2]:20} {w_[0].split('|')[0].strip()[:34]} vs "
          f"{w_[1].split('|')[0].strip()[:34]}")

con = duckdb.connect(); con.execute("SET memory_limit='2000MB'")
brows = con.execute(f"SELECT lab,mkt,tq,rx FROM read_parquet('{LMQ_B}') ORDER BY mkt, tq, lab, rx").fetchall()
conf_keys = {k for ks, _ in bad_conf.values() for k in ks}
susp_keys = {k for ks, _ in suspect.values() for k in ks}


def conc(remap):
    d = collections.defaultdict(dict)
    for lab, m, t, rx in brows:
        if not rx:
            continue
        mm = remap(m)
        d[(mm, t)][lab] = d[(mm, t)].get(lab, 0) + rx
    out = {}
    for k, v in d.items():
        tot = sum(v.values())
        if tot <= 0:
            continue
        sh = sorted((x / tot for x in v.values()), reverse=True)
        out[k] = dict(n=len(v), top=sh[0], hhi=sum(s * s for s in sh), rx=tot)
    return out


def stats(X):
    tot = sum(v["rx"] for v in X.values())
    one = [v for v in X.values() if v["n"] == 1]
    sole = [v for v in X.values() if v["top"] >= .95]
    return dict(mq=len(X), one_sh=len(one) / len(X),
                one_vol=sum(v["rx"] for v in one) / tot,
                sole_sh=len(sole) / len(X),
                sole_vol=sum(v["rx"] for v in sole) / tot,
                mean_hhi=float(np.mean([v["hhi"] for v in X.values()])))


B = stats(conc(lambda m: m))
C = stats(conc(lambda m: nmap.get(m, m)))
Cc = stats(conc(lambda m: m if m in conf_keys else nmap.get(m, m)))
Cx = stats(conc(lambda m: m if m in susp_keys else nmap.get(m, m)))

ABC = json.load(open(f"{R}/results/concentration_abc.json"))
# the reconstruction must reproduce the published specifications, or the counterfactual
# below is being computed on a different panel from the one the paper reports
for tag, got in (("B", B), ("C", C)):
    for field in ("sole_vol", "one_vol", "mq"):
        a, b = ABC[tag][field], got[field]
        if abs(a - b) > (1e-9 if field != "mq" else 0):
            sys.exit(f"reconstruction of specification {tag} does not match "
                     f"concentration_abc.json on {field}: {a} vs {b}")
print("\nreconstruction of specifications B and C from the raw-key panel matches the "
      "published values")

hdr = f"{'specification':<46}{'mkt-qtrs':>10}{'1 labeler':>11}{'vol':>9}{'top>=95%':>10}{'vol':>9}"
print("\n" + hdr); print("-" * len(hdr))
for tag, r in (("A raw string, form bucket (published)", None),
               ("B route-and-form, raw string", B),
               ("C route-and-form, normalised (published)", C),
               ("C without the confirmed-difference groups", Cc),
               ("C without those and the uncertain ones too", Cx)):
    if r is None:
        a = ABC["A"]
        print(f"{tag:<46}{a['mq']:>10,}{a['one_sh']:>10.1%}{a['one_vol']:>9.2%}"
              f"{a['sole_sh']:>10.1%}{a['sole_vol']:>9.2%}")
        continue
    print(f"{tag:<46}{r['mq']:>10,}{r['one_sh']:>10.1%}{r['one_vol']:>9.2%}"
          f"{r['sole_sh']:>10.1%}{r['sole_vol']:>9.2%}")

dA, dC, dCc, dCx = ABC["A"]["sole_vol"], C["sole_vol"], Cc["sole_vol"], Cx["sole_vol"]
print(f"\nthe headline fall, A to C:                      "
      f"{100*dA:.2f} -> {100*dC:.2f}  ({100*(dC-dA):+.2f} pp)")
print(f"without the confirmed-difference groups:         "
      f"{100*dA:.2f} -> {100*dCc:.2f}  ({100*(dCc-dA):+.2f} pp), "
      f"{100*(dCc-dA)/(dC-dA):.1f} percent of the fall survives")
print(f"without the uncertain groups as well:            "
      f"{100*dA:.2f} -> {100*dCx:.2f}  ({100*(dCx-dA):+.2f} pp), "
      f"{100*(dCx-dA)/(dC-dA):.1f} percent of the fall survives")

out = {"merge_groups": len(merged), "within_group_pairs": len(rows),
       **{f"pair_class_{k}": v for k, v in cls.items()},
       "duplicate_pairs": sum(cls[k] for k in DUP),
       "groups_clean": len(clean), "groups_suspect": len(suspect),
       "groups_confirmed_difference": len(bad_conf),
       "groups_uncertain": len(bad_unc),
       "suspect_raw_keys": len(susp_keys), "confirmed_raw_keys": len(conf_keys),
       "B": B, "C": C, "C_without_confirmed": Cc, "C_without_suspect": Cx,
       "A_sole_vol": dA,
       "fall_A_to_C_pp": 100 * (dC - dA),
       "fall_A_to_C_without_confirmed_pp": 100 * (dCc - dA),
       "fall_A_to_C_without_suspect_pp": 100 * (dCx - dA),
       "share_of_fall_independent_of_confirmed_merges": 100 * (dCc - dA) / (dC - dA),
       "share_of_fall_independent_of_suspect_merges": 100 * (dCx - dA) / (dC - dA),
       "note": ("A suspect group is one in which at least one within-group pair is not a "
                "naming duplicate or a source typographic error under the same test used "
                "on the external benchmark's candidate pairs. Suspect is not the same as "
                "wrong: the test is conservative and a pair it declines may still be one "
                "market under the administrative definition this paper uses. The "
                "counterfactual un-merges every suspect group completely, so it is an "
                "upper bound on how much the headline comparison could depend on merges "
                "the adjudication cannot support.")}
json.dump(stable(out), open(f"{R}/results/spec_c_merge_audit.json", "w"),
          indent=1, sort_keys=True)
print("\nwrote results/spec_c_merge_audit.{json,csv}")
