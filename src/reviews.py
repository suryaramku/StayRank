"""Stream guest comments into listing-level evidence. No reviewer identities in the index."""
import argparse
import csv
import gzip
import json
import re
import sqlite3
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from urllib.request import urlretrieve

from src.local import DB, CITIES

FOLDER = DB.parent / "reviews"
INDEX = FOLDER / "evidence.json"
QUIET = re.compile(r"\b(?:quiet|peaceful|tranquil|silent|no noise|not noisy|no issues with noise|couldn.t hear (?:any|the) noise)\b")
LOUD = re.compile(r"\b(?:noisy|loud|kept (?:me|us) (?:up|awake)|thin walls|walls (?:are |were )?(?:paper )?thin|(?:street|traffic|construction|bar|airplane|road) noise|not (?:very |that |so )?(?:quiet|peaceful)|could hear (?:the )?(?:traffic|neighbors|music))\b")
IGNORE = re.compile(r"\b(?:quiet hours|quiet time|not (?:too |very |that )?(?:noisy|loud)|no (?:street|traffic|road) noise|no issues with noise|no noise|no loud|no problems with noise|(?:didn.t|couldn.t) hear (?:any |the )?(?:traffic|street noise|neighbors))\b")
WIFI = re.compile(r"\b(?:wi[ -]?fi|internet)\b")
GOOD = re.compile(r"\b(?:fast|reliable|strong|excellent|great|good|solid|worked (?:well|perfectly))\b")
BAD = re.compile(r"\b(?:slow|unreliable|weak|spotty|poor|terrible|didn.t work|not working|no wi[ -]?fi|not (?:fast|reliable|good))\b")


def signals(text):
    text = text.lower()
    pos = neg = net = issue = False
    if any(x in text for x in ("quiet","peaceful","tranquil","silent","nois","loud","kept ","walls","could hear")):
        clean = IGNORE.sub(" ", text)
        neg = bool(LOUD.search(clean))
        pos = bool(QUIET.search(clean))
    if any(x in text for x in ("wifi", "wi-fi", "wi fi", "internet")):
        for m in WIFI.finditer(text):
            context = re.split(r"[.,;!?]", text[max(0,m.start()-28):m.start()])[-1] + m[0] + re.split(r"[.,;!?]", text[m.end():m.end()+28])[0]
            net |= bool(GOOD.search(context))
            issue |= bool(BAD.search(context))
    # A warning wins when a guest describes mixed experiences.
    return (neg and -1 or int(pos)), (issue and -1 or int(net))


def process(city):
    path = (Path("notes/recommendation-data/reviews.csv.gz") if city == "portland"
            else FOLDER / f"{city}.csv.gz")
    with sqlite3.connect(DB) as db:
        counts = {str(i): [0]*5 for i, in db.execute("SELECT rowid FROM stays WHERE city=?", (city,))}
    if not counts:
        raise ValueError(f"No listings for {city}. Build the catalog first.")
    stats = Counter()
    seen = set()
    with gzip.open(path, "rt", encoding="utf-8-sig", newline="") as f:
        rows = csv.reader(f)
        fields = next(rows)
        i, j, k = [fields.index(name) for name in ("listing_id","id","comments")]
        for row in rows:
            stats["raw"] += 1
            entry = counts.get(row[i])
            if entry is None:
                stats["outside_catalog"] += 1
                continue
            if not row[k].strip():
                stats["blank"] += 1
                continue
            review_id = int(row[j])
            if review_id in seen:
                stats["duplicates"] += 1
                continue
            seen.add(review_id)
            entry[0] += 1
            quiet, wifi = signals(row[k])
            if quiet:
                entry[1 if quiet > 0 else 2] += 1
            if wifi:
                entry[3 if wifi > 0 else 4] += 1
    stats.update(listings=len(counts), matched=len(seen))
    stats["reviewed"] = sum(bool(r[0]) for r in counts.values())
    stats["noise_evidence"] = sum(bool(r[1]+r[2]) for r in counts.values())
    stats["wifi_evidence"] = sum(bool(r[3]+r[4]) for r in counts.values())
    stats["mixed_noise"] = sum(bool(r[1] and r[2]) for r in counts.values())
    print(city, dict(stats), flush=True)
    return city, counts, stats


def build(download=False):
    FOLDER.mkdir(exist_ok=True, parents=True)
    if download:
        for city, (state, date) in CITIES.items():
            path = FOLDER / f"{city}.csv.gz"
            if not path.exists():
                tmp = path.with_suffix(".part")
                urlretrieve(f"https://data.insideairbnb.com/united-states/{state}/{city}/{date}/data/reviews.csv.gz", tmp)
                with gzip.open(tmp) as f:
                    while f.read(1024**2):
                        pass
                tmp.replace(path)
    from src.catalog import fingerprint
    digest = fingerprint()
    index = dict(digest=digest, listings={}, stats={})
    with ProcessPoolExecutor(max_workers=3) as pool:
        for city, rows, stats in pool.map(process, ["portland", *CITIES]):
            index["listings"].update(rows)
            index["stats"][city] = stats
    if fingerprint() != digest:
        raise ValueError("Catalog changed during build")
    tmp = INDEX.with_suffix(".tmp")
    tmp.write_text(json.dumps(index))
    tmp.replace(INDEX)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--download", action="store_true")
    build(parser.parse_args().download)
