# Portland research pipeline

Run commands from the repository root.

## Portland neural search

The prepared checkout already has the local artifacts. For a fresh setup run these once from the repo root. Only load trusted, locally generated graph files.

```sh
export HF_HOME="$PWD/data/hf"
.venv/bin/python -m src.data.loader
.venv/bin/python -m src.graph.build_graph
.venv/bin/python -m src.retrieval.embeddings
.venv/bin/python -m src.local --build
```

Run a query with or without --hybrid. The first run downloads model weights. Subsequent runs can set HF_HUB_OFFLINE=1 after both models are cached.

```sh
export HF_HOME="$PWD/data/hf"
.venv/bin/python -m src.pipeline 'quiet private room under $100' --hybrid
```

Hybrid mode merges dense and BM25 candidate lists using reciprocal rank fusion (k=60). TOPSIS still uses cosine similarity for the semantic feature. Graph construction compares every listing pair, so keep it city-specific. To assess retrieval quality, pool candidates from each method, grade relevance blinded to method and compare NDCG@10 on held-out queries before adopting a learned ranker.

## How It Works

```
User Query: "quiet cabin with hot tub under $200"
    │
    ▼
┌─────────────────────────────────────────────────┐
│  STAGE 1: VECTOR RETRIEVAL                       │
│  Embed query + listings with MiniLM              │
│  Cosine similarity → Top 50 candidates           │
├─────────────────────────────────────────────────┤
│  STAGE 2: GRAPH + PERSONALIZED PAGERANK          │
│  Item-item graph (Jaccard on amenity features)   │
│  + User-item bipartite graph (from reviews)      │
│  → Authority scores for candidates               │
├─────────────────────────────────────────────────┤
│  STAGE 3: REVIEW RELEVANCE (Cross-Encoder)       │
│  Score candidate reviews against user query      │
│  → "Do past guests describe what user wants?"    │
├─────────────────────────────────────────────────┤
│  STAGE 4: TOPSIS MULTI-CRITERIA RANKING          │
│  Combine: cosine_sim, pagerank, wilson_score,    │
│  review_relevance, price → closeness score [0,1] │
│  → Final top-K recommendations                   │
└─────────────────────────────────────────────────┘
```

## Key Algorithms

| Algorithm | Purpose |
|-----------|---------|
| Cosine Similarity (on sentence embeddings) | Semantic matching — "quiet" ≈ "peaceful" |
| Jaccard Similarity (on binary amenity features) | Graph edge construction — which listings offer similar amenities |
| Personalized PageRank | Authority — boost listings connected to query-relevant candidates |
| Wilson Score CI | Rating confidence — penalizes low-review-count listings |
| Cross-Encoder (ms-marco-MiniLM) | Review relevance — do reviews match what the user wants? |
| TOPSIS | Final ranking — optimal compromise across all criteria |

## Design Decisions

- **Jaccard over cosine for amenity similarity**: Amenity features are binary (yes/no). Jaccard is designed for set comparison and ignores shared absences.
- **Personalized PageRank over global**: Global PageRank just finds popular listings. PPR seeds on query-relevant candidates so authority scores are query-aware.
- **Why Cross-encoder**: Cross-encoder answers "do reviews describe what the user actually wants?" — much more useful signal.
- **TOPSIS over weighted sum**: TOPSIS penalizes being terrible on any single dimension. A listing that's consistently good across all criteria beats one that's amazing on one but bad on others.
- **Wilson score over raw ratings**: A 5.0★ from 2 reviews is less trustworthy than 4.7★ from 200 reviews. Wilson gives a confidence-adjusted lower bound.
