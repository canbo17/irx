# Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
"""Post-processing of the segmented instance masks: morphology and shape / size filters.

(De-smear refinement, re-segmenting on a deconvolved image, is driven by ``irx.service``.)
"""

from __future__ import annotations

from typing import Any

import numpy as np
from numpy.typing import NDArray
from scipy import ndimage

I32 = NDArray[np.int32]


def _disk(r: int) -> NDArray[np.bool_]:
    y, x = np.mgrid[-r:r + 1, -r:r + 1]
    return x * x + y * y <= r * r + 0.5


def refine(labels: I32, p: dict[str, Any]) -> I32:
    out = np.zeros_like(labels)
    ids = [int(i) for i in np.unique(labels) if i > 0]
    r_open, r_close = int(p.get("open", 0)), int(p.get("close", 0))
    dil = int(p.get("dilate", 0))
    fill = bool(p.get("fill", True))
    largest = bool(p.get("largest", True))
    amin, amax = int(p.get("min_area", 1)), int(p.get("max_area", 10**9))
    aspect = float(p.get("max_aspect", 0.0))
    slices = ndimage.find_objects(labels)
    for i in ids:
        s = slices[i - 1]
        if s is None:
            continue
        pad = max(r_open, r_close, dil) + 2
        ys = slice(max(s[0].start - pad, 0), s[0].stop + pad)
        xs = slice(max(s[1].start - pad, 0), s[1].stop + pad)
        m = labels[ys, xs] == i
        if r_close:
            m = ndimage.binary_closing(m, _disk(r_close))
        if r_open:
            m = ndimage.binary_opening(m, _disk(r_open))
        if fill:
            m = ndimage.binary_fill_holes(m)
        if dil:
            m = ndimage.binary_dilation(m, _disk(dil))
        if largest and m.any():
            lab, n = ndimage.label(m, structure=np.ones((3, 3)))
            if n > 1:
                m = lab == (1 + int(np.argmax(ndimage.sum_labels(m, lab, np.arange(1, n + 1)))))
        a = int(m.sum())
        if not (amin <= a <= amax):
            continue
        if aspect > 0 and a > 2:
            yy, xx = np.nonzero(m)
            ev = np.linalg.eigvalsh(np.cov(np.vstack([xx, yy])) + 1e-6 * np.eye(2))
            if np.sqrt(ev[1] / ev[0]) > aspect:
                continue
        sub = out[ys, xs]
        sub[m & (sub == 0)] = i
    return out
