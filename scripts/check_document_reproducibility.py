"""Check that the released PDFs were built with a pinned date, so they reproduce.

The repository releases every compiled document beside its sources and states that the
sources reproduce them. pdfTeX defeats that by stamping /CreationDate, /ModDate and the
file /ID from the wall clock: two builds of identical sources then differ in bytes, and a
reviewer who rebuilds cannot tell a timestamp apart from a real difference. The build
pins SOURCE_DATE_EPOCH in two places that must agree, springer/.latexmkrc for latexmk and
scripts/run_all.sh for the full pipeline run.

This stage fails when those two drift apart, or when a released PDF carries a date other
than the pinned one, which means it was compiled without the pin and is not the file the
sources produce.
"""
import os, re, sys, glob, datetime
_ROOT=os.environ.get("PSDR_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R=_ROOT
# matplotlib writes these; check_determinism.py covers their byte-stability
FIGURES={"fig1","fig2","fig3"}
fails=[]; n=0
def ck(label,cond,detail=""):
    global n; n+=1
    if not cond: fails.append((label,detail))

# 1. both build paths pin the date, and to the same instant
rc=open(f"{R}/springer/.latexmkrc").read()
sh=open(f"{R}/scripts/run_all.sh").read()
m_rc=re.search(r"SOURCE_DATE_EPOCH\}?\s*=\s*(\d+)", rc)
m_sh=re.search(r"export\s+SOURCE_DATE_EPOCH=(\d+)", sh)
ck("springer/.latexmkrc pins SOURCE_DATE_EPOCH", m_rc is not None)
ck("scripts/run_all.sh pins SOURCE_DATE_EPOCH", m_sh is not None)
ck("springer/.latexmkrc forces the source date", "FORCE_SOURCE_DATE" in rc)
ck("scripts/run_all.sh forces the source date", "FORCE_SOURCE_DATE=1" in sh)
if not (m_rc and m_sh):
    print("0 document reproducibility checks run")
    for l,d in fails: print(f"   {l}: {d}")
    sys.exit(1)
e_rc, e_sh = int(m_rc.group(1)), int(m_sh.group(1))
ck("the two build paths pin the same instant", e_rc==e_sh,
   f"springer/.latexmkrc pins {e_rc}, scripts/run_all.sh pins {e_sh}")

# 2. every released PDF carries that instant, in both date fields
want=datetime.datetime.fromtimestamp(e_rc, datetime.timezone.utc).strftime("D:%Y%m%d%H%M%SZ")
# only the compiled documents, which are the PDFs that have a .tex source beside them.
# The figure PDFs under springer/ are written by matplotlib, carry no LaTeX date fields,
# and are covered by check_determinism.py instead. A PDF with no source is itself a
# defect, so it is reported rather than skipped.
pdfs=[]
for p in sorted(glob.glob(f"{R}/springer/*.pdf")):
    stem=p[:-4]
    if os.path.exists(stem+".tex"): pdfs.append(p)
    elif os.path.basename(stem) in FIGURES: pass
    else: ck(f"{os.path.basename(p)} has a source beside it", False,
             "this PDF has no .tex source and is not a known figure, so nothing in the "
             "repository rebuilds it: it is a leftover and should not be tracked")
ck("the released documents are present", len(pdfs)>0, "no compiled document under springer/")
for p in pdfs:
    name=os.path.basename(p)
    b=open(p,"rb").read()
    for field in ("/CreationDate","/ModDate"):
        m=re.search(re.escape(field.encode())+rb"\s*\(([^)]*)\)", b)
        got=m.group(1).decode("latin-1") if m else None
        ck(f"{name} carries the pinned {field}", got==want,
           f"{field} is {got!r}, expected {want!r}: rebuild it with the pin in place "
           f"(cd springer && latexmk -pdf -g {name[:-4]}.tex)")
    # pdfTeX derives the file /ID from the same clock; with the date pinned its two
    # halves are identical, so a split pair is the same defect seen from another angle
    m=re.search(rb"/ID\s*\[\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", b)
    if m: ck(f"{name} has a deterministic file /ID", m.group(1)==m.group(2),
             "the two halves of /ID differ, so the build was not date-pinned")

print(f"{n} document reproducibility checks run")
if fails:
    print(f"\n{len(fails)} FAILED:")
    for l,d in fails: print(f"   {l}: {d}")
    sys.exit(1)
print("EVERY RELEASED DOCUMENT WAS BUILT WITH THE PINNED DATE, SO THE SOURCES REPRODUCE IT")
