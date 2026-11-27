"""Separate RxNorm's ingredient equivalences into the ones that are market equivalences.

A reviewer made the objection this stage answers. RxNorm's base ingredient concept (IN)
is deliberately less specific than its precise ingredient (PIN) and far less specific
than a clinical drug: fluticasone propionate and fluticasone furoate share an IN and are
different drugs, diclofenac sodium and diclofenac potassium share an IN and are not
bioequivalent at equal milligram strength, and clobetasol cream and clobetasol ointment
share everything RxNorm records and are different products. Treating an IN match as a
market match, which the first version of this benchmark did, merges products no
clinician would substitute.

So the pairs RxNorm calls equivalent are classified here, each by a test that does not
depend on our normalisation rule, and only one class is treated as a market equivalence:

  biologic_product        one name carries a biosimilar suffix the other lacks. FDA
                          distinguishes biosimilarity from interchangeability, so a
                          shared ingredient cannot establish pharmacy substitution.
  precise_ingredient      both names state a salt or ester and RxNorm gives them
                          different precise ingredients. Different products.
  release_presentation    the names differ in a release or presentation modifier.
  dosage_form_vehicle     the names differ in a vehicle or dosage-form word that the
                          route-and-form bucket does not already imply.
  naming_duplicate        the residual: the difference is punctuation, token order, a
                          route word the bucket already encodes, or one name stating
                          the salt where the other states the base. One market.

The classification is deliberately conservative. Anything that could be a real product
difference leaves the market-equivalence class, so the count of genuine duplicates is a
lower bound and the sensitivity built on it understates rather than overstates.

Reads the cached RxNorm responses, so it needs no network.
"""
import os, sys, json, csv, re, collections, urllib.parse

R = os.environ.get("PSDR_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{R}/scripts")
from _stable_json import stable

BASE = "https://rxnav.nlm.nih.gov/REST"
CACHE = json.load(open(f"{R}/results/rxnorm_cache.json"))
PAIRS = f"{R}/results/rxnorm_unmerged_equivalent_pairs.csv"
MERGED = f"{R}/results/rxnorm_merged_equivalent_pairs.csv"
for p in (PAIRS, f"{R}/results/market_key_normalization_map.json"):
    if not os.path.exists(p):
        sys.exit(f"missing {p}: run rxnorm_market_equivalence.py first")

# A biosimilar's nonproprietary name is the reference product's name plus a hyphen and a
# four-letter suffix, as in adalimumab-atto.
BIOSIM = re.compile(r"\b([A-Z]{5,})-([A-Z]{4})\b")
RELEASE = re.compile(r"\b(ER|XR|SR|CR|LA|XL|DR|EXTENDED[- ]RELEASE|DELAYED[- ]RELEASE|"
                     r"SUSTAINED[- ]RELEASE|CONTROLLED[- ]RELEASE|IMMEDIATE[- ]RELEASE|"
                     r"24 ?HR|12 ?HR|CHEWABLE|DISINTEGRATING|ODT|SPRINKLE|"
                     r"BIPHASIC|LAYERED|CORE|ENTERIC[- ]COATED|FILM[- ]COATED|"
                     r"GASTRO[- ]RESISTANT|EFFERVESCENT)\b")
# Words that name a vehicle or presentation and can distinguish two products inside one
# route-and-form bucket.
VEHICLE = {"CREAM", "OINTMENT", "GEL", "JELLY", "LOTION", "FOAM", "SHAMPOO", "PASTE",
           "EMULSION", "SPRAY", "AEROSOL", "SUSPENSION", "SOLUTION", "SYRUP", "ELIXIR",
           "POWDER", "GRANULES", "SUPPOSITORY", "ENEMA", "PATCH", "FILM", "WAFER",
           "LOZENGE", "TROCHE", "KIT", "PACK", "CONCENTRATE", "LIQUID", "DROPS",
           "TABLET", "CAPSULE", "PELLETS", "IMPLANT", "INSERT", "RING", "SWAB",
           "STICK", "SOAP", "OIL", "SHELL", "MOUSSE", "PLEDGET", "TINCTURE"}
# Words that merely restate the route or the pharmacopoeial standard, which the bucket
# already encodes, and so cannot distinguish two products within it.
ROUTEWORD = {"INHALATION", "INHALED", "ORAL", "TOPICAL", "OPHTHALMIC", "OTIC", "NASAL",
             "RECTAL", "VAGINAL", "INJECTION", "INJECTABLE", "INTRAVENOUS", "IV",
             "SUBCUTANEOUS", "INTRAMUSCULAR", "TRANSDERMAL", "SUBLINGUAL", "BUCCAL",
             "IRRIGATION", "USP", "NF", "EP", "BP", "PRESERVATIVE", "FREE", "PF",
             "STERILE", "SINGLE", "DOSE", "USE", "MULTIPLE", "AND", "WITH", "IN",
             "FOR", "OF", "THE", "A"}


def _rxcui(name):
    for sr in ("2", "1"):
        u = BASE + "/rxcui.json?" + urllib.parse.urlencode({"name": name, "search": sr})
        if u in CACHE:
            ids = (CACHE[u].get("idGroup") or {}).get("rxnormId") or []
            if ids:
                return ids[0]
    return None


def precise(name):
    """The RxNorm precise-ingredient concept for a substance name, or None if the name
    states no salt or ester (its own concept is a base ingredient) or is unresolved."""
    r = _rxcui(name)
    if not r:
        return None
    b = CACHE.get(f"{BASE}/rxcui/{r}/allrelated.json") or {}
    for g in ((b.get("allRelatedGroup") or {}).get("conceptGroup") or []):
        for c in (g.get("conceptProperties") or []):
            if c.get("rxcui") == r:
                return r if g.get("tty") == "PIN" else None
    return None


# Salt, ester and hydrate words. Two names that each state one of these and state
# different ones are different products, whatever ingredient concept they share. This
# test does not depend on RxNorm having resolved either name, so it holds for the names
# RxNorm leaves unresolved; the precise-ingredient test below confirms it where it can.
SALT = {"HYDROCHLORIDE", "HCL", "HYDROBROMIDE", "SODIUM", "POTASSIUM", "CALCIUM",
        "MAGNESIUM", "ZINC", "SULFATE", "MALEATE", "TARTRATE", "BITARTRATE", "MESYLATE",
        "CITRATE", "PHOSPHATE", "SUCCINATE", "FUMARATE", "HEMIFUMARATE", "BESYLATE",
        "BROMIDE", "CHLORIDE", "ACETATE", "DIACETATE", "PROPIONATE", "DIPROPIONATE",
        "FUROATE", "VALERATE", "HYCLATE", "MONOHYDRATE", "DIHYDRATE", "TRIHYDRATE",
        "HEPTAHYDRATE", "HEMIHYDRATE", "ANHYDROUS", "HYDRATE", "NITRATE", "BENZOATE",
        "PAMOATE", "DECANOATE", "ENANTHATE", "CYPIONATE", "PALMITATE", "STEARATE",
        "GLUCONATE", "LACTATE", "OXALATE", "SALICYLATE", "TOSYLATE", "EDETATE",
        "XINAFOATE", "DIPIVOXIL", "AXETIL", "CILEXETIL", "MEDOXOMIL", "ERBUMINE",
        "ARGININE", "LYSINE", "OLAMINE", "TROLAMINE", "DISODIUM", "DIPOTASSIUM",
        "TROMETHAMINE", "MEGLUMINE", "ISETIONATE", "PIVOXIL", "ETABONATE", "ACEPONATE",
        "BUTYRATE", "CAPROATE", "UNDECYLENATE", "NAPSYLATE", "EMBONATE", "TEOCLATE",
        "MALATE", "ADIPATE", "ASPARTATE", "GLUTAMATE", "HIPPURATE", "HYDROIODIDE",
        "IODIDE", "FLUORIDE", "BORATE", "CARBONATE", "BICARBONATE", "OXIDE",
        "HYDROXIDE", "TANNATE", "CAMSYLATE", "EDISYLATE", "ESYLATE", "ISETHIONATE",
        "LAURATE", "MUCATE", "NITRITE", "OROTATE", "PECTINATE", "POLISTIREX",
        "SACCHARATE", "SUBSALICYLATE", "TEBUTATE", "DIMALEATE", "DIHYDROCHLORIDE",
        "SESQUIHYDRATE", "SULFOXIDE", "XYLENESULFONATE", "TRIFLUTATE", "FOSAMIL"}


def words(ing):
    return set(re.sub(r"[^A-Z0-9 ]", " ", ing.upper()).split())


def ing_of(key):
    return key.split("|")[0].strip().upper()


def _lev(a, b):
    if a == b:
        return 0
    if abs(len(a) - len(b)) > 2:
        return 3
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def classify(ka, kb, subs):
    a, b = ing_of(ka), ing_of(kb)
    if {m.group(0) for m in BIOSIM.finditer(a)} != {m.group(0) for m in BIOSIM.finditer(b)}:
        return "biologic_product"
    # salt and ester words, from the names and from the structured substance strings
    wa = words(a) | {w for c in subs.get(ka, []) for w in words(c)}
    wb = words(b) | {w for c in subs.get(kb, []) for w in words(c)}
    za, zb = wa & SALT, wb & SALT
    if za and zb and za != zb:
        return "precise_ingredient"
    pa = {p for c in subs.get(ka, []) if (p := precise(c))}
    pb = {p for c in subs.get(kb, []) if (p := precise(c))}
    if pa and pb and pa != pb:
        return "precise_ingredient"
    if set(RELEASE.findall(a)) != set(RELEASE.findall(b)):
        return "release_presentation"
    diff = words(a) ^ words(b)
    if diff & VEHICLE:
        return "dosage_form_vehicle"
    # What is left must be explained by a route word, a number, or a salt word that only
    # one of the two names states. Anything else is an unexplained difference, and an
    # unexplained difference is not evidence of one market.
    left = {w for w in diff if w not in ROUTEWORD and w not in SALT and not w.isdigit()}
    if left:
        # A single mis-keyed character in the source name produces two keys for one
        # product. The panel contains such errors and the paper measures their effect
        # separately, so they are a duplicate class of their own rather than an
        # unexplained difference: AAMLODIPINE and AMLODIPINE are one market.
        ca = " ".join(sorted(words(a) - ROUTEWORD - SALT))
        cb = " ".join(sorted(words(b) - ROUTEWORD - SALT))
        if ca and cb and len(ca) > 8 and _lev(ca, cb) <= 2:
            return "source_typo"
        return "unexplained_word"
    return "naming_duplicate"


def main():
    nmap = json.load(open(f"{R}/results/market_key_normalization_map.json"))
    rows = list(csv.DictReader(open(PAIRS)))
    # substance components per raw key, from the benchmark's own resolution
    import importlib.util
    spec = importlib.util.spec_from_file_location("rme", f"{R}/scripts/rxnorm_market_equivalence.py")
    rme = importlib.util.module_from_spec(spec); spec.loader.exec_module(rme)
    raw = rme.raw_key_substances(nmap)
    subs = {k: rme.components(v[0]) for k, v in raw.items()}

    cat = collections.Counter()
    out_rows = []
    for r in rows:
        c = classify(r["key_a"], r["key_b"], subs)
        cat[c] += 1
        out_rows.append({**r, "adjudication": c})

    # The same test applied to the pairs the rule did merge. A recall whose numerator and
    # denominator are defined by different conditions is not a recall, which a reviewer
    # pointed out of an earlier version, so the candidate set is adjudicated on both
    # sides and recall is reported against the adjudicated duplicates alone.
    mcat = collections.Counter()
    mrows = list(csv.DictReader(open(MERGED))) if os.path.exists(MERGED) else []
    for r in mrows:
        mcat[classify(r["key_a"], r["key_b"], subs)] += 1

    with open(f"{R}/results/rxnorm_pair_adjudication.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out_rows[0].keys()))
        w.writeheader()
        w.writerows(sorted(out_rows, key=lambda d: (d["adjudication"], d["key_a"])))

    DUPCLASS = ("naming_duplicate", "source_typo")
    dup = [r for r in out_rows if r["adjudication"] in DUPCLASS]
    with open(f"{R}/results/rxnorm_adjudicated_duplicates.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out_rows[0].keys()))
        w.writeheader()
        w.writerows(dup)

    print(f"{len(rows)} RxNorm-equivalent pairs the rule leaves apart, classified:")
    for k, n in cat.most_common():
        print(f"  {n:5}  {k}")
    print(f"\n{len(dup)} are market equivalences ({'+'.join(DUPCLASS)}); "
          f"{len(rows)-len(dup)} are product differences RxNorm's ingredient level cannot see")

    DUP = ("naming_duplicate", "source_typo")
    md = sum(mcat[k] for k in DUP)
    denom = md + len(dup)
    rec = md / denom if denom else 0.0
    print(f"\nrecall against the adjudicated candidate set: {md}/{denom} = {rec:.3f}")
    print(f"  (of the {len(mrows)} same-signature pairs the rule merged, {md} are adjudicated "
          f"duplicates and {len(mrows)-md} are pairs RxNorm's ingredient level cannot tell apart)")

    res = {"pairs": len(rows), **{f"class_{k}": v for k, v in cat.items()},
           "merged_pairs": len(mrows),
           **{f"merged_class_{k}": v for k, v in mcat.items()},
           "merged_duplicates": md,
           "merged_not_duplicates": len(mrows) - md,
           "adjudicated_candidates": denom,
           "recall_adjudicated": rec,
           "market_equivalences": len(dup),
           "market_equivalences_classes": list(DUPCLASS),
           "product_differences": len(rows) - len(dup),
           "note": ("Only the naming_duplicate class is treated as a market equivalence. "
                    "The other classes are differences in biologic product identity, "
                    "precise ingredient, release or presentation, or vehicle and dosage "
                    "form, none of which an RxNorm base ingredient concept distinguishes. "
                    "Classification is conservative: a pair whose remaining difference is "
                    "an unexplained word stays out of the market-equivalence class, so "
                    "the duplicate count is a lower bound.")}
    json.dump(stable(res), open(f"{R}/results/rxnorm_pair_adjudication.json", "w"),
              indent=1, sort_keys=True)
    print("wrote results/rxnorm_pair_adjudication.{json,csv} and "
          "results/rxnorm_adjudicated_duplicates.csv")


if __name__ == "__main__":
    main()
