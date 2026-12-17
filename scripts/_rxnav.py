"""The RxNav client: one cached, rate-limited GET, shared by every stage that needs it.

Extracted from rxnorm_market_equivalence.py so that a second stage cannot end up with its
own copy with its own retry rules. Both stages read and write the same cache file, so a
concept fetched by one is free for the other and the pipeline reproduces offline once the
cache is populated.

Run anything that calls fetch() on a machine that can reach rxnav.nlm.nih.gov.
"""
import json, os, time, urllib.parse, urllib.request, urllib.error

_ROOT = os.environ.get("PSDR_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = f"{_ROOT}/results"

BASE = "https://rxnav.nlm.nih.gov/REST"
CACHE_PATH = f"{R}/rxnorm_cache.json"
MIN_INTERVAL = 0.06      # 20 requests/second is NLM's published ceiling
MAX_RETRY = 4

CACHE = json.load(open(CACHE_PATH)) if os.path.exists(CACHE_PATH) else {}
_last = [0.0]
_net = [0]


def fetch(path, params=None):
    """One cached GET. Returns parsed JSON, {} for 'nothing there', None for failure.

    No parameter value may contain '+': urlencode would percent-encode it and RxNav
    reads the encoded form as a literal, which is how an earlier version of this stage
    sent tty=IN%2BMIN and got HTTP 400 back. Endpoints are chosen to need no such value.
    """
    url = f"{BASE}{path}" + ("?" + urllib.parse.urlencode(params) if params else "")
    if url in CACHE:
        return CACHE[url]
    for attempt in range(MAX_RETRY):
        wait = MIN_INTERVAL - (time.time() - _last[0])
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "market-equivalence-audit"})
            with urllib.request.urlopen(req, timeout=30) as r:
                body = json.loads(r.read().decode() or "{}")
            _net[0] += 1
            CACHE[url] = body
            if _net[0] % 300 == 0:
                save_cache()
            return body
        except urllib.error.HTTPError as e:
            if e.code in (400, 404):      # no such concept, or no relation of that kind
                CACHE[url] = {}
                return {}
            if e.code in (403, 429, 500, 502, 503, 504) and attempt < MAX_RETRY - 1:
                time.sleep(2 ** attempt * 2)   # 403 here is the rate limit, per NLM's terms
                continue
            print(f"  HTTP {e.code} on {path}", flush=True)
            return None
        except Exception as e:
            if attempt < MAX_RETRY - 1:
                time.sleep(2 ** attempt * 2)
                continue
            print(f"  {type(e).__name__} on {path}: {e}", flush=True)
            return None
    return None


def save_cache():
    tmp = CACHE_PATH + ".tmp"
    json.dump(CACHE, open(tmp, "w"))
    os.replace(tmp, CACHE_PATH)


