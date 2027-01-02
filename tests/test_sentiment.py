import unittest
from unittest.mock import patch

from src.sentiment.train import validated, features
from src.sentiment.judge import predict
from src.sentiment.review import page
from src.sentiment.sample import split


class SentimentTests(unittest.TestCase):
    def setUp(self):
        self.r = dict(split="train",id="one",sentence="Fast Wi-Fi",aspect="internet",listing_id="1")

    @patch("src.sentiment.judge.api")
    def test_no_held_out_requests(self, api):
        for part in ("dev","test"):
            with self.assertRaises(ValueError):
                predict(dict(self.r,split=part))
        api.assert_not_called()
        api.return_value={"response":'"positive"'}
        self.assertEqual(predict(self.r),"positive")
        api.return_value={"response":'"unknown"'}
        with self.assertRaises(ValueError):
            predict(self.r)

    def test_training_integrity(self):
        silver = dict(self.r,version="v",label="positive")
        validated([self.r],[silver])
        for wrong in ([],[silver,silver],[dict(silver,label="bad")],[dict(silver,sentence="other")]):
            with self.assertRaises(ValueError):
                validated([self.r],wrong)
        with self.assertRaises(ValueError):
            validated([self.r,dict(self.r,split="test",id="two")],[silver])

    def test_blind(self):
        html = page([dict(self.r,split="dev",sentence="<script>",label="sentinel")], {})
        self.assertNotIn("<script>",html)
        self.assertNotIn("sentinel",html)
        self.assertNotEqual(features(self.r),features(dict(self.r,aspect="comfort")))
        self.assertEqual(split(1234),split("1234"))

class ComparisonTests(unittest.TestCase):
    def test_no_ai_test_labels(self):
        from src.sentiment.compare import reference
        with self.assertRaises(ValueError):
            reference([], "ai", "test")

    def test_target_is_paired_with_sentence(self):
        from src.sentiment.finetune import encode
        from unittest.mock import Mock
        tokenizer = Mock()
        encode(tokenizer, [dict(aspect="quietness",sentence="Clean but loud.")])
        self.assertEqual(tokenizer.call_args.args, (["quietness"],["Clean but loud."]))
