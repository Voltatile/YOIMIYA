"""Small, dependency-light statistics used by every number on screen."""
from __future__ import annotations

import math

import numpy as np

Z = 1.96


def wilson(k: int, n: int) -> tuple[float, float]:
    if n == 0:
        return 0.0, 1.0
    p, z2 = k / n, Z * Z
    mid, half = p + z2 / (2 * n), Z * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n))
    return max(0.0, (mid - half) / (1 + z2 / n)), min(1.0, (mid + half) / (1 + z2 / n))


def clustered(per_map: list[tuple[int, int]]) -> tuple[float, float]:
    """95% interval that respects that rounds of one map are not independent.

    `per_map` is [(hits, rounds)]. Returns the wider of Wilson and the map-clustered
    interval. With a single map no between-map variance exists, so nothing is ruled out.
    """
    k, n = sum(a for a, _ in per_map), sum(b for _, b in per_map)
    lo, hi = wilson(k, n)
    m = len(per_map)
    if m < 2 or n == 0:
        return 0.0, 1.0
    p = k / n
    se = math.sqrt(sum((a - p * b) ** 2 for a, b in per_map) * m / (m - 1)) / n
    return max(0.0, min(lo, p - Z * se)), min(1.0, max(hi, p + Z * se))


def logit_fit(x: np.ndarray, y: np.ndarray, steps: int = 30) -> tuple[np.ndarray, np.ndarray]:
    """Logistic regression by Newton's method. Returns (coefficients, z-scores)."""
    beta = np.zeros(x.shape[1])
    hess = np.eye(x.shape[1])
    for _ in range(steps):
        p = 1 / (1 + np.exp(-x @ beta))
        hess = (x * (p * (1 - p))[:, None]).T @ x + 1e-9 * np.eye(x.shape[1])
        beta = beta + np.linalg.solve(hess, x.T @ (y - p))
    return beta, beta / np.sqrt(np.diag(np.linalg.inv(hess)))


def ols(x: np.ndarray, y: np.ndarray, cluster: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Least squares with a constant. Returns (coefficients, standard errors); rounds of one cluster are not independent."""
    x = np.column_stack([x, np.ones(len(x))])
    a = np.linalg.pinv(x.T @ x)
    b = a @ x.T @ y
    _, c = np.unique(cluster, return_inverse=True)
    m, (n, k) = c.max() + 1, x.shape
    s = np.column_stack([np.bincount(c, col * (y - x @ b), minlength=m) for col in x.T])
    v = a @ (s.T @ s) @ a * m / max(m - 1, 1) * (n - 1) / max(n - k, 1)
    return b, np.sqrt(np.clip(np.diag(v), 0, None))


def auc(y: np.ndarray, p: np.ndarray) -> float:
    """How often a won round was given a higher chance than a lost one. 0.5 is a coin flip."""
    _, idx, count = np.unique(p, return_inverse=True, return_counts=True)
    rank = (np.cumsum(count) - (count - 1) / 2)[idx]  # ties share their average rank
    won = y > 0
    n = won.sum()
    return float((rank[won].sum() - n * (n + 1) / 2) / (n * (len(y) - n)))
