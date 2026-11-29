"""Φύλλα χάρτη 1:5.000 και 1:50.000 (διανομές σε ΕΓΣΑ87, ενσωματωμένες στο πακέτο)."""
from __future__ import annotations

import json
from functools import lru_cache
from importlib import resources


def _decode(d):
    feats = []
    u = d["unit"]
    for name, rings in zip(d["n"], d["g"]):
        rr = []
        for fl in rings:
            x = y = 0
            pts = []
            for i in range(0, len(fl), 2):
                x += fl[i]
                y += fl[i + 1]
                pts.append((x * u, y * u))
            rr.append(pts)
        xs = [p[0] for r in rr for p in r]
        ys = [p[1] for r in rr for p in r]
        feats.append((name, rr, (min(xs), min(ys), max(xs), max(ys))))
    return feats


@lru_cache(maxsize=None)
def _index(fname: str):
    with resources.files(__package__).joinpath("data", fname).open("r", encoding="utf-8") as fh:
        return _decode(json.load(fh))


def _in_ring(x, y, r):
    ins = False
    j = len(r) - 1
    for i in range(len(r)):
        xi, yi = r[i]
        xj, yj = r[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            ins = not ins
        j = i
    return ins


def _find(fname, E, N):
    hits = []
    for name, rings, (a, b, c, d) in _index(fname):
        if a <= E <= c and b <= N <= d and sum(_in_ring(E, N, r) for r in rings) % 2 == 1:
            hits.append(name)
    return " / ".join(hits) if hits else "— (εκτός διανομής)"


def sheet_5k(E: float, N: float) -> str:
    return _find("fyla5k.json", E, N)


def sheet_50k(E: float, N: float) -> str:
    return _find("fyla50k.json", E, N)
