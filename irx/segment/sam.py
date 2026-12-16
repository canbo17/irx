# Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
"""Segment Anything (SAM) as a segmentation option: MobileSAM in ONNX, run with onnxruntime on the CPU.

Local / desktop only. The web deployment has no onnxruntime, ``available()`` is then False and the UI
hides the option. The model files (MIT ONNX export of the Apache-2.0 MobileSAM weights, ~44 MB) are not
shipped: ``download()`` fetches them once, from a pinned Hugging Face revision, and checks SHA-256.

How it is used here (Kirillov et al. 2023; Zhang et al. 2023, MobileSAM):
- the whole image (after pre-processing) is stretched to 0-255 gray, resized so its longest side is
  1024 px, and encoded once (cached by content);
- every detection becomes a prompt: its peak as a positive point plus its box, widened a little;
- of SAM's candidate masks the one with the best predicted IoU is kept, but SAM's object-scale masks
  are rejected when they are much larger than the box (SAM happily returns "the cloud" or "the road").
SAM never decides what is a target: detection stays with the IR detectors.
"""

from __future__ import annotations

import hashlib
import os
import threading
import urllib.request
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray
from scipy import ndimage

REPO = "https://huggingface.co/Acly/MobileSAM/resolve/0d3b403339b4674a82493d5e97964dd78089ddc8"
FILES = {
    "mobile_sam_image_encoder.onnx": "580f5fb648ea1062c0aabc26217aed56921985f03f0cbbd852bba81d760cc749",
    "sam_mask_decoder_multi.onnx": "8976b90a87ba50a6a72217a5ff994f7d25ce16f2229fcc1ed259e1294c622ffe",
}
SIZE_MB = 44
LONG_SIDE = 1024
MAX_BOX_GROWTH = 6.0  # reject a SAM mask covering more than this x the (widened) prompt box

_lock = threading.Lock()
_state: dict[str, Any] = {"downloading": False, "error": None}


def model_dir() -> Path:
    """Where the model files live: $IRX_MODELS, else the user's cache folder."""
    if os.environ.get("IRX_MODELS"):
        return Path(os.environ["IRX_MODELS"])
    if os.uname().sysname == "Darwin":
        return Path.home() / "Library" / "Caches" / "irExploitTool" / "models"
    return Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "irx" / "models"


def runtime_ok() -> bool:
    try:
        import onnxruntime  # noqa: F401
    except ImportError:
        return False
    return True


def models_ok() -> bool:
    return all((model_dir() / f).is_file() for f in FILES)


def status() -> dict[str, Any]:
    rt = runtime_ok()
    return {"runtime": rt, "models": rt and models_ok(), "downloading": _state["downloading"],
            "error": _state["error"], "size_mb": SIZE_MB, "model": "MobileSAM (ONNX)",
            "folder": str(model_dir()) if rt else ""}  # no server paths on the web


def available() -> bool:
    return runtime_ok() and models_ok()


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download() -> dict[str, Any]:
    """Fetch the model files once (blocking); verified by SHA-256, written atomically."""
    if not runtime_ok():
        raise RuntimeError("onnxruntime is not installed: SAM runs in the desktop app / local server only")
    with _lock:
        if models_ok():
            return status()
        _state.update(downloading=True, error=None)
        try:
            d = model_dir()
            d.mkdir(parents=True, exist_ok=True)
            for name, sha in FILES.items():
                dest = d / name
                if dest.is_file() and _sha256(dest) == sha:
                    continue
                tmp = dest.with_suffix(".part")
                req = urllib.request.Request(f"{REPO}/{name}", headers={"User-Agent": "irExploitTool"})
                with urllib.request.urlopen(req, timeout=120) as r, tmp.open("wb") as f:
                    while chunk := r.read(1 << 20):
                        f.write(chunk)
                if _sha256(tmp) != sha:
                    tmp.unlink(missing_ok=True)
                    raise RuntimeError(f"checksum mismatch for {name}: download rejected")
                tmp.replace(dest)
            _sessions.cache_clear()
        except Exception as e:
            _state["error"] = str(e)
            raise
        finally:
            _state["downloading"] = False
    return status()


@lru_cache(maxsize=1)
def _sessions() -> tuple[Any, Any]:
    import onnxruntime as ort

    opt = ort.SessionOptions()
    opt.log_severity_level = 3
    prov = ["CPUExecutionProvider"]
    d = model_dir()
    enc = ort.InferenceSession(str(d / "mobile_sam_image_encoder.onnx"), opt, providers=prov)
    dec = ort.InferenceSession(str(d / "sam_mask_decoder_multi.onnx"), opt, providers=prov)
    return enc, dec


def to_gray8(img: NDArray[np.float64]) -> NDArray[np.float32]:
    """IR counts -> 0..255 gray (robust 0.5 / 99.5 % stretch), the way a viewer would show it."""
    lo, hi = np.percentile(img, [0.5, 99.5])
    return (np.clip((img - lo) / max(hi - lo, 1e-9), 0, 1) * 255).astype(np.float32)


_emb_cache: dict[str, tuple[NDArray[np.float32], float]] = {}


def embed(gray: NDArray[np.float32]) -> tuple[NDArray[np.float32], float]:
    """Image embedding (1, 256, 64, 64) and the resize factor; cached by image content."""
    key = hashlib.sha1(gray.tobytes() + str(gray.shape).encode()).hexdigest()
    if key in _emb_cache:
        return _emb_cache[key]
    h, w = gray.shape
    s = LONG_SIDE / max(h, w)
    nh, nw = round(h * s), round(w * s)
    big = ndimage.zoom(gray, (nh / h, nw / w), order=1)[:nh, :nw]
    rgb = np.repeat(big[..., None], 3, axis=2).astype(np.float32)
    enc, _ = _sessions()
    e = enc.run(None, {"input_image": rgb})[0]
    if len(_emb_cache) > 8:
        _emb_cache.pop(next(iter(_emb_cache)))
    _emb_cache[key] = (e, s)
    return e, s


def segment(img: NDArray[np.float64], dets: list[Any], pad: int = 3, coarse: NDArray[np.int32] | None = None,
            min_size: int = 8, prompt: str = "coarse") -> NDArray[np.int32]:
    """Instance labels from SAM, one prompt per detection.

    prompt "coarse": peak point + the box of the classical mask (``coarse``, same ids as ``dets``), so SAM
    gets the object's rough extent rather than only its warmest part; "det": peak + detection box;
    "point": peak only. Targets smaller than ``min_size`` px across keep the classical mask: SAM's
    features are ~16 px cells at 1024 px, too coarse for point targets.
    """
    if not available():
        raise RuntimeError("SAM is not available: download the model (Segment step) in the desktop app / local server")
    h, w = img.shape
    out = np.zeros((h, w), np.int32)
    todo = []
    for d in dets:
        cm = coarse == d.id if coarse is not None else None
        if cm is not None and cm.any():
            ys, xs = np.nonzero(cm)
            box = (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max()))
        else:
            box = d.bbox
        if max(box[2] - box[0], box[3] - box[1]) + 1 < min_size and cm is not None:
            out[cm & (out == 0)] = d.id  # point target: classical mask
            continue
        todo.append((d, box if prompt == "coarse" else d.bbox))
    if not todo:
        return out
    e, s = embed(to_gray8(img))
    _, dec = _sessions()
    for d, (x0, y0, x1, y1) in todo:
        x0, y0 = max(x0 - pad, 0), max(y0 - pad, 0)
        x1, y1 = min(x1 + pad, w - 1), min(y1 + pad, h - 1)
        # pixel centres at integer coordinates; SAM's coordinates are pixel-corner based (+0.5)
        if prompt == "point":
            pts = np.array([[[d.px + 0.5, d.py + 0.5], [0, 0]]], np.float32) * s
            lab = np.array([[1, -1]], np.float32)
        else:
            pts = np.array([[[d.px + 0.5, d.py + 0.5], [x0, y0], [x1 + 1, y1 + 1]]], np.float32) * s
            lab = np.array([[1, 2, 3]], np.float32)
        masks, iou, _ = dec.run(None, {
            "image_embeddings": e, "point_coords": pts, "point_labels": lab,
            "mask_input": np.zeros((1, 1, 256, 256), np.float32), "has_mask_input": np.zeros(1, np.float32),
            "orig_im_size": np.array([h, w], np.float32)})
        box_area = (x1 - x0 + 1) * (y1 - y0 + 1)
        best = None
        for j in np.argsort(-iou[0]):
            m = masks[0, j] > 0.0
            if m.any() and m.sum() <= MAX_BOX_GROWTH * box_area and m[d.py, d.px]:
                best = m
                break
        if best is None and coarse is not None:  # SAM leaked or missed the peak: keep the classical mask
            best = coarse == d.id
        if best is not None and best.any():
            if best[d.py, d.px]:
                lab_cc, _ = ndimage.label(best, structure=np.ones((3, 3)))
                best = lab_cc == lab_cc[d.py, d.px]
            out[best & (out == 0)] = d.id
    return out
