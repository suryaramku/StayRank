"""stage 3: score how well each candidate's reviews match the query."""

import numpy as np
import pandas as pd
from sentence_transformers import CrossEncoder
from src.config import CONFIG

MODEL_NAME = CONFIG['models']['cross_encoder']


class ReviewScorer:

    def __init__(self, reviews_df):
        print(f"Loading cross-encoder: {MODEL_NAME}")
        self.model = CrossEncoder(MODEL_NAME)

        # group reviews by listing so we can grab them fast
        self.reviews_by_listing = (
            reviews_df.groupby('listing_id')['comments']
            .apply(list)
            .to_dict()
        )

    def score_candidates(self, query, candidate_ids):
        """batch all (query, review) pairs into one predict call, then regroup."""
        top_k_reviews = CONFIG['pipeline']['cross_encoder_reviews_per_listing']
        top_n_scores = CONFIG['pipeline']['cross_encoder_top_scores']

        all_pairs = []
        boundaries = []

        for listing_id in candidate_ids:
            reviews = self.reviews_by_listing.get(listing_id, [])
            if not reviews:
                boundaries.append((listing_id, -1, -1))
                continue

            recent = reviews[-top_k_reviews:]
            start = len(all_pairs)
            for review in recent:
                all_pairs.append([query, review])
            boundaries.append((listing_id, start, len(all_pairs)))

        if all_pairs:
            all_scores = self.model.predict(all_pairs, batch_size=64)
        else:
            all_scores = []

        # take the mean of the top N scoring reviews per listing
        scores = {}
        for listing_id, start, end in boundaries:
            if start == -1:
                scores[listing_id] = 0.0
                continue
            listing_scores = all_scores[start:end]
            top = sorted(listing_scores, reverse=True)[:top_n_scores]
            scores[listing_id] = float(np.mean(top))

        return scores
