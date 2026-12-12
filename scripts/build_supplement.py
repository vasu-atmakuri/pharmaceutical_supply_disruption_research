"""Assemble the supplement from the full manuscript, by line range.

The supplement carries the material the 16-page main text points to and does not have
room for: the event-cause audit, replacement, recovery, the validation ladder and the
route-coverage series. The text is taken verbatim from manuscript.tex, which is built and
checked by the same pipeline, so nothing here is newly written prose that would need
re-verification. Cross-references that point into the main text are resolved through xr
against manuscript_final.aux rather than being retyped as section numbers.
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
RAW={name: "\n".join(L[a-1:b-1]).rstrip()+"\n" for name,a,b in BLOCKS}
# a section the short main text folded into its RxNorm subsection: the reference has to
# point somewhere that exists, and that is where the claim now lives
for _k in RAW:
    RAW[_k]=RAW[_k].replace("Section~\\ref{subsec:validres}",
                            "Section~\\ref{subsec:rxnorm}")
HEAD={"detvar": "Detector specifications and the persistence window",
      "rules":  "The three mapping rules behind the reclassification rate"}

# every label these blocks define. In the merged paper they are prefixed, because the main
# text already uses some of the same names and a duplicate label silently misdirects a
# reference rather than failing the build.
OWN=set()
for _t in RAW.values():
    OWN|=set(re.findall(r"\\label\{([^}]+)\}", _t))

def emit(prefix, level, ref):
    out=[]
    for name,_a,_b in BLOCKS:
        t=re.sub(r"\\(label|ref)\{([^}]+)\}",
                 lambda m: "\\%s{%s}" % (m.group(1), ref(m.group(2))), RAW[name])
        if level == "section":
            t=t.replace("\\subsection{","\\section{")
        if name in HEAD:
            t=(f"\\{level}{{{HEAD[name]}}}\\label{{{ref('subsec:'+name)}}}\n\n"+t)
        open(f"{S}/parts/{prefix}_{name}.tex","w").write(t)
        out.append(name)
    return out

# the separate supplement: references into the main text go through xr, and these blocks'
# own labels keep their names because nothing else in that document uses them
sup=emit("supp", "section", lambda x: f"M-{x}" if x in MAIN and x not in OWN else x)
# the merged paper: references into the main text are local, and these blocks' own labels
# are prefixed so they cannot collide with it
fin=emit("final", "subsection", lambda x: f"s-{x}" if x in OWN else x)
print(f"wrote {len(sup)} supplement parts and {len(fin)} merged-paper parts: " + " ".join(sup))
