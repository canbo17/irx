# Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
"""Wiener deconvolution: instant baseline (skills.md 4.1). NumPy + SciPy only."""

from __future__ import annotations

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy import fft as sfft

from irx.vendor.psfest._fft import make_grid, pad_reflect


def wiener(img: ArrayLike, kernel: ArrayLike, nsr: float = 1e-3) -> NDArray[np.float32]:
    """``X = conj(H) Y / (|H|^2 + nsr)`` per channel, mirror padding, result clipped to [0, 1].

    ``nsr``: noise-to-signal power ratio. Small = sharper but noisier; large = smoother.
    """
    if nsr < 0:
        raise ValueError("nsr must be >= 0")
    a = np.asarray(img, dtype=np.float64)
    squeeze = a.ndim == 2
    if squeeze:
        a = a[:, :, None]
    g = make_grid(a.shape[0], a.shape[1], kernel)
    filt = np.conj(g.otf) / (np.abs(g.otf) ** 2 + nsr)
    out = np.empty(a.shape, dtype=np.float32)
    for c in range(a.shape[2]):
        y = pad_reflect(a[:, :, c], g)
        out[:, :, c] = g.crop(sfft.irfft2(sfft.rfft2(y, workers=g.workers) * filt, g.shape,
                                          workers=g.workers))
    out = np.clip(out, 0.0, 1.0)
    return out[:, :, 0] if squeeze else out
