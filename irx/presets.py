# Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
"""Application scenarios: scene + sensor + processing defaults per use case.

Every preset is a complete pipeline config the UI loads and the user then edits. Geometry is for
the default 384 x 288 image, 17 um pitch, 25 mm focal length (IFOV 0.68 mrad).
"""

from __future__ import annotations

import copy
from typing import Any

PRE_DEFAULT: list[dict[str, Any]] = [
    {"kind": "badpixel", "on": True, "k": 6.0},
    {"kind": "destripe", "on": False, "size": 15},
    {"kind": "median", "on": False, "size": 3},
    {"kind": "gaussian", "on": False, "sigma": 0.8},
    {"kind": "bilateral", "on": False, "sigma_s": 1.5, "sigma_r": 20.0},
    {"kind": "lowpass", "on": False, "cutoff": 0.25, "order": 2},
    {"kind": "highpass", "on": False, "cutoff": 0.02, "order": 2},
    {"kind": "notch", "on": False, "width": 0.004, "keep_low": 0.02},
    {"kind": "desmear", "on": False, "method": "rl", "iterations": 20, "psf": "known", "sigma": 0.8,
     "nsr": 0.01, "tv": 0.0},
]

BASE: dict[str, Any] = {
    "source": "synthetic",
    "frame": -1,
    "scene": {"background": "sky", "width": 384, "height": 288, "frames": 1, "fps": 60.0, "seed": 1,
              "band": "lwir", "hour": 14.0, "air_c": 10.0, "humidity_pct": 50.0, "visibility_km": 20.0,
              "cloud_cover": 0.4, "clutter": 1.0, "elev_deg": 3.0, "cloud_drift": [0.3, 0.0],
              "pan": [0.0, 0.0], "pitch_um": 17.0, "focal_mm": 25.0, "f_number": 1.0, "targets": []},
    "degrade": {"psf": "gaussian", "sigma_px": 0.7,
                "zernike": [0.0, 0.0, 0.0, 0.15, 0.05, -0.03, 0.04, -0.02],
                "motion_px": 0.0, "motion_deg": 0.0, "jitter_px": 0.0, "netd_mk": 50.0,
                "fpn_gain_pct": 0.5, "fpn_offset_k": 0.15, "column_k": 0.05, "bad_pixel_pct": 0.02,
                "bits": 14, "seed": 7},
    "pre": {"input": "camera", "stages": PRE_DEFAULT},
    "detect": {"enhance": "mmsf", "bg_size": 11, "pre_sigma": 0.8, "radius": 4, "size": 9,
               "s1": 1.0, "s2": 3.0, "buf": 5, "lag": 1, "polarity": "hot",
               "score": "scr", "outer": 21, "guard": 7,
               "threshold": {"method": "hysteresis", "k1": 3.0, "k2": 6.0, "k": 5.0, "value": 5.0,
                             "variant": "ca", "train": 21, "guard": 7, "pfa": 1e-4, "os_pct": 75.0},
               "min_area": 1, "max_area": 5000},
    "segment": {"method": "kmeans", "k": 3, "pad": 6, "frac": 0.5, "source": "pre"},
    "post": {"open": 0, "close": 0, "fill": True, "largest": True, "dilate": 0, "min_area": 1,
             "max_area": 100000, "max_aspect": 0.0,
             "desmear": {"on": False, "method": "rl", "iterations": 30, "psf": "known", "sigma": 0.8}},
    "eval": {"gate_px": 3.0, "roc": True},
}


def _merge(base: dict[str, Any], over: dict[str, Any]) -> dict[str, Any]:
    out = copy.deepcopy(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def _t(kind: str, x: float, y: float, r: float, **kw: Any) -> dict[str, Any]:
    return {"kind": kind, "x": x, "y": y, "range_m": r, **kw}


# Processing defaults per scenario come from a grid search (2026-12-16) over enhancement, score, threshold,
# size limits, pre-filter chain and segmentation, scored on several frames (F1 for detection, IoU for
# masks). Scenes are set so the tuned chain does very well but not trivially: each note names what
# still breaks it.
_HYST = {"method": "hysteresis", "k1": 3.0}

SCENARIOS: dict[str, dict[str, Any]] = {
    "irst_missile": {
        "label": "IRST: supersonic missile in cloud clutter",
        "domain": "Defense",
        "about": "The paper's case (Kim et al. 2014): staring LWIR camera at 120 Hz, missile plumes crossing "
                 "cloud clutter at 1.4 and 2.6 km. The far one is sub-pixel and sits on cloud edges; the temporal "
                 "contrast filter (TCF) separates it from the slowly drifting clouds. Try M-MSF to see the cloud "
                 "edges come through.",
        "cfg": {"scene": {"background": "sky", "frames": 12, "fps": 120.0, "cloud_cover": 0.55, "hour": 14.0,
                          "elev_deg": 4.0, "cloud_drift": [0.4, 0.1],
                          "targets": [_t("missile", 60, 110, 1400, vx=5.0, vy=0.6, dt_scale=0.6),
                                      _t("missile", 330, 60, 2600, vx=-3.0, vy=0.4, heading_deg=180, dt_scale=0.6)]},
                "detect": {"enhance": "tcf", "buf": 3, "outer": 31, "guard": 9, "max_area": 60,
                           "threshold": {**_HYST, "k2": 10.0}},
                "segment": {"method": "grow", "frac": 0.7, "source": "raw"}},
    },
    "air_defense": {
        "label": "Air defense: aircraft and UAV at long range",
        "domain": "Defense",
        "about": "Sky with broken clouds; a jet at 9 km (a few pixels, SCR below 1 against the clouds) and a "
                 "fixed-wing UAV at 2 km. Six frames: the temporal contrast filter finds both; single-frame "
                 "filters (M-MSF, top-hat) lose the jet in the cloud edges.",
        "cfg": {"scene": {"background": "sky", "frames": 6, "cloud_cover": 0.5, "hour": 11.0, "elev_deg": 5.0,
                          "targets": [_t("aircraft", 120, 90, 9000, heading_deg=8, vx=0.6),
                                      _t("uav", 280, 160, 2000, heading_deg=-170, vx=-1.2)]},
                "detect": {"enhance": "tcf", "buf": 3, "max_area": 60, "threshold": {**_HYST, "k2": 10.0}},
                "segment": {"method": "grow", "frac": 0.7}},
    },
    "counter_uas": {
        "label": "Counter-UAS: small drones over a city skyline",
        "domain": "Defense / security",
        "about": "Evening, urban background with warm windows. Quadcopters at 250 m and 600 m, a fixed-wing UAV "
                 "at 900 m. Local contrast measure (LCM) and SCR hysteresis with a small-target size limit; try "
                 "top-hat + CFAR to see the warm windows come through as false alarms.",
        "cfg": {"scene": {"background": "urban", "frames": 6, "hour": 19.5, "cloud_cover": 0.2, "elev_deg": 2.2,
                          "targets": [_t("drone", 110, 70, 250, vx=0.8), _t("drone", 260, 120, 600, vx=-0.5),
                                      _t("uav", 320, 50, 900, vx=-0.7, heading_deg=180)]},
                "detect": {"enhance": "lcm", "max_area": 60, "threshold": {**_HYST, "k2": 6.0}},
                "segment": {"method": "grow", "frac": 0.7, "source": "raw"}},
    },
    "maritime": {
        "label": "Maritime surveillance: boats near the horizon",
        "domain": "Defense / coast guard",
        "about": "Sea with wave clutter and a sun-glint column at midday; boats at 2.5 km and 4 km, outside the "
                 "glint column. Max-median filter + SCR hysteresis. Push the far boat to 5 km, or move it into "
                 "the glint column (x ~ 200), or switch the band to MWIR (stronger glint) to see it fail.",
        "cfg": {"scene": {"background": "sea", "hour": 13.0, "cloud_cover": 0.2, "elev_deg": -1.6, "clutter": 1.0,
                          "targets": [_t("boat", 80, 116, 2500), _t("boat", 310, 112, 4000, heading_deg=180)]},
                "detect": {"enhance": "maxmedian", "size": 9, "max_area": 60, "threshold": {**_HYST, "k2": 6.0}}},
    },
    "auto_night": {
        "label": "Autonomous vehicle: pedestrians at night",
        "domain": "Automotive",
        "about": "Forward-looking uncooled LWIR camera on a road at night: pedestrians at 30-75 m and a car at "
                 "90 m are large, warm, extended targets; warm poles are the clutter. Max-median filter, k-sigma "
                 "threshold, a minimum size and region growing.",
        "cfg": {"scene": {"background": "road", "hour": 22.0, "cloud_cover": 0.0, "elev_deg": -0.9, "focal_mm": 14.0,
                          "targets": [_t("person", 150, 175, 30), _t("person", 255, 160, 55), _t("person", 210, 150, 75),
                                      _t("car", 222, 150, 90)]},
                "degrade": {"netd_mk": 60.0, "fpn_offset_k": 0.3, "column_k": 0.15},
                "pre": {"stages": [dict(s, on=s["kind"] in ("badpixel", "gaussian")) for s in PRE_DEFAULT]},
                "detect": {"enhance": "maxmedian", "size": 15, "threshold": {"method": "ksigma", "k": 5.0}, "min_area": 4},
                "segment": {"method": "grow", "frac": 0.5, "source": "raw"},
                "post": {"min_area": 6}},
    },
    "auto_day": {
        "label": "Autonomous vehicle: pedestrians on a hot afternoon",
        "domain": "Automotive",
        "about": "Same road at 15:00: the sun-heated asphalt and grass are warmer than people, so pedestrians "
                 "look COLD (dark) and the contrast is lower (the paper's diurnal signature variation). Top-hat "
                 "on cold targets, a high threshold and a minimum size; lane paint and pole bases are the "
                 "clutter. Compare with the night scenario, and try polarity 'hot' to see the people vanish.",
        "cfg": {"scene": {"background": "road", "hour": 15.0, "air_c": 28.0, "cloud_cover": 0.1, "elev_deg": -0.9, "seed": 11,
                          "focal_mm": 14.0,
                          "targets": [_t("person", 172, 175, 30), _t("person", 255, 160, 55), _t("car", 222, 150, 90)]},
                "degrade": {"netd_mk": 60.0, "fpn_offset_k": 0.3, "column_k": 0.15},
                "detect": {"enhance": "tophat", "radius": 8, "polarity": "cold", "score": "contrast",
                           "threshold": {"method": "ksigma", "k": 8.0}, "min_area": 20},
                "segment": {"method": "gmm", "k": 3, "source": "raw"},
                "post": {"min_area": 6}},
    },
    "overwatch": {
        "label": "Drone overwatch: people and vehicles from above",
        "domain": "Drones / search and rescue",
        "about": "Nadir view from a drone at 120 m at night: fields, roads and roofs; people are a few pixels, "
                 "cars tens of pixels, and two people stand close together. Mean subtraction (21 px) and a "
                 "k-sigma threshold on the contrast.",
        "cfg": {"scene": {"background": "topdown", "hour": 23.0, "focal_mm": 19.0,
                          "targets": [_t("person_top", 90, 80, 120), _t("person_top", 100, 90, 120),
                                      _t("person_top", 300, 210, 120), _t("car_top", 200, 150, 120, heading_deg=30)]},
                "detect": {"enhance": "mmsf", "bg_size": 21, "score": "contrast",
                           "threshold": {"method": "ksigma", "k": 8.0}, "max_area": 400},
                "segment": {"method": "kmeans", "k": 3, "source": "raw"}},
    },
    "ground_heater": {
        "label": "Ground surveillance: the paper's 450 C heater at 300 m",
        "domain": "Defense / test range",
        "about": "Kim et al. 2014 measurement setup: a 160 mm gas heater (450 C) at 300 m in front of mountains "
                 "and a near field; change the hour to see the day/night SCR variation of their Fig. 12.",
        "cfg": {"scene": {"background": "mountain", "hour": 12.0, "elev_deg": 0.6, "cloud_cover": 0.3,
                          "targets": [_t("heater", 140, 150, 300), _t("heater", 270, 230, 300)]},
                "detect": {"max_area": 60, "threshold": {**_HYST, "k2": 5.0}},
                "segment": {"method": "kmeans", "k": 3, "source": "raw"}},
    },
}

DEFAULT_SCENARIO = "air_defense"


def scenario_config(sid: str) -> dict[str, Any]:
    if sid not in SCENARIOS:
        raise ValueError(f"unknown scenario {sid!r}")
    return _merge(BASE, SCENARIOS[sid]["cfg"])


def merged(cfg: dict[str, Any]) -> dict[str, Any]:
    """A user config with every missing key filled from the defaults."""
    return _merge(BASE, cfg)
