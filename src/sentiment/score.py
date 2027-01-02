"""Require independent labels before reporting baseline quality."""
import argparse
import joblib
from sklearn.metrics import classification_report
from src.sentiment.judge import LABELS
from src.sentiment.review import connect, examples
from src.sentiment.sample import ROOT
from src.sentiment.train import features


def score(split):
    rows = examples(split)
    with connect() as db:
        saved = dict(db.execute("SELECT id,label FROM annotations"))
    n = sum(r["id"] in saved for r in rows)
    print(f"{split}: {n}/{len(rows)} human judgments")
    if n != len(rows):
        print("Waiting for complete independent labels.")
        return
    model = joblib.load(ROOT/"baseline.joblib")
    pred = model.predict([features(r) for r in rows])
    print(classification_report([saved[r["id"]] for r in rows],pred,labels=LABELS,zero_division=0))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--split",choices=("dev","test"),default="dev")
    score(parser.parse_args().split)
