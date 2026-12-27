# StayRank

Search Inside Airbnb snapshots locally. There are two modes.

| Mode | Coverage | Method |
| --- | --- | --- |
| Browser and src.local | 27,617 priced listings across four US cities after download | SQLite BM25, plus optional MiniLM and FAISS in the browser |
| src.pipeline | 3,635 Portland listings and 467,511 matching reviews | MiniLM, optional BM25 fusion, PageRank, cross-encoder and TOPSIS |

## Run this checkout

From the repo root, run `./StayRank.command` on macOS or `.venv/bin/python -m src.web`. Open http://127.0.0.1:8765 and use Ctrl+C in the server terminal to stop it. The app only listens on loopback. The links open Airbnb. Prices are USD snapshot prices, not live quotes.

## Reproduce from a fresh clone

Use Python 3.11 with SQLite FTS5. Explicitly select the virtual environment even if Conda is active.

```sh
uv venv --python 3.11
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python -m src.local --download
.venv/bin/python -m unittest discover -s tests
.venv/bin/python -m src.web
```

For the browser alone, installing PyYAML instead of the full requirements is sufficient. Skip --download to use just the bundled Portland files. The first browser start builds a missing index.

## How the browser search works

Build the listing vectors once after downloading the catalog. Stop the server before rebuilding data. Run these from the repo root with the full requirements installed.

```sh
.venv/bin/python -m src.catalog
.venv/bin/python -m src.benchmark
.venv/bin/python -m src.web
```

1. Offline, `src.local` converts compressed snapshots into a SQLite full-text index. The listing ID links each database row to a vector.
2. Offline, `src.catalog` encodes a short profile per listing with MiniLM (64-token limit, 384 normalized float32 values). Short profiles reduce build cost and can omit details. The saved file includes a digest of the database so the server can detect a stale index on startup.
3. At startup, `src.hybrid` loads these vectors into FAISS IndexFlatIP. A normalized dot product gives cosine similarity. This is exact linear search. At 27,617 rows the vector payload is about 40.5 MiB. Measure latency before switching to approximate search.
4. For each query, city, recognized room type and price cap restrict eligible results. Keyword mode uses weighted BM25. Semantic mode embeds the query once and retrieves nearby eligible listings. Hybrid retrieves 50 per method and adds 1/(60 + rank) for each list a listing appears on. The browser displays the top ten and their original ranks.
5. Compare the same query in all three modes. The benchmark checks constraints and measures warm retrieval time, excluding model loading and page rendering. It cannot tell you which results are more relevant.

Without data/search.npz the browser runs keyword search alone. After changing the database, rerun src.catalog before restarting. The Portland graph and review reranker below are a separate experiment.

## Search and expand the catalog

```sh
.venv/bin/python -m src.local --city chicago 'quiet studio under $150'
.venv/bin/python -m src.local --city austin 'private room under $90'
```

The June 2026 Portland data lives in notes/recommendation-data. The downloader adds September 2026 snapshots for Austin (10,005 priced), Chicago (7,452) and Seattle (6,525). For another US city save a detailed [Inside Airbnb](https://insideairbnb.com/get-the-data/) listings.csv.gz as data/cities/cityname.csv.gz and run `.venv/bin/python -m src.local --build`. Use one non-overlapping snapshot per city. Duplicate listing IDs abort the rebuild. Missing and nonpositive prices are excluded.

Search matches any remaining English keyword, with extra weight for title, neighborhood and amenities. A recognized room type and price cap are applied before the result limit. Price caps are inclusive. Amenities are preferences. Use the city dropdown for location. No booking history or availability is inferred.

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

## Project Structure

```
src/
├── data/
│   ├── loader.py              # Raw CSV → clean parquet
│   └── features.py            # Amenity parsing (25 binary features) + Wilson score
├── retrieval/
│   ├── embeddings.py          # Generate text embeddings (all-MiniLM-L6-v2)
│   └── vector_search.py       # Cosine similarity → top 50 candidates
├── graph/
│   ├── build_graph.py         # Item-item (Jaccard) + user-item (reviews) graph
│   └── pagerank.py            # Personalized PageRank scoring
├── scoring/
│   ├── cross_encoder.py       # Query vs review text relevance
│   └── wilson.py              # Rating confidence interval
├── ranking/
│   └── topsis.py              # Multi-criteria final ranking
└── pipeline.py                # End-to-end orchestrator
```

## Design Decisions

- **Jaccard over cosine for amenity similarity**: Amenity features are binary (yes/no). Jaccard is designed for set comparison and ignores shared absences.
- **Personalized PageRank over global**: Global PageRank just finds popular listings. PPR seeds on query-relevant candidates so authority scores are query-aware.
- **Why Cross-encoder**: Cross-encoder answers "do reviews describe what the user actually wants?" — much more useful signal.
- **TOPSIS over weighted sum**: TOPSIS penalizes being terrible on any single dimension. A listing that's consistently good across all criteria beats one that's amazing on one but bad on others.
- **Wilson score over raw ratings**: A 5.0★ from 2 reviews is less trustworthy than 4.7★ from 200 reviews. Wilson gives a confidence-adjusted lower bound.
