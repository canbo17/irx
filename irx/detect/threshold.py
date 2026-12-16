# Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
"""Binarisation (foreground / background separation) of a score map.

- ``otsu``      Otsu 1979: threshold maximising the between-class variance.
- ``kittler``   Kittler & Illingworth 1986: minimum-error threshold for two Gaussians.
- ``ksigma``    robust global: median + k * 1.4826 MAD.
- ``fixed``     a value.
- ``cfar``      2-D constant false alarm rate: per-pixel threshold from a training ring around
                the cell under test, outside a guard window. Variants: CA (cell averaging,
                Finn & Johnson 1968), GO / SO (greatest-of / smallest-of the half-rings,
                Hansen 1973, Trunk 1978), OS (ordered statistic, Rohling 1983). Gaussian clutter
                assumption: T = level + alpha * sigma, alpha = Phi^-1(1 - Pfa).
- ``hysteresis`` Kim et al. 2014 Fig. 3: low threshold k1 on the contrast finds candidate
                regions (8-connected), a region is kept if its peak SCR exceeds k2.
"""

from __future__ import annotations

from typing import Any

import numpy as np
from numpy.typing import NDArray
from scipy import ndimage
from scipy.special import ndtri

from irx.detect.enhance import ring_stats

F64 = NDArray[np.float64]
B = NDArray[np.bool_]

METHODS = ("otsu", "kittler", "ksigma", "fixed", "cfar", "hysteresis")


def _hist(x: F64, bins: int = 256) -> tuple[F64, F64]:
    lo, hi = np.percentile(x, [0.01, 99.99])
    if hi <= lo:
        hi = lo + 1.0
    c, e = np.histogram(np.clip(x, lo, hi), bins=bins, range=(lo, hi))
    return c.astype(np.float64), 0.5 * (e[1:] + e[:-1])


def otsu(x: F64) -> float:
    c, v = _hist(x)
    p = c / c.sum()
    w0 = np.cumsum(p)
    m = np.cumsum(p * v)
    mt = m[-1]
    w1 = 1 - w0
    with np.errstate(divide="ignore", invalid="ignore"):
        sb = (mt * w0 - m) ** 2 / (w0 * w1)
    sb[~np.isfinite(sb)] = -1
    return float(v[int(np.argmax(sb))])


def kittler(x: F64) -> float:
    c, v = _hist(x)
    p = c / c.sum()
    best, thr = np.inf, float(v[len(v) // 2])
    w0 = np.cumsum(p)
    m0 = np.cumsum(p * v)
    s0 = np.cumsum(p * v * v)
    for t in range(1, len(v) - 1):
        a, b = w0[t], 1 - w0[t]
        if a < 1e-6 or b < 1e-6:
            continue
        mu1, mu2 = m0[t] / a, (m0[-1] - m0[t]) / b
        v1 = s0[t] / a - mu1**2
        v2 = (s0[-1] - s0[t]) / b - mu2**2
        if v1 <= 1e-12 or v2 <= 1e-12:
            continue
        j = 1 + a * np.log(v1) + b * np.log(v2) - 2 * (a * np.log(a) + b * np.log(b))
        if j < best:
            best, thr = j, float(v[t])
    return thr


def ksigma(x: F64, k: float) -> float:
    med = float(np.median(x))
    return med + k * 1.4826 * float(np.median(np.abs(x - med)))


def cfar(x: F64, variant: str = "ca", train: int = 21, guard: int = 7, pfa: float = 1e-4,
         os_pct: float = 75.0) -> F64:
    """Per-pixel threshold map."""
    alpha = float(ndtri(1.0 - pfa))
    train, guard = max(train | 1, (guard | 1) + 2), guard | 1
    mu, sd = ring_stats(x, train, guard)
    if variant == "ca":
        return mu + alpha * sd
    if variant in ("go", "so"):
        # half rings: left / right / top / bottom means via shifted box filters
        r, g = train // 2, guard // 2
        width = r - g
        halves = []
        for axis in (0, 1):
            for sgn in (-1, 1):
                size = [train, train]
                size[axis] = width
                m = ndimage.uniform_filter(x, size=size, mode="reflect")
                shift = sgn * (g + 1 + width // 2)
                halves.append(np.roll(m, -shift, axis=axis))
        lvl = np.max(halves, axis=0) if variant == "go" else np.min(halves, axis=0)
        return lvl + alpha * sd
    if variant == "os":
        fp = np.ones((train, train), bool)
        c, g = train // 2, guard // 2
        fp[c - g:c + g + 1, c - g:c + g + 1] = False
        lvl = ndimage.percentile_filter(x, os_pct, footprint=fp, mode="reflect")
        return lvl + alpha * sd
    raise ValueError(f"unknown CFAR variant {variant!r}")


def binarize(score: F64, p: dict[str, Any], contrast: F64 | None = None) -> tuple[B, F64 | float]:
    """Returns (binary mask, threshold: a value or a per-pixel map)."""
    m = p.get("method", "otsu")
    if m == "otsu":
        t: float | F64 = otsu(score)
    elif m == "kittler":
        t = kittler(score)
    elif m == "ksigma":
        t = ksigma(score, float(p.get("k", 5.0)))
    elif m == "fixed":
        t = float(p.get("value", 5.0))
    elif m == "cfar":
        t = cfar(score, p.get("variant", "ca"), int(p.get("train", 21)), int(p.get("guard", 7)),
                 float(p.get("pfa", 1e-4)), float(p.get("os_pct", 75.0)))
    elif m == "hysteresis":
        c = score if contrast is None else contrast
        k1 = ksigma(c, float(p.get("k1", 2.5)))
        cand = c > k1
        lab, n = ndimage.label(cand, structure=np.ones((3, 3)))
        if n == 0:
            return cand, k1
        peak = ndimage.maximum(score, lab, index=np.arange(1, n + 1))
        keep = np.concatenate([[False], np.asarray(peak) > float(p.get("k2", 5.0))])
        return keep[lab], float(p.get("k2", 5.0))
    else:
        raise ValueError(f"unknown threshold method {m!r}")
    return score > t, t
