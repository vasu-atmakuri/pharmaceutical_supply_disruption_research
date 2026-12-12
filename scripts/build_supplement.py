"""Assemble the supplement from the full manuscript, by line range.

The supplement carries the material the 16-page main text points to and does not have
room for: the event-cause audit, replacement, recovery, the validation ladder and the
route-coverage series. The text is taken verbatim from manuscript.tex, which is built and
checked by the same pipeline, so nothing here is newly written prose that would need
re-verification. Cross-references that point into the main text are resolved through xr
against manuscript_B.aux rather than being retyped as section numbers.
"""
import re, os
_ROOT=os.environ.get("PSDR_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S=f"{_ROOT}/springer"
L=open(f"{S}/manuscript.tex").read().splitlines()
BLOCKS=[('detvar',338,359),('rules',602,628),('cause',933,1076),('replace',1076,1117),('matched',1117,1145),('bounds',1145,1159),
        ('strata',1159,1221),('recovery',1221,1299),('deficit',1299,1310),('entry',1310,1318),
        ('estab',1318,1332),('robust',1332,1488),('appendix',1698,1810)]
# labels that live in the main text, so a reference to them is an external reference
MAIN={'subsec:defect','subsec:market','subsec:treat','subsec:limits','subsec:data',
      'subsec:validate','subsec:clinical','subsec:rxnorm','subsec:impact','sec:results',
      'sec:methods','sec:discussion','sec:intro','sec:related','sec:conclusion',
      'tab:flow','tab:transition','tab:impact','tab:rxnorm','tab:clinical',
      'fig:defect'}
os.makedirs(f"{S}/parts", exist_ok=True)
written=[]
for name,a,b in BLOCKS:
    t="\n".join(L[a-1:b-1]).rstrip()+"\n"
    t=t.replace("Section~\\ref{subsec:validres}", "Section~\\ref{M-subsec:rxnorm}")
    t=re.sub(r"\\ref\{([^}]+)\}",
             lambda m: f"\\ref{{M-{m.group(1)}}}" if m.group(1) in MAIN else m.group(0), t)
    t=t.replace("\\subsection{","\\section{")   # top level in the supplement
    if name == "detvar":
        t=("\\section{Detector specifications and the persistence window}"
           "\\label{subsec:detvar}\n\n"+t)
    if name == "rules":
        t=("\\section{The three mapping rules behind the reclassification rate}"
           "\\label{subsec:rules}\n\n"+t)
    open(f"{S}/parts/supp_{name}.tex","w").write(t)
    written.append(name)
print("wrote", len(written), "supplement parts:", " ".join(written))
