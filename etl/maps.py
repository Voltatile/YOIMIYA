"""Floor plans drawn only from where players stood. No Riot artwork is used.

Screen frame, in metres: right = world +y, down = world -x (the usual minimap orientation).
"""
from __future__ import annotations

import csv
import math
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

SITES = {"haven": 3, "lotus": 3}


def load_callouts() -> dict:
    out = defaultdict(list)
    with open(Path(__file__).with_name("callouts.csv"), newline="") as fh:
        for r in csv.DictReader(fh):
            out[r["map"]].append((r["name"], float(r["x"]), float(r["y"])))
    return out


def plant_sites(points: list, k: int) -> list[tuple[float, float]]:
    """k-means on plant positions (best of several fixed-seed starts)."""
    x, rng, best = np.array(points, float), np.random.default_rng(0), None
    for _ in range(8):
        c = x[rng.choice(len(x), k, replace=False)]
        for _ in range(30):
            lab = ((x[:, None] - c) ** 2).sum(2).argmin(1)
            c = np.array([x[lab == i].mean(0) if (lab == i).any() else c[i] for i in range(k)])
        cost = ((x - c[lab]) ** 2).sum()
        if best is None or cost < best[0]:
            best = (cost, c)
    return [tuple(c) for c in best[1]]


class Frame:
    def __init__(self, name: str, bounds: dict, cells: Counter, plants: list, callouts: list):
        self.name = name
        self.x1, self.y0 = bounds["max"]["x"], bounds["min"]["y"]
        self.w = math.ceil((bounds["max"]["y"] - bounds["min"]["y"]) / 100)
        self.h = math.ceil((bounds["max"]["x"] - bounds["min"]["x"]) / 100)
        self.callouts = [(n, x, y) for n, x, y in callouts if not n.endswith("Site")]
        self.sites = []
        for sx, sy in plant_sites(plants, SITES.get(name, 2)) if len(plants) >= 10 else []:
            letter = min(callouts, key=lambda c: math.dist(c[1:], (sx, sy)))[0][0]
            self.sites.append((letter, sx, sy))
            self.callouts.append((f"{letter} Site", sx, sy))
        self.cells = cells

    def to_screen(self, x: float, y: float) -> tuple[float, float]:
        return round((y - self.y0) / 100, 1), round((self.x1 - x) / 100, 1)

    def place(self, x: float, y: float) -> str:
        return min(self.callouts, key=lambda c: math.dist(c[1:], (x, y)))[0]

    def site_of(self, pos) -> str | None:
        return min(self.sites, key=lambda s: math.dist(s[1:], pos))[0] if self.sites and pos else None

    def outline(self) -> str:
        """SVG path around every cell players used, as closed loops (even-odd fill)."""
        total = sum(self.cells.values())
        floor = max(2, total * 2e-6)
        grid = np.zeros((self.h + 4, self.w + 4), bool)
        for (cx, cy), n in self.cells.items():
            col, row = int(cy - self.y0 / 100) + 2, int(self.x1 / 100 - cx) + 1
            if n >= floor and 0 <= row < grid.shape[0] and 0 <= col < grid.shape[1]:
                grid[row, col] = True
        grid = _erode(_dilate(grid))
        grid[[0, -1], :] = grid[:, [0, -1]] = False
        return _trace(grid, offset=2)

    def export(self) -> dict:
        labels = [{"name": n, "x": self.to_screen(x, y)[0], "y": self.to_screen(x, y)[1]}
                  for n, x, y in self.callouts if not n.endswith("Site")]
        return {"map": self.name, "w": self.w, "h": self.h, "path": self.outline(), "labels": labels,
                "sites": [{"name": s, "x": self.to_screen(x, y)[0], "y": self.to_screen(x, y)[1]}
                          for s, x, y in sorted(self.sites)]}


def _dilate(g):
    out = g.copy()
    out[1:] |= g[:-1]; out[:-1] |= g[1:]; out[:, 1:] |= g[:, :-1]; out[:, :-1] |= g[:, 1:]
    return out


def _erode(g):
    return ~_dilate(~g)


def _trace(grid, offset: int) -> str:
    edges = defaultdict(list)
    rows, cols = np.nonzero(grid)
    for r, c in zip(rows.tolist(), cols.tolist()):
        for a, b, free in (((c, r), (c + 1, r), not grid[r - 1, c]), ((c + 1, r), (c + 1, r + 1), not grid[r, c + 1]),
                           ((c + 1, r + 1), (c, r + 1), not grid[r + 1, c]), ((c, r + 1), (c, r), not grid[r, c - 1])):
            if free:
                edges[a].append(b)
    parts = []
    while edges:
        start = next(iter(edges))
        loop, cur = [start], start
        while True:
            nxt = edges[cur].pop()
            if not edges[cur]:
                del edges[cur]
            if nxt == start:
                break
            loop.append(nxt)
            cur = nxt
        area = abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(loop, loop[1:] + loop[:1]))) / 2
        if area < 6:
            continue
        mids = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in zip(loop, loop[1:] + loop[:1])]
        n = len(mids)  # light smoothing, so that 1 m stair-steps read as walls
        smooth = [((mids[i - 1][0] + 2 * mids[i][0] + mids[(i + 1) % n][0]) / 4 - offset,
                   (mids[i - 1][1] + 2 * mids[i][1] + mids[(i + 1) % n][1]) / 4 - offset) for i in range(n)]
        keep = [p for i, p in enumerate(smooth) if abs((p[0] - smooth[i - 1][0]) * (smooth[(i + 1) % n][1] - p[1])
                                                       - (p[1] - smooth[i - 1][1]) * (smooth[(i + 1) % n][0] - p[0])) > 1e-6]
        parts.append("M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in keep) + "Z")
    return "".join(parts)
