"""Limitele hărții și ajutoare geografice."""
from __future__ import annotations

import math

# vest, sud, est, nord: București plus localitățile lipite de el
BOUNDS = (25.80, 44.28, 26.40, 44.60)


def inside(lon: float, lat: float) -> bool:
    w, s, e, n = BOUNDS
    return w <= lon <= e and s <= lat <= n


def simplify(points: list[tuple[float, float]], tolerance: float = 0.00006):
    """Douglas-Peucker iterativ; toleranța e în grade (0.00006 ≈ 5–7 m)."""
    if len(points) < 3:
        return points
    kx = math.cos(math.radians(points[0][1]))
    keep = {0, len(points) - 1}
    stack = [(0, len(points) - 1)]
    while stack:
        a, b = stack.pop()
        ax, ay = points[a][0] * kx, points[a][1]
        dx, dy = points[b][0] * kx - ax, points[b][1] - ay
        norm = dx * dx + dy * dy
        worst, index = 0.0, 0
        for i in range(a + 1, b):
            px, py = points[i][0] * kx - ax, points[i][1] - ay
            t = max(0.0, min(1.0, (px * dx + py * dy) / norm)) if norm else 0.0
            d = math.hypot(px - t * dx, py - t * dy)
            if d > worst:
                worst, index = d, i
        if worst > tolerance:
            keep.add(index)
            stack += [(a, index), (index, b)]
    return [points[i] for i in sorted(keep)]
