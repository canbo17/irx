# Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
"""Aperture, pupil function, PSF, OTF/MTF and the numbers derived from them.

Pipeline (Zabic et al. 2025, Eq. 1-4; skills.md Section 3.2-3.3)::

    W  = sum_j c_j Z_j                     wavefront, waves          (zernike.wavefront)
    P  = A * exp(-i 2 pi W)                pupil function            (pupil)
    PSF = |DFT(zero-pad(P, N))|^2 / sum    point spread function     (psf)

Sampling: the pupil has ``d_px`` samples across its diameter and is zero-padded to ``N x N``;
``Q = N / d_px`` is the number of PSF samples per ``lambda * F#``, so the PSF sample spacing is
``lambda F# / Q`` and ``Q >= 2`` is Nyquist. Physically ``Q = lambda F# / pixel_pitch``
(:func:`q_from_physical`); below 2 the PSF is computed on a finer grid and binned to the pixel
(:func:`psf_at_q`).

Orientation: the PSF centre (optical axis) is at index ``N // 2`` in both axes. The DFT is the
inverse transform, chosen so that a positive x tilt moves the PSF towards +x (higher column) and a
positive y tilt moves it up (lower row); a forward DFT gives the same PSF rotated by 180 degrees.

Pure NumPy (skills.md Section 6): runs in Pyodide.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import ceil
from typing import Literal

import numpy as np
from numpy.typing import ArrayLike, NDArray

from irx.vendor.psfest.zernike import unit_disk_grid

ApertureKind = Literal["circular", "annular", "gaussian", "hexagon", "square"]

Array = NDArray[np.float64]


# ---------------------------------------------------------------------------------- aperture
def aperture(d_px: int, kind: ApertureKind = "circular", obscuration: float = 0.0,
             gaussian_sigma: float = 0.5, rotation_deg: float = 0.0, vanes: int = 0,
             vane_width: float = 0.02, paint: NDArray[np.uint8] | None = None) -> Array:
    """Amplitude transmission ``A`` on the pupil grid (paper Eq. 3 is the circular case).

    Shapes (all inside the unit disk, where the Zernike modes live):
    ``circular``; ``annular``: central obstruction of radius ``obscuration`` (fraction of the
    pupil radius; the modes are then no longer orthogonal); ``gaussian``: apodised by
    ``exp(-rho^2 / (2 sigma^2))``, ``sigma`` in pupil radii; ``hexagon`` / ``square``: inscribed in
    the disk, turned by ``rotation_deg``.
    Add-ons: ``vanes`` radial spider vanes of full width ``vane_width`` (fraction of the diameter),
    starting at ``rotation_deg``; ``paint``: a ``d_px x d_px`` override map (0 = keep, 1 = block,
    2 = open), from the hand-painting tool.
    """
    x, y, rho, _ = unit_disk_grid(d_px)
    inside = rho <= 1.0
    rot = np.deg2rad(rotation_deg)
    if kind == "circular":
        a = inside.astype(np.float64)
    elif kind == "annular":
        if not 0.0 <= obscuration < 1.0:
            raise ValueError("obscuration must be in [0, 1)")
        a = (inside & (rho >= obscuration)).astype(np.float64)
    elif kind == "gaussian":
        if gaussian_sigma <= 0:
            raise ValueError("gaussian_sigma must be > 0")
        a = np.where(inside, np.exp(-(rho**2) / (2 * gaussian_sigma**2)), 0.0)
    elif kind == "hexagon":
        ok = inside.copy()
        for k in range(3):  # apothem sqrt(3)/2: corners touch the unit circle
            t = rot + k * np.pi / 3
            ok &= np.abs(x * np.cos(t) + y * np.sin(t)) <= np.sqrt(3) / 2
        a = ok.astype(np.float64)
    elif kind == "square":
        xr, yr = x * np.cos(rot) + y * np.sin(rot), -x * np.sin(rot) + y * np.cos(rot)
        h = 1 / np.sqrt(2)
        a = (inside & (np.abs(xr) <= h) & (np.abs(yr) <= h)).astype(np.float64)
    else:
        raise ValueError(f"unknown aperture kind {kind!r}")
    if vanes:
        if not 0 < vane_width < 1:
            raise ValueError("vane_width must be in (0, 1)")
        for k in range(vanes):
            t = rot + k * 2 * np.pi / vanes
            along = x * np.cos(t) + y * np.sin(t)
            across = -x * np.sin(t) + y * np.cos(t)
            a[(along > 0) & (np.abs(across) <= vane_width)] = 0.0
    if paint is not None:
        if paint.shape != a.shape:
            raise ValueError(f"paint map must be {d_px} x {d_px}")
        a[paint == 1] = 0.0
        a[(paint == 2) & inside] = 1.0
    return a


# ---------------------------------------------------------------------------------- pupil / PSF
def pupil(w_waves: ArrayLike, amp: ArrayLike) -> NDArray[np.complex128]:
    """Pupil function ``A * exp(-i 2 pi W)``, ``W`` in waves (the paper writes ``exp(-iW)``, W in
    radians: the same thing)."""
    w = np.asarray(w_waves, dtype=np.float64)
    a = np.asarray(amp, dtype=np.float64)
    if w.shape != a.shape:
        raise ValueError(f"wavefront {w.shape} and aperture {a.shape} differ in shape")
    return (a * np.exp(-2j * np.pi * w)).astype(np.complex128)


def fft_size(q: float, d_px: int) -> int:
    """Padded size ``N = round(q * d_px)`` (at least ``d_px``)."""
    if q < 1:
        raise ValueError(f"direct PSF needs q >= 1 (got {q}); use psf_at_q for coarser sampling")
    return max(round(q * d_px), d_px)


def effective_q(q: float, d_px: int) -> float:
    """The sampling actually used after rounding ``N`` to an integer."""
    return fft_size(q, d_px) / d_px


def psf(p: ArrayLike, q: float) -> Array:
    """Full ``N x N`` PSF of pupil ``p`` (``d_px x d_px``) at ``q`` samples per lambda F#.

    Normalised to sum 1; centre at ``N // 2``. ``N = round(q * d_px)``: see :func:`effective_q`.
    """
    pa = np.asarray(p, dtype=np.complex128)
    d = pa.shape[0]
    if pa.ndim != 2 or pa.shape[1] != d:
        raise ValueError("pupil must be square")
    n = fft_size(q, d)
    buf = np.zeros((n, n), dtype=np.complex128)
    o = n // 2 - d // 2  # pupil centre near n // 2; a shift of the pupil does not change |DFT|^2
    buf[o:o + d, o:o + d] = pa
    field = np.fft.fftshift(np.fft.ifft2(np.fft.ifftshift(buf)))
    out = field.real**2 + field.imag**2
    s = out.sum()
    if s <= 0:
        raise ValueError("pupil transmits no light")
    return out / s


def psf_at_q(p: ArrayLike, q: float) -> tuple[Array, float, int]:
    """PSF at any sampling ``q > 0``; returns ``(psf, q_used, supersample)``.

    ``q >= 2``: direct. ``q < 2``: computed at ``q * s`` with the smallest integer ``s`` making
    that >= 2, then summed over ``s x s`` blocks (pixel integration). For even ``s`` the binned
    centre sits half a fine sample off the axis. The result is cropped to an odd size, centre at
    ``size // 2``, and normalised to sum 1.
    """
    if q <= 0:
        raise ValueError("q must be > 0")
    if q >= 2:
        full = psf(p, q)
        return full, effective_q(q, np.asarray(p).shape[0]), 1
    s = ceil(2.0 / q)
    fine = psf(p, q * s)
    n = fine.shape[0]
    k = n // s
    k -= 1 - k % 2  # odd number of coarse pixels
    start = n // 2 - (k // 2) * s - s // 2
    if start < 0:
        k -= 2
        start += s
    blk = fine[start:start + k * s, start:start + k * s]
    coarse = blk.reshape(k, s, k, s).sum(axis=(1, 3))
    d = np.asarray(p).shape[0]
    return coarse / coarse.sum(), n / d / s, s


def crop(img: ArrayLike, size: int) -> Array:
    """Centred odd ``size x size`` crop around index ``N // 2`` (the optical axis)."""
    a = np.asarray(img, dtype=np.float64)
    if size % 2 == 0 or size < 1:
        raise ValueError("crop size must be odd and >= 1")
    n = a.shape[0]
    size = min(size, n - (1 - n % 2))  # largest odd size that fits around n // 2
    h = size // 2
    c = n // 2
    return a[c - h:c + h + 1, c - h:c + h + 1]


def energy_size(p: ArrayLike, fraction: float = 0.995, max_size: int | None = None) -> int:
    """Smallest odd square size around the axis holding ``fraction`` of the PSF energy.

    ``max_size`` caps it (kernel cost grows with its area).
    """
    a = np.asarray(p, dtype=np.float64)
    n = a.shape[0]
    c = n // 2
    yy, xx = np.indices(a.shape)
    cheb = np.maximum(np.abs(yy - c), np.abs(xx - c)).ravel()
    ring = np.bincount(cheb, weights=a.ravel())
    cum = np.cumsum(ring) / a.sum()
    h_max = min(c, n - 1 - c)
    h = int(np.searchsorted(cum[: h_max + 1], fraction))
    size = 2 * min(h, h_max) + 1
    if max_size is not None:
        size = min(size, max_size if max_size % 2 else max_size - 1)
    return size


def kernel(p: ArrayLike, fraction: float = 0.995, max_size: int = 255) -> Array:
    """PSF cropped to :func:`energy_size` and renormalised to sum 1: the convolution kernel."""
    k = crop(p, energy_size(p, fraction, max_size))
    return k / k.sum()


# ---------------------------------------------------------------------------------- OTF / MTF
def otf(p: ArrayLike) -> NDArray[np.complex128]:
    """Optical transfer function, zero frequency at ``N // 2``, ``OTF(0) = 1``.

    Frequency index ``k`` (from the centre) is ``k * q / N`` cycles per lambda F#, i.e.
    ``k / d_px`` of the incoherent cutoff ``1 / (lambda F#)``.
    """
    a = np.asarray(p, dtype=np.float64)
    o = np.fft.fftshift(np.fft.fft2(np.fft.ifftshift(a)))
    return o / o[a.shape[0] // 2, a.shape[1] // 2]


def mtf(p: ArrayLike) -> Array:
    """``|OTF|``, zero frequency at ``N // 2``."""
    return np.abs(otf(p))


def mtf_cuts(p: ArrayLike, q: float) -> dict[str, Array]:
    """x and y cuts of the MTF from the centre outward, with the frequency axis ``nu`` as a
    fraction of the cutoff ``1 / (lambda F#)`` (1.0 = cutoff)."""
    m = mtf(p)
    n = m.shape[0]
    c = n // 2
    nu = np.arange(n - c) * q / n
    return {"nu": nu, "x": m[c, c:], "y": m[c::-1, c][: n - c]}


def mtf_diffraction(nu: ArrayLike) -> Array:
    """Analytic MTF of an aberration-free circular pupil, ``nu`` in units of the cutoff."""
    v = np.clip(np.asarray(nu, dtype=np.float64), 0.0, 1.0)
    return (2 / np.pi) * (np.arccos(v) - v * np.sqrt(1 - v**2))


# ------------------------------------------------------------------------------- figures of merit
@dataclass(frozen=True)
class WavefrontStats:
    rms: float  # waves, piston removed, weighted by the aperture
    pv: float  # waves, peak to valley over the aperture


def wavefront_stats(w_waves: ArrayLike, amp: ArrayLike) -> WavefrontStats:
    """RMS (piston removed, aperture-weighted) and peak-to-valley of ``W`` inside the aperture."""
    w = np.asarray(w_waves, dtype=np.float64)
    a = np.asarray(amp, dtype=np.float64)
    inside = a > 0
    if not inside.any():
        raise ValueError("empty aperture")
    wt = a[inside]
    v = w[inside]
    mean = float(np.sum(wt * v) / wt.sum())
    rms = float(np.sqrt(np.sum(wt * (v - mean) ** 2) / wt.sum()))
    return WavefrontStats(rms=rms, pv=float(v.max() - v.min()))


def strehl(p: ArrayLike, p_ref: ArrayLike) -> float:
    """Peak ratio of a PSF to the aberration-free PSF of the same aperture and sampling."""
    return float(np.asarray(p, dtype=np.float64).max() / np.asarray(p_ref, dtype=np.float64).max())


def encircled_energy(p: ArrayLike, q: float, radii: ArrayLike) -> Array:
    """Fraction of the energy within each radius (in lambda F#) of the optical axis."""
    a = np.asarray(p, dtype=np.float64)
    c = a.shape[0] // 2
    yy, xx = np.indices(a.shape)
    r_px = np.hypot(yy - c, xx - c).ravel()
    order = np.argsort(r_px)
    cum = np.cumsum(a.ravel()[order]) / a.sum()
    idx = np.searchsorted(r_px[order], np.asarray(radii, dtype=np.float64) * q, side="right")
    return np.where(idx > 0, cum[np.maximum(idx - 1, 0)], 0.0)


# ---------------------------------------------------------------------------------- physical units
def q_from_physical(wavelength_nm: float, f_number: float, pixel_um: float) -> float:
    """``Q = lambda F# / pixel pitch``: PSF samples per lambda F# for a real sensor."""
    if wavelength_nm <= 0 or f_number <= 0 or pixel_um <= 0:
        raise ValueError("wavelength, F-number and pixel pitch must be > 0")
    return wavelength_nm * 1e-3 * f_number / pixel_um


AIRY_FIRST_ZERO = 1.2196698912665045  # first zero of the Airy pattern, in lambda F#

__all__ = [
    "AIRY_FIRST_ZERO", "WavefrontStats", "aperture", "crop", "effective_q", "encircled_energy",
    "energy_size", "fft_size", "kernel", "mtf", "mtf_cuts", "mtf_diffraction", "otf", "psf",
    "psf_at_q", "pupil", "q_from_physical", "strehl", "wavefront_stats",
]
