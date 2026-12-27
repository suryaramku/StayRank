"""Small warm latency and filter smoke test. Run with python -m src.benchmark."""
import sqlite3
from time import perf_counter
import numpy as np
from src.hybrid import CatalogSearch
from src.local import DB


def run(db):
    engine = CatalogSearch(db)
    print(engine.index.ntotal, "listings,", engine.index.d, "dimensions")
    queries = ["quiet private room under $150", "private room near downtown under $150",
               "private room with a desk under $150", "sunny private room under $150",
               "private room near transit under $150"]
    cities = [r[0] for r in db.execute("SELECT DISTINCT city FROM stays ORDER BY city")]
    for mode in ("keyword", "semantic", "hybrid"):
        engine.rank(db, queries[0], cities[0], mode)
        times = []
        checked = 0
        for city in cities:
            for query in queries:
                start = perf_counter()
                rows = engine.rank(db, query, city, mode)
                times.append((perf_counter() - start) * 1000)
                if not rows and mode != "keyword":
                    raise ValueError(f"No results for {city} {query}")
                for (_, actual, price, room, _), _, _ in rows:
                    if actual != city or price > 150 or room != "Private room":
                        raise ValueError("Hard filter violation")
                    checked += 1
        print(mode, len(times), "queries,", checked, "results, p50/p95 ms",
              np.percentile(times, [50, 95]).round(1))
    for mode in ("keyword", "semantic", "hybrid"):
        print(mode, engine.rank(db, "quiet studio under $150", "austin", mode)[0])


if __name__ == "__main__":
    with sqlite3.connect(DB) as conn:
        run(conn)
