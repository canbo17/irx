# Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
"""Image quality metrics: PSNR, SSIM, NCC (paper Eq. 5). NumPy + SciPy only.

Images are linear-light float arrays in [0, 1], ``(H, W)`` or ``(H, W, C)``; colour metrics are
the mean over channels.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import ArrayLike
from scipy.ndimage import gaussian_filter


def _pair(a: ArrayLike, b: ArrayLike) -> tuple[np.ndarray, np.ndarray]:
    x = np.asarray(a, dtype=np.float64)
    y = np.asarray(b, dtype=np.float64)
    if x.shape != y.shape:
        raise ValueError(f"shapes differ: {x.shape} vs {y.shape}")
    return x, y


def psnr(a: ArrayLike, ref: ArrayLike, data_range: float = 1.0) -> float:
    """Peak signal-to-noise ratio in dB (higher is better)."""
    x, y = _pair(a, ref)
    mse = float(np.mean((x - y) ** 2))
    return float("inf") if mse == 0 else 10 * np.log10(data_range**2 / mse)


def ncc(a: ArrayLike, ref: ArrayLike) -> float:
    """Normalised cross-correlation in [-1, 1] (paper Eq. 5 without the -100 factor)."""
    x, y = _pair(a, ref)
    x = x - x.mean()
    y = y - y.mean()
    d = np.sqrt(np.sum(x * x) * np.sum(y * y))
    return 0.0 if d == 0 else float(np.sum(x * y) / d)


def ssim(a: ArrayLike, ref: ArrayLike, data_range: float = 1.0, sigma: float = 1.5) -> float:
    """Structural similarity (Wang et al. 2004) with a Gaussian window, mean over the image."""
    x, y = _pair(a, ref)
    if x.ndim == 3:
        per = [ssim(x[..., c], y[..., c], data_range, sigma) for c in range(x.shape[2])]
        return float(np.mean(per))
    c1, c2 = (0.01 * data_range) ** 2, (0.03 * data_range) ** 2
    trunc = 3.5  # matches skimage's gaussian_weights window (truncate=3.5)

    def f(v: np.ndarray) -> np.ndarray:
        return gaussian_filter(v, sigma, truncate=trunc)

    mx, my = f(x), f(y)
    n = (2 * int(trunc * sigma + 0.5) + 1) ** 2
    cov = n / (n - 1)  # sample covariance, as skimage
    vx = cov * (f(x * x) - mx * mx)
    vy = cov * (f(y * y) - my * my)
    vxy = cov * (f(x * y) - mx * my)
    s = ((2 * mx * my + c1) * (2 * vxy + c2)) / ((mx * mx + my * my + c1) * (vx + vy + c2))
    pad = (int(trunc * sigma + 0.5) * 2 + 1) // 2  # skimage crops the window border
    return float(s[pad:-pad, pad:-pad].mean())


def all_metrics(a: ArrayLike, ref: ArrayLike) -> dict[str, float]:
    return {"psnr": psnr(a, ref), "ssim": ssim(a, ref), "ncc": ncc(a, ref)}
