# Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
"""Scores against the truth.

Detection (Kim et al. 2014, Table 5): detection rate DR = Pd, false alarms per frame (FAR),
position error PE [px]. A detection matches a truth target when its centroid lies within the
gate (max(gate_px, half the target size)) or its region overlaps the target's truth mask;
matching is greedy by distance, one-to-one.
Filtering: SCR = (peak - mu_ring) / sigma_ring at each truth target, the improvement
ISCR = SCR_out / SCR_in and the background suppression factor BSF = sigma_in / sigma_out.
Segmentation: IoU (Jaccard), Dice, pixel precision / recall per truth target.
Images: PSNR against the noise-free reference.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
from numpy.typing import NDArray
from scipy import ndimage

from irx.core.scene import TruthTarget
from irx.detect.components import Detection

F64 = NDArray[np.float64]


def match(dets: list[Detection], truth: list[TruthTarget], det_labels: NDArray[np.int32] | None,
          truth_mask: NDArray[np.int16] | None, gate_px: float = 3.0) -> dict[str, Any]:
    vis = [t for t in truth if t.visible]
    pairs = []
    for t in vis:
        gate = max(gate_px, 0.5 * t.size_px)
        hit: set[int] = set()
        if det_labels is not None and truth_mask is not None and t.bbox[2] >= t.bbox[0]:
            x0, y0, x1, y1 = t.bbox
            sub = det_labels[y0:y1 + 1, x0:x1 + 1][truth_mask[y0:y1 + 1, x0:x1 + 1] == t.id]
            hit = {int(v) for v in np.unique(sub) if v > 0}
        for d in dets:
            dist = math.hypot(d.x - t.x, d.y - t.y)
            if dist <= gate or d.id in hit:
                pairs.append((dist, t.id, d.id))
    pairs.sort()
    used_t: set[int] = set()
    used_d: set[int] = set()
    matches = []
    for dist, ti, di in pairs:
        if ti in used_t or di in used_d:
            continue
        used_t.add(ti)
        used_d.add(di)
        matches.append({"truth": ti, "det": di, "dist": dist})
    tp = len(matches)
    fp = len(dets) - tp
    fn = len(vis) - tp
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / len(vis) if vis else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "pd": rec, "precision": prec,
            "f1": 2 * prec * rec / (prec + rec) if prec + rec else 0.0,
            "fa_per_frame": fp, "pe_px": float(np.mean([m["dist"] for m in matches])) if matches else None,
            "matches": matches, "n_truth": len(vis)}


def segmentation(labels: NDArray[np.int32], truth_mask: NDArray[np.int16], truth: list[TruthTarget],
                 matches: list[dict[str, Any]]) -> dict[str, Any]:
    by_truth = {m["truth"]: m["det"] for m in matches}
    rows = []
    for t in truth:
        if not t.visible:
            continue
        tm = truth_mask == t.id
        d = by_truth.get(t.id)
        pm = labels == d if d else np.zeros_like(tm)
        inter = float(np.sum(tm & pm))
        union = float(np.sum(tm | pm))
        a, b = float(tm.sum()), float(pm.sum())
        rows.append({"truth": t.id, "kind": t.kind, "det": d, "iou": inter / union if union else 0.0,
                     "dice": 2 * inter / (a + b) if a + b else 0.0,
                     "precision": inter / b if b else 0.0, "recall": inter / a if a else 0.0,
                     "truth_px": int(a), "seg_px": int(b)})
    fg_pred = labels > 0
    fg_true = truth_mask > 0
    inter = float(np.sum(fg_pred & fg_true))
    union = float(np.sum(fg_pred | fg_true))
    return {"per_target": rows,
            "mean_iou": float(np.mean([r["iou"] for r in rows])) if rows else None,
            "mean_dice": float(np.mean([r["dice"] for r in rows])) if rows else None,
            "pixel_iou": inter / union if union else None}


def scr_at(img: F64, t: TruthTarget, polarity: str = "hot") -> tuple[float, float]:
    """(SCR, sigma of the background ring) at one target. Ring = window of half-size
    max(10, 2 x target size) around the bbox, outside a guard of 3 px."""
    x0, y0, x1, y1 = t.bbox
    if x1 < x0:
        return float("nan"), float("nan")
    h, w = img.shape
    g = 3
    r = int(max(10, 2 * t.size_px))
    ys, xs = slice(max(y0 - g - r, 0), min(y1 + g + r + 1, h)), slice(max(x0 - g - r, 0), min(x1 + g + r + 1, w))
    win = img[ys, xs]
    ring = np.ones(win.shape, bool)
    ring[max(y0 - g - ys.start, 0):y1 + g + 1 - ys.start, max(x0 - g - xs.start, 0):x1 + g + 1 - xs.start] = False
    if ring.sum() < 8:
        return float("nan"), float("nan")
    tgt = img[max(y0 - 1, 0):y1 + 2, max(x0 - 1, 0):x1 + 2]
    mu, sd = float(win[ring].mean()), float(win[ring].std())
    peak = float(tgt.max() if polarity != "cold" else -tgt.min())
    if polarity == "cold":
        mu = -mu
    return (peak - mu) / max(sd, 1e-9), sd


def scr_table(maps: dict[str, F64], truth: list[TruthTarget], polarity: str) -> list[dict[str, Any]]:
    rows = []
    for t in truth:
        if not t.visible:
            continue
        r: dict[str, Any] = {"truth": t.id, "kind": t.kind}
        for name, m in maps.items():
            s, sd = scr_at(m, t, polarity)
            r[name] = None if math.isnan(s) else s
            r[name + "_sigma"] = None if math.isnan(sd) else sd
        rows.append(r)
    return rows


def psnr(a: F64, ref: F64) -> float:
    rng = float(np.ptp(ref)) or 1.0
    mse = float(np.mean((a - ref) ** 2))
    return 10 * math.log10(rng * rng / mse) if mse > 0 else float("inf")


def roc(score: F64, truth: list[TruthTarget], truth_mask: NDArray[np.int16], gate_px: float,
        min_area: int, n: int = 40) -> dict[str, list[float]]:
    """Pd and false alarms per frame as a global threshold sweeps the score map.

    Fast form of :func:`match`: a target counts as detected when any above-threshold pixel lies
    inside its gate (truth mask grown by the gate radius); a false alarm is a connected
    component (area >= min_area) that touches no gate.
    """
    vis = [t for t in truth if t.visible]
    gate = np.zeros(score.shape, np.int32)
    yy, xx = np.indices(score.shape)
    for t in vis:
        r = max(gate_px, 0.5 * t.size_px)
        g = ((xx - t.x) ** 2 + (yy - t.y) ** 2 <= r * r) | (truth_mask == t.id)
        gate[g & (gate == 0)] = t.id
    lo, hi = np.percentile(score, [95.0, 100.0])
    thr = np.unique(np.concatenate([np.linspace(lo, hi, n), np.percentile(score, [99, 99.5, 99.9, 99.97])]))
    pd, fa = [], []
    st = np.ones((3, 3))
    for t in thr:
        b = score > t
        lab, nl = ndimage.label(b, structure=st)
        if nl and min_area > 1:
            area = np.bincount(lab.ravel(), minlength=nl + 1)
            lab = np.where(area[lab] >= min_area, lab, 0)
        on_gate = lab[gate > 0]
        hit_ids = set(np.unique(gate[(gate > 0) & (lab > 0)]).tolist())
        touching = set(np.unique(on_gate[on_gate > 0]).tolist())
        total = len(np.unique(lab[lab > 0]))
        pd.append(len(hit_ids) / len(vis) if vis else 0.0)
        fa.append(float(total - len(touching)))
    return {"threshold": [float(t) for t in thr], "pd": pd, "fa": fa}


def noise_sigma(x: F64) -> float:
    r = x - ndimage.median_filter(x, 3, mode="reflect")
    return 1.4826 * float(np.median(np.abs(r - np.median(r)))) / 0.8
