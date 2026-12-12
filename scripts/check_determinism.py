"""Re-run every stochastic stage and require byte-identical results.

A fixed RNG seed is not sufficient. The same draws index different elements when
the input array order changes, and Counter.most_common breaks ties by insertion
order. Both produced numbers that moved between runs of this pipeline, so the
guarantee is enforced here rather than assumed.
"""
import hashlib, json, os, shutil, subprocess, sys, tempfile
import os as _os
# Root of the repository. Set PSDR_ROOT to run outside the analysis VM.
_ROOT=_os.environ.get("PSDR_ROOT") or _os.path.expanduser("~/mnt/Research/pharmaceutical_supply_disruption_research")
# Parent folder holding the raw FDA and SDUD downloads.
_DATA=_os.environ.get("RESEARCH_ROOT") or _os.path.expanduser("~/mnt/Research")
R=_ROOT
W=_ROOT+"/scripts"   # the stages this re-runs live beside this file
STAGES=[("inference.py",["inference_normalized.json"]),
        ("reclass_multi.py",["reclassification_rules.json"]),
        ("national_impact.py",["national_impact.json"]),
        ("concentration_abc.py",["concentration_abc.json"]),
        ("threespec.py",["three_specifications.json"]),
        ("transition.py",["sole_event_transition.csv"]),
        ("validate_normalization.py",["normalization_validation.json"]),
        ("recovery_censored.py",["recovery_censored.json"]),
        ("sensitivities.py",["sensitivities.json"]),
        # These three write released artifacts rather than reported numbers, and all
        # three were unstable: a map written in dict insertion order, pair files whose
        # row order and pair orientation came from set iteration, and a figure whose
        # jittered points were placed by position in an unordered cohort. A clean-clone
        # reproduction showed them as thousands of changed lines with identical content.
        ("build_v2.py",["market_key_normalization_map.json"]),
        ("rxnorm_pair_adjudication.py",["rxnorm_pair_adjudication.csv",
                                        "rxnorm_adjudicated_duplicates.csv"]),
        ("build_figures.py",["figures/fig1_measurement_defect.pdf",
                             "figures/fig2_dispensing_and_replacement.pdf",
                             "figures/fig2_dispensing_and_replacement.png",
                             "figures/fig3_recovery_censored.pdf"])]
def _path(f):
    # a name with a folder in it is repo-relative; a bare name is a results file
    return f"{R}/{f}" if "/" in f else f"{R}/results/{f}"
def h(f):
    p=_path(f)
    if "/" in f or f.endswith(".csv"):
        return hashlib.sha256(open(p,"rb").read()).hexdigest()[:16]
    return hashlib.sha256(json.dumps(json.load(open(p)),sort_keys=True).encode()).hexdigest()[:16]
fails=[]
# Re-running a stage rewrites its output and bumps its mtime, which would make the
# figures look stale to verify_manuscript.py afterwards. Snapshot each file with its
# timestamp and restore both, so this check leaves the tree exactly as it found it.
_snap=tempfile.mkdtemp(prefix="determinism-")
for _s,_o in STAGES:
    for _f in _o:
        _src=_path(_f)
        shutil.copy2(_src, os.path.join(_snap, os.path.basename(_f)))
try:
  for script,outs in STAGES:
    before={f:h(f) for f in outs}
    p=subprocess.run([sys.executable,f"{W}/{script}"],capture_output=True,text=True)
    if p.returncode!=0:
        fails.append(f"{script} failed to re-run: {p.stderr.strip().splitlines()[-1:]}" ); continue
    for f in outs:
        after=h(f)
        status="same" if after==before[f] else "CHANGED"
        print(f"  {script:<28} {f:<34} {status}")
        if after!=before[f]:
            fails.append(f"{script} -> {f} changed on re-run ({before[f]} then {after})")
finally:
  for _s,_o in STAGES:
    for _f in _o:
        _dst=_path(_f)
        shutil.copy2(os.path.join(_snap,os.path.basename(_f)), _dst)  # copy2 keeps the mtime
  shutil.rmtree(_snap, ignore_errors=True)
if fails:
    print(f"\n{len(fails)} NOT REPRODUCIBLE:")
    for f in fails: print("   "+f)
    sys.exit(1)
print("ALL STOCHASTIC STAGES REPRODUCIBLE (tree restored)")
