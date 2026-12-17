"""The route-and-form bucket rule, read from the one place that defines it.

natpanel_route.py declares the rule as a DuckDB macro and the panel is built with it.
Any stage that needs to reproduce a product's market key has to use the same rule, and a
second copy of a fourteen-branch CASE expression would drift from the first. So the rule is
read out of that file rather than restated here. rxnorm_market_equivalence.py did this
inline; this module is that extraction, shared.
"""
import os

_ROOT = os.environ.get("PSDR_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def bucket_sql(root=None):
    """The CASE body of natpanel_route.py's rbucket macro, as SQL."""
    r = root or _ROOT
    src = open(f"{r}/scripts/natpanel_route.py").read()
    i = src.index(" CASE\n  WHEN rt LIKE '%OPHTHALMIC%'")
    j = src.index("ELSE 'OTHER' END", i) + len("ELSE 'OTHER' END")
    sql = src[i:j]
    if "ORAL TABLET" not in sql:
        raise SystemExit("could not read the route-bucket rule out of natpanel_route.py")
    return sql


def declare(con, name="rbucket", root=None):
    """Declare the macro on a DuckDB connection under the panel's own name."""
    con.execute(f"CREATE OR REPLACE MACRO {name}(rt,f) AS {bucket_sql(root)}")
    return name
