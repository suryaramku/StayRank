"""Explicit amenity requests are enforced on both retrieval paths."""
import json
import re

TAGS = {
    "Free parking on premises": r"free (?:on[- ]site )?parking on premises|free on[- ]site parking",
    "Free parking": r"free parking",
    "Parking": r"parking",
    "Dedicated workspace": r"(?:dedicated )?work\s?space|work desk",
    "EV charger": r"ev charg(?:er|ing)|electric car charg(?:er|ing)",
    "Pets allowed": r"pet[- ]friendly|dog[- ]friendly|pets allowed|with my dog",
    "Wifi": r"wi[ -]?fi|internet",
    "Kitchen": r"kitchen",
    "Air conditioning": r"air conditioning|a/c",
    "Hot tub": r"hot tub",
    "Crib": r"crib",
    "High chair": r"high chair",
    "Washer": r"washer",
    "Dryer": r"dryer",
    "Self check-in": r"self check[- ]in",
}


def requested(query):
    text = query.lower()
    found = []
    for name, pattern in TAGS.items():
        m = re.search(r"\b(?:" + pattern + r")\b", text)
        if not m or re.search(r"(?:no|without|don.t need|no need for|hair)\s+$",text[:m.start()]):
            continue
        if "parking" in name.lower() and any("parking" in x.lower() for x in found):
            continue
        found.append(name)
    return found


def matches(tags, name):
    if name == "Parking":
        return any("parking" in x for x in tags)
    if name == "Free parking":
        return any(x.startswith("free ") and "parking" in x for x in tags)
    if name == "Wifi":
        return any(re.search(r"\bwi[ -]?fi\b",x) and "pocket" not in x for x in tags)
    return any(x == name.lower() or x.startswith(name.lower()+" –") for x in tags)


def amenity_index(db):
    result = {key:set() for key in TAGS}
    for lid, raw in db.execute("SELECT rowid, amenities FROM stays"):
        tags = {s.lower().split(" – ")[0] for s in json.loads(raw or "[]")}
        for name in TAGS:
            if (name.lower() in tags or
                (name in ("Parking","Free parking","Wifi") and matches(tags,name))):
                result[name].add(lid)
    return result


def eligible_ids(index, names):
    return set.intersection(*(index[name] for name in names)) if names else None
