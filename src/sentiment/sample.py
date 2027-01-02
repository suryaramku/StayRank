"""Create a targeted pilot sample with held-out listings and unique sentences."""
import csv
import gzip
import hashlib
import html
import json
import random
import re
import sqlite3
from pathlib import Path
from src.local import DB, CITIES

ROOT = Path("data/sentiment")
PATTERNS = {
    "quietness": r"quiet|nois|loud|traffic|peaceful|hear |walls|sleep|awake",
    "internet": r"wi[ -]?fi|internet|zoom|connectivity|video calls",
    "cleanliness": r"clean|spotless|dirty|dust|stain|mold|filthy|tidy",
    "comfort": r"beds?\b|mattress|pillow|comfortable|cozy|comfy|sofa",
    "location": r"location|walkable|walking distance|neighborhood|downtown|transit|nearby",
}


def split(lid):
    n = int(hashlib.sha256(str(lid).encode()).hexdigest(),16) % 10
    return "test" if n == 0 else "dev" if n == 1 else "train"


def sample(db, city, used):
    rng = random.Random(city)
    ids = {str(i) for i, in db.execute("SELECT rowid FROM stays WHERE city=?", (city,))}
    path = (Path("notes/recommendation-data/reviews.csv.gz") if city == "portland"
            else Path("data/reviews") / f"{city}.csv.gz")
    rules = {a:re.compile(p,re.I) for a,p in PATTERNS.items()}
    buckets = {}
    with gzip.open(path,"rt",encoding="utf-8-sig",newline="") as f:
        rows = csv.reader(f)
        header = next(rows)
        i,j = header.index("listing_id"),header.index("comments")
        for row in rows:
            lid = row[i]
            if lid not in ids or rng.random() > .075:
                continue
            text = html.unescape(re.sub("<[^>]+>", " ", row[j]))
            for s in re.split(r"(?<=[.!?])\s+|[\r\n]+",text):
                s = " ".join(s.split())
                if not 28 <= len(s) <= 200 or re.search(r"@|https?://|\d{5}",s):
                    continue
                hits = [a for a,r in rules.items() if r.search(s)]
                if not hits:
                    continue
                a = rng.choice(hits)
                buckets.setdefault((a,split(lid)),[]).append((lid,s))
    picked = []
    for aspect in rules:
        for part, count in (("train",40),("dev",5),("test",5)):
            candidates = buckets[aspect,part]
            rng.shuffle(candidates)
            listings = set()
            for lid,s in candidates:
                norm = re.sub(r"\W","",s.lower())
                if norm in used or lid in listings:
                    continue
                used.add(norm)
                listings.add(lid)
                # Include off-topic pairs to teach abstention.
                target = aspect if len(listings)%5 else rng.choice([a for a in rules if not rules[a].search(s)] or [aspect])
                uid = hashlib.sha256(f"{lid}|{target}|{s}".encode()).hexdigest()[:20]
                picked.append(dict(id=uid, city=city, listing_id=lid, split=part, aspect=target, sentence=s))
                if len(listings)==count:
                    break
            if len(listings)!=count:
                raise ValueError((city,aspect,part,len(listings)))
    return picked


if __name__ == "__main__":
    ROOT.mkdir(parents=True,exist_ok=True)
    used, rows = set(), []
    with sqlite3.connect(DB) as db:
        for city in ["portland",*CITIES]:
            rows.extend(sample(db,city,used))
            print(city,len(rows),flush=True)
    random.Random(37).shuffle(rows)
    (ROOT/"sample.jsonl").write_text("".join(json.dumps(r)+"\n" for r in rows))
