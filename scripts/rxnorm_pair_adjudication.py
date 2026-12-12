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
             "IRRIGATION"}

# Words that name nothing about the product as this paper defines a market, which is
# ingredient, route and dosage form and explicitly not strength. A pharmacopoeial
# standard, a controlled-substance schedule marker and a strength are all outside the
# definition, so a name stating one where the other does not is not a market difference.
NONINFORMATIVE = {"USP", "NF", "EP", "BP", "AND", "WITH", "IN", "FOR", "OF", "THE", "A",
                  "SINGLE", "DOSE", "DOSES", "USE", "MULTIPLE", "EACH", "PER",
                  "CII", "CIII", "CIV", "CV", "CI", "C-II", "C-III", "C-IV", "C-V",
                  "MG", "MCG", "G", "GM", "ML", "L", "UNIT", "UNITS", "IU", "MEQ",
                  "MMOL", "PERCENT", "STRENGTH", "EQ", "BASE", "ANHYDROUS"}

# Words naming a formulation attribute rather than a route or a vehicle. Preservative-free
# is a distinct product from the preserved formulation of the same ingredients.
ATTRIBUTE = {"PRESERVATIVE", "FREE", "PF", "STERILE", "BUFFERED", "UNBUFFERED",
             "ISOTONIC", "HYPERTONIC", "CONCENTRATE", "DILUTED", "UNDILUTED"}

# Substances that appear in a product title as a diluent or vehicle. One of these named
# in a title while FDA does not list it as an active substance marks a premixed or
# ready-to-use presentation against a vial or concentrate, which is a product difference.
DILUENT = {"SODIUM", "CHLORIDE", "DEXTROSE", "WATER", "RINGERS", "LACTATED",
           "GLUCOSE", "MANNITOL", "SALINE"}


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
SALT = {"HYDROCHLORIDE", "HYDROBROMIDE", "SODIUM", "POTASSIUM", "CALCIUM",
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


# One salt written two ways is one salt. Only unambiguous abbreviations are listed; NA
# and K are not, because they occur as ordinary tokens.
SALT_SYNONYM = {"HCL": "HYDROCHLORIDE", "HCI": "HYDROCHLORIDE",
                "HBR": "HYDROBROMIDE", "HYDROCHLORID": "HYDROCHLORIDE",
                "SULPHATE": "SULFATE", "SULFAS": "SULFATE"}


def canon(w):
    return SALT_SYNONYM.get(w, w)


def words(ing):
    return set(re.sub(r"[^A-Z0-9 ]", " ", ing.upper()).split())


def ing_of(key):
    return key.split("|")[0].strip().upper()


def _wilson(k, n, z=1.96):
    """Wilson score interval. Reported with the recall so the letter and the manuscript
    take the bounds from one place rather than each computing them."""
    import math
    if not n:
        return (0.0, 0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (p, (c - h) / d, (c + h) / d)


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


def bucket_of(key):
    return key.split("|", 1)[1].strip().upper() if "|" in key else ""


def implied_by_bucket(word, bucket):
    """True when a name word only restates the route-and-form bucket.

    The market key already carries route and form, so TABLET inside the name of a key in
    the ORAL TABLET bucket distinguishes nothing. The edit-distance arm catches a
    truncated or mis-keyed restatement, such as TABLE for TABLETS, which is otherwise
    indistinguishable from a real vehicle difference.
    """
    bw = set(bucket.split())
    if word in bw:
        return True
    return any(len(w) > 4 and _lev(word, w) <= 2 for w in bw)


def classify(ka, kb, subs):
    a, b = ing_of(ka), ing_of(kb)
    bk = bucket_of(ka)
    if {m.group(0) for m in BIOSIM.finditer(a)} != {m.group(0) for m in BIOSIM.finditer(b)}:
        return "biologic_product"
    # salt and ester words, from the names and from the structured substance strings
    wa = words(a) | {w for c in subs.get(ka, []) for w in words(c)}
    wb = words(b) | {w for c in subs.get(kb, []) for w in words(c)}
    za = {canon(w) for w in wa} & SALT
    zb = {canon(w) for w in wb} & SALT
    if za and zb and za != zb:
        return "precise_ingredient"
    # One name stating a salt where the other does not is a naming difference only when
    # FDA records the same structured substance for both. Tafamidis meglumine and
    # tafamidis are each recorded as themselves, and their labelled regimens differ, so
    # the unsuffixed name is not a shorter way of writing the salt there.
    sa_ = {" ".join(sorted(words(c))) for c in subs.get(ka, [])}
    sb_ = {" ".join(sorted(words(c))) for c in subs.get(kb, [])}
    if za != zb and sa_ and sb_ and sa_ != sb_:
        return "precise_ingredient"
    pa = {p for c in subs.get(ka, []) if (p := precise(c))}
    pb = {p for c in subs.get(kb, []) if (p := precise(c))}
    if pa and pb and pa != pb:
        return "precise_ingredient"
    if set(RELEASE.findall(a)) != set(RELEASE.findall(b)):
        return "release_presentation"
    ca_, cb_ = {canon(w) for w in words(a)}, {canon(w) for w in words(b)}
    diff = {w for w in ca_ ^ cb_
            if not implied_by_bucket(w, bk) and w not in NONINFORMATIVE}
    if diff & VEHICLE:
        return "dosage_form_vehicle"
    if diff & ATTRIBUTE:
        return "dosage_form_vehicle"
    # A route word restates the bucket only when the bucket contains it. SUBLINGUAL in
    # an ORAL TABLET key and IRRIGATION in an ORAL LIQUID key name a different route
    # from the one the bucket asserts, and the second also reveals that the route
    # classification itself put the product in the wrong bucket.
    if diff & ROUTEWORD:
        return "route_mismatch"
    # A diluent named in one title and absent from FDA's active substances for either
    # key marks a premixed presentation against a vial or concentrate.
    act = {w for k in (ka, kb) for c in subs.get(k, []) for w in words(c)}
    if {w for w in diff & DILUENT if w not in act}:
        return "dosage_form_vehicle"
    # What is left must be explained by a route word, a number, or a salt word that only
    # one of the two names states. Anything else is an unexplained difference, and an
    # unexplained difference is not evidence of one market.
    left = {w for w in diff
            if w not in ROUTEWORD and w not in SALT and not w.isdigit()
            and not implied_by_bucket(w, bk)}
    if left:
        # A single mis-keyed character in the source name produces two keys for one
        # product. The panel contains such errors and the paper measures their effect
        # separately, so they are a duplicate class of their own rather than an
        # unexplained difference: AAMLODIPINE and AMLODIPINE are one market.
        # Compare twice: with salt and route words removed, and with the whole name.
        # A misspelling of a salt or route word (HYDROCHLOIDE, OPTHALMIC) survives the
        # first comparison as an unexplained token and is caught by the second.
        for xa, xb in ((words(a) - ROUTEWORD - SALT, words(b) - ROUTEWORD - SALT),
                       (words(a), words(b))):
            ca, cb = " ".join(sorted(xa)), " ".join(sorted(xb))
            if ca and cb and len(ca) > 8 and _lev(ca, cb) <= 2:
                return "source_typo"
        return "unexplained_word"
    return "naming_duplicate"


def components(edges):
    """Connected components of the proposed equivalences, lexically smallest key first."""
    par = {}

    def find(x):
        par.setdefault(x, x)
        while par[x] != x:
            par[x] = par[par[x]]
            x = par[x]
        return x

    for a, b in edges:
        ra, rb = find(a), find(b)
        if ra != rb:
            par[max(ra, rb)] = min(ra, rb)
    out = collections.defaultdict(list)
    for k in list(par):
        out[find(k)].append(k)
    return {r: sorted(ks) for r, ks in out.items()}


def validate_components(comps, subs):
    """A component is valid only if every pair inside it passes the adjudication.

    Classifying pairs independently and then closing them transitively is not sound, and
    a reviewer gave the counterexample: hydrocortisone acetate, butyrate and valerate are
    each a valid pair with the unsuffixed hydrocortisone key, because one name states an
    ester where the other states none, but closing those three edges puts three distinct
    esters in one market. The bare name is acting as a bridge between products the
    Methods deliberately keep apart.

    So every pair in a component is adjudicated, edge or not, and a component with any
    product difference inside it is rejected whole rather than split. Rejecting is the
    conservative choice: it leaves those keys separate, which is what the published
    specification already does.
    """
    good, bad = {}, {}
    for root, ks in comps.items():
        conflict = None
        for i in range(len(ks)):
            for j in range(i + 1, len(ks)):
                c = classify(ks[i], ks[j], subs)
                if c not in ("naming_duplicate", "source_typo"):
                    conflict = (ks[i], ks[j], c)
                    break
            if conflict:
                break
        (bad if conflict else good)[root] = (ks, conflict)
    return good, bad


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
        w.writerows(sorted(out_rows, key=lambda d: tuple(str(x) for x in d.values())))

    DUPCLASS = ("naming_duplicate", "source_typo")
    CONFIRMED = ("precise_ingredient", "biologic_product")
    dup_edges = [r for r in out_rows if r["adjudication"] in DUPCLASS]
    comps = components([(r["key_a"], r["key_b"]) for r in dup_edges])
    good, bad = validate_components(comps, subs)
    badkeys = {k for ks, _ in bad.values() for k in ks}
    dup = [r for r in dup_edges
           if r["key_a"] not in badkeys and r["key_b"] not in badkeys]

    with open(f"{R}/results/rxnorm_components.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["component_id", "n_keys", "valid", "conflict_class",
                    "conflict_key_a", "conflict_key_b", "normalised_markets", "keys"])
        for n, (root, (ks, cf)) in enumerate(
                sorted(list(good.items()) + list(bad.items())), 1):
            w.writerow([f"K{n:04d}", len(ks), int(cf is None), cf[2] if cf else "",
                        cf[0] if cf else "", cf[1] if cf else "",
                        " ;; ".join(sorted({nmap[k] for k in ks})), " ;; ".join(ks)])
    print(f"\n{len(comps)} components from {len(dup_edges)} adjudicated edges: "
          f"{len(good)} valid, {len(bad)} rejected for an internal product difference")
    for root, (ks, cf) in list(bad.items())[:4]:
        print(f"    rejected ({cf[2]}): {' | '.join(k.split('|')[0].strip() for k in ks)}")
    print(f"{len(dup)} of {len(dup_edges)} duplicate edges survive component validation")
    with open(f"{R}/results/rxnorm_adjudicated_duplicates.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out_rows[0].keys()))
        w.writeheader()
        w.writerows(sorted(dup, key=lambda d: tuple(str(x) for x in d.values())))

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
           "recall_adjudicated_lo": _wilson(md, denom)[1],
           "recall_adjudicated_hi": _wilson(md, denom)[2],
           "duplicate_edges": len(dup_edges),
           "components": len(comps),
           "components_valid": len(good),
           "components_rejected": len(bad),
           "market_equivalences": len(dup),
           "confirmed_product_differences": sum(cat[k] for k in CONFIRMED),
           "uncertain": sum(v for k, v in cat.items()
                            if k not in DUPCLASS and k not in CONFIRMED),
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
