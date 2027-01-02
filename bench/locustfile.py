"""Fixed-size loopback load test with no think time."""
import json
import math
import os
import time
from collections import Counter
import gevent
import requests
from locust import HttpUser, task, events
from locust.exception import StopUser

HOST = "http://127.0.0.1:8785"
CITIES = ["Chicago","Seattle","Austin","Portland"]
N = 200
queries = []
for i in range(N):
    if i % 2:
        # 100 distinct searches across the four cities.
        j = i//2
        queries.append(f"quiet apartment in {CITIES[j%4]} under ${110+j//4}")
    else:
        queries.append(f"quiet studio in {CITIES[(i//2)%4]} under $150")
queue = iter(enumerate(queries))
times, ids, results = [],set(),{}
counts = Counter()
start = None


@events.test_start.add_listener
def warmup(environment, **kwargs):
    assert environment.host in (None,HOST)
    for q in ["quiet apartment in Chicago under $201","quiet studio in Seattle under $199"]:
        response = requests.get(HOST+"/api/search",params={"q":q},timeout=30)
        assert response.json()["search_id"]


class Traveler(HttpUser):
    host = HOST

    @task
    def search(self):
        global start
        try:
            i,q = next(queue)
        except StopIteration:
            raise StopUser()
        begin = time.perf_counter()
        if start is None:
            start = begin
        with self.client.get("/api/search",params={"q":q},name="/api/search",
                             timeout=30,catch_response=True) as response:
            elapsed = (time.perf_counter()-begin)*1000
            try:
                body = response.json()
                sid = body["search_id"]
                if not sid or sid in ids or len(body["results"])!=10:
                    raise ValueError("invalid event or result count")
                ids.add(sid)
                results[i] = [r["listing_id"] for r in body["results"]]
                counts[body["cache"]] += 1
            except (KeyError,TypeError,ValueError) as exc:
                response.failure(str(exc))
        times.append(elapsed)
        if len(times)==N:
            duration = time.perf_counter()-start
            summary = dict(requests=N,errors=N-len(ids),cache=counts,rps=round(N/duration,2))
            for pct in (50,95,99):
                summary[f"p{pct}_ms"] = round(sorted(times)[math.ceil(pct*N/100)-1],2)
            print(json.dumps(summary),flush=True)
            with open(os.environ["BENCH_OUT"],"w") as f:
                json.dump(dict(summary=summary,results=results),f)
            gevent.spawn_later(.1,self.environment.runner.quit)
