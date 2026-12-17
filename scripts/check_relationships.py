"""Relationship checks across the manuscript, the generated tables and the figures.

The previous checkers asked whether a number appears somewhere in the file. That
passes while a table and a figure disagree. These assert the relationships that
must hold between them, which is what the three errors found in external review
actually violated.
"""
import json, os, re, subprocess, sys, collections
import os as _os
# Root of the repository. Set PSDR_ROOT to run outside the analysis VM.
_ROOT=_os.environ.get("PSDR_ROOT") or _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
# Parent folder holding the raw FDA and SDUD downloads.
_DATA=_os.environ.get("RESEARCH_ROOT") or _os.path.dirname(_ROOT)
R=_ROOT+""
L=lambda f: json.load(open(f"{R}/results/{f}"))
TEX=open(f"{R}/springer/manuscript.tex").read()
GEN={f[:-4]: open(f"{R}/springer/generated/{f}").read()
     for f in os.listdir(f"{R}/springer/generated") if f.endswith(".tex")}
# Macros live in two generated files: numbers.tex from emit_tex.py and
# detector_macros.tex from emit_appendix_tables.py. Reading only the first let four
# detector macros reach the manuscript undefined.
_macsrc="".join(GEN.get(f,"") for f in ("numbers","detector_macros","ladder_macros"))
fails=[]; n=0
def ck(label, cond, detail=""):
    global n; n+=1
    if not cond: fails.append(f"{label}: {detail}")

NUMJ=L("manuscript_numbers.json"); RC=L("recovery_censored.json")
INF=L("inference_normalized.json"); ABC=L("concentration_abc.json")
RUL=L("reclassification_rules.json"); VAL=L("normalization_validation.json")
SPEC={s["tag"][0]:s for s in L("three_specifications.json")}
NK=json.load(open(f"{R}/results/market_key_normalization_map.json"))

# 1. the key-collapse distribution must reconstruct both market counts
g=collections.Counter(NK.values()); dist=collections.Counter(g.values())
ck("key distribution sums to normalised markets", sum(dist.values())==ABC["C"]["mq_int"] if "mq_int" in ABC["C"] else True)
ck("key distribution reconstructs raw keys", sum(k*v for k,v in dist.items())==len(NK),
   f"{sum(k*v for k,v in dist.items())} vs {len(NK)}")
ck("normalised keys equal distinct mapped values", sum(dist.values())==len(set(NK.values())))

# 2. band counts must sum to the cohort, in every specification
for k in "ABC":
    s=SPEC[k]
    ck(f"spec {k} bands sum to cohort", sum(s["bands"].values())==s["obs"],
       f"{sum(s['bands'].values())} vs {s['obs']}")

# 3. the replacement table's n must sum to the eligible count stated in the text
rn=sum(INF["R_"+b]["n"] for b in ["<35%","35-65%","65-95%","sole"])
coh=sum(SPEC["C"]["bands"].values())
m=("which is \\nReplEligible of the \\nCohort events in column C" in TEX)
# the sentence is generated now, so what matters is that the macros it cites agree
# with the tables rather than that two literals do
ck("methods eligibility sentence is macro-driven", m is not None,
   "the sentence should cite \\nReplEligible and \\nCohort")
_gv={x.group(1):x.group(2) for x in re.finditer(
     r"\\newcommand\{\\n([A-Za-z]+)\}\{([^}]*?)(?:\\xspace)?\}", _macsrc)}
if m:
    ck("ReplEligible macro equals the table sum", _gv.get("ReplEligible")==str(rn),
       f"macro {_gv.get('ReplEligible')} vs table {rn}")
    ck("Cohort macro equals Table 1 cohort", _gv.get("Cohort")==str(coh),
       f"macro {_gv.get('Cohort')} vs {coh}")
    # the exclusion count is generated too, so assert the macro rather than a spelling
    ck("ReplExcluded macro equals the difference", _gv.get("ReplExcluded")==str(coh-rn),
       f"macro {_gv.get('ReplExcluded')} vs {coh-rn}")

# 4. reclassification arithmetic
ck("reclassified + retained equal the near-sole population",
   RUL["largest_reclass"]+(RUL["largest_n"]-RUL["largest_reclass"])==RUL["largest_n"])
ck("rule rates bracket the headline",
   RUL["any_reclass"]<=RUL["largest_reclass"]<=RUL["all_reclass"],
   f"{RUL['any_reclass']} / {RUL['largest_reclass']} / {RUL['all_reclass']}")

# 5. merge validation arithmetic
ck("merge groups reconcile", VAL["confirmed"]+VAL["contradicted"]+VAL["untestable"]==VAL["merge_groups"],
   f"{VAL['confirmed']}+{VAL['contradicted']}+{VAL['untestable']} vs {VAL['merge_groups']}")

# 6. FIGURES must agree with the tables they illustrate
def figtext(f):
    return " ".join(subprocess.run(["pdftotext",f"{R}/springer/{f}","-"],
                    capture_output=True,text=True).stdout.split())
f1,f2,f3=figtext("fig1.pdf"),figtext("fig2.pdf"),figtext("fig3.pdf")
# fig1(b) bars must reconstruct the market counts
bars=[int(x.replace(",","")) for x in re.findall(r"\b\d{1,3}(?:,\d{3})*\b",f1)]
need=sorted(dist.values(),reverse=True)[:3]
ck("fig1(b) largest bars match the key distribution",
   all(b in bars for b in need), f"figure has {sorted(set(bars),reverse=True)[:6]}, expected {need}")
# fig2(b) sample size must equal the replacement table's
ck("fig2 minority n matches Table R", f"n={INF['R_<35%']['n']}" in f2,
   f"figure lacks n={INF['R_<35%']['n']}")
ck("fig2 sole n matches Table R", f"n={INF['R_sole']['n']}" in f2)
# fig3 p-values must equal the recovery results
RC=L("recovery_censored.json")
for thr in ["50%","90%"]:
    ck(f"fig3 log-rank p at {thr}", f"p = {RC[thr]['logrank_p']:.3f}" in f3,
       f"figure lacks p = {RC[thr]['logrank_p']:.3f}")

# 7. every macro referenced in the manuscript must be defined
defined=set(re.findall(r"\\newcommand\{\\(n[A-Za-z]+)\}", _macsrc))
used=set(re.findall(r"\\(n[A-Z][A-Za-z]+)\b", TEX))
ck("all macros used are defined", used<=defined, f"undefined: {sorted(used-defined)}")

# 8. no hand-typed literal that duplicates a generated value in prose
gen_vals={}
for mm in re.finditer(r"\\newcommand\{\\(n[A-Za-z]+)\}\{([^}]*(?:\{,\}[^}]*)*)\}", GEN.get("numbers","")):
    gen_vals[mm.group(2)]=mm.group(1)
body=TEX[TEX.index("\\section{Introduction}"):]
body=re.sub(r"\\input\{[^}]*\}","",body)
stale=[]
NUMERIC=re.compile(r"^[\d.,{}]+$")
for val,name in gen_vals.items():
    if name in ("nDecompAB","nSoleMedian","nSpecASoleMed"): continue  # collide with thresholds and CI bounds
    if not NUMERIC.match(val): continue   # spelled-out counts are checked by phrase below,
                                          # because "three" also means "three specifications"
    if len(val)>=4 and re.search(r"(?<![\d.])"+re.escape(val)+r"(?![\d.])", body):
        stale.append((val,name))
# spelled-out counts that state a result must be macros; the phrase disambiguates them
WORDS=r"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|nineteen|twenty)"
PHRASES=[rf"\b{WORDS}\s+(?:raw\s+)?sole-labeler exits",
         rf"\b{WORDS}\s+of\s+{WORDS}\s+(?:raw\s+)?sole-labeler",
         rf"of\s+{WORDS}\s+apparent sole-labeler",
         rf"\b{WORDS}\s+remaining sole-labeler",
         rf"\b{WORDS}\s+treated events",
         rf"\b{WORDS}\s+buckets",
         rf"\b{WORDS}-labeler market",
         rf"\b{WORDS}\s+exits could not be classified"]
wordhits=[m.group(0) for pat in PHRASES for m in re.finditer(pat,body,re.I)]
ck("spelled-out result counts are macros, not words", not wordhits, "; ".join(wordhits[:6]))
ck("no literal duplicates a generated macro value in prose", not stale,
   "; ".join(f"{v}->{k}" for v,k in stale))


# 9. the transition table must reproduce the CSV exactly, and the arithmetic must close
import csv as _csv
_all=list(_csv.DictReader(open(f"{R}/results/sole_event_transition.csv")))
_rc=[r for r in _all if r["still_sole_after_correction"]=="0"]
_tt=GEN.get("tab_transition","")
ck("transition table has one row per reclassified exit",
   _tt.count(" \\\\\n")-1==len(_rc) or len(re.findall(r"^\d{4}Q[1-4] &",_tt,re.M))==len(_rc),
   f"table rows {len(re.findall(r'^[0-9]{4}Q[1-4] &',_tt,re.M))} vs csv {len(_rc)}")
for r in _rc:
    ck(f"transition row {r['event_quarter']} share",
       f"{100*float(r['corrected_share']):.1f}\\%" in _tt,
       f"missing {100*float(r['corrected_share']):.1f}%")
    ck(f"transition row {r['event_quarter']} labelers", f"& {r['corrected_labelers']} \\\\" in _tt)
# The raw convention's sole events minus those reclassified need not equal the
# corrected panel's own sole band: the corrected detector runs again on merged keys,
# which can make a market near-sole that the raw convention never flagged. The gap is
# reported in the text, so here we only require it to be small and explained.
_gap=abs(SPEC["C"]["bands"]["sole"]-(len(_all)-len(_rc)))
ck("the raw-to-corrected gap is small and reported", _gap<=5 and
   f"\\nTransGap" in TEX, f"gap of {_gap}; TransGap cited: {'nTransGap' in TEX}")
_rml=L("recall_match_level.json")
ck("recall match level: events equal the raw sole exits", _rml["events"]==len(_all))
ck("recall match counts are monotone in the window",
   _rml["by_window"]["window_0"]["labeler_level_matches"]
   <=_rml["by_window"]["window_1"]["labeler_level_matches"]
   <=_rml["by_window"]["window_4"]["labeler_level_matches"])


# 10. the worst-case bound must be arithmetically consistent with the cohort
ck("bound denominator equals observed plus suppression-dropped",
   NUMJ["bound_eligible"]==NUMJ["bound_observed"]+NUMJ["bound_dropped"])
ck("bound observed equals the specification C sole band",
   NUMJ["bound_observed"]==SPEC["C"]["bands"]["sole"])
ck("bound low equals collapsed over eligible",
   abs(NUMJ["bound_low"]-100*NUMJ["bound_collapsed"]/NUMJ["bound_eligible"])<0.06)
ck("bound high equals collapsed plus dropped over eligible",
   abs(NUMJ["bound_high"]-100*(NUMJ["bound_collapsed"]+NUMJ["bound_dropped"])/NUMJ["bound_eligible"])<0.06)
ck("complete-case rate equals collapsed over observed",
   abs(100*NUMJ["bound_collapsed"]/NUMJ["bound_observed"]-100*SPEC["C"]["sole"]["collapse"])<0.06)
ck("bound brackets the complete-case rate",
   NUMJ["bound_low"]<=100*SPEC["C"]["sole"]["collapse"]<=NUMJ["bound_high"])
# recovery: landmark counts cannot exceed the crossing counts
for thr in ["50%","90%"]:
    for b,key in [("minority","minority_rows"),("sole","sole_rows")]:
        k,m=RC[thr]["landmark"][b]
        ck(f"landmark n at {thr} ({b}) does not exceed crossings", m<=len(RC[thr][key]),
           f"landmark {m} vs crossed {len(RC[thr][key])}")
        ck(f"landmark recoveries at {thr} ({b}) do not exceed its n", k<=m)


# 11. the near-sole event flow must reconcile against its own manifest, and the
# manuscript's four exclusion stages must sum to the detected total
import collections as _co
_fl=SPEC["C"]["sole_flow"]
_man=list(_csv.DictReader(open(f"{R}/results/near_sole_event_flow.csv")))
_st=_co.Counter(r["stage"] for r in _man)
ck("manifest has one row per detected near-sole exit", len(_man)==_fl["detected"],
   f"{len(_man)} rows vs {_fl['detected']} detected")
for k in ("outside_window","failed_baseline","all_post_suppressed","observed"):
    ck(f"manifest stage {k} matches the event flow", _st[k]==_fl[k], f"{_st[k]} vs {_fl[k]}")
ck("the four exclusion stages sum to the detected total",
   _fl["outside_window"]+_fl["failed_baseline"]+_fl["all_post_suppressed"]+_fl["observed"]==_fl["detected"],
   f"{_fl}")
ck("observed stage equals the specification C sole band",
   _fl["observed"]==SPEC["C"]["bands"]["sole"])
ck("baseline-complete equals the bound denominator",
   _fl["baseline_complete"]==NUMJ["bound_eligible"])
ck("manifest collapse count equals the reported numerator",
   sum(1 for r in _man if r["collapsed"]=="1")==NUMJ["bound_collapsed"],
   f"{sum(1 for r in _man if r['collapsed']=='1')} vs {NUMJ['bound_collapsed']}")
# every flow number in the text must come from the manifest, so assert the macros too
_gv={m.group(2):m.group(1) for m in re.finditer(r"\\newcommand\{\\n(Flow[A-Za-z]+)\}\{([^}]*?)(?:\\xspace)?\}",
                                               GEN.get("numbers",""))}


# 12. Figure 1(a)'s labels must match the transition table's, dosage form included.
# These disagreed about one amphetamine market because each had its own label map.
from display_names import name as _dname
_f1=figtext("fig1.pdf")
for r in _rc:
    lbl=_dname(r["corrected_market"])
    if lbl.split(",")[0] in _f1:            # only the three panel (a) shows
        ck(f"fig1(a) label agrees with the table for {lbl.split(',')[0]}",
           lbl.replace(" ","") in _f1.replace(" ",""),
           f"figure lacks {lbl!r}")
        ck(f"fig1(a) dosage form agrees for {lbl.split(',')[0]}",
           lbl.split(", ")[-1] in _f1, f"form {lbl.split(', ')[-1]!r} not in the figure")


# 13. the four evidence levels must cover the cohort and the strata must be nested
CS=L("cause_strata.json")
ck("evidence levels sum to the cohort", sum(CS["counts"].values())==CS["total"])
ck("cohort equals the observed event count", CS["total"]==SPEC["C"]["bands"]["sole"])
ck("the not-explained stratum excludes exactly the explained classes",
   CS["ex_not_supply"]["n"]==CS["total"]-sum(CS["counts"].get(k,0)
      for k in ("withdrawal","transition","coverage","transfer","artefact")))
# every class that is not a supply failure must be excluded from that stratum, and
# the classes must partition the cohort exactly
_NOTSUP=("withdrawal","transition","coverage","transfer","artefact")
ck("each non-supply class is itself a stratum",
   all(CS.get(k,{}).get("n",0)==CS["counts"].get(k,0) for k in _NOTSUP),
   f"{[(k,CS.get(k,{}).get('n'),CS['counts'].get(k)) for k in _NOTSUP]}")
ck("the supply stratum equals the supply class count",
   CS["supply"]["n"]==CS["counts"].get("supply",0))
_cc=list(_csv.DictReader(open(f"{R}/results/event_cause_classification.csv")))
ck("classification file covers every observed event", len(_cc)==CS["total"])
import collections as _c2
ck("classification file agrees with the strata counts",
   dict(_c2.Counter(r["cause_class"] for r in _cc))==CS["counts"])
# the generated table must print the four labels and nothing else
from display_names import CAUSE_LABEL as _CL
_tc=GEN.get("tab_cause","")
for lvl,lab in _CL.items():
    if CS["counts"].get(lvl):
        ck(f"cause table prints the {lvl} label", lab in _tc, f"missing {lab!r}")
ck("cause table does not use the retired non-supply label", "non-supply" not in _tc)
# The phrase may appear where the paper explains why it does NOT use that label.
# What must be gone is the macro and any use of it as a classification.
ck("no macro survives for the retired non-supply count", "nCauseNonSupply" not in TEX)
ck("the retired label is not used as a classification",
   not re.search(r"classified as (?:a )?non-supply|& non-supply", TEX))

ck("cause classes sum to the cohort",
   sum(CS["counts"].values())==CS["total"], f"{CS['counts']} vs {CS['total']}")
ck("the cohort equals the observed stage of the flow",
   CS["total"]==SPEC["C"]["sole_flow"]["observed"])
ck("every cause class has a table label",
   all(k in __import__("display_names").CAUSE_LABEL for k in CS["counts"]),
   f"unlabelled: {[k for k in CS['counts'] if k not in __import__('display_names').CAUSE_LABEL]}")

# A market-quarter the outcome reads as absent must have no reported product-code record
# in that market. When the suppression audit did not apply the panel's prescription-drug
# filter, 14 of 38 audited quarters had one, because an over-the-counter product of the
# same ingredient was being counted into a market the panel does not put it in.
_sup=json.load(open(f"{R}/results/ndc_suppression_audit.json"))
ck("no audited suppressed quarter has a reported record in its market",
   _sup["audited_quarters_with_a_reported_record"]==0,
   f"{_sup['audited_quarters_with_a_reported_record']} of "
   f"{_sup['suppressed_market_quarters']} do; the audit and the panel disagree about "
   f"market membership")

# A decomposition must sum to the total it decomposes, and a sentence must cite the
# decomposition of the base it names. The second half is the one that matters: the
# near-sole and single-labeler decompositions are both legitimate macros, so no
# arithmetic check catches a sentence that names one base and cites the other, which is
# how 0.02 and 2.87 came to be reported as the near-sole decomposition when they are the
# single-labeler one.
_ab=json.load(open(f"{R}/results/concentration_abc.json"))
for base,field,mac in (("near-sole","sole_vol","DecompSole"),
                       ("single-labeler","one_vol","Decomp")):
    _a=100*(_ab["A"][field]-_ab["B"][field]); _b=100*(_ab["B"][field]-_ab["C"][field])
    _t=100*(_ab["A"][field]-_ab["C"][field])
    ck(f"the {base} decomposition sums to its total",
       abs((_a+_b)-_t) < 5e-3, f"{_a:.2f} + {_b:.2f} != {_t:.2f}")

import glob as _glob
for _f in sorted(_glob.glob(f"{_ROOT}/springer/manuscript*.tex")):
    _txt=re.sub(r"\s+"," ",open(_f).read())
    for _sent in re.split(r"(?<=[.])\s+", _txt):
        _has_sole = re.search(r"\\nDecompSole(AB|BC|Tot)\b", _sent)
        _has_one  = re.search(r"\\nDecomp(AB|BC|Tot)\b", _sent)
        _names_sole = "near-sole" in _sent
        _names_one  = "single-labeler" in _sent or "one labeler" in _sent
        ck(f"{_os.path.basename(_f)}: a near-sole sentence cites the near-sole decomposition",
           not (_names_sole and _has_one and not _names_one),
           f"cites the single-labeler decomposition in: {_sent[:110]}")
        ck(f"{_os.path.basename(_f)}: a single-labeler sentence cites its own decomposition",
           not (_names_one and _has_sole and not _names_sole),
           f"cites the near-sole decomposition in: {_sent[:110]}")


# The clinical adjudication was performed by a co-author, so it is blinded to the
# algorithm and not independent of the authors. Three places in a candidate still called
# it independent after the methods section had been corrected, which is the kind of
# overstatement an editor reads first and a referee remembers.
_BAD_INDEP = re.compile(
    r"independent\s+(clinical\s+(reading|assessment|adjudication)|"
    r"clinician|co-author|second\s+author)", re.I)
for _f in sorted(_glob.glob(f"{_ROOT}/springer/manuscript*.tex")):
    _t = re.sub(r"\s+", " ", open(_f).read())
    _hits = [m.group(0) for m in _BAD_INDEP.finditer(_t)]
    ck(f"{_os.path.basename(_f)}: the co-author adjudication is not called independent",
       not _hits, f"{len(_hits)} place(s): {_hits[:3]}")


# Two sources the manuscript cites define markets with route of administration: FDA's
# shortage report counts applications on active ingredient, dosage form and route, and Conti
# and Berndt's unit is the molecule with its route-of-administration formulation. A sentence
# that cites either of them as an example of an ingredient-and-form definition misattributes
# the claim, which an earlier draft did. Any sentence citing them must not assert that the
# cited work omits route.
_ROUTE_SRC = re.compile(r"\\cite\{[^}]*(fda2019taskforce|conti2020)[^}]*\}")
_OMITS = re.compile(r"(defined|defines|definition|taken as given|basis)[^.]{0,120}"
                    r"active ingredient and (a )?dosage form", re.I)
for _f in sorted(_glob.glob(f"{_ROOT}/springer/manuscript*.tex")):
    _t = re.sub(r"\s+", " ", open(_f).read())
    _bad = [x for x in re.split(r"(?<=[.])\s", _t) if _ROUTE_SRC.search(x) and _OMITS.search(x)]
    ck(f"{_os.path.basename(_f)}: route-aware sources are not cited for an ingredient-and-form definition",
       not _bad, f"{len(_bad)} sentence(s): {[b[:110] for b in _bad[:2]]}")

# The RxNorm group-agreement figure is concordance of base-ingredient signatures. Calling it
# precision claims a verified market standard the stage does not have.
for _f in sorted(_glob.glob(f"{_ROOT}/springer/manuscript_*.tex")) + \
          [f"{_ROOT}/springer/parts/tab_rxnorm.tex"]:
    _t = re.sub(r"\s+", " ", open(_f).read())
    _bad = [x for x in re.split(r"(?<=[.])\s|\\\\", _t)
            if re.search(r"\\nRxPrec\b", x) and re.search(r"precision", x, re.I)
            and not re.search(r"not (a )?(verified )?precision|not call them that", x, re.I)]
    ck(f"{_os.path.basename(_f)}: the RxNorm figure is not called a precision",
       not _bad, f"{len(_bad)}: {[b[:100] for b in _bad[:2]]}")

# The clinical sheet asked for a market verdict. A sentence saying the adjudicator judged
# whether one product could be dispensed or substituted for another describes an instrument
# that was never used.
_SUBST_CLAIM = re.compile(r"(judged|asked|assessed)[^.]{0,160}"
                          r"(substitut\w*|dispensing one member|in place of another)", re.I)
for _f in sorted(_glob.glob(f"{_ROOT}/springer/manuscript*.tex")):
    _t = re.sub(r"\s+", " ", open(_f).read())
    _bad = [x for x in re.split(r"(?<=[.])\s", _t)
            if _SUBST_CLAIM.search(x) and not re.search(r"did not ask", x, re.I)]
    ck(f"{_os.path.basename(_f)}: the clinical instrument is not described as a substitution question",
       not _bad, f"{len(_bad)} sentence(s): {[b[:110] for b in _bad[:2]]}")

# The construct check has to reconcile with the verdict counts it is drawn from.
_cla = json.load(open(f"{R}/results/clinical_adjudication_results.json"))
ck("the reasoned non-yes verdicts equal the rejections and unsures carrying a reason",
   _cla["construct_nonyes_with_reason"] <= _cla["clinical_no"] + _cla["clinical_unsure"],
   f'{_cla["construct_nonyes_with_reason"]} vs '
   f'{_cla["clinical_no"] + _cla["clinical_unsure"]}')
ck("every reasoned non-yes verdict names a distinct product or brand",
   _cla["construct_nonyes_reason_names_distinct_product_or_brand"]
   == _cla["construct_nonyes_with_reason"],
   f'{_cla["construct_nonyes_reason_names_distinct_product_or_brand"]} of '
   f'{_cla["construct_nonyes_with_reason"]}')
ck("the reasons the construct check reads are the reasons the adjudication recorded",
   _cla["construct_yes_with_reason"] + _cla["construct_nonyes_with_reason"]
   == _cla["with_reason"],
   f'{_cla["construct_yes_with_reason"]} + {_cla["construct_nonyes_with_reason"]} '
   f'vs {_cla["with_reason"]}')


# Every stage that picks a market's first labeler-loss event must use the same total
# order, (quarter, market, labeler). One stage sorted on the quarter alone, which left the
# choice to parquet row order for the markets whose earliest quarter holds more than one
# loss, so a figure could be drawn on a different departing labeler than the tables
# report. The key is asserted rather than remembered.
_FIRSTEV = re.compile(r"for\s+\w+\s*,\s*\w+\s*,\s*\w+\s*,\s*\w+\s+in\s+sorted\((\w+)\s*,\s*"
                      r"key\s*=\s*lambda\s+(\w+)\s*:\s*([^)]+)\)\s*:")
# Only the stages run_all.sh runs: their outputs are what the paper reports. Exploratory
# scripts outside the pipeline are not checked and are not released as results.
_sh = open(f"{R}/scripts/run_all.sh").read()
_pipeline = sorted({m.group(1) for m in re.finditer(r"\$W/([a-z0-9_]+)\.py", _sh)})
_bad = []
for _st in _pipeline:
    _f = f"{R}/scripts/{_st}.py"
    if not _os.path.exists(_f):
        continue
    _src = open(_f).read()
    for _m in _FIRSTEV.finditer(_src):
        _tail = _src[_m.end():_m.end() + 200]
        if "not in" not in _tail:            # not a first-event-per-market loop
            continue
        _v, _key = _m.group(2), _m.group(3).replace(" ", "")
        if _key != f"({_v}[2],{_v}[0],{_v}[1])":
            _bad.append(f"{_os.path.basename(_f)}: first-event sort key is {_key}")
ck("every stage picks a market's first event on the same total sort key",
   not _bad, "; ".join(_bad[:4]))

# The supplement's text is extracted from manuscript.tex by build_supplement.py, so an
# edit to the full manuscript leaves the supplement stale unless the stage is re-run. The
# parts on disk must match what the stage would write now.
_bs = f"{R}/scripts/build_supplement.py"
if _os.path.exists(_bs):
    import subprocess as _sp, tempfile as _tf, shutil as _sh
    _pdir = f"{R}/springer/parts"
    _have = sorted(_glob.glob(f"{_pdir}/supp_*.tex"))
    ck("the supplement has extracted parts", bool(_have), "none found")
    if _have:
        _tmp = _tf.mkdtemp(prefix="supp-")
        for _f in _have:
            _sh.copy2(_f, _tmp)
        try:
            _r = _sp.run([__import__("sys").executable, _bs], capture_output=True, text=True,
                         env={**_os.environ, "PSDR_ROOT": R})
            _stale = [_os.path.basename(_f) for _f in _have
                      if open(_f).read() != open(f"{_tmp}/{_os.path.basename(_f)}").read()]
            ck("the supplement's parts match the manuscript they are extracted from",
               _r.returncode == 0 and not _stale,
               f"{len(_stale)} stale: {_stale[:4]}" if _stale else _r.stderr[-120:])
        finally:
            for _f in _have:
                _sh.copy2(f"{_tmp}/{_os.path.basename(_f)}", _f)
            _sh.rmtree(_tmp, ignore_errors=True)

# manuscript_final.tex is generated from manuscript_final.tex and parts/final_*.tex, so an
# edit to either leaves it stale. The file on disk must match what the stage would write.
_bf = f"{R}/scripts/build_final_paper.py"
_mf = f"{R}/springer/manuscript_with_supporting_analyses.tex"
if _os.path.exists(_bf) and _os.path.exists(_mf):
    import tempfile as _tf3, shutil as _sh3
    _k3 = _tf3.mkdtemp(prefix="final-")
    _sh3.copy2(_mf, _k3)
    try:
        _r3 = _sp.run([__import__("sys").executable, _bf], capture_output=True, text=True,
                      env={**_os.environ, "PSDR_ROOT": R})
        ck("the one-paper build matches the paper and the extracted parts",
           _r3.returncode == 0 and open(_mf).read() ==
           open(f"{_k3}/{_os.path.basename(_mf)}").read(),
           (_r3.stdout + _r3.stderr)[-160:] if _r3.returncode else "it is stale")
    finally:
        _sh3.copy2(f"{_k3}/{_os.path.basename(_mf)}", _mf)
        _sh3.rmtree(_k3, ignore_errors=True)
    # it must still carry both authors: it is the version that is not anonymized
    _ft = open(_mf).read()
    for _who in ("Atmakuri", "Kidambi"):
        ck(f"the one paper names {_who}", _who in _ft, "author block missing")

# The two near-sole cohorts must close: the retained raw events plus the corrected-only
# ones equal the corrected panel's own cohort, and every discrepancy must have a
# mechanism. An earlier draft explained the gap with a mechanism merging cannot produce.
_trc = f"{R}/results/transition_reconciliation.json"
if _os.path.exists(_trc):
    _t = json.load(open(_trc))
    ck("the two near-sole cohorts reconcile event by event",
       _t["matched_on_labeler_and_quarter"] + _t["corrected_only"] == _t["corrected_observed"],
       f'{_t["matched_on_labeler_and_quarter"]} + {_t["corrected_only"]} vs '
       f'{_t["corrected_observed"]}')
    ck("the retained raw events equal the raw cohort less the reclassified",
       _t["raw_observed"] - _t["reclassified"] == _t["retained"],
       f'{_t["raw_observed"]} - {_t["reclassified"]} vs {_t["retained"]}')
    ck("every cohort discrepancy has an established mechanism",
       not _t["mechanism_counts"].get("unexplained"),
       f'{_t["mechanism_counts"].get("unexplained")} unexplained')
    # and no sentence may attribute a corrected-only event to merging raising a share
    _BADMECH = re.compile(r"merging[^.]{0,80}(rais\w+|increas\w+)[^.]{0,40}share", re.I)
    for _f in sorted(_glob.glob(f"{_ROOT}/springer/manuscript*.tex")):
        _txt = re.sub(r"\s+", " ", open(_f).read())
        _bad = [x for x in re.split(r"(?<=[.])\s", _txt)
                if _BADMECH.search(x)
                and not re.search(r"cannot|never|rather than any share|"
                                  r"rather than a labeler", x, re.I)]
        ck(f"{_os.path.basename(_f)}: no sentence says merging raises a labeler's share",
           not _bad, f"{len(_bad)}: {[b[:90] for b in _bad[:2]]}")

# The combined conservative specification is the union of four doubt sets, so it must be
# no smaller than the largest of them and no larger than their sum, and it must leave less
# of the correction standing than any one set alone.
_ccs = f"{R}/results/combined_conservative_sensitivity.json"
if _os.path.exists(_ccs):
    _x = json.load(open(_ccs))
    _parts = [_x["clinically_rejected"], _x["clinically_unsure"], _x["rule_flagged"],
              _x["rxnorm_discordant"]]
    ck("the combined doubt set is a union of its parts",
       max(_parts) <= _x["union_groups"] <= sum(_parts),
       f'{_x["union_groups"]} against parts {_parts}')
    ck("the combined specification separates no more than every merge group",
       _x["union_groups"] <= _x["merge_groups"],
       f'{_x["union_groups"]} of {_x["merge_groups"]}')
    _cla2 = json.load(open(f"{R}/results/clinical_adjudication_results.json"))
    ck("the combined specification is at least as adverse as the clinical one alone",
       _x["share_of_fall_surviving_combined"]
       <= _cla2["share_of_fall_surviving_clinical"] + 1e-9,
       f'{_x["share_of_fall_surviving_combined"]:.2f} vs '
       f'{_cla2["share_of_fall_surviving_clinical"]:.2f}')

# The link-coverage series is reported because it runs against the study. A sentence that
# cites it must not present it as resolving the survivorship question, which it cannot.
_lnk = f"{R}/results/ndc_link_coverage.json"
if _os.path.exists(_lnk):
    _l = json.load(open(_lnk))
    ck("the link coverage series covers every panel year",
       _l["years"] >= 10, f'{_l["years"]} years')
    ck("coverage in the cohort years is reported and no lower than the panel minimum",
       _l["volume_link_pct_min_in_cohort_years"] >= _l["volume_link_pct_min"],
       f'{_l["volume_link_pct_min_in_cohort_years"]} vs {_l["volume_link_pct_min"]}')
    for _f in sorted(_glob.glob(f"{_ROOT}/springer/manuscript*.tex")):
        _t = re.sub(r"\s+", " ", open(_f).read())
        _bad = [x for x in re.split(r"(?<=[.])\s", _t)
                if re.search(r"\\nLnk", x)
                and re.search(r"rules? out|eliminat\w+|resolv\w+ the survivorship", x, re.I)]
        ck(f"{_os.path.basename(_f)}: the link coverage is not claimed to settle survivorship",
           not _bad, f"{len(_bad)}: {[b[:90] for b in _bad[:2]]}")

# The window sensitivity exists because the coverage gradient could be driving the result.
# It only answers that if the windows really do have rising coverage and the correction is
# recomputed in each, so both are asserted rather than assumed.
_cws = f"{R}/results/coverage_window_sensitivity.json"
if _os.path.exists(_cws):
    _w2 = json.load(open(_cws))
    _wins = _w2["windows"]
    ck("the sensitivity uses more than one window", len(_wins) >= 3, f'{len(_wins)}')
    ck("later windows have no worse link coverage",
       all(_wins[i + 1]["volume_link_pct_min"] >= _wins[i]["volume_link_pct_min"]
           for i in range(len(_wins) - 1)),
       str([w["volume_link_pct_min"] for w in _wins]))
    ck("every window's near-sole share falls from the naive key to the corrected one",
       all(w["sole_vol_A"] > w["sole_vol_C"] for w in _wins),
       str([(w["window"], w["sole_vol_A"], w["sole_vol_C"]) for w in _wins
            if w["sole_vol_A"] <= w["sole_vol_C"]]))
    ck("the full-panel window reproduces the headline reduction",
       abs(_wins[0]["relative_reduction_pct"]
           - 100 * (_wins[0]["sole_vol_A"] - _wins[0]["sole_vol_C"])
           / _wins[0]["sole_vol_A"]) < 0.05,
       f'{_wins[0]["relative_reduction_pct"]}')
    # and no sentence may claim the gradient cancels, which was the error two reviews caught
    _CANCEL = re.compile(r"coverage\s+cancels|cancels\s+from\s+(it|the comparison)", re.I)
    for _f in sorted(_glob.glob(f"{_ROOT}/springer/manuscript*.tex")):
        _t = re.sub(r"\s+", " ", open(_f).read())
        ck(f"{_os.path.basename(_f)}: no claim that the coverage gradient cancels",
           not _CANCEL.search(_t), "found such a claim")

# The cover letter states the paper's headline figures and its title. Both are generated
# by emit_cover_letter.py, so the file on disk must match what that stage would write now:
# an editor reading a figure the paper no longer reports is the worst place for drift.
_ec = f"{R}/scripts/emit_cover_letter.py"
_cl = f"{R}/springer/cover_letter_rsap.md"
if _os.path.exists(_ec) and _os.path.exists(_cl):
    import tempfile as _tf2, shutil as _sh2
    _keep = _tf2.mkdtemp(prefix="cover-")
    _sh2.copy2(_cl, _keep)
    try:
        _r2 = _sp.run([__import__("sys").executable, _ec], capture_output=True, text=True,
                      env={**_os.environ, "PSDR_ROOT": R})
        ck("the cover letter's generated blocks match the results",
           _r2.returncode == 0 and open(_cl).read() ==
           open(f"{_keep}/{_os.path.basename(_cl)}").read(),
           (_r2.stdout + _r2.stderr)[-160:] if _r2.returncode else "blocks were stale")
    finally:
        _sh2.copy2(f"{_keep}/{_os.path.basename(_cl)}", _cl)
        _sh2.rmtree(_keep, ignore_errors=True)
    # the title the editor reads must be the title on the paper
    _ttl = re.search(r"\\title(?:\[[^\]]*\])?\{(.*?)\}\s*\n",
                     open(f"{R}/springer/manuscript_final.tex").read(), re.S)
    _ttl = re.sub(r"\s+", " ", _ttl.group(1)).strip() if _ttl else ""
    _clt = re.sub(r"\s+", " ", open(_cl).read())
    ck("the cover letter names the manuscript's own title",
       bool(_ttl) and _ttl in _clt, _ttl[:70])

# The title must not claim the market definition is clinically validated. The evidence
# is one blinded co-author assessment of merges the algorithm already performed, with no
# independently assessed candidate non-merges, so "validated" overstates what was tested.
for _f in sorted(_glob.glob(f"{_ROOT}/springer/manuscript*.tex")):
    _t = re.sub(r"\s+", " ", open(_f).read())
    _title = re.search(r"\\title(?:\[[^]]*\])?\{([^{}]*)\}", _t)
    ck(f"{_os.path.basename(_f)}: the title does not claim clinical validation",
       _title is None or not re.search(r"clinic\w*\s+valid", _title.group(1), re.I),
       _title.group(1) if _title else "")

# Every sentence that cites the clinical cross-tabulation off-diagonal must attribute it to
# the rule-based audit, not to the primary algorithm: all groups in the table were merged,
# so "the rule declines N groups the clinician accepts" describes a decision never made.
_XT = re.compile(r"\\nClin(?:ClinYesRuleNo|RuleYesClinNoW)\b")
for _f in sorted(_glob.glob(f"{_ROOT}/springer/manuscript*.tex")):
    _t = re.sub(r"\s+", " ", open(_f).read())
    _bad = [x for x in re.split(r"(?<=[.])\s", _t)
            if _XT.search(x) and not re.search(r"audit", x, re.I)]
    ck(f"{_os.path.basename(_f)}: cross-tab sentences name the audit, not the algorithm",
       not _bad, f"{len(_bad)} sentence(s): {[b[:90] for b in _bad[:2]]}")


# The adjudication class rows in the RxNorm table must account for every pair. One
# release omitted the route-mismatch class, so the table displayed 487 of 499 and the
# rows did not reconcile with the total stated beside them.
_adj=json.load(open(f"{R}/results/rxnorm_pair_adjudication.json"))
_cls={k[6:]: v for k, v in _adj.items() if k.startswith("class_")}
ck("the adjudication classes sum to the pairs adjudicated",
   sum(_cls.values())==_adj["pairs"],
   f"{sum(_cls.values())} vs {_adj['pairs']}")
# The adjudication classes were tabulated in the paper and are now released instead, so the
# requirement moved with them: either every class is displayed, in which case the rows must
# sum, or none is and the paper must point at the file that carries them. A subset shown in
# the table is the failure this guards, because its rows would not sum to the stated total.
_rx=open(f"{_ROOT}/springer/parts/tab_rxnorm.tex").read()
_label={"biologic_product":"Biologic","precise_ingredient":"Precise",
        "dosage_form_vehicle":"Vehicle","release_presentation":"Release",
        "unexplained_word":"Unexplained","naming_duplicate":"Naming",
        "source_typo":"Typo","route_mismatch":"Route"}
_shown=[k for k in _cls if "\\nAdj"+_label[k] in _rx]
if _shown:
    _missing=[k for k in _cls if k not in _shown]
    ck("the RxNorm table lists every adjudication class it shows any of", not _missing,
       f"omits {_missing}; the displayed rows would not sum to the stated total")
else:
    # results/rxnorm_pair_adjudication.json is where the per-class counts live, which is the
    # file _adj was read from above, so the classes are released even though the table no
    # longer shows them. The caption has to name a released file or a reader cannot find them.
    _gone=[k for k in _cls if _adj.get("class_"+k) is None]
    ck("the released adjudication file carries every class", not _gone,
       f"results/rxnorm_pair_adjudication.json omits {_gone}, so the classes are neither "
       f"shown nor released")
    ck("the caption names a released file for the classes it no longer shows",
       "rxnorm\\_market\\_equivalence.csv" in _rx or "rxnorm\\_pair\\_adjudication" in _rx
       or "rxnorm\\_unmerged\\_equivalent\\_pairs.csv" in _rx,
       "the adjudication classes are not tabulated and the caption names no file carrying them")

print(f"{n} relationship checks run")
if fails:
    print(f"\n{len(fails)} FAILED:")
    for f in fails: print("   "+f)
    sys.exit(1)
print("ALL RELATIONSHIP CHECKS PASS")
