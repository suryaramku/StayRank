def reciprocal_rank_fusion(*rankings, k=60):
    """Combine ordered ID lists without assuming comparable score scales."""
    scores = {}
    for ranking in rankings:
        for rank, lid in enumerate(dict.fromkeys(ranking), 1):
            scores[lid] = scores.get(lid, 0.0) + 1 / (k + rank)
    return sorted(scores, key=scores.get, reverse=True)
