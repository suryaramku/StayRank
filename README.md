# StayRank

Search Inside Airbnb snapshots locally. The browser is the main product. The Portland research pipeline runs separately.

| Mode | Coverage | Method |
| --- | --- | --- |
| Browser and src.local | 27,617 priced listings across four US cities after download | SQLite BM25, plus optional MiniLM and FAISS in the browser |
| src.pipeline | 3,635 Portland listings and 467,511 matching reviews | MiniLM, optional BM25 fusion, PageRank, cross-encoder and TOPSIS |

## What happens when you search?

Try “quiet apartment in Chicago under $150”. City, maximum nightly price and recognized room type filter both retrieval methods. Explicit amenity requests such as Wi-Fi, dedicated workspace, pet-friendly, EV charger or free parking use a shared eligibility list from the snapshot. Missing tags can exclude valid properties. Read the filter chips to check the interpretation. Unsupported terms remain text preferences. The parser does not resolve complex negations or multiple destination requests.

The browser merges two ranked lists, then adjusts 50 candidates using stored guest comments when quietness or internet quality matters. Open **Why this result?** for the two retrieval ranks and position before and after the adjustment. The full review text and experimental classifier are not queried at request time.

## FastAPI and PostgreSQL

Run `./StayRank.command` after installing both requirements files. The launcher uses a private local PostgreSQL instance in data/postgres with persistent tables and no TCP listener on macOS. For an existing PostgreSQL database set DATABASE_URL in the environment. It takes precedence. Use a dedicated database with table creation privileges. Running python -m src.web without either DATABASE_URL or STAYRANK_LOCAL_PG=1 leaves event logging off. The container needs DATABASE_URL for logging.

- Open http://127.0.0.1:8765/docs to try the API. GET /health shows database readiness.
- GET /api/search?q=quiet%20studio returns the actual mode, filters, results and a search ID. A null ID means logging was disabled or failed. The default homepage preview is excluded. Each explicit request, including a refresh, creates another search.
- POST /api/clicks accepts the returned search_id and listing_id as strings. Listing IDs can exceed JavaScript integer precision. Only one click per search and listing counts. Browser click reporting is best effort.
- Run `.venv/bin/python -m src.engagement` for counts and click-through rates by rank. Read src/events.sql for the schema and src/engagement.sql for the joins.

SQLite still serves the catalog. PostgreSQL stores raw submitted query text, city, filters, mode, retrieval time, ranked IDs and timestamps. The app adds no user identifier. Treat search text as sensitive. Data persists until deleted. Deleting a search cascades to its results and clicks. Protect access and set retention before public use. Served results include items below the fold. A click measures link interest and may reflect position bias. It does not establish a booking or a causal ranking improvement.

## Docker Compose

Use Docker with Compose v2 or newer. On this Mac the dedicated Colima profile keeps StayRank separate from other projects. For Docker Desktop or Linux omit both Colima lines.

```sh
colima start --profile stayrank --activate=false
export DOCKER_CONTEXT=colima-stayrank
```

On a fresh clone install the Python dependencies as described below, then run the offline jobs once. Skip these commands when the full catalog, vectors, encoder cache and review counts already exist.

```sh
.venv/bin/python -m src.local --download
.venv/bin/python -m src.catalog
.venv/bin/python -m src.reviews --download
```

From the repository root, stage the serving files and launch the stack.

```sh
python3 scripts/prepare.py
docker compose up -d --build --wait
docker compose ps
```

Open http://127.0.0.1:8877/ or http://127.0.0.1:8877/docs. The native app on port 8765 is separate. The Dockerfile installs CPU dependencies and packages the API. The app reads a mounted catalog, vectors, model and aggregated reviews from data/serving. The preparation script also creates a local .env with a random PostgreSQL password. Keep it with the database and out of source control. If .env already exists, supply a URL-safe POSTGRES_PASSWORD there.

Compose starts PostgreSQL and Redis first, then starts FastAPI after their health checks pass. Only FastAPI is published to the host, on loopback. PostgreSQL uses a named volume for interaction history. Redis uses disposable memory. Use `docker compose logs -f api` to debug. Use `docker compose down` to stop and preserve database records. Adding --volumes deletes that history. Stop the stack before restaging data. A data refresh does not require rebuilding the image.

## GitHub Actions

[StayRank CI](.github/workflows/ci.yml) builds the image, runs unit tests inside it, and starts a disposable Compose stack. A synthetic listing exercises keyword search, cache misses and hits, distinct search IDs, and duplicate click handling. CI avoids external dataset and model downloads. It does not evaluate neural ranking quality. No workflow publishes images or deploys the application publicly.

## Run this checkout

From the repo root, run `./StayRank.command` on macOS or `.venv/bin/python -m src.web`. Open http://127.0.0.1:8765 and use Ctrl+C in the server terminal to stop it. The app only listens on loopback. The links open Airbnb. Prices are USD snapshot prices, not live quotes.

## Reproduce from a fresh clone

Use Python 3.11 with SQLite FTS5. Explicitly select the virtual environment even if Conda is active.

```sh
uv venv --python 3.11
uv pip install --python .venv/bin/python -r requirements.txt -r requirements-local.txt
.venv/bin/python -m src.local --download
.venv/bin/python -m unittest discover -s tests
.venv/bin/python -m src.web
```

Skip --download to use just the bundled Portland files. The first browser start builds a missing index.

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

## Evaluate search quality

After building both indexes, run these commands from the repo root. The review app runs separately from the search app.

```sh
.venv/bin/python -m src.evaluation.build
.venv/bin/python -m src.evaluation.report metadata
.venv/bin/python -m src.evaluation.web
```

Open http://127.0.0.1:8766 and grade one query at a time. Use another terminal to run `.venv/bin/python -m src.evaluation.report dev`. Reserve the test split until you freeze your ranking decisions. Run the same report with `test` once ready.

### Two sources of relevance judgments

* Metadata gives a repeatable proxy. Six manually written queries across four cities check exact, case-sensitive amenity tags and inclusive budget caps. The EV charger paraphrase shares the original target. These 24 cases are correlated. Missing or differently named tags count as negatives even when the property might have the amenity. BM25 can read the same tags. This measures catalog matching and favors literal terms.
* Human review uses eight different intents. Four are for development and four are held out by intent. The pool is the shuffled union of the three top-ten lists per query. Grade evidence in each listing independently. Zero means unrelated or contradictory, one means weak support, two means a good match with some uncertainty and three means clear support for the whole request. Skip genuinely uncertain cases and return with Resume. A missing grade is never a zero. A single reviewer can introduce bias. For stronger evidence have a second reviewer grade independently and reconcile disagreements.

### Interpret the report

Each complete query counts equally. NDCG@10 uses exponential gain and log discounts, with the ideal ordering drawn from the available judgments. Precision@10 divides hits by ten even on short lists. MRR@10 uses the first hit and gives zero if none appear. Human hits require grade 2 or 3. All-zero human pools score zero. Metadata queries with no known positives are excluded and counted as unscorable. Recall@50 uses all known positives across the city and is only reported for metadata. A ten-deep human pool cannot establish full catalog recall.

Stop the grading app before rebuilding. Under ignored data/evaluation/, current points to a frozen JSON run. The reports write per-query scores to separate JSON files. Back up labels.sqlite before moving machines. Labels are keyed by database digest, city, query, rubric and listing ID. Rebuilding on the same snapshot reuses existing judgments. Grade any newly retrieved candidates before comparing systems on a common pool. Avoid tuning against test results. These are listing relevance judgments, not evidence about bookings or causal effects.

## Review-aware browser search

After building the four-city catalog and vectors, stop the web server, run the commands below and open http://127.0.0.1:8765/. Try "quiet apartment in Chicago under $150" and compare Review-aware with Hybrid.

```sh
.venv/bin/python -m src.reviews --download
.venv/bin/python -m src.review_eda
.venv/bin/python -m src.web
```

[Inside Airbnb](https://insideairbnb.com/get-the-data/) provides the detailed reviews under CC BY 4.0. The build uses the bundled Portland file and the same snapshot dates as the other listing downloads. Files are streamed and matched by city and integer listing ID, skipping empty text and duplicate review IDs within each city. The review index stores counts and no reviewer names. Rebuild it after changing the catalog.

The app reranks the first 50 hybrid candidates only when a query triggers quietness or Wi-Fi rules. Each review contributes at most one signal per topic. Mixed comments count as warnings. The ranking bonus in positions is 8 × (positive − 2 × negative) / (positive + negative + 4), averaged over requested topics. These weights are hand-picked. Missing evidence has zero bonus. Review-aware mode defaults to Hybrid without the review index. A single city mentioned by name overrides the city dropdown.

These English phrase rules miss paraphrases, can misread negation, and weight older comments equally. Counts describe detected phrases, not verified conditions. The metadata benchmark and existing blinded pools compare the three original methods only. Validate the new ranking separately before claiming a quality gain.

## Local sentiment pilot

This experiment is separate from the browser ranker. It uses one sentence and one target aspect per example. The five targets are quietness, internet, cleanliness, comfort and location. Llama 3.2 acts as a provisional annotator. A small TF-IDF and logistic regression model learns from those judgments. Neither the model's own judgments nor the handwritten prompt checks establish accuracy.

Start the installed Ollama server in a separate terminal with the local llama3.2:latest model available.

```sh
OLLAMA_HOST=127.0.0.1:11439 OLLAMA_NO_CLOUD=1 ollama serve
```

From the repo root with all four review snapshots present, run the following once for a fresh sample. Before changing the sample, prompt or model, archive data/sentiment/ so old annotations and model artifacts stay together.

```sh
.venv/bin/python -m src.sentiment.sample
.venv/bin/python -m src.sentiment.check
.venv/bin/python -m src.sentiment.judge --limit 25
.venv/bin/python -m src.sentiment.judge
.venv/bin/python -m src.sentiment.train
.venv/bin/python -m src.sentiment.review
```

The judge sends only the aspect and sentence plus instructions to loopback. Inspect the pilot before resuming. The generated data directory is ignored by Git. Review text may include personal details, so keep it local. The output file silver.jsonl records the model digest and prompt version. The job resumes from saved judgments.

The sampler targets aspect terms rather than drawing a representative sample of all stays. It assigns every fifth selected sentence to a different aspect where possible to include likely unrelated pairs. These pairs still need classification. It deduplicates normalized text, partitions by listing ID and selects 250 examples per city. This favors explicit English mentions and does not estimate real-world sentiment prevalence.

Use http://127.0.0.1:8767/ to grade the 100 development examples. Use unrelated when the aspect is absent and neutral when the aspect is explicitly mentioned without a clear opinion. Human labels stay in data/sentiment/human.sqlite. Run `.venv/bin/python -m src.sentiment.score` to report per-class metrics and macro F1 after grading. Use --split test with review and score only after freezing decisions. Never use the 100 final test examples for prompt or model selection.

### Fine-tuning and comparison

After generating the 800 training judgments and training the logistic regression baseline, run the following from the repo root. The first command uses the locally cached MiniLM weights from catalog indexing. It fine-tunes a separate copy of all encoder layers and a four-class classification head. It leaves the browser model and vector index unchanged.

```sh
HF_HUB_OFFLINE=1 .venv/bin/python -m src.sentiment.finetune
.venv/bin/python -m src.sentiment.compare
```

The model reads the aspect and sentence as a pair. The pilot uses four epochs, batch size 32, 64 tokens, AdamW with learning rate 0.00004 and inverse square root class weighting. The default comparison requires complete human development labels. The optional --source ai reads a separate local ai-dev.jsonl containing id and label, and is restricted to development. It measures agreement with another AI reviewer. Use --split test with human labels only after freezing model decisions.

The four-class comparison covers all five topics. The separate comparison with live rules only covers quietness and internet. Neutral and unrelated map to no signal there. Compare complaints detected and warnings issued before changing production ranking. This sentence-level diagnostic does not measure search relevance.

## Redis and load testing

See the [benchmark guide](bench/README.md) for startup, cache settings, isolated Locust tests and measured results.
