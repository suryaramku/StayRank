"""stage 4: topsis multi-criteria ranking. all columns must be 'higher = better'."""

import numpy as np


def topsis(matrix, weights):
    """
    rank candidates by closeness to ideal solution.
    returns scores between 0 (worst on everything) and 1 (best on everything).
    """
    weights = np.array(weights)

    # normalize columns to unit length
    col_norms = np.sqrt(np.sum(matrix ** 2, axis=0))
    col_norms[col_norms == 0] = 1.0
    normalized = matrix / col_norms

    weighted = normalized * weights

    ideal = weighted.max(axis=0)
    anti_ideal = weighted.min(axis=0)

    dist_to_ideal = np.sqrt(np.sum((weighted - ideal) ** 2, axis=1))
    dist_to_anti_ideal = np.sqrt(np.sum((weighted - anti_ideal) ** 2, axis=1))

    denominator = dist_to_ideal + dist_to_anti_ideal
    denominator[denominator == 0] = 1.0

    return dist_to_anti_ideal / denominator
