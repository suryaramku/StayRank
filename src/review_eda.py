"""Reproduce coverage statistics from the review join."""
import json
from collections import Counter
from statistics import median
from src.reviews import INDEX


def report():
    data = json.loads(INDEX.read_text())
    stats = data["stats"]
    totals = sum((Counter(s) for s in stats.values()), Counter())
    print("| City | Raw reviews | Matched | Listings | Reviewed | Quiet or noise | Both | Wi-Fi |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|")
    for city, counts in [*stats.items(), ("Total", totals)]:
        assert counts["raw"] == sum(counts.get(k,0) for k in ("matched","duplicates","blank","outside_catalog"))
        numbers = [counts[k] for k in ("raw","matched","listings","reviewed","noise_evidence","mixed_noise","wifi_evidence")]
        print("|",city.title(),"|"," | ".join(f"{x:,}" for x in numbers),"|")
    rows = list(data["listings"].values())
    assert sum(r[0] for r in rows) == totals["matched"]
    print(f"\nMedian reviews per listing including zeros: {median(r[0] for r in rows):g}")
    print("Outside priced catalog:", totals["outside_catalog"], "Duplicate IDs:", totals["duplicates"])
    for i, topic in [(1,"Noise"),(3,"Wi-Fi")]:
        print(topic, "listings with at least three signals:", sum(r[i]+r[i+1]>=3 for r in rows))


if __name__ == "__main__":
    report()
