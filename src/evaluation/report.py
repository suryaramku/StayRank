"""Macro-average over queries, keeping metadata and human judgments separate."""
import argparse
import json
import math
import sqlite3
from pathlib import Path
from statistics import mean

ROOT = Path("data/evaluation")


def load():
    key = (ROOT / "current").read_text().strip()
    return json.loads((ROOT / f"{key}.json").read_text())


def labels(db):
    db.execute("""CREATE TABLE IF NOT EXISTS grades(
        digest TEXT, city TEXT, query TEXT, rubric TEXT, listing INTEGER,
        grade INTEGER CHECK(grade BETWEEN 0 AND 3),
        PRIMARY KEY(digest,city,query,rubric,listing))""")
    return {(d,c,q,r,i): g for d,c,q,r,i,g in db.execute("SELECT * FROM grades")}


def key(data, q, lid):
    return data["digest"], q["city"], q["query"], q["rubric"], lid


def dcg(grades):
    return sum((2**g - 1) / math.log2(i + 2) for i, g in enumerate(grades[:10]))


def metrics(ids, grades, factual=False):
    top = [grades.get(i, 0) if factual else grades[i] for i in ids[:10]]
    ideal = dcg(sorted(grades.values(), reverse=True))
    threshold = 1 if factual else 2
    hits = [i for i, g in enumerate(top, 1) if g >= threshold]
    result = {"NDCG@10": dcg(top) / ideal if ideal else 0,
              "P@10": len(hits)/10, "MRR@10": 1/hits[0] if hits else 0}
    if factual:
        result["Recall@50"] = len(set(ids[:50]).intersection(grades))/len(grades) if grades else 0
    return result


def evaluate(data, saved, split):
    factual = split == "metadata"
    queries = data["facts"] if factual else [q for q in data["human"] if q["split"] == split]
    rows = []
    for q in queries:
        if factual:
            grades = dict.fromkeys(q["relevant"], 1)
            if not grades:
                continue
        else:
            grades = {i: saved.get(key(data, q, i)) for i in q["pool"]}
            if None in grades.values():
                continue
        for mode, ids in q["runs"].items():
            rows.append(dict(city=q["city"], query=q["query"], mode=mode,
                             **metrics(ids, grades, factual)))
    return rows, len(queries)


def summary(rows):
    result = {}
    for mode in sorted({r["mode"] for r in rows}):
        group = [r for r in rows if r["mode"] == mode]
        result[mode] = {k: round(mean(r[k] for r in group), 4) for k in group[0] if "@" in k}
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("split", choices=["metadata", "dev", "test"])
    opts = parser.parse_args()
    with sqlite3.connect(ROOT / "labels.sqlite") as db:
        rows, total = evaluate(load(), labels(db), opts.split)
    print(len(rows)//3, "of", total, "queries scorable")
    print(json.dumps(summary(rows), indent=2))
    (ROOT / (opts.split + "-scores.json")).write_text(json.dumps(rows, indent=2))
