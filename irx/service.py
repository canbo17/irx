# Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
"""Single entry for the web app and the CLI: ``run(config) -> result`` (plain dicts).

Stateless: the config carries everything (synthetic scenes are regenerated from their seed,
uploads travel as a data URL), so the same function serves the local FastAPI app and a
serverless host. Scene + sensor results are cached in-process for fast parameter tweaks.

Pipeline (skills.md Section 2): scene -> degrade -> pre-process -> detect -> segment ->
post-process -> evaluate.
"""

from __future__ import annotations

import base64
import io
import json
import math
import time
from dataclasses import asdict
from functools import lru_cache
from typing import Any

import numpy as np
from numpy.typing import NDArray
from scipy import ndimage

from irx import __version__, presets
from irx.core import scene as sc
from irx.core.radiometry import BANDS
from irx.core.sensor import DegradeConfig, degrade
from irx.detect import enhance as en
from irx.detect import threshold as th
from irx.detect.components import components
from irx.metrics import match, noise_sigma, psnr, roc, scr_table, segmentation
from irx.process import post as pp
from irx.process import pre as pr
from irx.segment import methods as sg

F64 = NDArray[np.float64]
MAX_UPLOAD_SIDE = 640
PRE_INPUTS = ("camera", "optics", "ideal")


# ----------------------------------------------------------------------------- encoding

def img16(a: NDArray[Any]) -> dict[str, Any]:
    """Float image -> uint16 base64 + range + robust display limits (client applies colormaps)."""
    a = np.asarray(a, dtype=np.float64)
    lo, hi = float(np.min(a)), float(np.max(a))
    span = hi - lo or 1.0
    q = np.round((a - lo) / span * 65535).astype("<u2")
    p1, p99 = np.percentile(a, [0.5, 99.5])
    return {"w": a.shape[1], "h": a.shape[0], "bits": 16, "lo": lo, "hi": hi,
            "p_lo": float(p1), "p_hi": float(p99), "b64": base64.b64encode(q.tobytes()).decode()}


def mask8(a: NDArray[Any]) -> dict[str, Any]:
    q = np.clip(np.asarray(a), 0, 255).astype(np.uint8)
    return {"w": q.shape[1], "h": q.shape[0], "bits": 8, "lo": 0, "hi": 255,
            "b64": base64.b64encode(q.tobytes()).decode()}


def frames8(a: NDArray[Any]) -> dict[str, Any]:
    p1, p99 = np.percentile(a, [0.5, 99.5])
    q = np.clip((a - p1) / ((p99 - p1) or 1) * 255, 0, 255).astype(np.uint8)
    return {"n": int(a.shape[0]), "w": int(a.shape[2]), "h": int(a.shape[1]), "lo": float(p1), "hi": float(p99),
            "b64": base64.b64encode(q.tobytes()).decode()}


def _f(x: float | None) -> float | None:
    return None if x is None or not math.isfinite(x) else float(x)


# ----------------------------------------------------------------------------- scene / upload

@lru_cache(maxsize=6)
def _synthetic(scene_json: str, degrade_json: str) -> tuple[sc.SceneFrames, Any, dict[str, Any]]:
    scfg = sc.SceneConfig.from_dict(json.loads(scene_json))
    frames = sc.render(scfg)
    dcfg = DegradeConfig.from_dict(json.loads(degrade_json))
    sensor = scfg.sensor()
    deg = degrade(frames.radiance, sensor, dcfg)
    info = {"counts_per_k": sensor.counts_per_k, "bits": dcfg.bits, "q": sensor.q,
            "ifov_mrad": sensor.ifov_rad * 1e3, "band": scfg.band, "band_um": BANDS[scfg.band],
            "noise_counts": deg.noise_counts}
    return frames, deg, info


def _decode_upload(data_url: str) -> F64:
    from PIL import Image, ImageOps

    raw = base64.b64decode(data_url.split(",", 1)[-1])
    if len(raw) > 12 * 1024 * 1024:
        raise ValueError("image too large (max 12 MB)")
    im = Image.open(io.BytesIO(raw))
    im = ImageOps.exif_transpose(im)
    if im.mode in ("I;16", "I;16B", "I;16L", "I", "F"):
        a = np.asarray(im, dtype=np.float64)
    else:
        a = np.asarray(im.convert("L"), dtype=np.float64)
    h, w = a.shape
    s = MAX_UPLOAD_SIDE / max(h, w)
    if s < 1:
        a = ndimage.zoom(a, s, order=1)
    if min(a.shape) < 32:
        raise ValueError("image too small (min 32 px)")
    return a


def _upload_truth(points: list[dict[str, Any]], shape: tuple[int, int]) -> tuple[list[sc.TruthTarget], NDArray[np.int16]]:
    mask = np.zeros(shape, np.int16)
    out = []
    yy, xx = np.indices(shape)
    for i, p in enumerate(points, start=1):
        x, y, r = float(p["x"]), float(p["y"]), max(float(p.get("r", 3)), 0.5)
        m = (xx - x) ** 2 + (yy - y) ** 2 <= r * r
        if not m.any():
            continue
        mask[m & (mask == 0)] = i
        rows, cols = np.nonzero(m)
        out.append(sc.TruthTarget(i, "marked", x, y, 0.0, 2 * r, float(m.sum()),
                                  (int(cols.min()), int(rows.min()), int(cols.max()), int(rows.max())),
                                  0.0, 1.0, True))
    return out, mask


# ----------------------------------------------------------------------------- run

def run(cfg_in: dict[str, Any]) -> dict[str, Any]:
    cfg = presets.merged(cfg_in)
    t_start = time.perf_counter()
    timing: dict[str, float] = {}
    notes: list[str] = []

    def lap(name: str, t0: float) -> float:
        t1 = time.perf_counter()
        timing[name] = round((t1 - t0) * 1000, 1)
        return t1

    t0 = t_start
    out: dict[str, Any] = {}
    truth: list[sc.TruthTarget] = []
    truth_mask: NDArray[np.int16] | None = None
    kernel: F64 | None = None
    if cfg["source"] == "upload":
        up = cfg.get("upload") or {}
        if not up.get("data"):
            raise ValueError("no uploaded image")
        img = _decode_upload(up["data"])
        stack = img[None]
        k = 0
        src_kind = "camera"
        if up.get("truth"):
            truth, truth_mask = _upload_truth(up["truth"], img.shape)
        out["scene"] = {"counts": img16(img), "truth": [asdict(t) for t in truth],
                        "truth_mask": mask8(truth_mask) if truth_mask is not None else None,
                        "kernel": None, "ideal": None, "blurred": None, "regions": [], "horizon_row": None,
                        "info": {"band": "unknown", "bits": None, "noise_counts": noise_sigma(img)}}
        blurred_ref = ideal_ref = None
    else:
        frames, deg, info = _synthetic(json.dumps(cfg["scene"], sort_keys=True),
                                       json.dumps(cfg["degrade"], sort_keys=True))
        n = deg.counts.shape[0]
        k = int(cfg.get("frame", -1))
        k = n - 1 if k < 0 or k >= n else k
        # what pre-processing (and everything after it) works on: the camera output by default,
        # or a noise-free reference for studies (after optics = blur only; perfect sensor = neither)
        src_kind = cfg["pre"].get("input", "camera")
        if src_kind not in PRE_INPUTS:
            raise ValueError(f"unknown pre-processing input {src_kind!r}")
        stack = {"camera": deg.counts, "optics": deg.blurred, "ideal": deg.ideal}[src_kind].astype(np.float64)
        img = stack[k]
        camera = deg.counts[k].astype(np.float64)
        truth = frames.truth[k]
        truth_mask = frames.masks[k]
        kernel = deg.kernel
        blurred_ref = deg.blurred[k].astype(np.float64)
        ideal_ref = deg.ideal[k].astype(np.float64)
        out["scene"] = {
            "counts": img16(camera), "ideal": img16(ideal_ref), "blurred": img16(blurred_ref),
            "truth": [asdict(t) for t in truth], "truth_mask": mask8(truth_mask),
            "kernel": {"size": list(kernel.shape), "values": kernel.round(6).ravel().tolist()},
            "regions": list(frames.regions.keys()), "horizon_row": frames.horizon_row,
            "info": {**info, **frames.meta},
            "truth_frames": [[{"id": t.id, "x": t.x, "y": t.y, "visible": t.visible} for t in fr] for fr in frames.truth],
        }
        if cfg.get("send_frames") and n > 1:
            out["scene"]["frames"] = frames8(deg.counts)
    t0 = lap("scene", t0)

    # ---------------------------------------------------------------- pre-processing
    stages_out = []
    stage_cfgs = [s for s in cfg["pre"]["stages"] if s.get("on")]
    x = img
    temporal = cfg["detect"]["enhance"] in en.TEMPORAL
    pre_stack = None
    bad_mask = None
    bp = next((s for s in stage_cfgs if s["kind"] == "badpixel"), None)
    if bp is not None and stack.shape[0] > 1:
        bad_mask = pr.badpixel_mask(stack.mean(axis=0), float(bp.get("k", 6.0)))
    for s in stage_cfgs:
        ts = time.perf_counter()
        x = pr.apply(x, s, kernel, bad_mask)
        row: dict[str, Any] = {"kind": s["kind"], "ms": round((time.perf_counter() - ts) * 1000, 1),
                               "noise_sigma": noise_sigma(x), "img": img16(x)}
        if blurred_ref is not None:
            row["psnr_blurred"] = _f(psnr(x, blurred_ref))
            row["psnr_ideal"] = _f(psnr(x, ideal_ref))
        stages_out.append(row)
    if temporal:
        if stack.shape[0] < 2:
            raise ValueError("temporal filters need an image sequence: set Frames >= 2 in the Scene step")
        # the same chain on every frame up to k (temporal filters look back)
        lo = max(0, k - int(cfg["detect"].get("buf", 5)) - int(cfg["detect"].get("lag", 1)))
        pre_stack = stack.copy()
        for i in range(lo, k + 1):
            if i == k:
                pre_stack[i] = x
                continue
            y = stack[i]
            for s in stage_cfgs:
                y = pr.apply(y, s, kernel, bad_mask)
            pre_stack[i] = y
    out["pre"] = {"stages": stages_out, "input": src_kind, "output": img16(x), "input_noise_sigma": noise_sigma(img),
                  "input_psnr_blurred": _f(psnr(img, blurred_ref)) if blurred_ref is not None else None,
                  "input_psnr_ideal": _f(psnr(img, ideal_ref)) if ideal_ref is not None else None}
    pre_img = x
    t0 = lap("pre", t0)

    # ---------------------------------------------------------------- detection
    d = cfg["detect"]
    pol = d.get("polarity", "hot")
    src = pre_stack if pre_stack is not None else pre_img[None]
    kk = k if pre_stack is not None else 0
    sign = -1.0 if pol == "cold" else 1.0
    contrast = en.enhance(d["enhance"], sign * src, kk, d)
    if pol == "both":  # hot and cold targets: run the (often one-sided) filter on both signs, keep the stronger
        contrast = np.maximum(contrast, en.enhance(d["enhance"], -src, kk, d))
    score = en.scr_map(contrast, int(d.get("outer", 21)), int(d.get("guard", 7))) if d.get("score") == "scr" else contrast
    binary, thr = th.binarize(score, d["threshold"], contrast)
    dets, det_labels = components(binary, score, int(d.get("min_area", 1)), int(d.get("max_area", 5000)))
    c, e = np.histogram(score, bins=120, range=tuple(np.percentile(score, [0.1, 99.99])))
    out["detect"] = {
        "contrast": img16(contrast), "score": img16(score), "score_name": "SCR" if d.get("score") == "scr" else "contrast",
        "binary": mask8(binary), "labels": mask8(det_labels),
        "threshold": float(thr) if np.isscalar(thr) else None,
        "threshold_map": img16(thr) if not np.isscalar(thr) else None,
        "hist": {"counts": c.tolist(), "edges": e.tolist()},
        "detections": [dd.dict() for dd in dets], "n_candidates_px": int(binary.sum()),
    }
    if len(dets) >= 250:
        notes.append("More than 250 detections: only the strongest 250 are kept. Raise the threshold.")
    t0 = lap("detect", t0)

    # ---------------------------------------------------------------- segmentation + post
    s = cfg["segment"]
    seg_src = img if s.get("source") == "raw" else pre_img
    seg = _segment(seg_src, dets, det_labels, s, pol)
    out["segment"] = {"labels": mask8(seg)}
    t0 = lap("segment", t0)
    p = cfg["post"]
    post = pp.refine(seg, p)
    ds = p.get("desmear", {})
    post_desmear = None
    if ds.get("on"):
        kern = kernel if (ds.get("psf") == "known" and kernel is not None) else pr.gaussian_kernel(float(ds.get("sigma", 0.8)))
        restored = pr.desmear(seg_src, kern, ds.get("method", "rl"), int(ds.get("iterations", 30)))
        seg2 = _segment(restored, dets, det_labels, s, pol)
        post_desmear = pp.refine(seg2, p)
        out["post"] = {"labels": mask8(post_desmear), "labels_plain": mask8(post), "restored": img16(restored)}
    else:
        out["post"] = {"labels": mask8(post), "labels_plain": None, "restored": None}
    t0 = lap("post", t0)

    # ---------------------------------------------------------------- evaluation
    ev: dict[str, Any] = {"has_truth": bool(truth)}
    if truth and truth_mask is not None:
        gate = float(cfg["eval"].get("gate_px", 3.0))
        m = match(dets, truth, det_labels, truth_mask, gate)
        ev["detection"] = m
        ev["segmentation"] = {"segment": segmentation(seg, truth_mask, truth, m["matches"]),
                              "post": segmentation(post, truth_mask, truth, m["matches"])}
        if post_desmear is not None:
            ev["segmentation"]["post_desmear"] = segmentation(post_desmear, truth_mask, truth, m["matches"])
        maps = {"input": img, "pre": pre_img, "enhanced": sign * contrast if pol != "both" else contrast}
        rows = scr_table(maps, truth, "cold" if pol == "cold" else "hot")
        for r in rows:
            if r.get("input") and r.get("enhanced"):
                r["iscr"] = r["enhanced"] / r["input"] if r["input"] > 0 else None
            if r.get("input_sigma") and r.get("enhanced_sigma"):
                r["bsf"] = r["input_sigma"] / r["enhanced_sigma"]
        ev["scr"] = rows
        if cfg["eval"].get("roc", True):
            ev["roc"] = roc(score, truth, truth_mask, gate, int(d.get("min_area", 1)))
        lap("eval", t0)
    out["eval"] = ev
    timing["total"] = round((time.perf_counter() - t_start) * 1000, 1)
    out["meta"] = {"version": __version__, "w": int(img.shape[1]), "h": int(img.shape[0]),
                   "frames": int(stack.shape[0]), "frame": k, "timing_ms": timing, "notes": notes,
                   "source": cfg["source"], "n_detections": len(dets)}
    return out


def _segment(img: NDArray[np.float64], dets: list[Any], det_labels: NDArray[Any], p: dict[str, Any],
             pol: str) -> NDArray[np.int32]:
    if p.get("method") == "sam":
        from irx.segment import sam

        # classical masks first (region growing): they give SAM the object's extent and stay as the
        # answer for point targets
        coarse = sg.segment(img, dets, det_labels, {**p, "method": p.get("sam_coarse", "grow")}, pol)
        return sam.segment(img, dets, 3, coarse, int(p.get("sam_min_px", 8)), p.get("sam_prompt", "coarse"))
    return sg.segment(img, dets, det_labels, p, pol)


def capabilities() -> dict[str, Any]:
    """What this backend can do beyond the core (the web deployment has no SAM)."""
    from irx.segment import sam

    return {"sam": sam.status()}


def info() -> dict[str, Any]:
    """Everything the UI needs to build its controls."""
    return {
        "version": __version__,
        "scenarios": [{"id": k, "label": v["label"], "domain": v["domain"], "about": v["about"]}
                      for k, v in presets.SCENARIOS.items()],
        "default_scenario": presets.DEFAULT_SCENARIO,
        "configs": {k: presets.scenario_config(k) for k in presets.SCENARIOS},
        "target_kinds": [{"id": k, "label": v["label"], "length_m": v["length_m"]} for k, v in sc.TARGET_KINDS.items()],
        "backgrounds": list(sc.BACKGROUNDS),
        "bands": {k: list(v) for k, v in BANDS.items()},
        "pre_stages": list(pr.STAGES),
        "enhance": {"spatial": list(en.SPATIAL), "temporal": list(en.TEMPORAL)},
        "thresholds": list(th.METHODS),
        "segment": list(sg.METHODS),
        "capabilities": capabilities(),
    }
