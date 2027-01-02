"""Exact dense search and rank fusion for the multi-city catalog."""
from threading import Lock

import numpy as np
import faiss
from src.catalog import INDEX, MODEL, encoder, fingerprint
from src.constraints import parse_constraints
from src.local import search
from src.retrieval.fusion import reciprocal_rank_fusion


def neighbors(index, vector, eligible, limit):
    """FAISS positions are offsets. Keep Airbnb IDs out of floating-point arrays."""
    positions = np.flatnonzero(eligible).astype(np.int64)
    if not positions.size:
        return []
    selector = faiss.IDSelectorBatch(positions)
    params = faiss.SearchParameters(sel=selector)
    _, offsets = index.search(np.asarray(vector, dtype=np.float32).reshape(1, -1),
                              min(limit, len(positions)), params=params)
    return offsets[0][offsets[0] >= 0]


class CatalogSearch:
    def __init__(self, db):
        with np.load(INDEX, allow_pickle=False) as index:
            if str(index["digest"]) != fingerprint() or str(index["model"]) != MODEL:
                raise ValueError("Stale index. Run python -m src.catalog")
            self.ids = index["ids"]
            vectors = index["vectors"]
        rows = db.execute("SELECT rowid,city,price,room,name FROM stays ORDER BY rowid").fetchall()
        self.rows = {r[0]: r for r in rows}
        if not np.array_equal(self.ids, list(self.rows)) or len(vectors) != len(rows):
            raise ValueError("Vector rows do not match listing IDs")
        self.cities = np.array([r[1] for r in rows])
        self.prices = np.array([r[2] for r in rows])
        self.rooms = np.array([r[3] for r in rows])
        self.index = faiss.IndexFlatIP(vectors.shape[1])
        self.index.add(vectors)
        self.model = encoder()
        self.lock = Lock()

    def dense(self, query, city, limit, allowed=None):
        filters = parse_constraints(query)
        eligible = self.prices <= filters.get("max_price", np.inf)
        if city:
            eligible &= self.cities == city.lower()
        if "room_type" in filters:
            eligible &= self.rooms == filters["room_type"]
        if allowed is not None:
            eligible &= np.isin(self.ids, np.fromiter(allowed,dtype=np.int64))
        if not eligible.any():
            return []
        with self.lock:
            vector = self.model.encode(query, normalize_embeddings=True)
        best = neighbors(self.index, vector, eligible, limit)
        return self.ids[best].tolist()

    def rank(self, db, query, city, mode="hybrid", limit=10, allowed=None):
        pool = max(limit, 50)
        keywords = [] if mode == "semantic" else [
            row[0] for row in search(db, query, city, pool, allowed)]
        dense = [] if mode == "keyword" else self.dense(query, city, pool, allowed)
        order = reciprocal_rank_fusion(keywords, dense)
        ranks = [{lid: i for i, lid in enumerate(ids, 1)} for ids in (keywords, dense)]
        return [(self.rows[lid], *(r.get(lid) for r in ranks)) for lid in order[:limit]]
