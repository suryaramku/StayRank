"""wilson score — standalone version for reference. main logic lives in features.py."""

import math


def wilson_lower_bound(rating, n, z=1.96):
    """lower bound of confidence interval for a star rating."""
    if n == 0:
        return 0.0

    p = rating / 5.0
    denominator = 1 + (z ** 2) / n
    centre = p + (z ** 2) / (2 * n)
    spread = z * math.sqrt((p * (1 - p) / n) + (z ** 2) / (4 * n ** 2))
    return (centre - spread) / denominator
