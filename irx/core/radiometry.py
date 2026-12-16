# Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
"""Band radiance, atmosphere and the sensor transfer (radiance -> digital counts).

The scene is built in band radiance [W m^-2 sr^-1] so very hot targets (plumes, 700 K) and
small contrasts (people, 5 K) mix correctly in a pixel. Follows the imaging chain of
Kim et al. 2014, Section 2.1 (Fig. 2, Eq. 1-6): source radiance contrast -> atmospheric
transmittance (Beer's law, tau = exp(-gamma R)) -> optics (PVF / PSF) -> detector -> ADC.
"""

from __future__ import annotations

from functools import lru_cache

import numpy as np
from numpy.typing import ArrayLike, NDArray

H = 6.62607015e-34  # Planck [J s]
C = 2.99792458e8  # speed of light [m/s]
KB = 1.380649e-23  # Boltzmann [J/K]
T0 = 273.15

BANDS: dict[str, tuple[float, float]] = {"lwir": (8.0, 12.0), "mwir": (3.0, 5.0), "swir": (1.0, 1.7)}


def _band_grid(band: str) -> NDArray[np.float64]:
    lo, hi = BANDS[band]
    return np.linspace(lo, hi, 64) * 1e-6


def band_radiance(t_k: ArrayLike, band: str = "lwir") -> NDArray[np.float64]:
    """In-band blackbody radiance L(T) [W m^-2 sr^-1] (trapezoid over 64 wavelengths)."""
    t = np.asarray(t_k, dtype=np.float64)
    lam = _band_grid(band)
    shape = t.shape
    tt = t.reshape(-1, 1)
    with np.errstate(over="ignore"):
        spec = 2 * H * C**2 / lam**5 / np.expm1(H * C / (lam * KB * np.maximum(tt, 1.0)))
    return np.asarray(np.trapezoid(spec, lam, axis=1).reshape(shape))


@lru_cache(maxsize=8)
def _table(band: str) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    t = np.linspace(150.0, 1500.0, 2701)
    return t, band_radiance(t, band)


def temperature_of(radiance: ArrayLike, band: str = "lwir") -> NDArray[np.float64]:
    """Inverse of :func:`band_radiance` (apparent temperature, table lookup)."""
    t, lt = _table(band)
    return np.interp(np.asarray(radiance, dtype=np.float64), lt, t)


def d_radiance_dt(t_k: float, band: str = "lwir") -> float:
    """dL/dT at ``t_k`` [W m^-2 sr^-1 K^-1]."""
    return float((band_radiance(t_k + 0.05, band) - band_radiance(t_k - 0.05, band)) / 0.1)


def attenuation_per_km(visibility_km: float, humidity_pct: float, band: str = "lwir") -> float:
    """Extinction coefficient gamma [1/km] for Beer's law, a coarse fit (not MODTRAN).

    Kim et al. 2014 measured tau(1.2 km) ~ 0.76 in LWIR at 23 km visibility (Fig. 6), i.e.
    gamma ~ 0.23 /km. Water vapour dominates LWIR (grows with humidity); aerosols (visibility)
    dominate shorter bands.
    """
    aerosol = 3.912 / max(visibility_km, 0.1) * {"lwir": 0.25, "mwir": 0.5, "swir": 0.8}[band]
    vapour = {"lwir": 0.15, "mwir": 0.08, "swir": 0.04}[band] * (humidity_pct / 50.0)
    return aerosol + vapour


def transmittance(range_m: ArrayLike, gamma_per_km: float) -> NDArray[np.float64]:
    """Beer's law tau = exp(-gamma R) (Kim et al. 2014, Section 2.1)."""
    return np.exp(-gamma_per_km * np.asarray(range_m, dtype=np.float64) / 1000.0)


class Sensor:
    """Linear detector + ADC around a reference temperature.

    counts = mid + counts_per_k * (L - L(T_ref)) / (dL/dT at T_ref), clipped to [0, 2^bits - 1].
    NETD [K] becomes a temporal noise of NETD * counts_per_k counts.
    """

    def __init__(self, band: str = "lwir", bits: int = 14, counts_per_k: float = 50.0,
                 t_ref_k: float = 290.0, pitch_um: float = 17.0, focal_mm: float = 25.0,
                 f_number: float = 1.0):
        self.band, self.bits, self.counts_per_k, self.t_ref = band, bits, counts_per_k, t_ref_k
        self.pitch_um, self.focal_mm, self.f_number = pitch_um, focal_mm, f_number
        self.l_ref = float(band_radiance(t_ref_k, band))
        self.gain = counts_per_k / d_radiance_dt(t_ref_k, band)
        self.full = 2**bits - 1
        self.mid = 0.45 * self.full

    @property
    def ifov_rad(self) -> float:
        """Instantaneous field of view of one pixel [rad]."""
        return self.pitch_um * 1e-6 / (self.focal_mm * 1e-3)

    @property
    def center_um(self) -> float:
        lo, hi = BANDS[self.band]
        return 0.5 * (lo + hi)

    @property
    def q(self) -> float:
        """Optical sampling Q = lambda F# / pitch (Q = 2: Nyquist-sampled diffraction)."""
        return self.center_um * self.f_number / self.pitch_um

    def to_counts(self, radiance: ArrayLike) -> NDArray[np.float64]:
        return self.mid + self.gain * (np.asarray(radiance, dtype=np.float64) - self.l_ref)

    def to_radiance(self, counts: ArrayLike) -> NDArray[np.float64]:
        return self.l_ref + (np.asarray(counts, dtype=np.float64) - self.mid) / self.gain
