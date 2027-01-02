"""Evaluate both classifiers, keeping AI diagnostics separate from human grades."""
import argparse
import os
import json
import joblib
from sklearn.metrics import classification_report, confusion_matrix
from src.reviews import signals
from src.sentiment.finetune import DEST, encode
from src.sentiment.review import connect, examples
from src.sentiment.train import ROOT, LABELS, features, load


def reference(rows, source, split):
    if source == "ai":
        if split != "dev":
            raise ValueError("AI diagnostics are development-only")
        saved = {r["id"]: r["label"] for r in load("ai-dev.jsonl")}
    else:
        with connect() as db:
            saved = dict(db.execute("SELECT id,label FROM annotations"))
    if not all(r["id"] in saved for r in rows):
        raise ValueError(f"Incomplete {source} judgments for {split}")
    return [saved[r["id"]] for r in rows]


def classify(rows):
    os.environ.setdefault("HF_HOME", str(ROOT.parent.absolute() / "hf"))
    import torch
    from transformers import AutoTokenizer, AutoModelForSequenceClassification
    tokenizer = AutoTokenizer.from_pretrained(DEST,local_files_only=True)
    model = AutoModelForSequenceClassification.from_pretrained(DEST,local_files_only=True).eval()
    preds = []
    with torch.inference_mode():
        for start in range(0,len(rows),32):
            logits = model(**encode(tokenizer,rows[start:start+32])).logits
            preds.extend(model.config.id2label[i] for i in logits.argmax(1).tolist())
    return preds


def compare(split, source):
    rows = examples(split)
    truth = reference(rows,source,split)
    base = joblib.load(ROOT/"baseline.joblib")
    predictions = {"tfidf":base.predict([features(r) for r in rows]).tolist(),
                   "minilm":classify(rows)}
    results = {"source":source,"split":split,"labels":LABELS}
    for name,pred in predictions.items():
        report = classification_report(truth,pred,labels=LABELS,zero_division=0,output_dict=True)
        results[name] = dict(report=report,confusion=confusion_matrix(truth,pred,labels=LABELS).tolist())
        print(name,report["accuracy"],report["macro avg"]["f1-score"],results[name]["confusion"])
    # The production rules only distinguish positive, negative and no signal.
    idx = [i for i,r in enumerate(rows) if r["aspect"] in ("quietness","internet")]
    polarity = {"negative":-1,"positive":1,"neutral":0,"unrelated":0}
    outputs = {"rules":[signals(rows[i]["sentence"])[int(rows[i]["aspect"]=="internet")] for i in idx]}
    outputs.update({name:[polarity[p[i]] for i in idx] for name,p in predictions.items()})
    results["supported"] = {}
    for name,values in outputs.items():
        actual = [polarity[truth[i]] for i in idx]
        matches = sum(a==b for a,b in zip(actual,values))
        neg = sum(a==b==-1 for a,b in zip(actual,values))
        results["supported"][name] = dict(correct=matches,total=len(idx),negative_hits=neg,
                                          negatives=actual.count(-1),warnings=values.count(-1))
    print(results["supported"])
    (ROOT/f"{source}-{split}-metrics.json").write_text(json.dumps(results,indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--source",choices=["human","ai"],default="human")
    p.add_argument("--split",choices=["dev","test"],default="dev")
    args = p.parse_args()
    compare(args.split,args.source)
