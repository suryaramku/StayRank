"""Local multi-city BM25 baseline over Inside Airbnb snapshots."""
import argparse
import csv
import gzip
import re
import sqlite3
from pathlib import Path
from urllib.request import urlretrieve

from src.constraints import parse_constraints

DB = Path("data/search.sqlite")
CITIES = {"seattle": ("wa", "2026-09-20"), "chicago": ("il", "2026-09-19"),
          "austin": ("tx", "2026-09-17")}


def records(path, city):
    with gzip.open(path, "rt", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            raw = r.get("price_quote_price_per_night") or r.get("price") or ""
            try:
                price = float(raw.replace("$", "").replace(",", ""))
            except ValueError:
                continue
            if 0 < price < float("inf"):
                yield (int(r["id"]), city, price, r["room_type"], r["name"],
                       r["neighbourhood_cleansed"], r["amenities"], r["description"])


def build(download=False):
    folder = DB.parent / "cities"
    folder.mkdir(parents=True, exist_ok=True)
    if download:
        for city, (state, date) in CITIES.items():
            path = folder / f"{city}.csv.gz"
            if not path.exists():
                url = f"https://data.insideairbnb.com/united-states/{state}/{city}/{date}/data/listings.csv.gz"
                tmp = path.with_suffix(".part")
                urlretrieve(url, tmp)
                with gzip.open(tmp) as f:
                    while f.read(1024 ** 2):
                        pass
                tmp.replace(path)
    files = {"portland": Path("notes/recommendation-data/listings.csv.gz")}
    files.update({p.name[:-7]: p for p in sorted(folder.glob("*.csv.gz"))})
    with sqlite3.connect(DB) as db:
        db.execute("BEGIN")
        db.execute("DROP TABLE IF EXISTS stays")
        db.execute("""CREATE VIRTUAL TABLE stays USING fts5(
            city UNINDEXED, price UNINDEXED, room UNINDEXED, name, area, amenities, description)""")
        for city, path in files.items():
            db.executemany("INSERT INTO stays(rowid, city, price, room, name, area, amenities, description) VALUES(?,?,?,?,?,?,?,?)",
                           records(path, city))
        print(db.execute("SELECT city,count(*) FROM stays GROUP BY city").fetchall())


def search(db, query, city=None, limit=10, allowed=None):
    filters = parse_constraints(query)
    clauses, args = [], []
    if allowed is not None:
        if not allowed:
            return []
        db.create_function("allowed_listing", 1, allowed.__contains__)
        clauses.append("allowed_listing(rowid)")
    for key, predicate in (("max_price", "price <= ?"), ("room_type", "room = ?")):
        if key in filters:
            clauses.append(predicate)
            args.append(filters[key])
    if city:
        clauses.append("city = ?")
        args.append(city.lower())
    stop = set("a an the in with and near for under below less than cheaper max room private shared entire whole apartment house hotel".split())
    terms = [w for w in re.findall("[a-z]+", query.lower()) if w not in stop]
    order = "price, rowid"
    if terms:
        clauses.append("stays MATCH ?")
        args.append(" OR ".join(f'"{t}"' for t in terms))
        order = "bm25(stays,0,0,0,4,3,2,1), rowid"
    where = " AND ".join(clauses) or "1"
    return db.execute(f"SELECT rowid,city,price,room,name FROM stays WHERE {where} ORDER BY {order} LIMIT ?",
                      [*args, limit]).fetchall()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query", nargs="?")
    parser.add_argument("--city")
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--build", action="store_true")
    opts = parser.parse_args()
    if opts.download or opts.build or not DB.exists():
        build(opts.download)
    if opts.query:
        with sqlite3.connect(DB) as conn:
            rows = search(conn, opts.query, opts.city)
            if not rows:
                print("No matches. Try another city or budget.")
            for lid, city, price, room, name in rows:
                print(f"{city} | ${price:.2f} | {room} | {name} | https://airbnb.com/rooms/{lid}")
