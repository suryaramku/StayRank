"""Train an aspect-conditioned sparse baseline. Never fit on held-out rows."""
import json
import re
from collections import Counter

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from src.sentiment.judge import LABELS
from src.sentiment.sample import ROOT


def features(row):
    words = re.findall(r"\w+",row["sentence"].lower())
    return " ".join(words + [row["aspect"]+"_"+w for w in words])


def validated(sample, labels):
    train = {r["id"]: r for r in sample if r["split"]=="train"}
    other = [r for r in sample if r["split"]!="train"]
    for field in ["listing_id","sentence"]:
        if {r[field] for r in train.values()} & {r[field] for r in other}:
            raise ValueError(f"Leaked {field}")
    if len(labels)!=len(train) or {r["id"] for r in labels} != set(train):
        raise ValueError("Expected exactly one judgment per training example")
    if len({r["version"] for r in labels}) != 1:
        raise ValueError("Mixed judge versions")
    for r in labels:
        if r["label"] not in LABELS or not train[r["id"]].items() <= r.items():
            raise ValueError("Wrong sample or label")


def load(name):
    return list(map(json.loads,(ROOT/name).read_text().splitlines()))


def train():
    rows = load("silver.jsonl")
    validated(load("sample.jsonl"),rows)
    y = [r["label"] for r in rows]
    model = make_pipeline(TfidfVectorizer(ngram_range=(1,2),sublinear_tf=True),
                          LogisticRegression(class_weight="balanced",C=3,max_iter=1000))
    model.fit([features(r) for r in rows], y)
    joblib.dump(model,ROOT/"baseline.joblib")
    print("Training judgments:", Counter(y))
    for aspect in sorted({r["aspect"] for r in rows}):
        print(aspect,Counter(r["label"] for r in rows if r["aspect"]==aspect))


if __name__ == "__main__":
    train()
