# Running StayRank

Run commands from the repository root.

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

[StayRank CI](../.github/workflows/ci.yml) builds the image, runs unit tests inside it, and starts a disposable Compose stack. A synthetic listing exercises keyword search, cache misses and hits, distinct search IDs, and duplicate click handling. CI avoids external dataset and model downloads. It does not evaluate neural ranking quality. No workflow publishes images or deploys the application publicly.

## Redis and load testing

See the [benchmark guide](../bench/README.md) for startup, cache settings, isolated Locust tests and measured results.
