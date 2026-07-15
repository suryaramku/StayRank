# Airbnb Recommender — File-by-File Design

## File 1: src/data/loader.py

```python
"""
Loads raw CSVs, cleans data, exports clean parquet.
Run once. Everything downstream reads from the output.
"""

INPUT:  data/albany/listings.csv.gz, data/albany/reviews.csv.gz
OUTPUT: data/albany/processed/listings_clean.parquet
        data/albany/processed/reviews_clean.parquet

def load_listings(path):
    # Read CSV
    # Keep 28 columns
    # Rename price_quote_price_per_night → price_per_night
    # Clean booleans (host_is_superhost: 't'→True, 'f'→False)
    # Fill nulls (bedrooms=1, beds=1, bathrooms=1, reviews_per_month=0)
    # Drop rows with no price (4199 → 3635)
    # Fill description NaN with ""
    return df

def load_reviews(path):
    # Read CSV
    # Drop rows with NaN comments
    # Keep only listing_ids that exist in clean listings
    return df
```

---

## File 2: src/data/features.py

```python
"""
Feature engineering: amenity parsing + Wilson score.
Called by loader.py or standalone.
"""

AMENITY_CATEGORIES = {
    "has_hot_tub": ["hot tub", "sauna", "jacuzzi"],
    "has_pool": ["pool", "swimming pool"],
    "has_fireplace": ["fireplace", "wood stove"],
    "has_ac": ["air conditioning", "central air"],
    "has_outdoor_space": ["patio", "balcony", "garden", "bbq", "grill", "fire pit", "deck", "yard"],
    "has_view": ["mountain view", "lake view", "waterfront", "river view"],
    "has_self_checkin": ["self check-in", "lockbox", "keypad", "smart lock"],
    "has_private_entrance": ["private entrance"],
    "has_workspace": ["dedicated workspace", "ethernet", "monitor"],
    "has_wifi": ["wifi"],
    "has_full_kitchen": ["kitchen", "oven", "stove", "dishwasher"],
    "has_coffee": ["coffee maker", "coffee", "espresso"],
    "has_free_parking": ["free parking", "free street parking", "free parking on premises"],
    "has_washer_dryer": ["washer", "dryer", "laundry"],
    "is_pet_friendly": ["pets allowed"],
    "is_family_friendly": ["crib", "high chair", "children", "baby", "pack n play"],
    "has_entertainment": ["tv", "game console", "sound system", "books and reading material"],
    "has_security": ["exterior security cameras", "smoke alarm", "carbon monoxide alarm", "fire extinguisher"],
    "has_heating": ["heating", "central heating", "radiant heating"],
    "has_bathtub": ["bathtub"],
    "allows_long_stays": ["long term stays allowed"],
    "has_outdoor_dining": ["outdoor dining area", "barbecue utensils"],
    "is_single_level": ["single level home"],
    "has_elevator": ["elevator"],
    "has_lock_on_bedroom": ["lock on bedroom door"],
}

def parse_amenities(amenities_json_str) -> list:
    # JSON string → list of amenity names

def categorize_amenities(amenities_list) -> dict:
    # List of amenity names → 25 binary features + amenity_count
    # For each category, check if ANY keyword appears in any amenity (case-insensitive)

def wilson_score(rating, n_reviews, z=1.96) -> float:
    # rating: 0-5 scale → convert to proportion p = rating / 5.0
    # n = n_reviews
    # Returns lower bound of Wilson confidence interval:
    # (p + z²/2n - z * sqrt(p(1-p)/n + z²/4n²)) / (1 + z²/n)
    # If n_reviews == 0, return 0.0
```

---

## File 3: src/retrieval/embeddings.py

```python
"""
Generate and cache text embeddings for all listings.
Run once. Saved to disk as .npy file.
"""

INPUT:  data/albany/processed/listings_clean.parquet (name + description columns)
OUTPUT: data/albany/processed/embeddings.npy (3635 × 384 matrix)

from sentence_transformers import SentenceTransformer

model = SentenceTransformer('all-MiniLM-L6-v2')  # free, local, 384-dim

def generate_embeddings(listings_df):
    # Concatenate: name + " " + description per listing
    # Encode all texts → numpy matrix (3635, 384)
    # Save to disk

def load_embeddings():
    # Load .npy from disk
```

---

## File 4: src/retrieval/vector_search.py

```python
"""
Stage 1: Given a user query, find top 50 semantically similar listings.
"""

INPUT:  user query (string), embeddings.npy, listings_clean.parquet
OUTPUT: list of 50 listing IDs + cosine similarity scores

def search(query: str, top_k=50) -> list[tuple[int, float]]:
    # Embed query with same MiniLM model → (384,) vector
    # Cosine similarity against all 3635 listing embeddings
    # Return top 50 (listing_id, cosine_score) pairs
```

---

## File 5: src/graph/build_graph.py

```python
"""
Build the recommendation graph. Run once, save as pickle.
"""

INPUT:  data/albany/processed/listings_clean.parquet (amenity cols + lat/lon)
        data/albany/processed/reviews_clean.parquet (reviewer_id, listing_id)
OUTPUT: data/albany/processed/graph.pkl

import networkx as nx

def build_item_item_graph(listings_df, threshold=0.5) -> nx.Graph:
    # For each pair of listings:
    #   amenity_vec_A = [has_hot_tub, has_pool, ...] (25 binary values)
    #   amenity_vec_B = [has_hot_tub, has_pool, ...]
    #   jaccard = sum(A & B) / sum(A | B)
    #   if jaccard > threshold:
    #       add edge (listing_A, listing_B, weight=jaccard)
    #
    # Optional: also require same neighbourhood or geo distance < 5km
    #
    # Note: 3635 listings = 3635*3634/2 = ~6.6M pairs to check
    # Optimization: use scipy or numpy vectorized operations

def build_user_item_graph(reviews_df) -> nx.Graph:
    # For each row in reviews:
    #   add edge (reviewer_id, listing_id)
    # Mark node types: G.nodes[id]['type'] = 'listing' or 'reviewer'

def build_combined_graph(listings_df, reviews_df) -> nx.Graph:
    # Merge both graphs into one
    # Listing nodes connect to: other listings (Jaccard) + reviewers (bipartite)
    # Reviewer nodes connect to: listings they reviewed
    # Save with pickle
```

---

## File 6: src/graph/pagerank.py

```python
"""
Stage 2: Personalized PageRank on the graph.
Called at query time with seed listings from Stage 1.
"""

INPUT:  graph.pkl (preloaded), list of 50 seed listing IDs
OUTPUT: dict of {listing_id: pagerank_score} for all listings

def personalized_pagerank(G, seed_ids: list[int], alpha=0.85) -> dict:
    # Create personalization dict:
    #   seed nodes get equal weight (1/len(seeds))
    #   all other nodes get 0
    #
    # Run: nx.pagerank(G, alpha=alpha, personalization=personalization)
    #
    # Filter output to only listing nodes (not reviewer nodes)
    # Return {listing_id: score}
```

---

## File 7: src/scoring/cross_encoder.py

```python
"""
Stage 3: Score how relevant each candidate's reviews are to the query.
Called at query time.
"""

INPUT:  user query, 50 candidate listing IDs, reviews_clean.parquet
OUTPUT: dict of {listing_id: review_relevance_score}

from sentence_transformers import CrossEncoder

model = CrossEncoder('cross-encoder/ms-marco-MiniLM-L-6-v2')  # free, local

def score_candidates(query: str, candidate_ids: list[int], reviews_df, top_k_reviews=10) -> dict:
    scores = {}
    for listing_id in candidate_ids:
        # Get this listing's reviews (most recent top_k)
        listing_reviews = reviews_df[reviews_df['listing_id'] == listing_id]['comments']
        recent = listing_reviews.tail(top_k_reviews).tolist()
        
        if not recent:
            scores[listing_id] = 0.0
            continue
        
        # Cross-encoder: score each (query, review) pair
        pairs = [[query, review] for review in recent]
        review_scores = model.predict(pairs)
        
        # Take mean of top 3 best-matching reviews
        top3 = sorted(review_scores, reverse=True)[:3]
        scores[listing_id] = float(np.mean(top3))
    
    return scores
```

---

## File 8: src/scoring/wilson.py

```python
"""
Wilson score — already computed at preprocessing time.
This file just has the formula for reference/reuse.
"""

import math

def wilson_lower_bound(rating: float, n: int, z: float = 1.96) -> float:
    # Convert 5-star rating to proportion
    # p = rating / 5.0
    # Apply Wilson CI formula
    # Return lower bound (0 to 1)
    
    if n == 0:
        return 0.0
    
    p = rating / 5.0
    denominator = 1 + (z**2) / n
    centre = p + (z**2) / (2 * n)
    spread = z * math.sqrt((p * (1 - p) / n) + (z**2) / (4 * n**2))
    
    return (centre - spread) / denominator
```

---

## File 9: src/ranking/topsis.py

```python
"""
Stage 4: TOPSIS multi-criteria ranking.
Takes all scores, produces final closeness score per candidate.
"""

INPUT:  matrix of (n_candidates × n_criteria), weights
OUTPUT: array of closeness scores (0 to 1), sorted

import numpy as np

def topsis(matrix: np.ndarray, weights: list[float]) -> np.ndarray:
    # matrix shape: (50, 5) — candidates × criteria
    # All columns are "benefit" (higher = better)
    # weights: [w1, w2, w3, w4, w5], should sum to 1
    
    # Step 1: Normalize (L2 per column)
    # norm = matrix / sqrt(sum of squares per column)
    
    # Step 2: Weight
    # weighted = norm * weights
    
    # Step 3: Ideal (max per column) and Anti-ideal (min per column)
    # A_plus = weighted.max(axis=0)
    # A_minus = weighted.min(axis=0)
    
    # Step 4: Distances
    # D_plus = sqrt(sum((weighted - A_plus)^2, axis=1))  per row
    # D_minus = sqrt(sum((weighted - A_minus)^2, axis=1)) per row
    
    # Step 5: Closeness
    # C = D_minus / (D_plus + D_minus)
    
    return C  # array of scores, 0 to 1
```

---

## File 10: src/pipeline.py

```python
"""
End-to-end orchestrator.
User query in → ranked listing recommendations out.
"""

INPUT:  user query string
OUTPUT: top K listings with scores and explanations

class RecommendationPipeline:
    def __init__(self):
        # Load precomputed assets:
        #   - listings_clean.parquet
        #   - embeddings.npy
        #   - graph.pkl
        #   - reviews_clean.parquet
        #   - cross-encoder model
    
    def recommend(self, query: str, top_k: int = 10):
        # Stage 1: Vector search → 50 candidates + cosine scores
        candidates = vector_search(query, top_k=50)
        
        # Stage 2: PageRank → authority scores for candidates
        pagerank_scores = personalized_pagerank(G, candidate_ids)
        
        # Stage 3: Cross-encoder → review relevance scores
        review_scores = score_candidates(query, candidate_ids, reviews_df)
        
        # Gather other scores (wilson already in listings_df, price already there)
        # wilson_scores = listings_df.loc[candidate_ids, 'wilson_score']
        # price_inv = 1 / listings_df.loc[candidate_ids, 'price_per_night']
        
        # Stage 4: Build TOPSIS matrix and rank
        matrix = np.column_stack([
            cosine_scores,      # from Stage 1
            pagerank_scores,    # from Stage 2
            wilson_scores,      # precomputed
            review_relevance,   # from Stage 3
            price_inv,          # 1/price (higher = cheaper = better)
        ])
        
        weights = [0.25, 0.15, 0.20, 0.25, 0.15]  # tunable
        
        closeness = topsis(matrix, weights)
        
        # Sort by closeness, return top K
        ranked = sorted(zip(candidate_ids, closeness), key=lambda x: -x[1])
        return ranked[:top_k]
```

---

## Precomputed (run once) vs Query-time (run per request)

| File | When it runs |
|------|-------------|
| loader.py | Once (preprocessing) |
| features.py | Once (preprocessing) |
| embeddings.py | Once (generate + save) |
| build_graph.py | Once (build + pickle) |
| vector_search.py | Per query |
| pagerank.py | Per query |
| cross_encoder.py | Per query |
| topsis.py | Per query |
| pipeline.py | Per query (orchestrates the above) |
