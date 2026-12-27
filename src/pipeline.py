"""query in → ranked recommendations out."""

from src.constraints import parse_constraints, apply_constraints
import pickle
import sqlite3
from src.local import DB, search
import pandas as pd
from pathlib import Path

from src.config import CONFIG
from src.retrieval.vector_search import VectorSearcher
from src.graph.pagerank import personalized_pagerank
from src.scoring.cross_encoder import ReviewScorer
from src.ranking.topsis import topsis

PROCESSED_DIR = Path(CONFIG['data']['processed_dir'])


def adjust_weights(query, base_weights):
    """bump weights based on what the query cares about."""
    weights = list(base_weights)
    q = query.lower()
    adj = CONFIG['weights']['adjustments']

    if any(s in q for s in CONFIG['signals']['price']):
        weights[4] += adj['price_boost']
    if any(s in q for s in CONFIG['signals']['vibe']):
        weights[3] += adj['vibe_boost']
    if any(s in q for s in CONFIG['signals']['amenity']):
        weights[0] += adj['amenity_boost']

    total = sum(weights)
    return [w / total for w in weights]


class RecommendationPipeline:

    def __init__(self):
        print("Loading pipeline...")

        self.listings = pd.read_parquet(PROCESSED_DIR / "listings_clean.parquet")
        self.listings = self.listings.set_index('id')
        reviews_df = pd.read_parquet(PROCESSED_DIR / "reviews_clean.parquet")

        with open(PROCESSED_DIR / "graph.pkl", 'rb') as f:
            self.graph = pickle.load(f)

        self.searcher = VectorSearcher()
        self.review_scorer = ReviewScorer(reviews_df)
        print("Ready.\n")

    def recommend(self, query, top_k=None, weights=None, hybrid=False):
        if top_k is None:
            top_k = CONFIG['pipeline']['final_top_k']
        if weights is None:
            weights = adjust_weights(query, CONFIG['weights']['base'])

        # stage 1 — vector search
        print(f"Stage 1: vector search for '{query[:50]}...'")
        constraints = parse_constraints(query)
        eligible = apply_constraints(self.listings.index, self.listings, constraints)
        if not len(eligible):
            return pd.DataFrame(columns=["id", "name", "price_per_night", "closeness_score"])
        lexical_ids = []
        if hybrid:
            if not DB.exists():
                raise FileNotFoundError("Run python -m src.local --build first")
            with sqlite3.connect(DB) as db:
                lexical_ids = [row[0] for row in search(
                    db, query, "portland", CONFIG["pipeline"]["vector_search_top_k"])]
        search_results = self.searcher.search(query, eligible=eligible, lexical_ids=lexical_ids)
        candidate_ids = [lid for lid, _ in search_results]
        cosine_scores = {lid: score for lid, score in search_results}

        # stage 2 — pagerank
        print("Stage 2: personalized pagerank...")
        pagerank_scores = personalized_pagerank(self.graph, candidate_ids)

        # stage 3 — cross-encoder
        print("Stage 3: cross-encoder review scoring...")
        review_scores = self.review_scorer.score_candidates(query, candidate_ids)

        # stage 4 — topsis
        print("Stage 4: topsis ranking...")
        rows = []
        for lid in candidate_ids:
            if lid not in self.listings.index:
                continue
            row = self.listings.loc[lid]
            rows.append({
                'id': lid,
                'cosine_sim': cosine_scores.get(lid, 0.0),
                'pagerank': pagerank_scores.get(lid, 0.0),
                'wilson_score': row.get('wilson_score', 0.0),
                'review_relevance': review_scores.get(lid, 0.0),
                'price_inv': 1.0 / row['price_per_night'] if row['price_per_night'] > 0 else 0.0,
            })

        results_df = pd.DataFrame(rows)
        matrix = results_df[['cosine_sim', 'pagerank', 'wilson_score', 'review_relevance', 'price_inv']].values
        results_df['closeness_score'] = topsis(matrix, weights)
        results_df = results_df.sort_values('closeness_score', ascending=False)

        detail_cols = ['name', 'description', 'price_per_night',
                       'neighbourhood_cleansed', 'room_type',
                       'review_scores_rating', 'number_of_reviews']
        output = results_df.merge(self.listings[detail_cols], left_on='id', right_index=True)

        return output.head(top_k)


def main():
    import sys
    query = sys.argv[1] if len(sys.argv) > 1 else "quiet cabin in the woods with a hot tub"

    pipeline = RecommendationPipeline()
    results = pipeline.recommend(query, hybrid="--hybrid" in sys.argv[2:])

    if results.empty:
        print("No matches within your constraints.")
    for i, row in results.iterrows():
        print(f"\n{'='*60}")
        print(f"#{results.index.get_loc(i) + 1}: {row['name']}")
        print(f"  score: {row['closeness_score']:.3f}")
        rating = row['review_scores_rating']
        label = "Unrated" if pd.isna(rating) else f"{rating:.1f}★"
        print(f"  ${row['price_per_night']:.0f}/night | {label} ({int(row['number_of_reviews'])} reviews)")
        print(f"  {row['neighbourhood_cleansed']} | {row['room_type']}")


if __name__ == "__main__":
    main()
