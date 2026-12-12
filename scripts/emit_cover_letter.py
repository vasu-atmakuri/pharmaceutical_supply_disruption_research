"""Regenerate the cover letter's title and figures from the analysis.

The response letter had a count that went stale for several rounds because its wording
drifted away from the pattern that kept it current. A cover letter has the same exposure
and worse consequences, since it is the first thing an editor reads, so every quantity in
it is written from the results here and the title is read from the manuscript rather than
retyped. Each generated block must be present exactly once or this fails.
"""
import json, os, re, sys

_ROOT = os.environ.get("PSDR_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R, S = f"{_ROOT}/results", f"{_ROOT}/springer"
L = lambda f: json.load(open(f"{R}/{f}"))
NUM = L("manuscript_numbers.json")
CLA = L("clinical_adjudication_results.json")
RX = L("rxnorm_market_equivalence.json")
ABC = L("concentration_abc.json")
TRANS = f"{R}/sole_event_transition.csv"
P = f"{S}/cover_letter_rsap.md"
TEX = open(f"{S}/manuscript_final.tex").read()

_t = re.search(r"\\title(?:\[[^\]]*\])?\{(.*?)\}\s*\n", TEX, re.S)
if not _t:
    sys.exit("could not read the title out of manuscript_final.tex")
TITLE = re.sub(r"\s+", " ", _t.group(1)).strip()

import csv
A = 100 * ABC["A"]["sole_vol"]
C = 100 * ABC["C"]["sole_vol"]
_tr = list(csv.DictReader(open(TRANS)))
RAW_SOLE = len(_tr)
RECLASS = sum(1 for r in _tr if r["still_sole_after_correction"] == "0")

BLOCKS = {
 "opening": lambda: (
   f'Please consider the enclosed manuscript, "{TITLE}", for publication in Research\n'
   f'in Social and Administrative Pharmacy as an Original Research article.'),
 "findings": lambda: (
   f'**What we find.** Of {NUM["raw_route_keys"]:,} route-aware market keys, '
   f'{NUM["keys_absorbed"]} are duplicates of another key. Correcting\n'
   f'the market definition moves the share of national Medicaid dispensing in '
   f'near-sole-supplier\nmarkets from {A:.2f} to {C:.2f} percent, a relative reduction of '
   f'{100*(A-C)/A:.0f} percent. RxNorm\'s ingredient\nhierarchy, which is external to us, '
   f'confirms {100*RX["precision"]:.1f} percent of the merges. A blinded clinical\n'
   f'assessment of all {CLA["groups_adjudicated"]} merge groups by the second author accepts '
   f'{100*CLA["clinical_agreement"]:.1f} percent of those given a\nverdict, and '
   f'{CLA["share_of_fall_surviving_clinical"]:.1f} percent of the national correction survives '
   f'separating every group that\nassessment rejects. Applied to a downstream result, the '
   f'corrected definition removes {RECLASS} of {RAW_SOLE}\n'
   f'apparent sole-supplier exits, because the apparent sole supplier in fact shared its market '
   f'with\nlabelers filed under a different key for the same product.'),
}

doc = open(P).read()
fails, n = [], 0
for name, fn in BLOCKS.items():
    pat = r"<!-- GENERATED:%s -->\n.*?\n<!-- END:%s -->" % (name, name)
    if len(re.findall(pat, doc, re.S)) != 1:
        fails.append(f"block {name!r} is not in the cover letter exactly once")
        continue
    doc = re.sub(pat, lambda _m, _f=fn, _n=name:
                 f"<!-- GENERATED:{_n} -->\n{_f()}\n<!-- END:{_n} -->", doc, flags=re.S)
    n += 1
if fails:
    print(f"{len(fails)} COVER-LETTER SUBSTITUTIONS DID NOT APPLY:")
    for f in fails:
        print("   " + f)
    sys.exit(1)
open(P, "w").write(doc)
print(f"{n} generated blocks in the cover letter refreshed from results")
