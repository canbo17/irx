# Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
"""Sensor degradation: optics PSF, motion smear / jitter, detector noise, ADC.

Input: radiance frames from :mod:`irx.core.scene`. Output: digital counts (float32 holding
integers 0 .. 2^bits - 1), plus the noise-free blurred frames for scoring the restoration steps.

Optics PSF options:
- ``gaussian``: Gaussian of sigma px, the paper's PVF model (Kim et al. 2014, Eq. 5 and text).
- ``zernike``: diffraction-limited pupil with Zernike aberrations, computed by the vendored
  psfEstimationTool code (``irx.vendor.psfest``) at the sensor's sampling Q = lambda F# / pitch.
- ``none``.
Smear (``motion``): linear motion blur of a given length / angle (platform motion during the
integration time), plus per-frame line-of-sight jitter (random sub-pixel shifts).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

import numpy as np
from numpy.typing import NDArray
from scipy import ndimage

from irx.core.radiometry import Sensor
from irx.vendor.psfest import smear as psmear

F32 = NDArray[np.float32]
F64 = NDArray[np.float64]


@dataclass
class DegradeConfig:
    psf: str = "gaussian"  # gaussian | zernike | none
    sigma_px: float = 0.7
    zernike: tuple[float, ...] = (0.0, 0.0, 0.0, 0.15, 0.05, -0.03, 0.04, -0.02)  # Noll 1-8, waves
    motion_px: float = 0.0
    motion_deg: float = 0.0
    jitter_px: float = 0.0
    netd_mk: float = 50.0
    fpn_gain_pct: float = 0.5
    fpn_offset_k: float = 0.15
    column_k: float = 0.05
    bad_pixel_pct: float = 0.02
    bits: int = 14
    seed: int = 7

    @staticmethod
    def from_dict(d: dict[str, Any]) -> DegradeConfig:
        known = {k: v for k, v in d.items() if k in DegradeConfig.__dataclass_fields__}
        if "zernike" in known:
            known["zernike"] = tuple(float(v) for v in known["zernike"])
        c = DegradeConfig(**known)
        if c.psf not in ("gaussian", "zernike", "none"):
            raise ValueError(f"unknown psf {c.psf!r}")
        if not 8 <= c.bits <= 16:
            raise ValueError("ADC bits must be 8-16")
        return c


@lru_cache(maxsize=16)
def _zernike_kernel(coeffs: tuple[float, ...], q: float) -> F64:
    spec = psmear.OpticsSpec(coeffs=coeffs, scheme="noll", d_px=64, q=q)
    return psmear.kernel(psmear.compute(spec), energy=0.99, max_size=31)


def motion_kernel(length_px: float, angle_deg: float) -> F64:
    """Normalised line kernel (box along the motion direction, anti-aliased)."""
    if length_px < 0.5:
        return np.ones((1, 1))
    half = math.ceil(length_px / 2) + 1
    n = 2 * half + 1
    ss = 8
    g = (np.arange(n * ss) + 0.5) / ss - half - 0.5
    gy, gx = np.meshgrid(g, g, indexing="ij")
    a = math.radians(angle_deg)
    along = gx * math.cos(a) - gy * math.sin(a)
    across = gx * math.sin(a) + gy * math.cos(a)
    m = (np.abs(along) <= length_px / 2) & (np.abs(across) <= 0.5)
    k = m.reshape(n, ss, n, ss).mean(axis=(1, 3))
    return k / k.sum()


def psf_kernel(cfg: DegradeConfig, sensor: Sensor) -> F64:
    """Total blur kernel = optics PSF (*) motion smear (jitter is applied per frame)."""
    if cfg.psf == "gaussian" and cfg.sigma_px > 0.05:
        r = math.ceil(4 * cfg.sigma_px)
        x = np.arange(-r, r + 1)
        g = np.exp(-0.5 * (x / cfg.sigma_px) ** 2)
        k = np.outer(g, g)
    elif cfg.psf == "zernike":
        k = _zernike_kernel(cfg.zernike, round(sensor.q, 3))
    else:
        k = np.ones((1, 1))
    mk = motion_kernel(cfg.motion_px, cfg.motion_deg)
    if mk.size > 1:
        from scipy.signal import fftconvolve
        k = fftconvolve(k, mk)
    k = np.maximum(k, 0)
    return k / k.sum()


@dataclass
class Degraded:
    counts: F32  # (n, H, W) what the camera delivers
    blurred: F32  # (n, H, W) counts after optics / smear, before noise (noise-free reference)
    ideal: F32  # (n, H, W) counts of the perfect sensor (no blur, no noise)
    kernel: F64
    noise_counts: float  # temporal noise std [counts]
    bad_pixels: NDArray[np.bool_]


def degrade(radiance: F32, sensor: Sensor, cfg: DegradeConfig) -> Degraded:
    from scipy.signal import fftconvolve

    rng = np.random.default_rng(cfg.seed)
    n, h, w = radiance.shape
    sensor.bits = cfg.bits
    sensor.full = 2**cfg.bits - 1
    sensor.mid = 0.45 * sensor.full
    k = psf_kernel(cfg, sensor)
    ideal = sensor.to_counts(radiance).astype(np.float32)
    blurred = np.empty_like(ideal)
    ph, pw = k.shape[0] // 2, k.shape[1] // 2
    for i in range(n):
        f = radiance[i].astype(np.float64)
        if cfg.jitter_px > 0:
            f = ndimage.shift(f, rng.normal(0, cfg.jitter_px, 2), order=1, mode="nearest")
        if k.size > 1:
            fp = np.pad(f, ((ph, ph), (pw, pw)), mode="reflect")
            f = fftconvolve(fp, k, mode="valid")
        blurred[i] = sensor.to_counts(f)
    cpk = sensor.counts_per_k
    sigma = cfg.netd_mk / 1000.0 * cpk
    gain = 1.0 + rng.normal(0, cfg.fpn_gain_pct / 100.0, (h, w))
    offset = rng.normal(0, cfg.fpn_offset_k * cpk, (h, w)) + rng.normal(0, cfg.column_k * cpk, (1, w))
    bad = rng.random((h, w)) < cfg.bad_pixel_pct / 100.0
    hot = rng.random((h, w)) < 0.5
    out = np.empty_like(blurred)
    for i in range(n):
        y = (blurred[i] - sensor.mid) * gain + sensor.mid + offset + rng.normal(0, sigma, (h, w))
        y = np.where(bad, np.where(hot, sensor.full, 0.0), y)
        out[i] = np.clip(np.round(y), 0, sensor.full)
    return Degraded(out.astype(np.float32), blurred, ideal, k, float(sigma), bad)
