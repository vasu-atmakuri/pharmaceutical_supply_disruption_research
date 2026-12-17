"""Benchmark the paper's market key against building one straight from RxNorm concepts.

A reviewer asked, twice, why an analyst should use this paper's substance-constrained
normalisation rather than mapping NDCs onto RxNorm and grouping on those concepts. The
paper's existing RxNorm work answers a different question: whether the groups the rule
merges share an ingredient signature. It does not build a competing market key.

This stage builds one. Each product carries openFDA's own product-level RxCUI; RxNav's
allrelated gives that concept's ingredients and dose form. The RxNorm market key is the
ingredient set with the dose-form group, which is the closest RxNorm analogue of the
paper's molecule-and-route-and-form market, and a finer variant using the specific dose
form is reported beside it.

Every comparison runs on the products where both keys exist, because a key defined on more
products would otherwise look different for reasons that have nothing to do with the rule.
The coverage of that common population is reported as the first result, since it bounds
what the comparison can say.

Reads results/ndc_rxcui_map.json and the RxNav cache, both produced by
fetch_rxnorm_ndc_concepts.py. Touches no network.
"""
import json, os, sys, collections
_ROOT = os.environ.get("PSDR_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{_ROOT}/scripts")
import duckdb
from _market_key import declare

MAP = f"{_ROOT}/results/ndc_rxcui_map.json"
CACHE = f"{_ROOT}/results/rxnorm_cache.json"
NORM = f"{_ROOT}/results/market_key_normalization_map.json"
OUT = f"{_ROOT}/results/rxnorm_direct_benchmark.json"
for p in (MAP, CACHE, NORM):
    if not os.path.exists(p):
        sys.exit(f"FAIL: {os.path.basename(p)} is missing; run fetch_rxnorm_ndc_concepts.py first")

# 1. RxCUI -> ingredient set and dose form, out of the cache
pmap = json.load(open(MAP))
cache = json.load(open(CACHE))
need = {r for v in pmap.values() for r in v}
concept = {}
missing = 0
for r in need:
    b = cache.get(f"https://rxnav.nlm.nih.gov/REST/rxcui/{r}/allrelated.json")
    if not b:
        missing += 1
        continue
    g = (b.get("allRelatedGroup") or {}).get("conceptGroup") or []
    by = {x.get("tty"): [p["name"] for p in (x.get("conceptProperties") or [])] for x in g}
    ins = sorted(set(by.get("IN") or []))
    if not ins:
        missing += 1
        continue
    concept[r] = (ins, sorted(set(by.get("DFG") or [])), sorted(set(by.get("DF") or [])))
del cache
print(f"RxCUIs with an ingredient concept : {len(concept):,} of {len(need):,} "
      f"({missing:,} without)")

# 2. product -> RxNorm keys, unioning ingredients where a product carries several RxCUIs
rows = []
for k, rx in pmap.items():
    ins, dfg, df = set(), set(), set()
    for r in rx:
        c = concept.get(r)
        if c:
            ins |= set(c[0]); dfg |= set(c[1]); df |= set(c[2])
    if not ins:
        continue
    lab, pcode = k.split("|")
    rows.append((lab, pcode,
                 ",".join(sorted(ins)),
                 "|".join(sorted(dfg)) or "UNSPECIFIED",
                 "|".join(sorted(df)) or "UNSPECIFIED"))
print(f"products with an RxNorm key       : {len(rows):,}")

con = duckdb.connect(); con.execute("SET memory_limit='2200MB'")
declare(con)
con.execute("CREATE TABLE rxk(lab VARCHAR, pcode VARCHAR, ins VARCHAR, dfg VARCHAR, df VARCHAR)")
con.executemany("INSERT INTO rxk VALUES (?,?,?,?,?)", rows)
norm = json.load(open(NORM))
con.execute("CREATE TABLE nm(raw VARCHAR, norm VARCHAR)")
con.executemany("INSERT INTO nm VALUES (?,?)", list(norm.items()))

# 3. the product-level panel, with every key side by side
# The join, the padding and the two filters are natpanel_route.py's, exactly. A benchmark
# computed over a different product population than the panel would differ for reasons that
# have nothing to do with the market key, and an earlier version of this stage omitted the
# prescription-drug filter and reported 3,660 markets for specification B against the
# panel's 3,294.
con.execute(f"""CREATE TABLE p AS
  SELECT n.lab, (n.yr-1991)*4+n.qtr tq, n.rx,
         xw.generic||' | '||rbucket(COALESCE(xw.route,''),COALESCE(xw.form,'')) key_b,
         k.ins||' | '||k.dfg key_rdfg,
         k.ins||' | '||k.df  key_rdf
  FROM read_parquet('{_ROOT}/data/sdud_parts/*.parquet') n
  JOIN read_parquet('/tmp/xw_route.parquet') xw
    ON xw.lab=lpad(n.lab,5,'0') AND xw.pcode=lpad(n.pcode,4,'0')
  JOIN read_parquet('/tmp/ptype.parquet') pt
    ON pt.lab=lpad(n.lab,5,'0') AND pt.pcode=lpad(n.pcode,4,'0')
  LEFT JOIN rxk k ON k.lab=lpad(n.lab,5,'0') AND k.pcode=lpad(n.pcode,4,'0')
  WHERE n.rx IS NOT NULL AND xw.generic<>'' AND pt.ptype='HUMAN PRESCRIPTION DRUG'""")
con.execute("""CREATE TABLE q AS
  SELECT p.*, COALESCE(nm.norm, p.key_b) key_c FROM p LEFT JOIN nm ON nm.raw=p.key_b""")
tot, common = con.execute("""SELECT SUM(rx), SUM(CASE WHEN key_rdfg IS NOT NULL THEN rx ELSE 0 END)
                             FROM q""").fetchone()
print(f"panel volume on the common population: {common:,.0f} of {tot:,.0f} "
      f"({100*common/tot:.1f}%)")

# 4. the same measures the paper reports, each key on the common population only
def measure(key, common_only=True):
    where = "key_rdfg IS NOT NULL AND " if common_only else ""
    con.execute(f"""CREATE OR REPLACE TABLE lmq AS
        SELECT lab, {key} mkt, tq, SUM(rx) rx FROM q
        WHERE {where}{key} IS NOT NULL GROUP BY 1,2,3""")
    con.execute("""CREATE OR REPLACE TABLE mq AS
        SELECT mkt, tq, SUM(rx) rx, MAX(rx) top, SUM(rx*rx) ss, COUNT(*) nlab FROM lmq
        GROUP BY 1,2 HAVING SUM(rx)>0""")
    return con.execute("""SELECT COUNT(DISTINCT mkt),
               SUM(CASE WHEN top/rx>=0.95 THEN rx ELSE 0 END)/SUM(rx)*100,
               AVG(ss/(rx*rx))*100, SUM(rx)
        FROM mq""").fetchone()

res = {}
for tag, key in (("B_route_raw","key_b"), ("C_paper","key_c"),
                 ("R_rxnorm_dose_form_group","key_rdfg"), ("R_rxnorm_dose_form","key_rdf")):
    m, near, hhi, vol = measure(key)
    res[tag] = dict(markets=m, near_sole_volume_pct=round(near,4),
                    mean_hhi_pct=round(hhi,4), volume=float(vol))
    print(f"  {tag:26s} markets={m:6,d}  near-sole={near:6.2f}%  meanHHI={hhi:6.2f}")

# 5. where the two rules disagree about which products belong together
pair = con.execute("""
  WITH prod AS (SELECT DISTINCT key_c, key_rdfg FROM q WHERE key_rdfg IS NOT NULL AND key_c IS NOT NULL)
  SELECT (SELECT COUNT(*) FROM (SELECT key_c FROM prod GROUP BY 1 HAVING COUNT(DISTINCT key_rdfg)>1)),
         (SELECT COUNT(*) FROM (SELECT key_rdfg FROM prod GROUP BY 1 HAVING COUNT(DISTINCT key_c)>1))
""").fetchone()
res["disagreement"] = dict(paper_markets_rxnorm_splits=pair[0],
                           rxnorm_markets_paper_splits=pair[1])
print(f"  paper markets RxNorm splits: {pair[0]:,}   RxNorm markets the paper splits: {pair[1]:,}")

# Specification B over the whole panel population, not the common one, must reproduce the
# panel's own market count. That is what proves this stage reads the same products the panel
# does. The comparison itself runs on the common population, where B is legitimately smaller.
_b = measure("key_b", common_only=False)[0]
_panel = json.load(open(f"{_ROOT}/results/three_specifications.json"))
_pb = [d for d in _panel if d["tag"][0]=="B"][0]["markets"]
if _b != _pb:
    print(f"\nWARNING: specification B gives {_b:,} markets here against the panel's {_pb:,}. "
          f"The benchmark population is not the panel's; the comparison is not valid until "
          f"they agree.")
else:
    print(f"population check: specification B reproduces the panel's {_pb:,} markets")
res["population_matches_panel"] = bool(_b == _pb)
res["panel_b_markets"] = _pb
res["coverage"] = dict(common_volume=float(common), panel_volume=float(tot),
                       common_volume_pct=round(100*common/tot,4),
                       rxcuis_with_ingredient=len(concept), rxcuis_needed=len(need),
                       products_with_rxnorm_key=len(rows))
json.dump(res, open(OUT,"w"), indent=1, sort_keys=True)
print(f"\nwrote results/rxnorm_direct_benchmark.json")
