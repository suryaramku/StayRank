"""Exercise FastAPI, Redis and PostgreSQL on a disposable Compose project."""
import json
import os
from urllib.request import Request, urlopen
from uuid import uuid4

BASE = "http://127.0.0.1:" + os.getenv("STAYRANK_HTTP_PORT","8877")


def request(path, payload=None):
    req = Request(BASE + path, data=json.dumps(payload).encode() if payload else None,
                  headers={"Content-Type":"application/json"})
    with urlopen(req,timeout=30) as response:
        return json.load(response)


health = request("/health")
assert health["postgres"] == "ready", health
query = "/api/search?q=quiet+apartment+in+Chicago+under+%24150+" + uuid4().hex
a,b = request(query),request(query)
assert (a["cache"],b["cache"]) == ("miss","hit")
assert a["search_id"] and b["search_id"] and a["search_id"] != b["search_id"]
assert a["results"] and a["results"] == b["results"]
assert all(r["city"]=="chicago" and r["price"]<=150 for r in a["results"])
for search in (a,b):
    click = dict(search_id=search["search_id"],listing_id=search["results"][0]["listing_id"])
    assert request("/api/clicks",click)["status"] == "recorded"
    assert request("/api/clicks",click)["status"] == "duplicate"
print("Passed",health,a["mode"],len(a["results"]),"results")
