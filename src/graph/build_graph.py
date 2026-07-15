"""builds a graph connecting listings (by amenity similarity) and reviewers. run once."""

import pickle
import numpy as np
import pandas as pd
import networkx as nx
from pathlib import Path
from src.config import CONFIG
from src.data.features import AMENITY_COLUMNS

PROCESSED_DIR = Path(CONFIG['data']['processed_dir'])


def build_item_item_edges(listings_df, threshold=None):
    """jaccard on amenity features, only keep pairs above threshold."""
    if threshold is None:
        threshold = CONFIG['graph']['jaccard_threshold']
    print("Building item-item edges...")

    # drop near-universal features — they make everything look similar
    max_prev = CONFIG['graph']['max_feature_prevalence']
    prevalence = listings_df[AMENITY_COLUMNS].mean()
    cols = [c for c in AMENITY_COLUMNS if prevalence[c] <= max_prev]
    print(f"  using {len(cols)}/{len(AMENITY_COLUMNS)} features (dropped universal ones)")

    matrix = listings_df[cols].values.astype(np.int8)
    ids = listings_df['id'].values
    n = len(ids)
    edges = []

    for i in range(n):
        if i % 500 == 0:
            print(f"  {i}/{n}...")

        vec_i = matrix[i]
        others = matrix[i + 1:]

        intersections = np.sum(vec_i & others, axis=1)
        unions = np.sum(vec_i | others, axis=1)

        valid = unions > 0
        scores = np.zeros(len(others))
        scores[valid] = intersections[valid] / unions[valid]

        above = np.where(scores > threshold)[0]
        for idx in above:
            j = i + 1 + idx
            edges.append((int(ids[i]), int(ids[j]), float(scores[idx])))

    print(f"  item-item edges: {len(edges)}")
    return edges


def build_user_item_edges(reviews_df):
    """one edge per unique (reviewer, listing) pair."""
    print("Building user-item edges...")
    pairs = reviews_df[['reviewer_id', 'listing_id']].drop_duplicates()
    edges = list(pairs.itertuples(index=False, name=None))
    print(f"  user-item edges: {len(edges)}")
    return edges


def build_graph(listings_df, reviews_df, jaccard_threshold=None):
    if jaccard_threshold is None:
        jaccard_threshold = CONFIG['graph']['jaccard_threshold']

    G = nx.Graph()

    for lid in listings_df['id'].values:
        G.add_node(int(lid), type='listing')

    for lid_a, lid_b, weight in build_item_item_edges(listings_df, jaccard_threshold):
        G.add_edge(lid_a, lid_b, weight=weight, edge_type='item_item')

    for reviewer_id, listing_id in build_user_item_edges(reviews_df):
        if reviewer_id not in G:
            G.add_node(reviewer_id, type='reviewer')
        G.add_edge(reviewer_id, listing_id, weight=1.0, edge_type='user_item')

    n_reviewers = G.number_of_nodes() - len(listings_df)
    print(f"\n  graph: {G.number_of_nodes()} nodes "
          f"({len(listings_df)} listings + {n_reviewers} reviewers), "
          f"{G.number_of_edges()} edges")
    return G


def main():
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    listings_df = pd.read_parquet(PROCESSED_DIR / "listings_clean.parquet")
    reviews_df = pd.read_parquet(PROCESSED_DIR / "reviews_clean.parquet")

    G = build_graph(listings_df, reviews_df)

    output_path = PROCESSED_DIR / "graph.pkl"
    with open(output_path, 'wb') as f:
        pickle.dump(G, f)
    print(f"Saved → {output_path}")


if __name__ == "__main__":
    main()
