import sqlite3
import unittest
from unittest.mock import Mock
from io import BytesIO
from urllib.parse import urlencode

from src.evaluation.report import evaluate, metrics, labels, key
from src.evaluation.web import Handler, TOKEN


class EvaluationTests(unittest.TestCase):
    def test_rank_discount_and_threshold(self):
        g = {1: 3, 2: 1, 3: 0}
        self.assertEqual(metrics([1,2,3],g)["NDCG@10"],1)
        result = metrics([2,1,3],g)
        self.assertLess(result["NDCG@10"],1)
        self.assertEqual(result["MRR@10"],0.5)
        self.assertEqual(result["P@10"],0.1)
        self.assertEqual(metrics([3],{3:0})["NDCG@10"],0)

    def test_recall_full_denominator(self):
        result = metrics([4,1,2], {1:1,2:1,3:1,8:1}, True)
        self.assertEqual(result["Recall@50"],0.5)
        self.assertEqual(result["MRR@10"],0.5)

    def test_partial_grades_and_edits(self):
        db = sqlite3.connect(":memory:")
        labels(db)
        q = dict(city="test", query="quiet", rubric="quiet room", split="dev",
                 pool=[1,2], runs={"keyword":[1,2],"semantic":[2,1],"hybrid":[2,1]})
        data = dict(digest="snapshot", human=[q])
        handler = Mock()
        handler.server.db = db
        handler.server.data = data
        def post(pos, grade):
            body = urlencode(dict(pos=pos, grade=grade, split="dev", token=TOKEN)).encode()
            handler.headers = {"Content-Length":len(body)}
            handler.rfile = BytesIO(body)
            Handler.do_POST(handler)
        post(0,0)
        self.assertFalse(evaluate(data,labels(db),"dev")[0])
        post(1,3)
        rows, _ = evaluate(data,labels(db),"dev")
        self.assertEqual(len(rows),3)
        self.assertEqual(rows[1]["NDCG@10"],1)
        post(1,2)
        self.assertEqual(labels(db)[key(data,q,2)],2)
        self.assertEqual(len(labels(db)),2)
        db.close()
