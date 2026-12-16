// Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
/** Decoding of the server's base64 images into values (cached per payload). */
import type { Frames, Img } from "../api";

const cache = new WeakMap<object, Float32Array>();

function bytes(b64: string): Uint8Array {
  const s = atob(b64);
  const out = new Uint8Array(s.length);
  for (let i = 0; i < s.length; i++) out[i] = s.charCodeAt(i);
  return out;
}

/** Values in physical units (counts, contrast, SCR...) for 16-bit images; labels for 8-bit. */
export function values(img: Img): Float32Array {
  const hit = cache.get(img);
  if (hit) return hit;
  const b = bytes(img.b64);
  const n = img.w * img.h;
  const out = new Float32Array(n);
  if (img.bits === 16) {
    const dv = new DataView(b.buffer);
    const span = (img.hi - img.lo) / 65535;
    for (let i = 0; i < n; i++) out[i] = img.lo + dv.getUint16(i * 2, true) * span;
  } else {
    for (let i = 0; i < n; i++) out[i] = b[i];
  }
  cache.set(img, out);
  return out;
}

const fcache = new WeakMap<object, Uint8Array>();
export function frameBytes(f: Frames): Uint8Array {
  const hit = fcache.get(f);
  if (hit) return hit;
  const b = bytes(f.b64);
  fcache.set(f, b);
  return b;
}

/** Display limits: robust percentiles from the server, or the full range. */
export function limits(img: Img, mode: "auto" | "full"): [number, number] {
  if (mode === "full" || img.p_lo === undefined || img.p_hi === undefined) return [img.lo, img.hi];
  return img.p_hi > img.p_lo ? [img.p_lo, img.p_hi] : [img.lo, img.hi];
}

export const fmt = (v: number | null | undefined, d = 2): string =>
  v === null || v === undefined || !Number.isFinite(v) ? "—" : Math.abs(v) >= 1e4 || (Math.abs(v) < 1e-3 && v !== 0) ? v.toExponential(2) : v.toFixed(d);
