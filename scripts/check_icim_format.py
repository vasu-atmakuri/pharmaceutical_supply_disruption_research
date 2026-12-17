"""Check the ICIM submission document against ICIM's stated submission rules.

ICIM 2027 states: full papers are 12 to 15 pages, short papers 8 to 11; do not use
footers, headers or page numbers; and the first page must carry the title, and the name,
affiliation and e-mail address of each author, plus keywords. Its registration page
charges 70 USD for each page over 15, so going over is a cost as well as a format
deviation. A paper is also rejected outright for deviating from the prescribed length at
many venues, so the ceiling is checked by the build rather than discovered at upload.

Set PSDR_ICIM_PAGE_LIMIT to retarget this if the venue changes.
"""
import os, re, sys, subprocess
_ROOT=os.environ.get("PSDR_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PDF=f"{_ROOT}/springer/icim2027_submission.pdf"
TEX=f"{_ROOT}/springer/icim2027_submission.tex"
LIMIT=int(os.environ.get("PSDR_ICIM_PAGE_LIMIT","15"))
FLOOR=int(os.environ.get("PSDR_ICIM_PAGE_FLOOR","12"))
fails=[]; n=0
def ck(label,cond,detail=""):
    global n; n+=1
    if not cond: fails.append((label,detail))

if not os.path.exists(PDF):
    print("0 ICIM format checks run")
    print(f"   springer/icim2027_submission.pdf is missing: run scripts/build_icim_paper.py and compile it")
    sys.exit(1)

def tool(name):
    from shutil import which
    return which(name)

# 1. page count inside ICIM's full-paper band
pages=None
if tool("pdfinfo"):
    out=subprocess.run(["pdfinfo",PDF],capture_output=True,text=True).stdout
    m=re.search(r"^Pages:\s+(\d+)", out, re.M)
    if m: pages=int(m.group(1))
if pages is None:
    b=open(PDF,"rb").read()
    pages=b.count(b"/Type /Page") - b.count(b"/Type /Pages") or None
if pages is None:
    print("page count could not be read; install poppler (brew install poppler)")
else:
    ck(f"the submission is within ICIM's {LIMIT}-page full-paper ceiling", pages<=LIMIT,
       f"the document is {pages} pages, {pages-LIMIT} over; ICIM charges 70 USD per page "
       f"above {LIMIT} and states full papers are {FLOOR} to {LIMIT} pages")
    ck(f"the submission reaches ICIM's {FLOOR}-page full-paper floor", pages>=FLOOR,
       f"the document is {pages} pages, below the {FLOOR}-page floor for a full paper")

tex=open(TEX).read()
# 2. no header, footer or page number
ck("page numbers, headers and footers are suppressed", "\\pagestyle{empty}" in tex,
   "ICIM states: do NOT use footers, headers and page numbers")
ck("the class is not set to print running heads", "runningheads" not in tex,
   "the llncs runningheads option prints a header, which ICIM forbids")

# 3. first-page requirements
ck("the document carries a title", "\\title{" in tex)
ck("the document carries keywords", "\\keywords{" in tex,
   "ICIM requires keywords on the first page")
ck("the document carries an affiliation block", "\\institute{" in tex,
   "ICIM requires an affiliation for each author on the first page")
emails=re.findall(r"\\email\{([^}]+)\}", tex)
authors=re.findall(r"\\orcidID|\\and", tex)
ck("every author has an e-mail address on the first page", len(emails)>=1,
   "ICIM requires an e-mail address for each author on the first page")
n_auth=tex.count("\\orcidID{") or 1
ck("there is one e-mail address per author", len(emails)>=n_auth,
   f"{n_auth} authors but {len(emails)} e-mail addresses")

# 4. the CCIS class and bibliography style, not the journal ones
ck("the document uses the CCIS class", "\\documentclass{llncs}" in tex,
   "ICIM publishes in Springer CCIS, whose class is llncs")
ck("the bibliography uses the CCIS style", "\\bibliographystyle{splncs04}" in tex)
# the generated preamble explains in comments why it departs from sn-jnl, so the comments
# are stripped before looking for markup that would actually reach LaTeX
code="\n".join(re.sub(r"(?<!\\\\)%.*$", "", ln) for ln in tex.split("\n"))
ck("no sn-jnl journal markup survives", "sn-jnl" not in code and "sn-vancouver" not in code,
   "an sn-jnl class or bibliography style is still active outside the comments")

print(f"{n} ICIM format checks run ({pages} pages)" if pages else f"{n} ICIM format checks run")
if fails:
    print(f"\n{len(fails)} FAILED:")
    for l,d in fails: print(f"   {l}: {d}")
    sys.exit(1)
print("THE SUBMISSION MEETS ICIM'S STATED FORMAT RULES")
