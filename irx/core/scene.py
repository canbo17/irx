# Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
"""Synthetic IR scenes: background clutter + physical targets, rendered in band radiance.

A scene is fully defined by a plain dict (``SceneConfig``) and a seed, so the same config always
gives the same frames (stateless API, reproducible tests).

Physics (Kim et al. 2014, Section 2): every pixel holds band radiance. A target covering a
fraction f of a pixel at range R contributes f * (tau L_target + (1 - tau) L_air), the rest of
the pixel keeps the background; tau = exp(-gamma R) (Beer's law). Sub-pixel targets therefore
become dim points whose energy is then spread by the optics PSF (the paper's PVF), the
signature-variation mechanism the paper analyses.

Diurnal model (paper Section 3.3, Fig. 12-13, Table 4, simplified): solar loading
s = max(0, sin(pi (h - 6) / 12)) warms the ground and buildings and raises the clutter by day;
at night natural backgrounds cool below the air and become smoother, buildings stay warm.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import numpy as np
from numpy.typing import NDArray
from scipy import ndimage

from irx.core import radiometry as rad
from irx.core.textures import fbm, fbm1d, smoothstep

F32 = NDArray[np.float32]
F64 = NDArray[np.float64]

BACKGROUNDS = ("sky", "mountain", "urban", "sea", "road", "topdown")
GLINT_GAIN = {"lwir": 0.3, "mwir": 1.0, "swir": 1.4}  # sun-glint strength by band (relative)

# ----------------------------------------------------------------------------- targets
# Each component: (shape, params in metres of the local frame, temperature spec)
# local frame: u along the body (heading), v up (side view) or left (top view); origin = centre.
# temperature spec: ("rel", dT over air) or ("abs", K)
Comp = tuple[str, tuple[float, ...], tuple[str, float]]

TARGET_KINDS: dict[str, dict[str, Any]] = {
    "missile": {"label": "Missile / rocket (plume)", "length_m": 1.0, "comps": [
        ("ellipse", (-1.05, 0.0, 0.75, 0.16), ("abs", 720.0)),   # plume behind the body
        ("rect", (-0.5, 0.5, -0.05, 0.05), ("rel", 35.0)),        # body, aerodynamic heating
        ("ellipse", (-0.55, 0.0, 0.12, 0.08), ("abs", 900.0)),   # nozzle
    ]},
    "aircraft": {"label": "Aircraft (jet)", "length_m": 15.0, "comps": [
        ("rect", (-2.0, 1.0, -6.5, 6.5), ("rel", 4.0)),           # wings (seen from below/side)
        ("ellipse", (0.0, 0.0, 7.5, 0.8), ("rel", 6.0)),          # fuselage
        ("rect", (-7.5, -6.0, -2.5, 2.5), ("rel", 4.0)),          # tail plane
        ("ellipse", (-7.8, 0.0, 0.9, 0.45), ("abs", 650.0)),     # exhaust
    ]},
    "uav": {"label": "Fixed-wing UAV", "length_m": 2.0, "comps": [
        ("rect", (-0.15, 0.15, -1.5, 1.5), ("rel", 3.0)),
        ("ellipse", (0.0, 0.0, 1.0, 0.12), ("rel", 5.0)),
        ("ellipse", (-0.95, 0.0, 0.12, 0.1), ("rel", 45.0)),     # engine
    ]},
    "drone": {"label": "Quadcopter drone", "length_m": 0.45, "comps": [
        ("rect", (-0.22, 0.22, -0.02, 0.02), ("rel", 6.0)),
        ("rect", (-0.02, 0.02, -0.22, 0.22), ("rel", 6.0)),
        ("ellipse", (0.0, 0.0, 0.08, 0.06), ("rel", 12.0)),       # battery / body
        ("ellipse", (0.2, 0.2, 0.035, 0.035), ("rel", 25.0)),     # motors
        ("ellipse", (-0.2, 0.2, 0.035, 0.035), ("rel", 25.0)),
        ("ellipse", (0.2, -0.2, 0.035, 0.035), ("rel", 25.0)),
        ("ellipse", (-0.2, -0.2, 0.035, 0.035), ("rel", 25.0)),
    ]},
    "person": {"label": "Person", "length_m": 1.75, "upright": True, "comps": [
        ("rect", (-0.85, -0.05, -0.16, 0.16), ("abs", 300.0)),    # legs
        ("ellipse", (0.25, 0.0, 0.38, 0.22), ("abs", 302.0)),     # torso
        ("ellipse", (0.75, 0.0, 0.11, 0.09), ("abs", 307.0)),     # head
    ]},
    "car": {"label": "Car", "length_m": 4.5, "comps": [
        ("rect", (-2.25, 2.25, -0.45, 0.35), ("rel", 2.0)),       # body
        ("rect", (-1.0, 1.0, 0.35, 0.85), ("rel", 0.5)),          # cabin / glass
        ("rect", (1.3, 2.25, -0.1, 0.35), ("rel", 25.0)),         # engine / hood
        ("ellipse", (1.4, -0.45, 0.33, 0.33), ("rel", 10.0)),     # tyres
        ("ellipse", (-1.4, -0.45, 0.33, 0.33), ("rel", 10.0)),
        ("ellipse", (-2.3, -0.4, 0.12, 0.08), ("rel", 60.0)),     # exhaust
    ]},
    "boat": {"label": "Boat", "length_m": 12.0, "comps": [
        ("rect", (-6.0, 6.0, -1.0, 0.6), ("rel", 2.5)),           # hull
        ("rect", (-2.5, 2.0, 0.6, 2.4), ("rel", 6.0)),            # cabin
        ("ellipse", (-5.9, 0.4, 0.35, 0.3), ("rel", 80.0)),       # exhaust
    ]},
    "person_top": {"label": "Person (seen from above)", "length_m": 0.5, "comps": [
        ("ellipse", (0.0, 0.0, 0.25, 0.14), ("abs", 301.0)),     # shoulders
        ("ellipse", (0.0, 0.0, 0.1, 0.09), ("abs", 306.0)),      # head
    ]},
    "car_top": {"label": "Car (seen from above)", "length_m": 4.5, "comps": [
        ("rect", (-2.25, 2.25, -0.9, 0.9), ("rel", 3.0)),
        ("rect", (-1.0, 0.9, -0.75, 0.75), ("rel", 1.0)),         # roof / glass
        ("rect", (1.3, 2.2, -0.75, 0.75), ("rel", 22.0)),         # hood over the engine
    ]},
    "heater": {"label": "Gas heater 450 C (Kim et al. 2014 test target)", "length_m": 0.16, "comps": [
        ("ellipse", (0.0, 0.0, 0.08, 0.08), ("abs", 723.0)),
    ]},
    "hotspot": {"label": "Generic hot spot", "length_m": 0.5, "comps": [
        ("ellipse", (0.0, 0.0, 0.25, 0.25), ("rel", 20.0)),
    ]},
}


@dataclass
class Target:
    kind: str = "drone"
    x: float = 100.0  # pixel column of the centre at frame 0
    y: float = 100.0  # pixel row
    range_m: float = 500.0
    heading_deg: float = 0.0  # rotation in the image plane (0 = body points right)
    vx: float = 0.0  # px / frame
    vy: float = 0.0
    range_rate_mps: float = 0.0  # < 0: incoming (target grows)
    dt_scale: float = 1.0  # multiplies every relative temperature (signature strength)
    size_scale: float = 1.0


@dataclass
class SceneConfig:
    background: str = "sky"
    width: int = 384
    height: int = 288
    frames: int = 1
    fps: float = 60.0
    seed: int = 1
    band: str = "lwir"
    hour: float = 14.0
    air_c: float = 10.0
    humidity_pct: float = 50.0
    visibility_km: float = 20.0
    cloud_cover: float = 0.4
    clutter: float = 1.0  # multiplier on background texture strength
    elev_deg: float = 3.0  # camera elevation of the image centre (side views)
    cloud_drift: tuple[float, float] = (0.3, 0.0)  # px / frame
    pan: tuple[float, float] = (0.0, 0.0)  # whole-scene motion px / frame (camera slew)
    pitch_um: float = 17.0
    focal_mm: float = 25.0
    f_number: float = 1.0
    targets: list[Target] = field(default_factory=list)

    @staticmethod
    def from_dict(d: dict[str, Any]) -> SceneConfig:
        d = dict(d)
        tg = [Target(**{k: v for k, v in t.items() if k in Target.__dataclass_fields__})
              for t in d.pop("targets", [])]
        known = {k: v for k, v in d.items() if k in SceneConfig.__dataclass_fields__}
        for k in ("cloud_drift", "pan"):
            if k in known:
                known[k] = tuple(known[k])
        cfg = SceneConfig(**known, targets=tg)
        cfg.validate()
        return cfg

    def validate(self) -> None:
        if self.background not in BACKGROUNDS:
            raise ValueError(f"unknown background {self.background!r}")
        if not (32 <= self.width <= 1024 and 32 <= self.height <= 1024):
            raise ValueError("image size must be 32-1024 px")
        if not 1 <= self.frames <= 64:
            raise ValueError("frames must be 1-64")
        if self.width * self.height * self.frames > 384 * 288 * 32:
            raise ValueError("too many pixels: reduce the frame count or the image size")
        if self.band not in rad.BANDS:
            raise ValueError(f"unknown band {self.band!r}")
        for t in self.targets:
            if t.kind not in TARGET_KINDS:
                raise ValueError(f"unknown target kind {t.kind!r}")
            if t.range_m <= 0:
                raise ValueError("target range must be > 0")

    def sensor(self) -> rad.Sensor:
        return rad.Sensor(self.band, pitch_um=self.pitch_um, focal_mm=self.focal_mm,
                          f_number=self.f_number, t_ref_k=self.air_c + rad.T0)


# ----------------------------------------------------------------------------- backgrounds

@dataclass
class Background:
    base_t: F64  # apparent temperature [K] of the fixed part (padded canvas)
    cloud_t: F64 | None  # temperature of the drifting cloud layer
    cloud_a: F64 | None  # opacity 0..1 of the cloud layer
    sky_mask: F64  # 1 where the view is sky (targets above the horizon), padded canvas
    pad: int
    horizon_row: float  # row of the horizon in the output frame (may lie outside)
    regions: dict[str, F64] = field(default_factory=dict)  # named masks (unpadded) for analysis


def _solar(hour: float) -> float:
    return max(0.0, math.sin(math.pi * (hour - 6.0) / 12.0))


def _sky_temperature(elev_rad: F64, t_air: float, humidity: float) -> F64:
    """Clear-sky apparent temperature vs elevation: near the air at the horizon, ~50 K colder
    toward the zenith in LWIR (less in a humid atmosphere)."""
    drop = 52.0 * (1.0 - 0.35 * humidity / 100.0)
    e = np.clip(elev_rad, 0.0, math.pi / 2)
    return t_air - 2.0 - drop * np.sin(e) ** 0.35


def make_background(cfg: SceneConfig, rng: np.random.Generator) -> Background:
    sens = cfg.sensor()
    ifov = sens.ifov_rad
    drift = max(abs(cfg.cloud_drift[0]), abs(cfg.cloud_drift[1]))
    pan = max(abs(cfg.pan[0]), abs(cfg.pan[1]))
    pad = math.ceil((drift + pan) * cfg.frames) + 4
    h, w = cfg.height + 2 * pad, cfg.width + 2 * pad
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    t_air = cfg.air_c + rad.T0
    s = _solar(cfg.hour)
    night = 1.0 - s
    clut = cfg.clutter
    regions: dict[str, F64] = {}

    if cfg.background == "topdown":
        # nadir view from a drone / aircraft: fields, roads, roofs
        tex = fbm(h, w, 2.3, rng)
        fields = fbm(h, w, 3.6, rng)
        patch = np.floor((fields - fields.min()) / (np.ptp(fields) + 1e-9) * 5)
        patch_t = rng.normal(0, 1.0 + 2.5 * s, 6)[patch.astype(int)]
        base = t_air + 6.0 * s - 2.0 * night + patch_t + clut * (0.6 + 1.6 * s) * tex
        for _ in range(3):  # roads
            ang = rng.uniform(0, math.pi)
            off = rng.uniform(-0.3, 0.3) * min(h, w)
            d = np.abs((xx - w / 2) * math.sin(ang) - (yy - h / 2) * math.cos(ang) - off)
            road = d < rng.uniform(3, 6)
            base = np.where(road, t_air + 10.0 * s + 3.0 * night, base)
        for _ in range(int(rng.integers(3, 7))):  # roofs
            cy, cx = rng.uniform(0, h), rng.uniform(0, w)
            ry, rx = rng.uniform(6, 18), rng.uniform(6, 18)
            m = (np.abs(yy - cy) < ry) & (np.abs(xx - cx) < rx)
            base = np.where(m, t_air + 15.0 * s + 1.0 * night + rng.normal(0, 1.5), base)
        return Background(base, None, None, np.zeros_like(base), pad, -1e9, regions)

    # side-looking views: horizon from the camera elevation
    horizon = cfg.height / 2 + math.radians(cfg.elev_deg) / ifov + pad  # padded row
    elev = (horizon - yy) * ifov
    sky_t = _sky_temperature(elev, t_air, cfg.humidity_pct)
    base = sky_t.copy()
    sky = (yy < horizon).astype(np.float64)

    # clouds: drifting layer above the horizon
    cloud_t = cloud_a = None
    if cfg.cloud_cover > 0:
        c = fbm(h, w, 3.3, rng, aniso=2.2)
        thr = np.quantile(c, 1.0 - cfg.cloud_cover)
        a = smoothstep(c, thr, thr + 0.9) * np.clip((horizon - yy) / 6.0, 0, 1)
        inner = fbm(h, w, 3.2, rng)
        # cloud bases are close to the air temperature; sunlit edges warmer by day (MWIR more)
        cloud_t = (t_air - 10.0 + 1.5 * clut * inner + 2.0 * s * (1 - a)
                   + (6.0 * s if cfg.band != "lwir" else 0.0) * (1 - a))
        cloud_a = a * 0.95

    ground_tex = fbm(h, w, 2.7, rng)
    ground_t = (t_air + 7.0 * s - 2.5 * night + clut * (0.8 + 2.2 * s) * ground_tex)

    if cfg.background == "sky":
        ground = yy >= horizon
        base = np.where(ground, ground_t, base)
    elif cfg.background == "mountain":
        ridge = fbm1d(w, 2.4, rng) * 0.05 * cfg.height + 0.12 * cfg.height
        ridge_row = horizon - np.abs(ridge)[None, :]
        far = (yy >= ridge_row) & (yy < horizon + 0.25 * cfg.height)
        mtn_tex = fbm(h, w, 2.7, rng)
        mtn_t = t_air + 3.0 * s - 1.5 * night + clut * (0.7 + 1.8 * s) * mtn_tex
        base = np.where(yy >= ridge_row, mtn_t, base)
        near = yy >= horizon + 0.25 * cfg.height
        base = np.where(near, ground_t + 1.0 * s, base)
        sky = (yy < ridge_row).astype(np.float64)
        regions["mountain"] = far.astype(np.float64)
        regions["near field"] = near.astype(np.float64)
    elif cfg.background == "urban":
        base = np.where(yy >= horizon, ground_t, base)
        sky = (yy < horizon).astype(np.float64)
        bmask = np.zeros_like(base)
        x = 0.0
        while x < w:
            bw = rng.uniform(0.05, 0.16) * cfg.width
            bh = rng.uniform(0.08, 0.35) * cfg.height
            top = horizon - bh
            m = (xx >= x) & (xx < x + bw) & (yy >= top) & (yy < horizon + 2)
            facade = t_air + 4.0 * s + 2.5 * night + rng.normal(0, 1.5)
            base = np.where(m, facade + 0.3 * clut * ground_tex, base)
            # windows: warm at night (heated rooms), glare-free by day
            win = m & ((yy - top) % 9 < 4) & ((xx - x) % 8 < 4) & (yy > top + 3)
            lit = rng.random() < 0.7
            base = np.where(win, facade + (4.0 * night - 1.0 * s) * lit, base)
            sky = np.where(m, 0.0, sky)
            bmask = np.maximum(bmask, m)
            x += bw + rng.uniform(0, 0.04) * cfg.width
        regions["building"] = bmask
    elif cfg.background == "sea":
        below = yy >= horizon
        depth = np.clip((yy - horizon) / (cfg.height * 0.6), 0.02, 1.0)  # 0 at horizon
        waves = fbm(h, w, 1.6, rng, aniso=6.0)
        # sea emissivity drops toward grazing angles: reflects the (cold) sky near the horizon
        sea_t = t_air - 1.0 - 3.0 * (1 - depth) + clut * (0.4 + 0.8 * depth) * waves
        # sun glint: a glitter column below the sun (azimuth moves left -> right over the day),
        # sparse elsewhere
        sun_x = w * (0.25 + 0.5 * np.clip((cfg.hour - 6.0) / 12.0, 0.0, 1.0))
        column = 0.04 + np.exp(-0.5 * ((xx - sun_x) / (0.09 * w)) ** 2)
        glint = (rng.random((h, w)) < 0.0012 * s * depth * column) * rng.uniform(5, 25, (h, w))
        # reflected sunlight is a small part of the LWIR signal and dominates SWIR / MWIR
        glint = ndimage.gaussian_filter(glint, 0.7) * 4 * GLINT_GAIN.get(cfg.band, 1.0)
        base = np.where(below, sea_t + glint, base)
        regions["sea"] = below.astype(np.float64)
    elif cfg.background == "road":
        hz = horizon
        below = yy >= hz
        # perspective road from the vanishing point at the horizon centre
        vx = w / 2
        dist = np.maximum(yy - hz, 1e-3)
        half = 0.9 * dist  # road half width in px grows with rows below the horizon
        road = below & (np.abs(xx - vx) < half)
        asphalt = t_air + 12.0 * s + 3.0 * night + 0.3 * clut * ground_tex
        base = np.where(below, ground_t, base)
        base = np.where(road, asphalt, base)
        lane = road & (np.abs(xx - vx) < 0.03 * dist + 0.4) & (((dist ** 0.5) * 3).astype(int) % 2 == 0)
        base = np.where(lane, asphalt - 4.0, base)
        for side in (-1, 1):  # poles / trees along the road
            for k in range(5):
                d = 8 + k * k * 6
                px = vx + side * (0.9 * d + 4 + d * 0.3)
                ph = 2.2 * d
                m = (np.abs(xx - px) < max(0.6, 0.04 * d)) & (yy < hz + d) & (yy > hz + d - ph)
                base = np.where(m, t_air - 1.0 + 2.0 * s, base)
        regions["road"] = road.astype(np.float64)
    sky = np.where(yy < horizon, sky, 0.0)
    regions["sky"] = sky
    return Background(base, cloud_t, cloud_a, sky, pad, horizon - pad, regions)


# ----------------------------------------------------------------------------- target rendering

def _coverage(comps: list[Comp], px_per_m: float, heading: float, upright: bool,
              ss: int, t_air: float, dt_scale: float, band: str,
              fx: float, fy: float) -> tuple[F64, F64, int, int]:
    """Supersampled footprint of one target. Returns (fraction, mean radiance where covered,
    chip origin row, col offsets relative to the target centre pixel).
    ``fx, fy``: offset of the centre from its nearest pixel centre, in [-0.5, 0.5].
    Convention everywhere: pixel (row r, col c) has its centre at coordinates (x=c, y=r)."""
    ext = 0.0
    for _, p, _ in comps:
        if len(p) == 4:
            ext = max(ext, abs(p[0]) + abs(p[2]), abs(p[1]) + abs(p[3]))
    half = math.ceil(ext * px_per_m * 1.5) + 2
    n = 2 * half + 1
    g = (np.arange(n * ss) + 0.5) / ss - half - 0.5  # pixel coords of subsamples rel. centre pixel
    gx = g[None, :] - fx
    gy = g[:, None] - fy
    c, s_ = math.cos(heading), math.sin(heading)
    # image -> local metres (v up: image rows go down)
    u = (gx * c - gy * s_) / px_per_m
    v = (-gx * s_ - gy * c) / px_per_m
    if upright:  # people stand: body axis = image vertical, ignore heading
        u, v = -gy / px_per_m * np.ones_like(gx), gx / px_per_m * np.ones_like(gy)
    temp = np.full((n * ss, n * ss), np.nan)
    for shape, p, (mode, val) in comps:
        if shape == "rect":
            m = (u >= p[0]) & (u <= p[1]) & (v >= p[2]) & (v <= p[3])
        else:
            m = ((u - p[0]) / p[2]) ** 2 + ((v - p[1]) / p[3]) ** 2 <= 1.0
        t = val if mode == "abs" else t_air + val * dt_scale
        if mode == "abs" and dt_scale != 1.0:
            t = t_air + (val - t_air) * dt_scale
        temp[m] = t
    covered = ~np.isnan(temp)
    lrad = np.where(covered, rad.band_radiance(np.where(covered, temp, t_air), band), 0.0)
    frac = covered.reshape(n, ss, n, ss).mean(axis=(1, 3))
    lsum = lrad.reshape(n, ss, n, ss).sum(axis=(1, 3))
    cnt = covered.reshape(n, ss, n, ss).sum(axis=(1, 3))
    lmean = np.where(cnt > 0, lsum / np.maximum(cnt, 1), 0.0)
    return frac, lmean, half, half


@dataclass
class TruthTarget:
    id: int
    kind: str
    x: float  # coverage-weighted centroid [px]
    y: float
    range_m: float
    size_px: float  # body length in pixels
    area_px: float  # covered pixel area (sum of fractions)
    bbox: tuple[int, int, int, int]  # x0, y0, x1, y1 (inclusive)
    peak_dt_k: float  # peak apparent temperature contrast at the sensor (before blur)
    tau: float
    visible: bool


@dataclass
class SceneFrames:
    radiance: F32  # (n, H, W) band radiance at the sensor aperture, no blur, no noise
    masks: NDArray[np.int16]  # (n, H, W) truth labels: 0 background, k = target id
    truth: list[list[TruthTarget]]
    sky: F32  # (H, W) sky mask of frame 0
    regions: dict[str, F32]
    horizon_row: float
    meta: dict[str, Any]


def render(cfg: SceneConfig) -> SceneFrames:
    rng = np.random.default_rng(cfg.seed)
    bg = make_background(cfg, rng)
    sens = cfg.sensor()
    t_air = cfg.air_c + rad.T0
    gamma = rad.attenuation_per_km(cfg.visibility_km, cfg.humidity_pct, cfg.band)
    l_air = float(rad.band_radiance(t_air, cfg.band))
    l_base = rad.band_radiance(bg.base_t, cfg.band)
    l_cloud = rad.band_radiance(bg.cloud_t, cfg.band) if bg.cloud_t is not None else None
    n, h, w, pad = cfg.frames, cfg.height, cfg.width, bg.pad
    out = np.empty((n, h, w), np.float32)
    masks = np.zeros((n, h, w), np.int16)
    truth: list[list[TruthTarget]] = []
    dt = 1.0 / cfg.fps
    for k in range(n):
        if l_cloud is not None and bg.cloud_a is not None:
            dy, dx = cfg.cloud_drift[1] * k, cfg.cloud_drift[0] * k
            a = ndimage.shift(bg.cloud_a, (dy, dx), order=1, mode="nearest")
            lc = ndimage.shift(l_cloud, (dy, dx), order=1, mode="nearest")
            sky = bg.sky_mask
            frame = l_base * (1 - a * sky) + lc * a * sky
        else:
            frame = l_base
        py, px = pad - cfg.pan[1] * k, pad - cfg.pan[0] * k
        iy, ix = math.floor(py), math.floor(px)
        fy, fx = py - iy, px - ix
        if fy or fx:
            frame = ndimage.shift(frame, (-fy, -fx), order=1, mode="nearest")
        f = frame[iy:iy + h, ix:ix + w].astype(np.float64)
        tk: list[TruthTarget] = []
        for i, t in enumerate(cfg.targets, start=1):
            spec = TARGET_KINDS[t.kind]
            r = max(t.range_m + t.range_rate_mps * dt * k, 1.0)
            px_per_m = 1.0 / (r * sens.ifov_rad)
            comps = [(sh, tuple(v * t.size_scale for v in p), tv) for sh, p, tv in spec["comps"]]
            cx, cy = t.x + t.vx * k, t.y + t.vy * k
            icx, icy = round(cx), round(cy)
            # sub-samples per pixel: >= ~24 across the target so sub-pixel coverage is not quantised
            size_px = px_per_m * spec["length_m"] * t.size_scale
            ss = 3 if size_px >= 40 else int(min(64, max(8, math.ceil(24 / max(size_px, 1e-3)))))
            frac, lobj, hy, hx = _coverage(comps, px_per_m, math.radians(t.heading_deg),
                                           bool(spec.get("upright")), ss, t_air, t.dt_scale,
                                           cfg.band, cx - icx, cy - icy)
            tau = float(rad.transmittance(r, gamma))
            lt = tau * lobj + (1 - tau) * l_air
            y0, x0 = icy - hy, icx - hx
            ys, xs = slice(max(y0, 0), min(y0 + frac.shape[0], h)), slice(max(x0, 0), min(x0 + frac.shape[1], w))
            if ys.start >= ys.stop or xs.start >= xs.stop:
                tk.append(TruthTarget(i, t.kind, cx, cy, r, spec["length_m"] * t.size_scale * px_per_m,
                                      0.0, (0, 0, -1, -1), 0.0, tau, False))
                continue
            cy0, cx0 = ys.start - y0, xs.start - x0
            fr = frac[cy0:cy0 + ys.stop - ys.start, cx0:cx0 + xs.stop - xs.start]
            lt_ = lt[cy0:cy0 + ys.stop - ys.start, cx0:cx0 + xs.stop - xs.start]
            bgp = f[ys, xs].copy()
            f[ys, xs] = bgp * (1 - fr) + fr * lt_
            # truth mask: pixels at least half covered, or the best-covered pixel of a point target
            m = fr >= 0.5
            if not m.any() and fr.max() > 0:
                m = fr == fr.max()
            sub = masks[k, ys, xs]
            sub[m] = i
            area = float(fr.sum())
            if area > 0:
                yy, xx = np.mgrid[ys, xs]
                ycen, xcen = float((fr * yy).sum() / area), float((fr * xx).sum() / area)
            else:
                ycen, xcen = cy, cx
            rows, cols = np.nonzero(m)
            bbox = ((int(cols.min() + xs.start), int(rows.min() + ys.start),
                     int(cols.max() + xs.start), int(rows.max() + ys.start)) if rows.size else (0, 0, -1, -1))
            contrast = np.where(fr > 0, (f[ys, xs] - bgp), 0.0)
            peak_dt = float(np.max(np.abs(contrast)) / rad.d_radiance_dt(t_air, cfg.band)) if area > 0 else 0.0
            tk.append(TruthTarget(i, t.kind, xcen, ycen, r,
                                  spec["length_m"] * t.size_scale * px_per_m, area, bbox, peak_dt, tau,
                                  rows.size > 0))
        truth.append(tk)
        out[k] = f
    reg = {k: v[pad:pad + h, pad:pad + w].astype(np.float32) for k, v in bg.regions.items()}
    sky0 = bg.sky_mask[pad:pad + h, pad:pad + w].astype(np.float32)
    meta = {"ifov_mrad": sens.ifov_rad * 1e3, "q": sens.q, "gamma_per_km": gamma,
            "solar": _solar(cfg.hour), "fov_deg": [math.degrees(w * sens.ifov_rad), math.degrees(h * sens.ifov_rad)],
            "t_air_k": t_air}
    return SceneFrames(out, masks, truth, sky0, reg, bg.horizon_row, meta)
