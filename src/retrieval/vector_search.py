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

    def search(self, query, top_k=None):
        if top_k is None:
            top_k = CONFIG['pipeline']['vector_search_top_k']

        query_vec = self.model.encode([query])[0]
        query_normed = query_vec / np.linalg.norm(query_vec)

        similarities = self.embeddings_normed @ query_normed
        top_indices = np.argsort(similarities)[::-1][:top_k]

        return [
            (int(self.listing_ids[i]), float(similarities[i]))
            for i in top_indices
        ]
