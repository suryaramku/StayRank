import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from src.serve import create_app


class ApiTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name)/"catalog.db"
        with sqlite3.connect(path) as db:
            db.execute("CREATE VIRTUAL TABLE stays USING fts5(city,price,room,name,area,amenities,description)")
            db.execute("""INSERT INTO stays(rowid,city,price,room,name,area,amenities,description)
                       VALUES (1000000000000000001,'austin',85,'Private room','Quiet studio','','[]','')""")
        self.enterContext(patch("src.serve.DB",path))
        with patch.dict(os.environ,{"DATABASE_URL":"","STAYRANK_LOCAL_PG":""}):
            self.client = TestClient(create_app())
        self.addCleanup(self.client.close)

    def test_precision_and_disabled_logging(self):
        result = self.client.get("/api/search",params={"q":"quiet under $100"}).json()
        self.assertIsNone(result["search_id"])
        self.assertEqual(result["results"][0]["listing_id"],"1000000000000000001")
        self.assertEqual(result["mode"],"keyword")
        self.assertEqual(self.client.get("/health").json()["postgres"],"disabled")

    def test_inputs(self):
        for params in ({"q":" "},{"q":"x"*181},{"q":"studio","mode":"bad"}):
            self.assertEqual(self.client.get("/api/search",params=params).status_code,422)
        self.assertEqual(self.client.post("/api/clicks",json={}).status_code,422)
        self.assertEqual(self.client.get("/api/search",params={"q":"under $1"}).json()["results"],[])
