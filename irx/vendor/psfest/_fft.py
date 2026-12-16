# Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
"""Shared FFT plumbing for deconvolution: padding, OTF on the padded grid, circular conv.

float32, and all CPU cores for big grids: ~5x faster than float64 on one core; the
difference to float64 RL is far below the image noise (tests compare with skimage)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy import fft as sfft


@dataclass(frozen=True)
class Grid:
    """Padded working grid for one image size + kernel."""

    h: int
    w: int
    pad: int
    shape: tuple[int, int]  # padded, FFT-friendly
    otf: NDArray[np.complex64]  # rfft2 of the kernel, centred at (0, 0)
    otf_conj: NDArray[np.complex64]
    workers: int  # threads per FFT: all cores for big grids, 1 for small (threads cost more there)

    def conv(self, x: NDArray[np.float32]) -> NDArray[np.float32]:
        return sfft.irfft2(sfft.rfft2(x, workers=self.workers) * self.otf, self.shape,
                           workers=self.workers)

    def corr(self, x: NDArray[np.float32]) -> NDArray[np.float32]:
        """Correlation = convolution with the flipped kernel (the RL back-projection)."""
        return sfft.irfft2(sfft.rfft2(x, workers=self.workers) * self.otf_conj, self.shape,
                           workers=self.workers)

    def crop(self, x: NDArray[np.float32]) -> NDArray[np.float32]:
        return x[self.pad:self.pad + self.h, self.pad:self.pad + self.w]


def make_grid(h: int, w: int, kernel: ArrayLike, pad: int | None = None) -> Grid:
    """Grid for an ``h x w`` channel. ``pad`` defaults to the kernel half size (at least 8)."""
    k = np.asarray(kernel, dtype=np.float64)
    if k.ndim != 2 or k.shape[0] % 2 == 0 or k.shape[1] % 2 == 0:
        raise ValueError("kernel must be 2-D with odd sides")
    k = k / k.sum()
    p = max(8, max(k.shape) // 2) if pad is None else pad
    shape = (sfft.next_fast_len(h + 2 * p, real=True), sfft.next_fast_len(w + 2 * p, real=True))
    buf = np.zeros(shape)
    kh, kw = k.shape
    buf[:kh, :kw] = k
    buf = np.roll(buf, (-(kh // 2), -(kw // 2)), axis=(0, 1))  # kernel centre to (0, 0)
    otf = sfft.rfft2(buf).astype(np.complex64)
    workers = -1 if shape[0] * shape[1] >= 320 * 320 else 1
    return Grid(h, w, p, shape, otf, np.conj(otf), workers)


def pad_reflect(ch: ArrayLike, g: Grid) -> NDArray[np.float32]:
    """Mirror-pad one channel onto the padded grid (extra FFT rows/cols mirror too)."""
    a = np.asarray(ch, dtype=np.float32)
    bottom = g.shape[0] - g.h - g.pad
    right = g.shape[1] - g.w - g.pad
    return np.pad(a, ((g.pad, bottom), (g.pad, right)), mode="symmetric")
