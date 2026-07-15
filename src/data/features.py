"""amenity parsing (json → binary features) and wilson score."""

import json
import math
import pandas as pd
from src.config import CONFIG

AMENITY_CATEGORIES = CONFIG['amenity_categories']
AMENITY_COLUMNS = list(AMENITY_CATEGORIES.keys())


def parse_amenities(amenities_str):
    if pd.isna(amenities_str):
        return []
    try:
        return json.loads(amenities_str)
    except (json.JSONDecodeError, TypeError):
        return []


def categorize_amenities(amenities_list):
    """check if any keyword matches any amenity (case-insensitive substring)."""
    amenities_lower = [a.lower() for a in amenities_list]
    features = {}

    for category, keywords in AMENITY_CATEGORIES.items():
        features[category] = int(any(
            kw in amenity
            for amenity in amenities_lower
            for kw in keywords
        ))

    features["amenity_count"] = len(amenities_list)
    return features


def add_amenity_features(df):
    """parse the amenities json column into 25 binary columns + count."""
    df = df.copy()
    parsed = df['amenities'].apply(parse_amenities)
    amenity_df = pd.DataFrame(parsed.apply(categorize_amenities).tolist())
    df = pd.concat([df.reset_index(drop=True), amenity_df], axis=1)
    df.drop(columns=['amenities'], inplace=True)
    return df


def wilson_lower_bound(rating, n, z=1.96):
    """confidence-adjusted rating — penalizes listings with few reviews."""
    if n == 0 or pd.isna(rating):
        return 0.0

    p = rating / 5.0
    denominator = 1 + (z ** 2) / n
    centre = p + (z ** 2) / (2 * n)
    spread = z * math.sqrt((p * (1 - p) / n) + (z ** 2) / (4 * n ** 2))
    return (centre - spread) / denominator


def add_wilson_scores(df):
    df = df.copy()
    df['wilson_score'] = df.apply(
        lambda row: wilson_lower_bound(row['review_scores_rating'], int(row['number_of_reviews'])),
        axis=1
    )
    return df
