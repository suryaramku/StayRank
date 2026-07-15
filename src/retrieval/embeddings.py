"""encode each listing's text into a 384-dim vector. run once, saves to disk."""

import numpy as np
import pandas as pd
from pathlib import Path
from sentence_transformers import SentenceTransformer
from src.config import CONFIG

PROCESSED_DIR = Path(CONFIG['data']['processed_dir'])
MODEL_NAME = CONFIG['models']['embedding']
AMENITY_LABELS = CONFIG['embedding_amenity_labels']


def build_listing_text(row):
    """mash structured fields into a sentence for the model to embed."""
    parts = [row.get('name', '') or '']

    desc = row.get('description', '') or ''
    if desc:
        parts.append(desc)

    room_type = row.get('room_type', '') or ''
    if room_type:
        parts.append(room_type)

    neighbourhood = row.get('neighbourhood_cleansed', '') or ''
    if neighbourhood:
        parts.append(f"in {neighbourhood}")

    amenities = [label for col, label in AMENITY_LABELS.items() if row.get(col, 0) == 1]
    if amenities:
        parts.append(f"Amenities: {', '.join(amenities)}")

    return ". ".join(parts)


def generate_embeddings():
    print(f"Loading model: {MODEL_NAME}")
    model = SentenceTransformer(MODEL_NAME)

    df = pd.read_parquet(PROCESSED_DIR / "listings_clean.parquet")
    texts = [build_listing_text(row) for _, row in df.iterrows()]
    print(f"Encoding {len(texts)} listings...")

    embeddings = model.encode(texts, show_progress_bar=True, batch_size=64)
    embeddings = np.array(embeddings)

    output_path = PROCESSED_DIR / "embeddings.npy"
    np.save(output_path, embeddings)
    print(f"Saved: {embeddings.shape} → {output_path}")
    return embeddings


def load_embeddings():
    return np.load(PROCESSED_DIR / "embeddings.npy")


if __name__ == "__main__":
    generate_embeddings()
