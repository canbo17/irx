# Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
"""Target segmentation inside a chip around each detection (low-cost methods).

- ``otsu``      Otsu threshold of the chip, keep the component holding the detection peak.
- ``kmeans``    K-means (Lloyd 1982, k-means++ init, Arthur & Vassilvitskii 2007) on intensity;
                target = the peak's cluster and every hotter cluster.
- ``gmm``       Gaussian mixture by expectation-maximisation (Dempster, Laird & Rubin 1977);
                target = pixels whose posterior for the peak's (or a hotter) component > 0.5.
- ``grow``      region growing from the peak while value > bg + frac * (peak - bg)
                (frac 0.5 = full width at half maximum).
- ``detection`` the detector's own binary mask (no segmentation step, for comparison).
SAM (Segment Anything, Kirillov et al. 2023) is planned as an optional local backend
(skills.md Section 4.5).

All methods are native NumPy (scikit-learn may cross-check them in tests only).
"""

from __future__ import annotations

from typing import Any

import numpy as np
from numpy.typing import NDArray
from scipy import ndimage

from irx.detect.components import Detection
from irx.detect.threshold import otsu

F64 = NDArray[np.float64]
B = NDArray[np.bool_]

METHODS = ("otsu", "kmeans", "gmm", "grow", "detection")


def kmeans1d(v: F64, k: int, rng: np.random.Generator, iters: int = 30) -> tuple[NDArray[np.int64], F64]:
    """Lloyd's algorithm with k-means++ seeding on 1-D data. Returns (labels, sorted centres)."""
    k = max(1, min(k, np.unique(v).size))
    c = [v[rng.integers(v.size)]]
    for _ in range(1, k):
        d2 = np.min((v[:, None] - np.array(c)[None, :]) ** 2, axis=1)
        p = d2 / d2.sum() if d2.sum() > 0 else None
        c.append(v[rng.choice(v.size, p=p)])
    cen = np.sort(np.array(c, dtype=np.float64))
    lab = np.zeros(v.size, np.int64)
    for _ in range(iters):
        lab = np.argmin(np.abs(v[:, None] - cen[None, :]), axis=1)
        new = np.array([v[lab == j].mean() if np.any(lab == j) else cen[j] for j in range(k)])
        if np.allclose(new, cen):
            break
        cen = new
    order = np.argsort(cen)
    remap = np.empty_like(order)
    remap[order] = np.arange(k)
    return remap[lab], cen[order]


def gmm1d(v: F64, k: int, rng: np.random.Generator, iters: int = 60) -> tuple[F64, F64]:
    """EM for a 1-D Gaussian mixture. Returns (responsibilities n x k, means sorted ascending)."""
    lab, mu = kmeans1d(v, k, rng)
    k = mu.size
    var = np.array([max(v[lab == j].var(), 1e-6) if np.any(lab == j) else v.var() + 1e-6 for j in range(k)])
    w = np.array([max(np.mean(lab == j), 1e-3) for j in range(k)])
    floor = max(v.var() * 1e-4, 1e-9)
    resp = np.zeros((v.size, k))
    prev = -np.inf
    for _ in range(iters):
        lp = -0.5 * (v[:, None] - mu) ** 2 / var - 0.5 * np.log(2 * np.pi * var) + np.log(w)
        m = lp.max(axis=1, keepdims=True)
        ll = m[:, 0] + np.log(np.exp(lp - m).sum(axis=1))
        resp = np.exp(lp - ll[:, None])
        nk = resp.sum(axis=0) + 1e-12
        w = nk / v.size
        mu = (resp * v[:, None]).sum(axis=0) / nk
        var = np.maximum((resp * (v[:, None] - mu) ** 2).sum(axis=0) / nk, floor)
        tot = float(ll.sum())
        if abs(tot - prev) < 1e-6 * abs(tot):
            break
        prev = tot
    order = np.argsort(mu)
    return resp[:, order], mu[order]


MAX_CHIP_GROW = 96  # px added around a detection at most
LEAK_FRACTION = 0.4  # a grown chip whose mask covers more than this is background leakage


def _chip(det: Detection, shape: tuple[int, int], pad: int) -> tuple[slice, slice]:
    x0, y0, x1, y1 = det.bbox
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    hw = max((x1 - x0) // 2 + pad, 7)
    hh = max((y1 - y0) // 2 + pad, 7)
    return slice(max(cy - hh, 0), min(cy + hh + 1, shape[0])), slice(max(cx - hw, 0), min(cx + hw + 1, shape[1]))


def _keep_peak(mask: B, py: int, px: int) -> B:
    lab, n = ndimage.label(mask, structure=np.ones((3, 3)))
    if n == 0:
        return mask
    k = lab[py, px]
    if k == 0:  # peak not in the mask: take the component nearest the peak
        d = ndimage.distance_transform_edt(lab == 0, return_indices=True)[1]
        k = lab[d[0][py, px], d[1][py, px]]
    return lab == k


def segment_chip(x: F64, det_mask: B, py: int, px: int, method: str, p: dict[str, Any],
                 rng: np.random.Generator) -> B:
    """Binary target mask for one chip; (py, px) = detection peak inside the chip."""
    if method == "detection":
        return det_mask
    if method == "otsu":
        return _keep_peak(x > otsu(x), py, px)
    v = x.ravel()
    if method == "kmeans":
        lab, _ = kmeans1d(v, int(p.get("k", 3)), rng)
        lab = lab.reshape(x.shape)
        return _keep_peak(lab >= lab[py, px], py, px) if lab[py, px] > 0 else _keep_peak(lab == lab.max(), py, px)
    if method == "gmm":
        resp, _ = gmm1d(v, int(p.get("k", 3)), rng)
        resp = resp.reshape(*x.shape, -1)
        j = int(np.argmax(resp[py, px]))
        j = max(j, 1) if resp.shape[-1] > 1 else 0
        return _keep_peak(resp[..., j:].sum(axis=-1) > 0.5, py, px)
    if method == "grow":
        border = np.concatenate([x[0], x[-1], x[:, 0], x[:, -1]])
        bg = float(np.median(border))
        thr = bg + float(p.get("frac", 0.5)) * (x[py, px] - bg)
        return _keep_peak(x > thr, py, px)
    raise ValueError(f"unknown segmentation {method!r}")


def segment(img: F64, dets: list[Detection], det_labels: NDArray[np.int32], p: dict[str, Any],
            polarity: str = "hot") -> NDArray[np.int32]:
    """Instance label image: 0 background, i = segment of detection i."""
    method = p.get("method", "kmeans")
    pad = int(p.get("pad", 6))
    rng = np.random.default_rng(int(p.get("seed", 0)))
    x = -img if polarity == "cold" else img
    out = np.zeros(img.shape, np.int32)
    for d in dets:
        grow = 0
        prev: tuple[B, slice, slice] | None = None
        while True:
            ys, xs = _chip(d, img.shape, pad + grow)
            chip = x[ys, xs]
            if chip.size < 9:
                m = None
                break
            py, px = d.py - ys.start, d.px - xs.start
            if polarity == "both":  # per detection: is it warmer or colder than its surroundings?
                border = np.concatenate([chip[0], chip[-1], chip[:, 0], chip[:, -1]])
                if chip[py, px] < np.median(border):
                    chip = -chip
            m = segment_chip(chip, det_labels[ys, xs] == d.id, py, px, method, p, rng)
            if prev is not None and m.mean() > LEAK_FRACTION:  # the mask leaked into the background: keep the smaller chip
                m, ys, xs = prev
                break
            # an extended target can be much larger than its detection (often just the warmest part):
            # widen the chip while the mask runs into a chip edge that is not the image edge
            touches = ((m[0].any() and ys.start > 0) or (m[-1].any() and ys.stop < img.shape[0])
                       or (m[:, 0].any() and xs.start > 0) or (m[:, -1].any() and xs.stop < img.shape[1]))
            if not touches or grow >= MAX_CHIP_GROW or method == "detection":
                break
            prev = (m, ys, xs)
            grow = max(2 * grow, pad, 6)
        if m is None:
            continue
        sub = out[ys, xs]
        sub[m & (sub == 0)] = d.id
    return out
