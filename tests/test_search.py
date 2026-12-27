import sqlite3
import unittest

import pandas as pd
from src.constraints import apply_constraints, parse_constraints
from src.local import search
from src.retrieval.fusion import reciprocal_rank_fusion


class SearchTests(unittest.TestCase):
    def test_no_relaxation(self):
        df = pd.DataFrame(dict(price_per_night=[90, 150], room_type=["Private room"]*2))
        self.assertEqual(apply_constraints(df.index, df, parse_constraints("under $100")), [0])
        self.assertEqual(apply_constraints(df.index, df, parse_constraints("under $1")), [])
        self.assertEqual(parse_constraints("houseboat"), {})

    def test_fusion(self):
        self.assertEqual(reciprocal_rank_fusion([1, 2], [3, 2]), [2, 1, 3])

    def test_filters_before_limit(self):
        db = sqlite3.connect(":memory:")
        db.execute("CREATE VIRTUAL TABLE stays USING fts5(city,price,room,name,area,amenities,description)")
        for city, price in [("austin", 50), ("seattle", 200), ("seattle", 90)]:
            db.execute("INSERT INTO stays VALUES(?,?,'Private room','quiet','','','')", (city, price))
        self.assertEqual(search(db, "quiet private room under $100", "Seattle", 1)[0][0], 3)
        self.assertFalse(search(db, "under $1"))
        db.close()
