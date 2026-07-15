"""load raw csvs, clean, export processed parquet files. run once."""

import pandas as pd
from pathlib import Path
from src.config import CONFIG
from src.data.features import add_amenity_features, add_wilson_scores

RAW_DIR = Path(CONFIG['data']['raw_dir'])
PROCESSED_DIR = Path(CONFIG['data']['processed_dir'])

KEEP_COLS = [
    'id', 'name', 'description',
    'latitude', 'longitude', 'neighbourhood_cleansed',
    'property_type', 'room_type', 'accommodates',
    'bedrooms', 'beds', 'bathrooms',
    'price_quote_price_per_night',
    'host_is_superhost',
    'review_scores_rating', 'review_scores_cleanliness',
    'review_scores_location', 'review_scores_value',
    'review_scores_checkin', 'review_scores_communication',
    'number_of_reviews', 'reviews_per_month',
    'minimum_nights', 'availability_30',
    'estimated_occupancy_l365d',
    'first_review', 'last_review',
    'amenities',
]


def load_and_clean_listings():
    print("Loading listings...")
    listings = pd.read_csv(RAW_DIR / "listings.csv.gz")
    print(f"  raw: {listings.shape[0]} rows × {listings.shape[1]} cols")

    existing = [c for c in KEEP_COLS if c in listings.columns]
    df = listings[existing].copy()
    df = df.rename(columns={'price_quote_price_per_night': 'price_per_night'})

    if 'host_is_superhost' in df.columns:
        df['host_is_superhost'] = df['host_is_superhost'].map(
            {'t': True, 'f': False, True: True, False: False}
        ).fillna(False)

    fill_map = {
        'bedrooms': 1, 'beds': 1, 'bathrooms': 1,
        'reviews_per_month': 0, 'number_of_reviews': 0,
        'minimum_nights': 1, 'availability_30': 0,
    }
    for col, val in fill_map.items():
        if col in df.columns:
            df[col] = df[col].fillna(val)

    df['description'] = df['description'].fillna('')

    before = len(df)
    df = df.dropna(subset=['price_per_night'])
    print(f"  dropped {before - len(df)} listings with no price")

    df = add_amenity_features(df)
    df = add_wilson_scores(df)

    print(f"  final: {df.shape[0]} rows × {df.shape[1]} cols")
    return df


def load_and_clean_reviews(valid_listing_ids):
    print("Loading reviews...")
    reviews = pd.read_csv(RAW_DIR / "reviews.csv.gz")
    print(f"  raw: {reviews.shape[0]} rows")

    reviews = reviews.dropna(subset=['comments'])
    reviews = reviews[reviews['listing_id'].isin(valid_listing_ids)]
    print(f"  after filtering: {reviews.shape[0]} rows")
    return reviews


def main():
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    listings_df = load_and_clean_listings()
    listings_df.to_parquet(PROCESSED_DIR / "listings_clean.parquet", index=False)
    print(f"  saved → {PROCESSED_DIR / 'listings_clean.parquet'}")

    valid_ids = set(listings_df['id'].values)
    reviews_df = load_and_clean_reviews(valid_ids)
    reviews_df.to_parquet(PROCESSED_DIR / "reviews_clean.parquet", index=False)
    print(f"  saved → {PROCESSED_DIR / 'reviews_clean.parquet'}")

    print("\ndone.")


if __name__ == "__main__":
    main()
