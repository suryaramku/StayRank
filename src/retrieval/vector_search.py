"""stage 1: embed the query, find top-K similar listings by cosine similarity."""

import numpy as np
import pandas as pd
from pathlib import Path
from sentence_transformers import SentenceTransformer
from src.config import CONFIG

PROCESSED_DIR = Path(CONFIG['data']['processed_dir'])
MODEL_NAME = CONFIG['models']['embedding']


class VectorSearcher:

    def __init__(self):
        self.model = SentenceTransformer(MODEL_NAME)
        self.embeddings = np.load(PROCESSED_DIR / "embeddings.npy")
        self.listings = pd.read_parquet(PROCESSED_DIR / "listings_clean.parquet")
        self.listing_ids = self.listings['id'].values

        # pre-normalize so dot product = cosine similarity
        norms = np.linalg.norm(self.embeddings, axis=1, keepdims=True)
        self.embeddings_normed = self.embeddings / norms

    def search(self, query, top_k=None, eligible=None, lexical_ids=None):
        if top_k is None:
            top_k = CONFIG['pipeline']['vector_search_top_k']

        query_vec = self.model.encode([query])[0]
        query_normed = query_vec / np.linalg.norm(query_vec)

        similarities = self.embeddings_normed @ query_normed
        indices = np.arange(len(similarities))
        if eligible is not None:
            indices = indices[np.isin(self.listing_ids, eligible)]
        top_indices = indices[np.argsort(-similarities[indices])[:top_k]]

        if lexical_ids:
            from src.retrieval.fusion import reciprocal_rank_fusion
            positions = {int(self.listing_ids[i]): i for i in indices}
            fused = reciprocal_rank_fusion(
                [int(self.listing_ids[i]) for i in top_indices],
                [lid for lid in lexical_ids if lid in positions],
            )
            top_indices = [positions[lid] for lid in fused[:top_k]]

        return [
            (int(self.listing_ids[i]), float(similarities[i]))
            for i in top_indices
        ]
