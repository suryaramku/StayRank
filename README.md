# StayRank

StayRank is a local search engine for Airbnb listings. If you search for a quiet apartment, repeated noise complaints from guests can push a listing down the results even when the host describes it as quiet.

Try **quiet apartment in Chicago under $150** in the four-city version. Open **Why this result?** to see the ranking before and after reviews.

## Run locally

With [uv](https://docs.astral.sh/uv/) installed, run these commands from the repo root for a keyword search over the bundled Portland listings.

```sh
uv venv --python 3.11
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python -m src.web
```

Open [localhost:8765](http://127.0.0.1:8765/). The first launch builds the search index.

For review-aware search across Austin, Chicago, Portland and Seattle, stop the server with Ctrl+C, then run the following once to download the data, build embeddings and process reviews. The last command restarts the server.

```sh
.venv/bin/python -m src.local --download
.venv/bin/python -m src.catalog
.venv/bin/python -m src.reviews --download
.venv/bin/python -m src.web
```

## How ranking works

1. Filter listings by city, budget and requested amenities.
2. Combine keyword matches (BM25) with semantic matches (MiniLM and FAISS) using reciprocal rank fusion.
3. Rerank the top 50 results using guest feedback on quietness or Wi-Fi quality when relevant to the query. The scoring formula gives complaints twice the weight of praise and limits the impact of sparse feedback.

The four-city dataset covers 27,617 listings and about 2.2 million reviews from [Inside Airbnb](https://insideairbnb.com/get-the-data/) (CC BY 4.0). Prices come from snapshots and may have changed.

[API and Docker setup](docs/running.md) · [Ranking evaluation](docs/experiments.md) · [Load tests](bench/README.md) · [Portland experiments](docs/portland.md)
