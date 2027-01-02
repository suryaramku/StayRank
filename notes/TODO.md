# Concepts to Revisit

## LSH (Locality-Sensitive Hashing)
- Use when n > 50K+ listings and pairwise comparison is too slow
- Hash similar items into same bucket, only compare within buckets
- For Jaccard specifically: `datasketch` library (MinHashLSH)
- For embedding vectors: SimHash or FAISS
- Reference: https://pyimagesearch.com/2025/01/27/approximate-nearest-neighbor-with-locality-sensitive-hashing-lsh/
- Tradeoff: approximate (might miss some pairs) but O(n) instead of O(n²)

## Scaling the graph construction
- At 100K+ listings: use igraph instead of NetworkX (C backend, 30x faster)
- At 500K+: use FAISS k-NN to find each listing's 20 nearest neighbors instead of all-pairs
- Neo4j if you need persistent graph queries

## Multi-user serving
- When multiple users hit this simultaneously, need to think about:
  - Caching cross-encoder results (Redis or lru_cache)
  - Serving embeddings from a vector DB (Pinecone/Weaviate) vs in-memory numpy
  - API layer (FastAPI) in front of the pipeline

## Review sentiment (deferred)
- Revisit whether MiniLM needs further fine-tuning to understand guest sentiment about specific features, especially mixed reviews and negation. Compare the pilot with the live rules on human-labeled examples before changing search rankings.
