# Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
"""Target enhancement (background suppression) and the signal-to-clutter ratio map.

Spatial (one frame):
- ``mmsf``      modified mean subtraction filter, Kim et al. 2014 Eq. 7-9: 3x3 Gaussian
                pre-filter minus an 11x11 moving-average background.
- ``median``    median background subtraction.
- ``tophat``    white top-hat: image minus its grey opening (Bai & Zhou 2010).
- ``maxmedian`` max-median filter: background = max of the medians along 4 lines through the
                pixel (Deshpande et al. 1999), keeps edges of clouds out of the residual.
- ``lcm``       local contrast (difference form of Chen et al. 2014): centre-cell mean minus
                the largest of the 8 surrounding cell means, max over scales.
- ``dog``       difference of Gaussians (band-pass blob detector).
- ``none``      image minus its global median.
Temporal (frame k and earlier frames):
- ``tcf``       temporal contrast filter, Kim et al. 2014 Eq. 12: I_k - min of the previous
                K-1 frames (moving targets stand out, the min removes the target's own trail).
- ``tvf``       temporal variance filter over K frames (Silverman et al. 1998, baseline).
- ``diff``      frame difference I_k - I_{k-d}.

SCR (Kim et al. 2014 Eq. 10): SCR = (I_T - mu_B) / sigma_B with mu_B, sigma_B from a
background ring (outer window minus a guard window) around every pixel.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray
from scipy import ndimage

F64 = NDArray[np.float64]

SPATIAL = ("mmsf", "median", "tophat", "maxmedian", "lcm", "dog", "none")
TEMPORAL = ("tcf", "tvf", "diff")


def _disk(r: int) -> NDArray[np.bool_]:
    y, x = np.mgrid[-r:r + 1, -r:r + 1]
    return x * x + y * y <= r * r + 0.5


def mmsf(x: F64, bg_size: int = 11, pre_sigma: float = 0.8) -> F64:
    it = ndimage.gaussian_filter(x, pre_sigma, mode="reflect") if pre_sigma > 0 else x
    mu = ndimage.uniform_filter(x, bg_size, mode="reflect")
    return it - mu


def tophat(x: F64, radius: int = 4) -> F64:
    return x - ndimage.grey_opening(x, footprint=_disk(radius), mode="reflect")


def maxmedian(x: F64, size: int = 9) -> F64:
    r = size // 2
    lines = []
    fp = np.zeros((size, size), bool)
    for f in (lambda m: m.__setitem__((r, slice(None)), True),
              lambda m: m.__setitem__((slice(None), r), True),
              lambda m: np.fill_diagonal(m, True),
              lambda m: np.fill_diagonal(np.fliplr(m), True)):
        m = fp.copy()
        f(m)
        lines.append(ndimage.median_filter(x, footprint=m, mode="reflect"))
    return x - np.max(lines, axis=0)


def lcm(x: F64, scales: tuple[int, ...] = (3, 5, 7)) -> F64:
    best = np.full_like(x, -np.inf)
    for s in scales:
        m = ndimage.uniform_filter(x, s, mode="reflect")
        nb = [np.roll(np.roll(m, dy * s, 0), dx * s, 1)
              for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dy or dx]
        best = np.maximum(best, m - np.max(nb, axis=0))
    return best


def dog(x: F64, s1: float = 1.0, s2: float = 3.0) -> F64:
    return ndimage.gaussian_filter(x, s1, mode="reflect") - ndimage.gaussian_filter(x, s2, mode="reflect")


def tcf(frames: F64, k: int, buf: int = 5, pre_sigma: float = 0.8) -> F64:
    """Kim et al. 2014 Eq. 12 on Gaussian pre-filtered frames; buffer size K = ``buf``."""
    lo = max(0, k - buf + 1)
    if k - lo < 1:
        raise ValueError("TCF needs at least 2 frames: increase the frame count or pick a later frame")
    f = [ndimage.gaussian_filter(frames[i], pre_sigma) if pre_sigma > 0 else frames[i]
         for i in range(lo, k + 1)]
    return f[-1] - np.min(f[:-1], axis=0)


def tvf(frames: F64, k: int, buf: int = 5) -> F64:
    lo = max(0, k - buf + 1)
    if k - lo < 1:
        raise ValueError("TVF needs at least 2 frames")
    return np.var(frames[lo:k + 1], axis=0)


def diff(frames: F64, k: int, lag: int = 1) -> F64:
    if k - lag < 0:
        raise ValueError("frame difference needs an earlier frame")
    return frames[k] - frames[k - lag]


def ring_stats(x: F64, outer: int, guard: int) -> tuple[F64, F64]:
    """Mean and std over the ring (outer x outer window minus guard x guard window)."""
    outer = max(outer | 1, (guard | 1) + 2)
    guard = guard | 1
    so = ndimage.uniform_filter(x, outer, mode="reflect") * outer**2
    so2 = ndimage.uniform_filter(x * x, outer, mode="reflect") * outer**2
    sg = ndimage.uniform_filter(x, guard, mode="reflect") * guard**2
    sg2 = ndimage.uniform_filter(x * x, guard, mode="reflect") * guard**2
    n = outer**2 - guard**2
    mu = (so - sg) / n
    var = np.maximum((so2 - sg2) / n - mu * mu, 0.0)
    return mu, np.sqrt(var)


def scr_map(contrast: F64, outer: int = 21, guard: int = 7) -> F64:
    mu, sd = ring_stats(contrast, outer, guard)
    floor = max(float(np.median(sd)) * 0.2, 1e-6)
    return (contrast - mu) / np.maximum(sd, floor)


def enhance(method: str, frames: F64, k: int, p: dict[str, float]) -> F64:
    x = frames[k]
    if method == "mmsf":
        return mmsf(x, int(p.get("bg_size", 11)), float(p.get("pre_sigma", 0.8)))
    if method == "median":
        s = int(p.get("bg_size", 11))
        return x - ndimage.median_filter(x, s, mode="reflect")
    if method == "tophat":
        return tophat(x, int(p.get("radius", 4)))
    if method == "maxmedian":
        return maxmedian(x, int(p.get("size", 9)) | 1)
    if method == "lcm":
        return lcm(x)
    if method == "dog":
        return dog(x, float(p.get("s1", 1.0)), float(p.get("s2", 3.0)))
    if method == "none":
        return x - float(np.median(x))
    if method == "tcf":
        return tcf(frames, k, int(p.get("buf", 5)), float(p.get("pre_sigma", 0.8)))
    if method == "tvf":
        return tvf(frames, k, int(p.get("buf", 5)))
    if method == "diff":
        return diff(frames, k, int(p.get("lag", 1)))
    raise ValueError(f"unknown enhancement {method!r}")
