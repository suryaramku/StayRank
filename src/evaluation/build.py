"""Freeze retrieval runs, metadata checks and a blinded human judgment pool."""
import hashlib
import json
import random
import sqlite3
from pathlib import Path

from src.catalog import fingerprint
from src.hybrid import CatalogSearch
from src.local import DB

ROOT = Path("data/evaluation")
MODES = ("keyword", "semantic", "hybrid")
# Explicit caps and amenity targets are independent of the search parser.
FACTS = [
    ("EV charger under $200", 200, ["EV charger"]),
    ("somewhere to plug in my electric car under $200", 200, ["EV charger"]),
    ("dedicated workspace under $140", 140, ["Dedicated workspace"]),
    ("crib and high chair under $250", 250, ["Crib", "High chair"]),
    ("free parking on premises under $180", 180, ["Free parking on premises"]),
    ("pets allowed under $160", 160, ["Pets allowed"]),
]
INTENTS = [
    ("dev", "austin", "quiet studio under $150", 150, "Studio layout and evidence of quiet surroundings."),
    ("dev", "chicago", "walkable neighborhood with cafes under $180", 180, "Evidence that cafes are within walking distance."),
    ("dev", "portland", "cozy retreat for a rainy weekend under $170", 170, "Comfortable indoor space for relaxing in wet weather."),
    ("dev", "seattle", "bright space for remote work under $180", 180, "Natural light and a suitable work area."),
    ("test", "austin", "romantic getaway with outdoor seating under $220", 220, "A setting for two with outdoor seating."),
    ("test", "chicago", "easy train ride downtown under $160", 160, "Nearby rail transit with a route downtown."),
    ("test", "portland", "family friendly place near a park under $200", 200, "Evidence of child-friendly features and nearby park."),
    ("test", "seattle", "peaceful stay with water views under $230", 230, "Evidence of tranquility and views of water from the property."),
]


def retrieve(engine, db, city, text, depth):
    return {mode: [row[0] for row, _, _ in engine.rank(db, text, city, mode, depth)]
            for mode in MODES}


def build(db):
    engine = CatalogSearch(db)
    facts, human = [], []
    for city in sorted(set(engine.cities.tolist())):
        catalog = [(lid, price, set(json.loads(raw or "[]"))) for lid, price, raw in
                   db.execute("SELECT rowid,price,amenities FROM stays WHERE city=?", (city,))]
        for text, cap, targets in FACTS:
            relevant = sorted(lid for lid, price, tags in catalog if price <= cap and tags.issuperset(targets))
            facts.append(dict(city=city, query=text, cap=cap, targets=targets, relevant=relevant,
                              runs=retrieve(engine, db, city, text, 50)))
    for split, city, text, cap, rubric in INTENTS:
        runs = retrieve(engine, db, city, text, 10)
        pool = sorted(set().union(*runs.values()))
        if not pool:
            raise ValueError(f"No candidates for {city}: {text}")
        random.Random(city + text).shuffle(pool)
        human.append(dict(city=city, query=text, cap=cap, rubric=rubric, split=split, runs=runs, pool=pool))
    for q in facts + human:
        for ids in q["runs"].values():
            for lid in ids:
                row = engine.rows[lid]
                if row[1] != q["city"] or row[2] > q["cap"]:
                    raise ValueError(f"Constraint violation for {lid}")
    payload = json.dumps(dict(digest=fingerprint(), facts=facts, human=human), sort_keys=True)
    key = hashlib.sha256(payload.encode()).hexdigest()[:16]
    ROOT.mkdir(exist_ok=True, parents=True)
    (ROOT / f"{key}.json").write_text(payload)
    (ROOT / "current").write_text(key)
    print(key, len(facts), "metadata queries", [(q["city"], len(q["pool"])) for q in human])


if __name__ == "__main__":
    with sqlite3.connect(DB) as db:
        build(db)
