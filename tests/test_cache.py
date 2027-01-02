from unittest import TestCase
from unittest.mock import Mock
from redis import ConnectionError
from src.cache import RankingCache


class CacheTest(TestCase):
    def setUp(self):
        self.client = Mock()
        self.data = {}
        self.client.get.side_effect = self.data.get
        self.client.set.side_effect = lambda k,v,ex: self.data.update({k:v})
        self.cache = RankingCache(self.client,"index-a")
        self.compute = Mock(return_value=({"results":[{"listing_id":"123"}],"search_id":None},{},[]))

    def test_reuse(self):
        first = self.cache.run(self.compute,"quiet   place","Austin","reviews")[0]
        first["search_id"]="one"
        second = self.cache.run(self.compute,"quiet place","austin","reviews")[0]
        self.assertEqual((first["cache"],second["cache"]),("miss","hit"))
        self.assertIsNone(second["search_id"])
        self.assertEqual(self.client.set.call_args.kwargs["ex"],300)
        self.assertEqual(self.compute.call_count,1)
        self.assertEqual(self.cache.stats()["hit_rate"],.5)

    def test_separation(self):
        for city,mode in [("austin","reviews"),("seattle","reviews"),("austin","hybrid")]:
            self.cache.run(self.compute,"quiet",city,mode)
        RankingCache(self.client,"index-b").run(self.compute,"quiet","austin","reviews")
        self.assertEqual(self.compute.call_count,4)

    def test_outage(self):
        self.client.get.side_effect = ConnectionError()
        result = self.cache.run(self.compute,"quiet","","reviews")[0]
        self.assertEqual(result["cache"],"bypass")
        self.assertEqual(result["results"][0]["listing_id"],"123")
