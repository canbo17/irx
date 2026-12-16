# Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
"""Grouping detected pixels into objects: 8-connected components (the paper's 8-NN clustering)."""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np
from numpy.typing import NDArray
from scipy import ndimage

F64 = NDArray[np.float64]


@dataclass
class Detection:
    id: int
    x: float  # score-weighted centroid
    y: float
    area: int
    bbox: tuple[int, int, int, int]  # x0, y0, x1, y1 inclusive
    peak: float  # peak score
    px: int  # peak position
    py: int

    def dict(self) -> dict[str, object]:
        return asdict(self)


def components(binary: NDArray[np.bool_], score: F64, min_area: int = 1, max_area: int = 10**9,
               max_count: int = 250) -> tuple[list[Detection], NDArray[np.int32]]:
    lab, n = ndimage.label(binary, structure=np.ones((3, 3)))
    if n == 0:
        return [], lab
    idx = np.arange(1, n + 1)
    area = ndimage.sum_labels(np.ones_like(score), lab, idx)
    w = np.maximum(score - float(np.median(score)), 0) + 1e-9
    sw = ndimage.sum_labels(w, lab, idx)
    yy, xx = np.indices(score.shape)
    cy = ndimage.sum_labels(w * yy, lab, idx) / sw
    cx = ndimage.sum_labels(w * xx, lab, idx) / sw
    peak = ndimage.maximum(score, lab, idx)
    ppos = ndimage.maximum_position(score, lab, idx)
    sl = ndimage.find_objects(lab)
    dets: list[Detection] = []
    for i in range(n):
        if not (min_area <= area[i] <= max_area):
            continue
        s = sl[i]
        assert s is not None
        dets.append(Detection(0, float(cx[i]), float(cy[i]), int(area[i]),
                              (s[1].start, s[0].start, s[1].stop - 1, s[0].stop - 1),
                              float(peak[i]), int(ppos[i][1]), int(ppos[i][0])))
    dets.sort(key=lambda d: -d.peak)
    dets = dets[:max_count]
    remap = np.zeros(n + 1, np.int32)
    for j, d in enumerate(dets, start=1):
        remap[lab[d.py, d.px]] = j
        d.id = j
    return dets, remap[lab]
