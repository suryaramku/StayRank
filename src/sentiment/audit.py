"""Flag possible misses for inspection. Phrase matches do not establish truth."""
import json
import re
from collections import Counter
from src.sentiment.sample import ROOT, PATTERNS
from src.reviews import signals


def flags(row):
    aspect, text, label = row["aspect"], row["sentence"], row["label"]
    mentioned = bool(re.search(PATTERNS[aspect],text,re.I))
    if label == "unrelated" and mentioned:
        yield "unrelated_with_keyword"
    if label != "unrelated" and not mentioned:
        yield "no_target_keyword"
    if aspect in ("quietness","internet"):
        signal = signals(text)[int(aspect=="internet")]
        if signal and label != ("positive" if signal>0 else "negative"):
            yield "rules_disagree"


if __name__ == "__main__":
    counts = Counter()
    with (ROOT/"audit.jsonl").open("w") as output:
        for line in (ROOT/"silver.jsonl").read_text().splitlines():
            row = json.loads(line)
            reasons = list(flags(row))
            if reasons:
                counts.update(reasons)
                output.write(json.dumps(dict(**row,flags=reasons))+"\n")
    print(counts)
