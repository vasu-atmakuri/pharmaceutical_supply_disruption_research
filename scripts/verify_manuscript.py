"""Structural verification of the manuscript.

Numeric agreement is no longer checked here: every reported quantity is a macro
emitted from the results files by emit_tex.py, so a stale number is not
representable. What remains checkable is structure: that the abstract carries no
hand-typed figure, that every cross-reference and citation resolves, that each
figure and table is referenced in the text, and that the compiled PDF is current.
"""
import os, re, subprocess, sys, json, time
import os as _os
import glob as _glob
# Root of the repository. Set PSDR_ROOT to run outside the analysis VM.
_ROOT=_os.environ.get("PSDR_ROOT") or _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
# Parent folder holding the raw FDA and SDUD downloads.
_DATA=_os.environ.get("RESEARCH_ROOT") or _os.path.dirname(_ROOT)
R=_ROOT+""
S=f"{R}/springer"; TEX=open(f"{S}/manuscript.tex").read()
fails=[]; n=0
def ck(l,c,d=""):
    global n; n+=1
    if not c: fails.append(f"{l}: {d}")

# 1. the abstract must contain no literal statistic
ab=TEX[TEX.index("\\abstract{"):]; ab=ab[:ab.index("\\keywords")]
body=re.sub(r"\\n[A-Za-z]+","",ab)
lits=[x for x in re.findall(r"(?<![\w.])\d+(?:\.\d+)?(?![\w.])",body)
      if x not in ("1","2","2016","2026","4","5","02","0","35","65","90","95",
                   "0.02")]  # band and threshold definitions, not results
ck("abstract carries no hand-typed statistic", not lits, f"literals: {lits}")

ck("no double-escaped macros", not re.search(r"\\\\\\\\n[A-Z]",TEX),
   f"found: {re.findall(chr(92)*4+'n[A-Za-z]+',TEX)[:5]}")

# 2. every \ref resolves to a \label, every \cite to a bib entry
labels=set(re.findall(r"\\label\{([^}]+)\}",TEX))
refs=set(re.findall(r"\\ref\{([^}]+)\}",TEX))
ck("all refs resolve", refs<=labels, f"dangling: {sorted(refs-labels)}")
bib=open(f"{S}/refs.bib").read()
keys=set(re.findall(r"@\w+\{([^,]+),",bib))
cited=set(k.strip() for g in re.findall(r"\\cite[tp]?\{([^}]+)\}",TEX) for k in g.split(","))
ck("all citations resolve", cited<=keys, f"missing: {sorted(cited-keys)}")
# refs.bib is shared by every document built from this repository, so a key is uncited
# only if no document cites it. Checking against one document alone reported the
# references added for the short paper as unused.
_allcited = set()
for _f in sorted(_glob.glob(f"{S}/manuscript*.tex")) + [f"{S}/supplement.tex"]:
    if _os.path.exists(_f):
        _allcited |= {k.strip() for g in re.findall(r"\\cite[tp]?\{([^}]+)\}", open(_f).read())
                      for k in g.split(",")}
for _f in sorted(_glob.glob(f"{S}/parts/*.tex")):
    _allcited |= {k.strip() for g in re.findall(r"\\cite[tp]?\{([^}]+)\}", open(_f).read())
                  for k in g.split(",")}
ck("no uncited references in any document built here",
   not (keys - _allcited), f"uncited: {sorted(keys - _allcited)}")

import shutil as _sh
_SKIPPED = []
def _tool(cmd):
    """Run a command, or return None when the binary is not installed."""
    if _sh.which(cmd[0]) is None:
        if cmd[0] not in _SKIPPED:
            _SKIPPED.append(cmd[0])
        return None
    return subprocess.run(cmd, capture_output=True, text=True).stdout

# 3. every float is referenced in the text, and no \ref is broken in the PDF
for lab in sorted(l for l in labels if l.startswith(("fig:","tab:"))):
    ck(f"{lab} referenced in text", f"\\ref{{{lab}}}" in TEX)
pdf=_tool(["pdftotext",f"{S}/manuscript.pdf","-"])
if pdf is not None:
    ck("no broken references in the PDF", "??" not in pdf and "efsubsec" not in pdf and "efsec" not in pdf)
    ck("no undefined macro text in the PDF", not re.search(r"\\n[A-Z]",pdf))
else:
    pdf = ""


# 6. the RENDERED PDF must not join a number to the following word. TeX swallows the
# space after a control word, so a macro defined without \xspace silently produces
# "292testable" throughout. Reading extracted text for presence does not catch this.
WORDS=("percent","testable","matched","points","markets","market","events","event","exits",
       "exit","buckets","labeler","labelers","groups","keys","minority","control","controls",
       "sole","raw","of","in","and","observations","prescriptions","quarters","ingredient")
joined=re.findall(r"\b\d[\d.,]*(?:"+"|".join(WORDS)+r")\b",pdf)
ck("no number joined to a word in the rendered PDF", not joined,
   f"{len(joined)} found, e.g. {sorted(set(joined))[:6]}")
_nums=[l for l in open(f"{S}/generated/numbers.tex").read().splitlines()
       if l.startswith("\\newcommand")]
_noxs=[l for l in _nums if not l.rstrip().endswith("\\xspace}")]
ck("every macro definition carries xspace", not _noxs,
   f"{len(_noxs)} of {len(_nums)} lack it, e.g. {_noxs[:3]}")
ck("xspace package loaded", "\\usepackage{xspace}" in TEX)

# 4. the PDF must be newer than the sources it was built from
pt=os.path.getmtime(f"{S}/manuscript.pdf")
for f in ["manuscript.tex","generated/numbers.tex","generated/tab_flow.tex","generated/tab_concentration.tex",
          "generated/tab_rules.tex","generated/tab_replacement.tex","fig1.pdf","fig2.pdf","fig3.pdf"]:
    ck(f"PDF newer than {f}", pt>=os.path.getmtime(f"{S}/{f}")-1,
       f"{f} is {(os.path.getmtime(f'{S}/{f}')-pt)/60:.1f} min newer than the PDF")

# 5. the figures must be newer than the panel they are drawn from
for f in ["fig1.pdf","fig2.pdf","fig3.pdf"]:
    ck(f"{f} newer than the results files",
       os.path.getmtime(f"{S}/{f}")>=os.path.getmtime(f"{R}/results/inference_normalized.json")-1,
       f"{f} predates inference_normalized.json")


# ---- no page's content runs past the bottom of the text block ----
# A nineteen-row table in a fixed float cannot break across pages, so it overran the
# footer: the page number sat on top of the last row and the row's descenders were
# clipped. Every other check passed, because nothing here had ever looked at where the
# ink lands. This reads each page's lowest text and flags a page that reaches
# meaningfully below the line the footer sits on, which is the same on every page.
_bb=_tool(["pdftotext","-bbox-layout",f"{S}/manuscript.pdf","-"]) or ""
if _bb:
    import collections as _col
    _pages=re.findall(r'<page width="[\d.]+" height="([\d.]+)">(.*?)</page>', _bb, re.S)
    _bot=[]
    for _i,(_h,_body) in enumerate(_pages,1):
        _ys=[float(_m) for _m in re.findall(r'yMax="([\d.]+)"', _body)]
        _bot.append((_i, max(_ys) if _ys else 0.0))
    if _bot:
        _modal=_col.Counter(round(_b) for _,_b in _bot).most_common(1)[0][0]
        _over=[(i,b) for i,b in _bot if b > _modal+6]
        ck("no page overflows the text block", not _over,
           "; ".join(f"page {i} reaches {b-_modal:.0f}pt past the footer line"
                     for i,b in _over))
else:
    print("   (page-overflow check skipped: pdftotext -bbox-layout produced nothing)")

# A count macro followed by a bare plural verb breaks when the count is one. Two
# occurrences of "\nFlowFailedBaseW fail" reached the rendered PDF in different
# sections, one fixed a round before the other, so the pattern is checked rather than
# the instances.
_MAC = {m.group(1): m.group(2) for m in re.finditer(
    r"\\newcommand\{\\(n[A-Za-z]+)\}\{([^}]*)\}",
    open(f"{S}/generated/numbers.tex").read())}
_VERBS = r"(fail|differ|have|are|remain|fall|carry|state|contain|show|become|include)\b"
_tex = open(f"{S}/manuscript.tex").read()
_sing = [m for m in re.finditer(r"\\(n[A-Za-z]+)\s+" + _VERBS, _tex)
         # only "one" is singular: zero takes a plural verb in English, and treating it
         # as singular reported a correct sentence as a defect once this check could
         # actually fail the build
         if _MAC.get(m.group(1), "").replace("\\xspace", "").strip().lower() == "one"]
ck("no singular count macro is followed by a plural verb",
   not _sing,
   "; ".join(f"\\{m.group(1)} {m.group(2)} (macro reads "
             f"{_MAC.get(m.group(1),'?').replace(chr(92)+'xspace','').strip()!r})"
             for m in _sing))

# A spelled-out count that opens a sentence must use the capitalised macro. Three such
# counts reached the rendered PDF as "fourteen", "four" and "zero" mid-paragraph, which a
# reviewer read before we did.
_MACV = {m.group(1): m.group(2).replace("\\xspace", "").strip()
         for m in re.finditer(r"\\newcommand\{\\(n[A-Za-z]+)\}\{([^}]*)\}",
                              open(f"{S}/generated/numbers.tex").read())}
for _f in sorted(_glob.glob(f"{S}/manuscript*.tex")) + sorted(_glob.glob(f"{S}/parts/*.tex")):
    _t = open(_f).read()
    _low = [m.group(2) for m in re.finditer(r"((?<=[.])\s+|(?<=\n\n))\\(n[A-Za-z]+)\b", _t)
            if (_MACV.get(m.group(2), "X")[:1] or "X").isalpha()
            and (_MACV.get(m.group(2), "X")[:1] or "X").islower()]
    ck(f"{_os.path.basename(_f)}: no lowercase count word opens a sentence",
       not _low, f"{len(_low)}: {sorted(set(_low))[:4]}")

# The paper has a sixteen-page ceiling, set because the venue will have one and because a
# shorter paper is a better one. The long-form analyses live in the supplement and in the
# merged single-file version, both of which are free to be long. The ceiling is asserted
# here so it cannot be lost to an edit that nobody measures.
# The paper is submitted without a supplement, so it must not refer to one: a reference
# to supplementary material that is not uploaded is a broken promise to a reviewer. The
# long-form analyses stay in the repository and the paper cites the released files.
for _f in sorted(_glob.glob(f"{S}/manuscript_final.tex")):
    _t = re.sub(r"\s+", " ", open(_f).read())
    _sup = re.findall(r"[Ss]upplementary (?:material|information)|the supplement\b", _t)
    ck(f"{_os.path.basename(_f)}: the paper promises no supplementary material",
       not _sup, f"{len(_sup)}: {sorted(set(_sup))[:3]}")

# The ceiling a venue imposes. Override with PSDR_PAGE_LIMIT when a venue allows fewer:
#   PSDR_PAGE_LIMIT=10 python3 scripts/verify_manuscript.py
_CEILING = int(_os.environ.get("PSDR_PAGE_LIMIT", "16"))
_paper = f"{S}/manuscript_final.pdf"
if _os.path.exists(_paper):
    _pp = _tool(["pdfinfo", _paper])
    if _pp is None:
        print(f"   (page-ceiling check skipped: pdfinfo is not installed)")
    else:
        _m = re.search(r"^Pages:\s+(\d+)", _pp, re.M)
        _pp = int(_m.group(1)) if _m else 0
        ck(f"the paper is within its {_CEILING}-page ceiling",
           0 < _pp <= _CEILING, f"manuscript_final.pdf is {_pp} pages")

print(f"{n} structural checks run")
if fails:
    print(f"\n{len(fails)} FAILED:")
    for f in fails: print("   "+f)
    sys.exit(1)

if _SKIPPED:
    print(f"NOTE: {len(_SKIPPED)} tool(s) not installed, so the checks that read the "
          f"rendered PDF were skipped: {', '.join(sorted(_SKIPPED))}. "
          "Install poppler (brew install poppler) to run them.")
    print("STRUCTURAL CHECKS PASS, EXCEPT THOSE NEEDING A MISSING TOOL")
else:
    print("ALL STRUCTURAL CHECKS PASS")
