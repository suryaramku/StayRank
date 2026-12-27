import unittest
import numpy as np
import faiss
from src.hybrid import neighbors


class FilteredSearch(unittest.TestCase):
    def test_exact_against_numpy(self):
        rng = np.random.default_rng(11)
        vectors = rng.normal(size=(512, 32)).astype("float32")
        index = faiss.IndexFlatIP(32)
        index.add(vectors)
        query = vectors[0]
        for count in (0, 1, 4, 200, 512):
            allowed = np.arange(len(vectors)) >= len(vectors) - count
            scores = vectors @ query
            expected = sorted(np.flatnonzero(allowed), key=lambda i: -scores[i])[:10]
            self.assertEqual(list(neighbors(index, query, allowed, 10)), expected)

    def test_fusion_preserves_big_ids_and_filters(self):
        import sqlite3
        from threading import Lock
        from unittest.mock import Mock
        from src.hybrid import CatalogSearch
        from src.web import page
        big = 10**18
        db = sqlite3.connect(":memory:")
        db.execute("CREATE VIRTUAL TABLE stays USING fts5(city,price,room,name,area,amenities,description)")
        engine = CatalogSearch.__new__(CatalogSearch)
        engine.ids = np.arange(big, big + 3, dtype=np.int64)
        engine.rooms = np.array(["Private room"] * 3)
        engine.prices = np.array([190, 80, 90])
        engine.cities = np.array(["austin", "austin", "seattle"])
        engine.rows = {}
        for i in range(3):
            row = (big+i, str(engine.cities[i]), int(engine.prices[i]), "Private room", "quiet")
            db.execute("INSERT INTO stays(rowid,city,price,room,name) VALUES(?,?,?,?,?)", row)
            engine.rows[big+i] = row
        engine.index = faiss.IndexFlatIP(2)
        engine.index.add(np.array([[1, 0], [0, 1], [1, 0]], dtype="float32"))
        engine.lock = Lock()
        engine.model = Mock()
        engine.model.encode.return_value = np.array([1., 0.])
        for mode in ("semantic", "keyword", "hybrid"):
            result = engine.rank(db, "quiet under $100", "austin", mode)
            self.assertEqual([r[0][0] for r in result], [big+1])
        html = page(db, "quiet under $100", "austin", "hybrid", engine)
        self.assertIn("Keyword rank 1 · Semantic rank 1", html)
        self.assertIn(str(big+1), html)
        self.assertEqual(engine.rank(db, "quiet under $1", "austin"), [])
        db.close()
