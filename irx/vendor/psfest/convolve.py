# Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
"""FFT convolution with a chosen boundary, and the noise model (skills.md Section 3.4).

Boundary modes decide what lies beyond the image edge, and so the edge artefacts:
``reflect`` mirrors the image (default, fewest artefacts), ``wrap`` treats it as periodic,
``zero`` pads with black (dark halos at the edges).

NumPy + SciPy only.
"""

from __future__ import annotations

from typing import Literal

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy import fft as sfft

Boundary = Literal["reflect", "wrap", "zero"]
BOUNDARIES: tuple[Boundary, ...] = ("reflect", "wrap", "zero")
_PAD_MODE = {"reflect": "symmetric", "wrap": "wrap", "zero": "constant"}

Array = NDArray[np.float32]


def convolve(img: ArrayLike, kernel: ArrayLike, boundary: Boundary = "reflect") -> Array:
    """Convolve every channel of ``img`` (``(H, W)`` or ``(H, W, C)``) with an odd-sized kernel.

    Output has the input's shape; the kernel centre is ``(kh // 2, kw // 2)``.
    """
    if boundary not in BOUNDARIES:
        raise ValueError(f"boundary must be one of {BOUNDARIES}")
    a = np.asarray(img, dtype=np.float32)
    k = np.asarray(kernel, dtype=np.float64)
    if k.ndim != 2 or k.shape[0] % 2 == 0 or k.shape[1] % 2 == 0:
        raise ValueError("kernel must be 2-D with odd sides")
    squeeze = a.ndim == 2
    if squeeze:
        a = a[:, :, None]
    h, w, _ = a.shape
    ph, pw = k.shape[0] // 2, k.shape[1] // 2
    padded = np.pad(a, ((ph, ph), (pw, pw), (0, 0)), mode=_PAD_MODE[boundary])  # type: ignore[call-overload]
    sh = (padded.shape[0] + k.shape[0] - 1, padded.shape[1] + k.shape[1] - 1)
    fsh = (sfft.next_fast_len(sh[0], real=True), sfft.next_fast_len(sh[1], real=True))
    kf = sfft.rfft2(k, fsh)
    out = np.empty_like(a)
    for c in range(a.shape[2]):
        full = sfft.irfft2(sfft.rfft2(padded[:, :, c], fsh) * kf, fsh)
        # full linear convolution; the image pixel (0, 0) sits at padded (ph, pw) -> full (2ph, 2pw)
        out[:, :, c] = full[2 * ph:2 * ph + h, 2 * pw:2 * pw + w]
    return out[:, :, 0] if squeeze else out


def add_noise(img: ArrayLike, photons: float | None = None, read_noise: float = 0.0,
              bits: int | None = None, seed: int = 0) -> Array:
    """Sensor noise on a linear image in [0, 1].

    ``photons``: photo-electrons at full white (shot noise, Poisson); ``None`` = no shot noise.
    ``read_noise``: Gaussian read noise in electrons (needs ``photons``).
    ``bits``: quantise to ``2**bits`` levels after noise. Seeded: same seed, same noise.
    """
    a = np.clip(np.asarray(img, dtype=np.float64), 0.0, 1.0)
    rng = np.random.default_rng(seed)
    if photons is not None:
        if photons <= 0:
            raise ValueError("photons must be > 0")
        e = rng.poisson(a * photons).astype(np.float64)
        if read_noise > 0:
            e += rng.normal(0.0, read_noise, a.shape)
        a = e / photons
    elif read_noise > 0:
        raise ValueError("read noise is given in electrons and needs a photon count")
    a = np.clip(a, 0.0, 1.0)
    if bits is not None:
        levels = 2**bits - 1
        a = np.round(a * levels) / levels
    return a.astype(np.float32)
