"""Build normalized MiniLM vectors once, with listing IDs preserved as int64."""
import hashlib
import os
import sqlite3
from pathlib import Path

import numpy as np
from src.config import CONFIG
from src.local import DB

INDEX = DB.with_suffix(".npz")
MODEL = CONFIG["models"]["embedding"]


def encoder():
    os.environ.setdefault("HF_HOME", str(DB.parent.absolute() / "hf"))
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer(MODEL)
    model.max_seq_length = 64
    return model


def fingerprint():
    with DB.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def build_vectors():
    digest = fingerprint()
    with sqlite3.connect(DB) as db:
        rows = db.execute("SELECT rowid,name,area,room,description,amenities FROM stays ORDER BY rowid").fetchall()
    ids = np.array([r[0] for r in rows], dtype=np.int64)
    texts = [f"{name}. {area}. {room}. {desc[:130]} {amenities[:100]}"
             for _, name, area, room, desc, amenities in rows]
    model = encoder()
    print(len(ids), model.device, flush=True)
    vectors = model.encode(texts, batch_size=128, normalize_embeddings=True, show_progress_bar=True)
    if fingerprint() != digest:
        raise RuntimeError("Catalog changed during encoding. Rebuild vectors.")
    tmp = INDEX.with_suffix(".tmp.npz")
    np.savez(tmp, ids=ids, vectors=vectors, digest=digest, model=MODEL)
    tmp.replace(INDEX)
    print(vectors.shape)


if __name__ == "__main__":
    build_vectors()
