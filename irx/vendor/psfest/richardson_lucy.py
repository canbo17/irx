# Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
"""Richardson-Lucy deconvolution (Richardson 1972, Lucy 1974), with options (skills.md 4.1).

    x_{k+1} = x_k * ( K^T ( y / (K x_k) ) )        K = convolution with the PSF

Options:
- ``accelerate``: Biggs & Andrews (1997) vector extrapolation between iterations; reaches the
  same quality in far fewer iterations.
- ``tv``: total-variation regularisation (Dey et al. 2006): divide the update by
  ``1 - tv * div(grad x / |grad x|)``; suppresses noise growth at high iteration counts.
- mirror padding by the kernel half size, cropped afterwards (the paper pads each patch by 10 px).

The OTF is computed once per PSF; every step is two real FFT pairs per channel.
NumPy + SciPy only.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np
from numpy.typing import ArrayLike, NDArray

from irx.vendor.psfest._fft import Grid, make_grid, pad_reflect

EPS = 1e-12

# called after each iteration with (k, n_iter, current estimate (H, W, C) in [0, inf)); may raise
Callback = Callable[[int, int, NDArray[np.float32]], None]


@dataclass
class RLResult:
    image: NDArray[np.float32]
    iterations: int
    snapshots: dict[int, NDArray[np.float32]] = field(default_factory=dict)


def _tv_term(x: NDArray[np.float32], tv: float) -> NDArray[np.float32]:
    """``1 - tv * div(grad x / |grad x|)`` with forward/backward differences."""
    gx = np.diff(x, axis=1, append=x[:, -1:])
    gy = np.diff(x, axis=0, append=x[-1:, :])
    norm = np.sqrt(gx * gx + gy * gy) + 1e-8
    nx, ny = gx / norm, gy / norm
    div = (np.diff(nx, axis=1, prepend=0.0 * nx[:, :1])
           + np.diff(ny, axis=0, prepend=0.0 * ny[:1, :]))
    return np.maximum(1.0 - tv * div, 0.1)  # keep the divisor positive


F32 = NDArray[np.float32]


def _step(x: F32, y: F32, g: Grid, tv: float) -> F32:
    est = g.conv(x)
    corr = g.corr((y / np.maximum(est, np.float32(EPS))).astype(np.float32, copy=False))
    new = x * corr
    if tv > 0:
        new = new / _tv_term(x, tv)
    return np.maximum(new, 0.0)


def snapshot_schedule(n_iter: int, count: int = 24) -> list[int]:
    """Iterations kept for scrubbing: each one up to 10, then about geometric, plus the last."""
    s = set(range(1, min(n_iter, 10) + 1))
    if n_iter > 10:
        s |= {round(float(v)) for v in np.geomspace(10, n_iter, max(count - 10, 2))}
    s.add(n_iter)
    return sorted(s)


def richardson_lucy(img: ArrayLike, kernel: ArrayLike, iterations: int = 30, *,
                    accelerate: bool = True, tv: float = 0.0, keep: list[int] | None = None,
                    callback: Callback | None = None) -> RLResult:
    """Deconvolve ``img`` (``(H, W)`` or ``(H, W, C)``, linear, >= 0) by ``kernel``.

    ``keep``: iterations whose estimate is stored in ``snapshots`` (cropped, float32).
    ``callback(k, iterations, x)`` runs after each iteration with the cropped estimate.
    """
    if iterations < 1:
        raise ValueError("iterations must be >= 1")
    if tv < 0:
        raise ValueError("tv must be >= 0")
    a = np.asarray(img, dtype=np.float32)
    squeeze = a.ndim == 2
    if squeeze:
        a = a[:, :, None]
    h, w, nc = a.shape
    g = make_grid(h, w, kernel)
    ys = [np.maximum(pad_reflect(a[:, :, c], g), 0.0) for c in range(nc)]
    xs = [np.full_like(y, max(float(y.mean()), EPS)) for y in ys]  # flat start
    prev: list[NDArray[np.float32] | None] = [None] * nc
    g1: list[NDArray[np.float32] | None] = [None] * nc
    g2: list[NDArray[np.float32] | None] = [None] * nc
    keep_set = set(keep or [])
    snaps: dict[int, NDArray[np.float32]] = {}

    def cropped() -> NDArray[np.float32]:
        return np.stack([g.crop(x) for x in xs], axis=-1)

    for k in range(1, iterations + 1):
        for c in range(nc):
            x = xs[c]
            yk = x
            gp, gpp, xp = g1[c], g2[c], prev[c]
            if accelerate and gp is not None and gpp is not None and xp is not None:
                alpha = float(np.sum(gp * gpp) / (np.sum(gpp * gpp) + EPS))
                alpha = min(max(alpha, 0.0), 1.0)
                yk = np.maximum(x + alpha * (x - xp), 0.0)
            new = _step(yk, ys[c], g, tv)
            g2[c], g1[c] = gp, new - yk
            prev[c], xs[c] = x, new
        if k in keep_set or callback is not None:
            cur = cropped()
            if k in keep_set:
                snaps[k] = np.clip(cur, 0.0, 1.0).astype(np.float32)
            if callback is not None:
                callback(k, iterations, cur)
    out = np.clip(cropped(), 0.0, 1.0).astype(np.float32)
    if squeeze:
        out = out[:, :, 0]
        snaps = {k: v[:, :, 0] for k, v in snaps.items()}
    return RLResult(out, iterations, snaps)
