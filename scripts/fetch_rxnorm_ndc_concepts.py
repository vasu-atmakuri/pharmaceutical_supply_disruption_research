"""Populate the RxNav cache for the direct NDC-to-RxNorm benchmark.

A reviewer asked why an analyst should use this paper's substance-constrained
normalisation rather than mapping NDCs straight onto RxNorm concepts and grouping on
those. Answering it needs an RxNorm market key for the panel's own products, built the way
an analyst taking the standard route would build it, and compared on the same linked
population.

The expensive half of that is already local. openFDA's NDC directory carries a
product-level RxCUI for most of the dispensing volume in this panel, so no NDC lookups are
needed. What is missing is the ingredient concept behind each of those RxCUIs, which comes
from RxNav's allrelated endpoint, one call per distinct RxCUI, cached to
results/rxnorm_cache.json and therefore paid once.

This stage only fills the cache; it computes nothing. Run it with PSDR_RXNAV_FETCH=1 on a
machine that can reach rxnav.nlm.nih.gov. Without that variable it reports what the fetch
would cost and touches the network not at all, which is also how the pipeline runs it, so
a clone with a populated cache reproduces the benchmark offline.
"""
import json, os, sys, time
_ROOT = os.environ.get("PSDR_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{_ROOT}/scripts")
from _rxnav import fetch, save_cache, CACHE, CACHE_PATH, BASE, MIN_INTERVAL
try:
    import duckdb
except ImportError:
    duckdb = None   # the coverage report needs it; the fetch itself does not

RESEARCH = os.environ.get("RESEARCH_ROOT") or os.path.dirname(_ROOT)
NDC_JSON = f"{RESEARCH}/crosswalk/drug-ndc-0001-of-0001.json"
OUT = f"{_ROOT}/results/ndc_rxcui_map.json"

if not os.path.exists(NDC_JSON):
    sys.exit(f"FAIL: {NDC_JSON} is missing; run scripts/ensure_inputs.py first")

# 1. openFDA's own product-level RxCUIs, keyed the way the panel keys products
recs = json.load(open(NDC_JSON))["results"]
pmap = {}
for x in recs:
    pn, rx = x.get("product_ndc"), (x.get("openfda") or {}).get("rxcui")
    if pn and rx and "-" in pn:
        a, b = pn.split("-", 1)
        pmap[f"{a.zfill(5)}|{b.zfill(4)}"] = sorted(set(rx))
print(f"openFDA products carrying an RxCUI: {len(pmap):,}")

# 2. restrict to the products this panel actually dispenses, and weight by volume
if duckdb is None:
    print("panel coverage report skipped: duckdb is not installed on this machine")
    tot = cov = pr = prc = None
else:
  con = duckdb.connect()
  con.execute("CREATE TABLE m(lab VARCHAR, pcode VARCHAR)")
  con.executemany("INSERT INTO m VALUES (?,?)", [tuple(k.split("|")) for k in pmap])
  tot, cov, pr, prc = con.execute(f"""
      SELECT SUM(p.rx), SUM(CASE WHEN m.lab IS NOT NULL THEN p.rx ELSE 0 END),
             COUNT(DISTINCT p.lab||p.pcode),
             COUNT(DISTINCT CASE WHEN m.lab IS NOT NULL THEN p.lab||p.pcode END)
      FROM read_parquet('{_ROOT}/data/sdud_parts/*.parquet') p
      LEFT JOIN m ON m.lab=p.lab AND m.pcode=p.pcode""").fetchone()
  print(f"panel products with an RxCUI      : {prc:,} of {pr:,} ({100*prc/pr:.1f}%)")
  print(f"panel volume with an RxCUI        : {cov:,.0f} of {tot:,.0f} ({100*cov/tot:.1f}%)")

# the join above gives the coverage; the distinct RxCUI set is what the fetch needs
need = sorted({r for v in pmap.values() for r in v})
urls = [f"{BASE}/rxcui/{r}/allrelated.json" for r in need]
missing = [u for u in urls if u not in CACHE]
print(f"distinct RxCUIs                   : {len(need):,}")
print(f"already cached                    : {len(need)-len(missing):,}")
print(f"still to fetch                    : {len(missing):,}")
mins = len(missing) * MIN_INTERVAL / 60
print(f"estimated fetch time at 20/s      : {mins:.0f} minutes")

json.dump(pmap, open(OUT, "w"), indent=0, sort_keys=True)
print(f"wrote results/ndc_rxcui_map.json ({len(pmap):,} products)")

if not os.environ.get("PSDR_RXNAV_FETCH"):
    print("\nPSDR_RXNAV_FETCH is not set, so nothing was fetched. To populate the cache:")
    print("   PSDR_RXNAV_FETCH=1 python3 scripts/fetch_rxnorm_ndc_concepts.py")
    sys.exit(0)

t0 = time.time()
for n, r in enumerate(need, 1):
    fetch(f"/rxcui/{r}/allrelated.json")
    if n % 500 == 0:
        el = time.time() - t0
        print(f"   {n:,}/{len(need):,}  {el/60:.1f} min elapsed", flush=True)
save_cache()
print(f"cache now holds {len(CACHE):,} responses")
