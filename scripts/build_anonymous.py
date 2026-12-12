"""Split the submission candidate into an anonymized manuscript and a title page.

Research in Social and Administrative Pharmacy runs a double anonymized review and asks
for the title page, with author details, and the anonymized manuscript, without them, as
separate files. Doing that split by hand invites the one mistake that matters, which is
leaving an identifier in the anonymized file, so it is done here and asserted by
check_relationships.py: the anonymized output must contain none of the author names, the
ORCIDs, the e-mail addresses, the affiliation or the repository account name.

The repository URL is the hard case. The paper's reproducibility claim rests on it, and
the URL carries the first author's account name. The anonymized file therefore states
what the repository holds and says the address is withheld for review and available to the
editor, and the title page carries the address itself.
"""
import os, re, sys

_ROOT = os.environ.get("PSDR_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = f"{_ROOT}/springer"
SRC = f"{S}/manuscript_B.tex"
src = open(SRC).read()

# every string that identifies an author, checked against the output below
IDENTIFIERS = ["Atmakuri", "Kidambi", "vasu-atmakuri", "athmakurivasu",
               "souseelyakidambi", "0009-0007-5955-2466", "0009-0003-9788-8949",
               "Independent Researcher", "Dallas"]

REPO = "https://github.com/vasu-atmakuri/pharmaceutical_supply_disruption_research"

# ---- the title page: author details, the repository address, the contributions ----
title = re.search(r"\\title(\[[^\]]*\])?\{(.*?)\}\s*\n", src, re.S)
authors = re.findall(r"^\\author\*?\[.*$", src, re.M)
affils = re.findall(r"^\\affil\[.*$", src, re.M)
contrib = re.search(r"\\textbf\{Author contributions\.\}.*?(?=\n\n)", src, re.S)
if not (title and authors and affils and contrib):
    sys.exit("manuscript_B.tex does not have the title, author, affiliation and "
             "contribution blocks this stage expects")

tp = ["%% Title page for double anonymized submission: author details live here and",
      "%% nowhere in manuscript_B_anonymous.tex.",
      "\\documentclass[pdflatex,sn-vancouver-num,Numbered]{sn-jnl}",
      "\\usepackage{amsmath}", "\\usepackage{url}", "\\usepackage{orcidlink}",
      "\\usepackage{xspace}",
      "%% the contributions line states a generated count, like every other quantity",
      "\\input{generated/numbers}",
      "\\begin{document}", "",
      "\\title" + (title.group(1) or "") + "{" + title.group(2) + "}", ""]
tp += authors + [""] + affils + ["", "\\maketitle", "",
      "\\noindent", contrib.group(0), "",
      "\\noindent",
      "\\textbf{Code and data availability.} The repository is at",
      f"\\url{{{REPO}}}. It is referred to in the anonymized manuscript without its",
      "address, so that the manuscript carries no identifier.", "",
      "\\end{document}"]
open(f"{S}/manuscript_B_titlepage.tex", "w").write("\n".join(tp) + "\n")

# ---- the anonymized manuscript ----
a = src
for block in authors + affils:
    a = a.replace(block + "\n", "")
a = a.replace(contrib.group(0) + "\n", "")
a = a.replace("\\usepackage{orcidlink}\n", "")
a = a.replace(f"\\url{{{REPO}}}", "a public repository whose address is withheld for "
              "anonymized review and is available to the editor")
# the title page is a separate file, so the body needs an author line the class accepts
a = a.replace("\\maketitle", "\\author[1]{\\fnm{} \\sur{}}\n"
              "\\affil[1]{\\orgname{}}\n\n\\maketitle", 1)
open(f"{S}/manuscript_B_anonymous.tex", "w").write(a)

leaks = [i for i in IDENTIFIERS if i in a]
if leaks:
    sys.exit(f"the anonymized manuscript still contains: {leaks}")
print(f"wrote manuscript_B_anonymous.tex and manuscript_B_titlepage.tex; "
      f"no identifier among the {len(IDENTIFIERS)} checked remains in the anonymized file")
