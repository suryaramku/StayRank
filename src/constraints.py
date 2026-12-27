import re
from src.config import CONFIG

def parse_constraints(query):
    """pull hard constraints (price cap, room type) out of the query string."""
    constraints = {}

    price_match = re.search(
        r'(?:under|below|less than|cheaper than|max|<)\s*\$?\s*(\d+(?:\.\d+)?)',
        query, re.IGNORECASE
    )
    if price_match:
        constraints['max_price'] = float(price_match.group(1))

    query_lower = query.lower()
    for alias, room_type in CONFIG['room_type_aliases'].items():
        if re.search(r"\b" + re.escape(alias) + r"\b", query_lower):
            constraints['room_type'] = room_type
            break

    return constraints


def apply_constraints(candidate_ids, listings, constraints):
    """filter out candidates that violate constraints."""
    if not constraints:
        return candidate_ids

    filtered = []

    for lid in candidate_ids:
        if lid not in listings.index:
            continue
        row = listings.loc[lid]

        if 'max_price' in constraints and row['price_per_night'] > constraints['max_price']:
            continue
        if 'room_type' in constraints and row['room_type'] != constraints['room_type']:
            continue

        filtered.append(lid)


    return filtered
