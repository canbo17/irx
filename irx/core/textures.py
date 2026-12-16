# Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
"""Procedural textures for IR backgrounds: fractal (1/f^beta) noise by spectral synthesis."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

F64 = NDArray[np.float64]


def fbm(h: int, w: int, beta: float, rng: np.random.Generator, aniso: float = 1.0) -> F64:
    """Zero-mean, unit-std fractal noise with power spectrum ~ 1/f^beta.

    ``aniso`` > 1 stretches the texture horizontally (sea waves, cloud banks, strata).
    beta ~ 2 gives smooth clouds, ~ 3 very smooth terrain, ~ 1 fine grain.
    """
    ky = np.fft.fftfreq(h)[:, None]
    kx = np.fft.rfftfreq(w)[None, :]
    f = np.sqrt((kx * aniso) ** 2 + ky**2)  # kx weighted up: power falls faster along x = longer features in x
    f[0, 0] = 1.0
    amp = f ** (-beta / 2.0)
    amp[0, 0] = 0.0
    spec = amp * (rng.standard_normal(amp.shape) + 1j * rng.standard_normal(amp.shape))
    out = np.fft.irfft2(spec, s=(h, w))
    s = out.std()
    return out / s if s > 0 else out


def fbm1d(n: int, beta: float, rng: np.random.Generator) -> F64:
    """1-D fractal profile (ridge lines, skylines)."""
    k = np.fft.rfftfreq(n)
    k[0] = 1.0
    amp = k ** (-beta / 2.0)
    amp[0] = 0.0
    out = np.fft.irfft(amp * (rng.standard_normal(k.size) + 1j * rng.standard_normal(k.size)), n)
    s = out.std()
    return out / s if s > 0 else out


def smoothstep(x: F64, lo: float, hi: float) -> F64:
    t = np.clip((x - lo) / max(hi - lo, 1e-9), 0.0, 1.0)
    return t * t * (3 - 2 * t)
