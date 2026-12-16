# Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
"""Zernike polynomials on the unit disk and the index schemes on top of them.

Every mode is ``(n, m)``: radial order ``n`` and signed azimuthal frequency ``m`` (``m > 0``:
``cos(m theta)``, ``m < 0``: ``sin(|m| theta)``), with ``n - |m|`` even and ``>= 0``. The index
schemes (skills.md Section 3.1) are only an ordering + normalisation on top of that:

======== =========== ============================================ ==========================
scheme   first index order                                        normalisation
======== =========== ============================================ ==========================
noll     1 (piston)  Noll (1976); Zemax "Standard" uses the same  orthonormal (RMS 1 on disk)
osa      0           ANSI Z80.28: j = (n(n+2) + m) / 2            orthonormal
fringe   1           Univ. of Arizona 37-term set                 peak 1 (R(1) = 1)
wyant    0           same order as fringe, zero-based             peak 1
======== =========== ============================================ ==========================

Coefficient arrays are in scheme order: ``coeffs[k]`` belongs to index ``first_index + k``.
Coefficients are in waves (RMS waves for noll/osa, peak-normalised waves for fringe/wyant), so the
wavefront is ``W = sum_k coeffs[k] * Z_k`` in waves (Zabic et al. 2025, Eq. 1).

Angles: ``theta`` is measured from +x towards +y (x to the right, y up). On image grids row 0 is
the top, so y = -(row offset).

Pure NumPy (skills.md Section 6): runs in Pyodide.
"""

from __future__ import annotations

from collections.abc import Sequence
from functools import cache, lru_cache
from math import factorial, sqrt
from typing import Literal

import numpy as np
from numpy.typing import ArrayLike, NDArray

Scheme = Literal["noll", "osa", "fringe", "wyant"]
SCHEMES: tuple[Scheme, ...] = ("noll", "osa", "fringe", "wyant")
SCHEME_LABELS: dict[Scheme, str] = {
    "noll": "Noll",
    "osa": "OSA / ANSI",
    "fringe": "Fringe (University of Arizona)",
    "wyant": "Wyant",
}
FIRST_INDEX: dict[Scheme, int] = {"noll": 1, "osa": 0, "fringe": 1, "wyant": 0}
# Fringe / Wyant are defined as the 37-term set; Noll / OSA go to 66 terms (n <= 10).
MAX_TERMS: dict[Scheme, int] = {"noll": 66, "osa": 66, "fringe": 37, "wyant": 37}

Mode = tuple[int, int]

# Common names (OSA naming; "vertical" / "oblique" for the astigmatism and trefoil pairs).
_NAMES: dict[Mode, str] = {
    (0, 0): "piston",
    (1, 1): "tip (x tilt)",
    (1, -1): "tilt (y tilt)",
    (2, 0): "defocus",
    (2, -2): "oblique astigmatism",
    (2, 2): "vertical astigmatism",
    (3, -1): "vertical coma",
    (3, 1): "horizontal coma",
    (3, -3): "vertical trefoil",
    (3, 3): "oblique trefoil",
    (4, 0): "primary spherical",
    (4, 2): "vertical secondary astigmatism",
    (4, -2): "oblique secondary astigmatism",
    (4, 4): "vertical quadrafoil",
    (4, -4): "oblique quadrafoil",
    (5, 1): "horizontal secondary coma",
    (5, -1): "vertical secondary coma",
    (6, 0): "secondary spherical",
    (8, 0): "tertiary spherical",
}


def _check_scheme(scheme: str) -> Scheme:
    if scheme not in SCHEMES:
        raise ValueError(f"unknown Zernike scheme {scheme!r}; use one of {SCHEMES}")
    return scheme


def _check_mode(n: int, m: int) -> None:
    if n < 0 or abs(m) > n or (n - abs(m)) % 2:
        raise ValueError(f"invalid Zernike mode (n={n}, m={m}): need n >= |m| and n - |m| even")


def mode_name(n: int, m: int) -> str:
    """Common name of a mode, or ``Z(n,m)`` when it has none."""
    _check_mode(n, m)
    return _NAMES.get((n, m), f"Z({n},{m})")


# ---------------------------------------------------------------------------------- orderings
@cache
def _order(scheme: Scheme) -> tuple[Mode, ...]:
    """All modes of ``scheme`` in index order, up to ``MAX_TERMS``."""
    out: list[Mode] = []
    if scheme == "noll":
        # by n, then |m| increasing; of a +/-|m| pair the even index gets cos (m > 0)
        n = 0
        while len(out) < MAX_TERMS[scheme]:
            for am in range(n % 2, n + 1, 2):
                if am == 0:
                    out.append((n, 0))
                    continue
                j = len(out) + 1  # Noll index of the next slot
                pair = [(n, am), (n, -am)] if j % 2 == 0 else [(n, -am), (n, am)]
                out.extend(pair)
            n += 1
    elif scheme == "osa":
        n = 0
        while len(out) < MAX_TERMS[scheme]:
            out.extend((n, m) for m in range(-n, n + 1, 2))
            n += 1
    else:  # fringe / wyant: group k = (n + |m|) / 2, then |m| decreasing, cos before sin
        k = 0
        while len(out) < MAX_TERMS[scheme] - 1:
            for am in range(k, -1, -1):
                n = 2 * k - am
                out.extend([(n, am), (n, -am)] if am else [(n, 0)])
            k += 1
        # The standard 37-term set stops after group 5 and ends with (12, 0), not group 6.
        out = [*out[:36], (12, 0)]
    return tuple(out[: MAX_TERMS[scheme]])


def index_to_nm(j: int, scheme: Scheme) -> Mode:
    """``(n, m)`` of index ``j`` in ``scheme`` (``j`` counted from the scheme's first index)."""
    scheme = _check_scheme(scheme)
    k = j - FIRST_INDEX[scheme]
    if not 0 <= k < MAX_TERMS[scheme]:
        lo = FIRST_INDEX[scheme]
        raise ValueError(f"{scheme} index must be {lo}..{lo + MAX_TERMS[scheme] - 1}, got {j}")
    return _order(scheme)[k]


def nm_to_index(n: int, m: int, scheme: Scheme) -> int:
    """Index of mode ``(n, m)`` in ``scheme``; ``ValueError`` if the scheme does not hold it."""
    scheme = _check_scheme(scheme)
    _check_mode(n, m)
    try:
        return _order(scheme).index((n, m)) + FIRST_INDEX[scheme]
    except ValueError:
        raise ValueError(f"mode (n={n}, m={m}) is not in the {scheme} set") from None


def modes(scheme: Scheme, n_terms: int) -> list[Mode]:
    """The first ``n_terms`` modes of ``scheme``, in index order."""
    scheme = _check_scheme(scheme)
    if not 1 <= n_terms <= MAX_TERMS[scheme]:
        raise ValueError(f"{scheme}: n_terms must be 1..{MAX_TERMS[scheme]}, got {n_terms}")
    return list(_order(scheme)[:n_terms])


def norm_factor(n: int, m: int, scheme: Scheme) -> float:
    """Multiplier of ``R_n^m * trig`` in ``scheme``: ``sqrt(2(n+1)/(1+delta_m0))`` or 1."""
    scheme = _check_scheme(scheme)
    _check_mode(n, m)
    if scheme in ("noll", "osa"):
        return sqrt((2 * (n + 1)) / (2 if m == 0 else 1))
    return 1.0


# ---------------------------------------------------------------------------------- evaluation
def radial(n: int, m: int, rho: ArrayLike) -> NDArray[np.float64]:
    """Radial polynomial ``R_n^|m|(rho)`` by its explicit sum (exact integer coefficients).

    Fine for the orders used here (n <= 12); beyond n ~ 30 a recurrence would be needed.
    """
    _check_mode(n, m)
    r = np.asarray(rho, dtype=np.float64)
    am = abs(m)
    out = np.zeros_like(r)
    for k in range((n - am) // 2 + 1):
        c = (-1) ** k * factorial(n - k) / (
            factorial(k) * factorial((n + am) // 2 - k) * factorial((n - am) // 2 - k)
        )
        out += c * r ** (n - 2 * k)
    return out


def zernike(n: int, m: int, rho: ArrayLike, theta: ArrayLike, scheme: Scheme = "noll"
            ) -> NDArray[np.float64]:
    """Mode ``(n, m)`` with the normalisation of ``scheme``; not masked to the disk."""
    th = np.asarray(theta, dtype=np.float64)
    if m > 0:
        ang = np.cos(m * th)
    elif m < 0:
        ang = np.sin(-m * th)
    else:
        ang = np.ones_like(th)
    return norm_factor(n, m, scheme) * radial(n, m, rho) * ang


def unit_disk_grid(d_px: int) -> tuple[NDArray[np.float64], ...]:
    """``x, y, rho, theta`` on a ``d_px x d_px`` grid sampling the unit disk's bounding square.

    Sample centres at ``(i - (d_px-1)/2) / (d_px/2)``: symmetric about the centre, so inverting
    ``r -> -r`` maps samples onto samples. x grows with the column, y grows upward (row 0 = top).
    """
    if d_px < 2:
        raise ValueError("d_px must be >= 2")
    c = (np.arange(d_px) - (d_px - 1) / 2) / (d_px / 2)
    x = np.broadcast_to(c[None, :], (d_px, d_px)).copy()
    y = np.broadcast_to(-c[:, None], (d_px, d_px)).copy()
    return x, y, np.hypot(x, y), np.arctan2(y, x)


@lru_cache(maxsize=16)
def _basis_cached(scheme: Scheme, n_terms: int, d_px: int) -> NDArray[np.float64]:
    _, _, rho, theta = unit_disk_grid(d_px)
    inside = rho <= 1.0
    b = np.zeros((n_terms, d_px, d_px))
    for k, (n, m) in enumerate(modes(scheme, n_terms)):
        b[k] = np.where(inside, zernike(n, m, rho, theta, scheme), 0.0)
    b.setflags(write=False)
    return b


def basis(scheme: Scheme, n_terms: int, d_px: int) -> NDArray[np.float64]:
    """Stack ``basis[k, y, x]`` of the first ``n_terms`` modes on the pupil grid, zero outside
    the unit disk. Cached and read-only: copy before changing it."""
    return _basis_cached(_check_scheme(scheme), int(n_terms), int(d_px))


def wavefront(coeffs: ArrayLike, scheme: Scheme, d_px: int) -> NDArray[np.float64]:
    """``W = sum_k coeffs[k] Z_k`` on the pupil grid, in waves (zero outside the disk)."""
    c = np.asarray(coeffs, dtype=np.float64)
    if c.ndim != 1 or c.size == 0:
        raise ValueError("coeffs must be a non-empty 1-D array")
    return np.tensordot(c, basis(scheme, c.size, d_px), axes=1)


# ---------------------------------------------------------------------------------- conversions
def convert(coeffs: ArrayLike, from_scheme: Scheme, to_scheme: Scheme,
            n_terms: int | None = None) -> NDArray[np.float64]:
    """Re-express coefficients in another scheme (re-index + rescale by the normalisation).

    The same wavefront results: ``c_to = c_from * N_from / N_to`` per mode. The output holds
    ``n_terms`` modes, or by default the shortest prefix of ``to_scheme`` that contains every
    input mode. A non-zero coefficient on a mode the target set lacks raises ``ValueError``.
    """
    fs, ts = _check_scheme(from_scheme), _check_scheme(to_scheme)
    c = np.asarray(coeffs, dtype=np.float64)
    src = modes(fs, c.size)
    pos: list[int | None] = []
    for n, m in src:
        try:
            pos.append(nm_to_index(n, m, ts) - FIRST_INDEX[ts])
        except ValueError:
            pos.append(None)
    if n_terms is None:
        n_terms = max((p for p in pos if p is not None), default=0) + 1
    out = np.zeros(n_terms)
    for (n, m), p, v in zip(src, pos, c, strict=True):
        if v == 0:
            continue
        if p is None or p >= n_terms:
            raise ValueError(f"mode {mode_name(n, m)} (n={n}, m={m}) has no slot in {ts} "
                             f"with {n_terms} terms")
        out[p] = v * norm_factor(n, m, fs) / norm_factor(n, m, ts)
    return out


def twin(coeffs: ArrayLike, scheme: Scheme) -> NDArray[np.float64]:
    """Coefficients of the wavefront ``-W(-r)``, which gives exactly the same PSF.

    ``Z_n^m(-r) = (-1)^n Z_n^m(r)``, so even-n modes (defocus, astigmatism, spherical) flip sign
    and odd-n modes (tip/tilt, coma, trefoil) keep it. Compare estimates modulo this symmetry
    (skills.md Section 4.4).
    """
    c = np.asarray(coeffs, dtype=np.float64).copy()
    for k, (n, _m) in enumerate(modes(scheme, c.size)):
        if n % 2 == 0:
            c[k] = -c[k]
    return c


def table(scheme: Scheme, n_terms: int) -> list[dict[str, object]]:
    """Rows for the UI: index, n, m, name."""
    f = FIRST_INDEX[_check_scheme(scheme)]
    return [{"index": f + k, "n": n, "m": m, "name": mode_name(n, m)}
            for k, (n, m) in enumerate(modes(scheme, n_terms))]


__all__: Sequence[str] = (
    "FIRST_INDEX", "MAX_TERMS", "SCHEMES", "SCHEME_LABELS", "Scheme", "basis", "convert",
    "index_to_nm", "mode_name", "modes", "nm_to_index", "norm_factor", "radial", "table", "twin",
    "unit_disk_grid", "wavefront", "zernike",
)
