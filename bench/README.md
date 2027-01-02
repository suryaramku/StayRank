# Ranking cache benchmark

Start Redis with ./Redis.command from the repository root. It uses a private Unix socket, no persistence and a 64 MB LRU limit. Start ./StayRank.command after Redis or set REDIS_URL explicitly. If Redis is down, search falls back to live retrieval. GET /api/cache reports per-process counts. Hit rate excludes disabled and bypassed calls. The default TTL is 300 seconds. Restart after data or code changes. Set STAYRANK_CACHE_VERSION to force a new namespace, especially when using custom model weights.

For isolated testing, install requirements.txt and requirements-local.txt in the project environment. Install locust==2.37.10 separately, then run these from the repo root.

1. Start `.venv/bin/python bench/server.py off`. It listens on loopback port 8785 and uses data/bench-postgres. Wait for /health.
2. In another terminal run `BENCH_OUT=data/off.json locust -f bench/locustfile.py --headless -u 4 -r 100 -t 120s --only-summary`.
3. Stop only the benchmark server. Start `.venv/bin/python bench/server.py redis`. Each start uses a fresh namespace. Repeat step 2 with data/mixed.json and immediately again with data/warm.json.
4. Compare the ordered listing ID arrays in the three results objects. Requests verify ten results and distinct search IDs. Two warmup requests are excluded per run.

| Local run | Hits | p50 ms | p95 ms | p99 ms | Requests/s | Errors |
|---|---:|---:|---:|---:|---:|---:|
| Disabled | 0/200 | 275.52 | 551.45 | 616.84 | 13.15 | 0 |
| Mixed | 96/200 | 120.94 | 168.09 | 223.86 | 47.66 | 0 |
| Warm replay | 200/200 | 7.31 | 9.21 | 10.45 | 529.15 | 0 |

Four virtual users with no think time sent 100 distinct budget searches alternating with 100 repetitions of four city queries. All 200 ordered result lists matched across runs. PostgreSQL event writes remained enabled. Metrics use the client timer through the HTTP response and nearest-rank percentiles. These short consecutive runs share one Mac with the load generator. The warm replay lasted under one second. Hardware conditions and prior warmup can affect these measurements. They do not establish sustained capacity or ranking quality.
