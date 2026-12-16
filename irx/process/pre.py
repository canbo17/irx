# Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
"""Pre-processing: a user-ordered chain of image filters applied before detection.

Every stage takes and returns float64 counts. Stages (``kind``):
- ``badpixel``  de-speckle: replace pixels far from their 3x3 median (> k robust sigmas)
- ``destripe``  column non-uniformity: subtract each column's high-pass median offset
- ``median``    median filter, odd size (impulse / speckle noise)
- ``gaussian``  Gaussian low-pass, sigma px (the paper's 3x3 Gaussian pre-filter ~ sigma 0.8)
- ``mean``      box filter
- ``bilateral`` edge-preserving smoothing (range sigma in counts)
- ``lowpass`` / ``highpass``  Butterworth in the frequency domain (cutoff in cycles/px, order)
- ``notch``     frequency notch on the horizontal-frequency axis: removes column stripes
- ``desmear``   Richardson-Lucy or Wiener deconvolution with the known or a Gaussian PSF
                (vendored psfEstimationTool code)
"""

from __future__ import annotations

from typing import Any

import numpy as np
from numpy.typing import NDArray
from scipy import ndimage

from irx.vendor.psfest.richardson_lucy import richardson_lucy
from irx.vendor.psfest.wiener import wiener

F64 = NDArray[np.float64]

STAGES = ("badpixel", "destripe", "median", "gaussian", "mean", "bilateral", "lowpass", "highpass",
          "notch", "desmear")


def robust_sigma(x: F64) -> float:
    """Noise std from the median absolute deviation of a high-pass (Laplacian-like) residual."""
    r = x - ndimage.median_filter(x, 3, mode="reflect")
    mad = float(np.median(np.abs(r - np.median(r))))
    return 1.4826 * mad / 0.8  # 3x3 median residual keeps ~0.8 of white noise std


def badpixel_mask(x: F64, k: float = 6.0) -> NDArray[np.bool_]:
    r = x - ndimage.median_filter(x, 3, mode="reflect")
    s = 1.4826 * float(np.median(np.abs(r))) + 1e-9
    return np.abs(r) > k * s


def badpixel(x: F64, k: float = 6.0, mask: NDArray[np.bool_] | None = None) -> F64:
    """Replace bad pixels by their 3x3 median. For sequences pass ``mask`` (found once on the
    temporal mean): deciding per frame makes pixels near the threshold flicker, which temporal
    filters then report as moving targets."""
    m = badpixel_mask(x, k) if mask is None else mask
    return np.where(m, ndimage.median_filter(x, 3, mode="reflect"), x)


def destripe(x: F64, size: int = 15) -> F64:
    hp = x - ndimage.uniform_filter1d(x, size, axis=1, mode="reflect")
    off = np.median(hp, axis=0, keepdims=True)
    return x - (off - np.median(off))


def bilateral(x: F64, sigma_s: float = 1.5, sigma_r: float = 20.0) -> F64:
    r = int(np.ceil(2 * sigma_s))
    acc = np.zeros_like(x)
    wsum = np.zeros_like(x)
    xp = np.pad(x, r, mode="reflect")
    h, w = x.shape
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            nb = xp[r + dy:r + dy + h, r + dx:r + dx + w]
            wt = np.exp(-(dx * dx + dy * dy) / (2 * sigma_s**2) - (nb - x) ** 2 / (2 * sigma_r**2))
            acc += wt * nb
            wsum += wt
    return acc / wsum


def _freq(h: int, w: int) -> tuple[F64, F64, F64]:
    fy = np.fft.fftfreq(h)[:, None]
    fx = np.fft.rfftfreq(w)[None, :]
    return fy, fx, np.sqrt(fx**2 + fy**2)


def butterworth(x: F64, cutoff: float, order: int, high: bool) -> F64:
    h, w = x.shape
    _, _, f = _freq(h, w)
    g = 1.0 / (1.0 + (f / max(cutoff, 1e-4)) ** (2 * order))
    if high:
        g = 1.0 - g
        g[0, 0] = 1.0  # keep the mean level so the image stays in counts
    return np.fft.irfft2(np.fft.rfft2(x) * g, s=(h, w))


def notch(x: F64, width: float = 0.004, keep_low: float = 0.02) -> F64:
    """Column stripes vary along x only: their energy sits on the fy = 0 axis. Suppress that
    axis except near DC (which holds real low-frequency scene content)."""
    h, w = x.shape
    fy, fx, _ = _freq(h, w)
    m = (np.abs(fy) <= width) & (np.abs(fx) > keep_low)
    return np.fft.irfft2(np.fft.rfft2(x) * np.where(m, 0.0, 1.0), s=(h, w))


def gaussian_kernel(sigma: float) -> F64:
    r = max(1, int(np.ceil(4 * sigma)))
    g = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k = np.outer(g, g)
    return k / k.sum()


def desmear(x: F64, kernel: F64, method: str = "rl", iterations: int = 30, nsr: float = 0.01,
            tv: float = 0.0) -> F64:
    """Deconvolve counts: shift to >= 0 (RL needs positive data), restore, shift back."""
    lo = float(x.min())
    y = (x - lo).astype(np.float32)
    scale = float(y.max()) or 1.0
    y /= scale
    if method == "wiener":
        r = wiener(y, kernel, nsr=nsr)
    else:
        r = richardson_lucy(y, kernel, iterations=iterations, accelerate=True, tv=tv).image
    return np.asarray(r, dtype=np.float64) * scale + lo


def apply(x: F64, stage: dict[str, Any], true_kernel: F64 | None,
          bad_mask: NDArray[np.bool_] | None = None) -> F64:
    k = stage.get("kind")
    p = stage
    if k == "badpixel":
        return badpixel(x, float(p.get("k", 6.0)), bad_mask)
    if k == "destripe":
        return destripe(x, int(p.get("size", 15)))
    if k == "median":
        return ndimage.median_filter(x, int(p.get("size", 3)) | 1, mode="reflect")
    if k == "gaussian":
        return ndimage.gaussian_filter(x, float(p.get("sigma", 0.8)), mode="reflect")
    if k == "mean":
        return ndimage.uniform_filter(x, int(p.get("size", 3)), mode="reflect")
    if k == "bilateral":
        return bilateral(x, float(p.get("sigma_s", 1.5)), float(p.get("sigma_r", 20.0)))
    if k == "lowpass":
        return butterworth(x, float(p.get("cutoff", 0.25)), int(p.get("order", 2)), False)
    if k == "highpass":
        return butterworth(x, float(p.get("cutoff", 0.02)), int(p.get("order", 2)), True)
    if k == "notch":
        return notch(x, float(p.get("width", 0.004)), float(p.get("keep_low", 0.02)))
    if k == "desmear":
        src = p.get("psf", "known")
        if src == "known" and true_kernel is not None:
            kern = true_kernel
        else:
            kern = gaussian_kernel(float(p.get("sigma", 0.8)))
        return desmear(x, kern, p.get("method", "rl"), int(p.get("iterations", 30)),
                       float(p.get("nsr", 0.01)), float(p.get("tv", 0.0)))
    raise ValueError(f"unknown pre-processing stage {k!r}")
