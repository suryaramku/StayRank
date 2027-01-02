"""Small, bounded adjustments to an existing hybrid order."""
import json
import re
from src.reviews import INDEX


def load_reviews():
    if not INDEX.exists():
        return {}
    from src.catalog import fingerprint
    data = json.loads(INDEX.read_text())
    if data["digest"] != fingerprint():
        print("Reviews are stale. Run python -m src.reviews")
        return {}
    return {int(i): r for i,r in data["listings"].items()}


def aspects(query):
    text = query.lower()
    result = []
    if re.search(r"\b(quiet|peaceful|tranquil|silent|noise|noisy|light sleeper|sleep well)\b", text):
        result.append(1)
    if re.search(r"\b(wi[ -]?fi|internet|remote work|work remotely|working remotely|video calls)\b", text):
        result.append(3)
    return result


def adjustment(row, requested):
    if not row or not requested:
        return 0
    # Four neutral pseudo-observations dampen sparse evidence.
    return sum((row[i] - 2*row[i+1]) / (row[i]+row[i+1]+4)
               for i in requested) * 8 / len(requested)


def rerank(results, evidence, query):
    requested = aspects(query)
    def priority(pair):
        rank, (listing, _, _) = pair
        return rank - adjustment(evidence.get(listing[0]), requested)
    return [item for _, item in sorted(enumerate(results), key=priority)]


def explain(row, query):
    if not row or not row[0]:
        return "No guest reviews in this snapshot"
    parts = [f"Reviews {row[0]:,}"]
    for i in aspects(query):
        if i == 1:
            parts.append(f"Quiet mentions {row[1]} · Noise warnings {row[2]}")
        else:
            parts.append(f"Wi-Fi reports · {row[3]} positive · {row[4]} negative")
    return " · ".join(parts)
