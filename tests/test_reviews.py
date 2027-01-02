import unittest
from src.reviews import signals
from src.review_rank import rerank, adjustment, explain


class GuestEvidenceTests(unittest.TestCase):
    def test_noise(self):
        for comment in ("The nightclub downstairs kept us awake.", "Very noisy during weekends.",
                        "Could hear traffic throughout the night.", "Quiet by day but loud at night."):
            self.assertEqual(signals(comment)[0], -1)
        self.assertEqual(signals("Quiet hours after ten."), (0,0))
        self.assertEqual(signals("Peaceful. No street noise."), (1,0))
        self.assertEqual(signals("Not noisy."), (0,0))
        self.assertEqual(signals("Not very quiet."), (-1,0))

    def test_wifi(self):
        self.assertEqual(signals("Fast Wi-Fi, loud neighbors."), (-1,1))
        self.assertEqual(signals("The internet was unreliable."), (0,-1))

    def test_only_requested_features_affect_order(self):
        rows = [((i,), None, None) for i in (1,2)]
        evidence = {1:[10,0,5,4,0],2:[10,4,0,0,5]}
        self.assertEqual(rerank(rows, evidence, "peaceful studio"), rows[::-1])
        self.assertEqual(rerank(rows, evidence, "wifi"), rows)
        self.assertEqual(rerank(rows, evidence, "near transit"), rows)
        self.assertEqual(adjustment(None,[1]),0)
        self.assertIn("No guest reviews", explain(None,"quiet"))
