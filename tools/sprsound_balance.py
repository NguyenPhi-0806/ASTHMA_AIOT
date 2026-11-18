"""Training-only per-source class weighting, preserving SPRSound total weight."""
import numpy as np


def sprsound_weights(y, source, split, indices, enabled):
    indices = np.asarray(indices)
    weights = np.ones(len(indices), dtype=np.float32)
    if not np.all(np.asarray(split)[indices] == 'train'):
        raise ValueError('Sample weights accept training indices only')
    mask = np.asarray(source)[indices] == 'sprsound'
    counts = {c: int(np.sum(mask & (np.asarray(y)[indices] == c))) for c in (0, 2)}
    if enabled:
        if not all(counts.values()):
            raise ValueError('SPRSound training needs both normal and wheeze')
        total = sum(counts.values())
        for c, count in counts.items():
            weights[mask & (np.asarray(y)[indices] == c)] = total / (2 * count)
    return weights
