# Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
"""The smearing pipeline in one place: coefficients -> wavefront -> pupil -> PSF -> image.

Used by the API (live controls) and the CLI. Pure NumPy + SciPy.
"""

from __future__ import annotations

import base64
from dataclasses import dataclass, field, replace
from functools import lru_cache

import numpy as np
from numpy.typing import NDArray

from irx.vendor.psfest import optics, zernike
from irx.vendor.psfest.convolve import Boundary, add_noise, convolve
from irx.vendor.psfest.optics import ApertureKind
from irx.vendor.psfest.zernike import Scheme

F64 = NDArray[np.float64]


@dataclass(frozen=True)
class OpticsSpec:
    """Everything that fixes the PSF. Coefficients in waves, scheme order."""

    coeffs: tuple[float, ...]
    scheme: Scheme = "noll"
    d_px: int = 128
    q: float = 3.0  # PSF samples per lambda F#
    aperture: ApertureKind = "circular"
    obscuration: float = 0.0
    gaussian_sigma: float = 0.5
    rotation_deg: float = 0.0
    vanes: int = 0
    vane_width: float = 0.02
    paint: str | None = None  # base64 uint8 d_px x d_px override map (0 keep, 1 block, 2 open)


@lru_cache(maxsize=16)
def _amplitude(d_px: int, kind: ApertureKind, obscuration: float, gaussian_sigma: float,
               rotation_deg: float, vanes: int, vane_width: float, paint: str | None) -> F64:
    pm: NDArray[np.uint8] | None = None
    if paint:
        raw = np.frombuffer(base64.b64decode(paint), dtype=np.uint8)
        if raw.size != d_px * d_px:
            raise ValueError(f"paint map has {raw.size} values, expected {d_px * d_px}")
        pm = raw.reshape(d_px, d_px)
    a = optics.aperture(d_px, kind, obscuration, gaussian_sigma, rotation_deg, vanes, vane_width,
                        pm)
    if not np.any(a > 0):
        raise ValueError("the aperture lets no light through")
    a.setflags(write=False)
    return a


def amplitude(spec: OpticsSpec) -> F64:
    """Aperture amplitude ``A`` for ``spec`` (cached, read-only)."""
    return _amplitude(spec.d_px, spec.aperture, spec.obscuration, spec.gaussian_sigma,
                      spec.rotation_deg, spec.vanes, spec.vane_width, spec.paint)


@dataclass
class OpticsResult:
    spec: OpticsSpec
    amp: F64
    wavefront: F64  # waves
    pupil: NDArray[np.complex128]
    psf: F64  # full grid (direct) or binned grid (q < 2), centre at size // 2
    psf_dl: F64  # same aperture and sampling, no aberration
    q_used: float
    supersample: int
    stats: dict[str, float] = field(default_factory=dict)


@lru_cache(maxsize=8)
def _psf_dl(spec: OpticsSpec) -> F64:
    amp = amplitude(spec)
    p, _, _ = optics.psf_at_q(optics.pupil(np.zeros_like(amp), amp), spec.q)
    p.setflags(write=False)
    return p


def compute(spec: OpticsSpec) -> OpticsResult:
    amp = amplitude(spec)
    w = zernike.wavefront(np.asarray(spec.coeffs, dtype=np.float64), spec.scheme, spec.d_px)
    w = np.where(amp > 0, w, 0.0)
    pup = optics.pupil(w, amp)
    p, q_used, ss = optics.psf_at_q(pup, spec.q)
    ref = _psf_dl(replace(spec, coeffs=(0.0,), scheme="noll"))
    ws = optics.wavefront_stats(w, amp)
    stats = {"rms": ws.rms, "pv": ws.pv, "strehl": optics.strehl(p, ref)}
    return OpticsResult(spec, amp, w, pup, p, ref, q_used, ss, stats)


def kernel(res: OpticsResult, energy: float = 0.995, max_size: int = 255) -> F64:
    """Convolution kernel: the PSF cropped to ``energy`` (capped), renormalised."""
    return optics.kernel(res.psf, energy, max_size)


def smear(img: NDArray[np.float32], k: F64, boundary: Boundary = "reflect",
          photons: float | None = None, read_noise: float = 0.0, bits: int | None = None,
          seed: int = 0) -> NDArray[np.float32]:
    """Blur a linear image with kernel ``k`` and add sensor noise."""
    out = convolve(img, k, boundary)
    if photons is None and read_noise == 0 and bits is None:
        return np.clip(out, 0.0, 1.0).astype(np.float32)
    return add_noise(out, photons, read_noise, bits, seed)
