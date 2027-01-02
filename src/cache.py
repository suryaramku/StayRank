"""Cache shared ranking output only. IDs and event writes belong to each request."""
import hashlib
import json
import os
from collections import Counter
from pathlib import Path
from threading import Lock
from time import perf_counter

from redis import Redis, RedisError


def version(db, engine):
    h = hashlib.sha256(os.getenv("STAYRANK_CACHE_VERSION", "1").encode())
    paths = [db,db.with_suffix(".npz"),db.parent/"reviews/evidence.json",Path("config.yaml")]
    paths += sorted(Path("src").glob("*.py")) + sorted(Path("src/retrieval").glob("*.py"))
    for path in paths:
        if path.is_file():
            with path.open("rb") as f:
                for chunk in iter(lambda:f.read(1024*1024),b""):
                    h.update(chunk)
    if engine:
        h.update(str(engine.model[0].auto_model.config._commit_hash).encode())
    return h.hexdigest()[:24]


class RankingCache:
    def __init__(self, client=None, namespace="", ttl=300):
        self.client, self.namespace, self.ttl = client,namespace,ttl
        self.counts = Counter()
        self.lock = Lock()

    @classmethod
    def configured(cls, db, engine):
        url = os.getenv("REDIS_URL")
        if not url:
            return cls()
        client = Redis.from_url(url,socket_timeout=.25,socket_connect_timeout=.25)
        return cls(client,version(db,engine),int(os.getenv("STAYRANK_TTL","300")))

    def stats(self):
        with self.lock:
            counts = dict(self.counts)
        eligible = counts.get("hit",0)+counts.get("miss",0)
        return {"enabled":self.client is not None,"counts":counts,
                "hit_rate":counts.get("hit",0)/eligible if eligible else None}

    def run(self, compute, query, city, mode):
        start = perf_counter()
        normalized = " ".join(query.split())
        city = city.strip().lower()
        value = None
        status = "disabled"
        if self.client is not None:
            payload = json.dumps([normalized,city,mode]).encode()
            key = f"stayrank:{self.namespace}:{hashlib.sha256(payload).hexdigest()}"
            try:
                raw = self.client.get(key)
                if raw:
                    value = json.loads(raw)
                status = "hit" if value else "miss"
            except (RedisError, ValueError):
                status = "bypass"
        if not value:
            value = compute(normalized,city,mode)
            if status == "miss":
                try:
                    self.client.set(key,json.dumps(value),ex=self.ttl)
                except RedisError:
                    status = "bypass"
        result,modes,cities = value
        with self.lock:
            self.counts[status] += 1
        result = dict(result,query=query,search_id=None,cache=status,
                      retrieval_ms=round((perf_counter()-start)*1000,2))
        return result,modes,cities
