// Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
/** IR image panel: colormapped canvas, wheel zoom around the cursor, drag to pan, double-click
 *  to fit, hover readout, and overlays (truth circles, detection boxes, label masks) drawn in
 *  image coordinates so they zoom with the picture. Panels sharing a `view` move together. */
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import type { Det, Img, Truth } from "../api";
import { lut } from "../lib/colormaps";
import { fmt, limits, values } from "../lib/img";

export interface View { z: number; cx: number; cy: number }
export const FIT: View = { z: 1, cx: NaN, cy: NaN };

export interface Disp { cmap: string; reverse: boolean; stretch: "auto" | "full"; truth: boolean; dets: boolean; mask: boolean }

/** label colours (categorical, readable on gray and ironbow) */
const PAL = [[56, 189, 248], [250, 204, 21], [244, 114, 182], [52, 211, 153], [251, 146, 60], [167, 139, 250], [248, 113, 113], [45, 212, 191]];

interface Props {
  img: Img;
  title: ReactNode;
  disp: Disp;
  view: View;
  setView: (v: View) => void;
  unit?: string;
  /** draw the image itself as labels (categorical colours) instead of a colormap */
  labels?: boolean;
  /** fixed display range (e.g. a threshold-centred SCR map) */
  range?: [number, number];
  truth?: Truth[];
  dets?: Det[];
  mask?: Img | null;
  maskStyle?: "fill" | "outline";
  onPick?: (x: number, y: number) => void;
  extra?: ReactNode;
  footer?: ReactNode;
}

export default function ImageView({ img, title, disp, view, setView, unit = "", labels, range, truth, dets, mask, maskStyle = "outline", onPick, extra, footer }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const base = useRef<HTMLCanvasElement>(null);
  const over = useRef<HTMLCanvasElement>(null);
  const [size, setSize] = useState({ w: 400, h: 300 });
  const [hover, setHover] = useState<{ x: number; y: number } | null>(null);
  const drag = useRef<{ x: number; y: number; cx: number; cy: number; moved: boolean } | null>(null);
  const data = useMemo(() => values(img), [img]);
  const [lo, hi] = range ?? (labels ? [0, 255] : limits(img, disp.stretch));

  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const ro = new ResizeObserver(() => setSize({ w: el.clientWidth, h: el.clientHeight }));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  useEffect(() => {
    const cv = base.current;
    if (!cv) return;
    cv.width = img.w; cv.height = img.h;
    const ctx = cv.getContext("2d");
    if (!ctx) return;
    const out = ctx.createImageData(img.w, img.h);
    const n = img.w * img.h;
    if (labels) {
      for (let i = 0; i < n; i++) {
        const v = data[i];
        const c = v > 0 ? PAL[(v - 1) % PAL.length] : [12, 18, 32];
        out.data[i * 4] = c[0]; out.data[i * 4 + 1] = c[1]; out.data[i * 4 + 2] = c[2]; out.data[i * 4 + 3] = 255;
      }
    } else {
      const t = lut(disp.cmap, disp.reverse);
      const span = hi - lo || 1;
      for (let i = 0; i < n; i++) {
        const k = Math.max(0, Math.min(255, Math.round(((data[i] - lo) / span) * 255)));
        out.data[i * 4] = t[k * 3]; out.data[i * 4 + 1] = t[k * 3 + 1]; out.data[i * 4 + 2] = t[k * 3 + 2]; out.data[i * 4 + 3] = 255;
      }
    }
    ctx.putImageData(out, 0, 0);
  }, [img, data, disp.cmap, disp.reverse, lo, hi, labels]);

  useEffect(() => {
    const cv = over.current;
    if (!cv) return;
    cv.width = img.w; cv.height = img.h;
    const ctx = cv.getContext("2d");
    if (!ctx) return;
    ctx.clearRect(0, 0, img.w, img.h);
    if (!mask || !disp.mask || mask.w !== img.w) return;
    const m = values(mask);
    const out = ctx.createImageData(img.w, img.h);
    const w = img.w, h = img.h;
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      const i = y * w + x, v = m[i];
      if (!v) continue;
      if (maskStyle === "outline") {
        const edge = x === 0 || y === 0 || x === w - 1 || y === h - 1 || m[i - 1] !== v || m[i + 1] !== v || m[i - w] !== v || m[i + w] !== v;
        if (!edge) continue;
      }
      const c = PAL[(v - 1) % PAL.length];
      out.data[i * 4] = c[0]; out.data[i * 4 + 1] = c[1]; out.data[i * 4 + 2] = c[2];
      out.data[i * 4 + 3] = maskStyle === "outline" ? 255 : 120;
    }
    ctx.putImageData(out, 0, 0);
  }, [mask, img.w, img.h, disp.mask, maskStyle]);

  const fit = Math.min(size.w / img.w, size.h / img.h) || 1;
  const s = fit * view.z;
  const cx = Number.isNaN(view.cx) ? img.w / 2 : view.cx;
  const cy = Number.isNaN(view.cy) ? img.h / 2 : view.cy;
  const tx = size.w / 2 - cx * s, ty = size.h / 2 - cy * s;
  const toImg = (e: { clientX: number; clientY: number }) => {
    const r = box.current!.getBoundingClientRect();
    return { x: (e.clientX - r.left - tx) / s, y: (e.clientY - r.top - ty) / s, mx: e.clientX - r.left, my: e.clientY - r.top };
  };

  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const onWheel = (e: WheelEvent) => {
      e.preventDefault();
      const p = toImg(e);
      const z = Math.min(64, Math.max(1, view.z * Math.exp(-e.deltaY * 0.0015)));
      const s2 = fit * z;
      setView({ z, cx: z === 1 ? NaN : p.x - (p.mx - size.w / 2) / s2, cy: z === 1 ? NaN : p.y - (p.my - size.h / 2) / s2 });
    };
    el.addEventListener("wheel", onWheel, { passive: false });
    return () => el.removeEventListener("wheel", onWheel);
  });

  const hv = hover && hover.x >= 0 && hover.y >= 0 && hover.x < img.w && hover.y < img.h
    ? { x: Math.floor(hover.x), y: Math.floor(hover.y) } : null;
  const hval = hv ? data[hv.y * img.w + hv.x] : null;
  const stroke = Math.max(0.6, 1.4 / s);

  return (
    <div className="iv">
      <div className="iv-head"><span className="iv-title">{title}</span>{extra}</div>
      <div ref={box} className={`iv-box ${onPick ? "pick" : ""}`}
        onPointerDown={(e) => { (e.target as Element).setPointerCapture?.(e.pointerId); drag.current = { x: e.clientX, y: e.clientY, cx, cy, moved: false }; }}
        onPointerMove={(e) => {
          const p = toImg(e); setHover({ x: p.x, y: p.y });
          const d = drag.current;
          if (!d) return;
          const dx = e.clientX - d.x, dy = e.clientY - d.y;
          if (Math.abs(dx) + Math.abs(dy) > 3) d.moved = true;
          if (d.moved && view.z > 1) setView({ z: view.z, cx: d.cx - dx / s, cy: d.cy - dy / s });
        }}
        onPointerUp={(e) => { const d = drag.current; drag.current = null; if (d && !d.moved && onPick) { const p = toImg(e); onPick(p.x, p.y); } }}
        onPointerLeave={() => setHover(null)}
        onDoubleClick={() => setView(FIT)}>
        <div className="iv-layer" style={{ width: img.w, height: img.h, transform: `translate(${tx}px, ${ty}px) scale(${s})` }}>
          <canvas ref={base} />
          <canvas ref={over} />
          <svg viewBox={`0 0 ${img.w} ${img.h}`} width={img.w} height={img.h}>
            {disp.dets && dets?.map((d) => (
              <rect key={`d${d.id}`} x={d.bbox[0] - 1.5} y={d.bbox[1] - 1.5} width={d.bbox[2] - d.bbox[0] + 4} height={d.bbox[3] - d.bbox[1] + 4}
                fill="none" stroke="#fb923c" strokeWidth={stroke} />
            ))}
            {disp.truth && truth?.filter((t) => t.visible).map((t) => (
              <circle key={`t${t.id}`} cx={t.x + 0.5} cy={t.y + 0.5} r={Math.max(4, t.size_px / 2 + 3)} fill="none" stroke="#4ade80" strokeWidth={stroke} strokeDasharray={`${3 * stroke} ${2 * stroke}`} />
            ))}
          </svg>
        </div>
      </div>
      <div className="iv-foot">
        {footer}
        <span className="mono iv-read">{hv ? `x ${hv.x}  y ${hv.y}  ${labels ? (hval ? `label ${hval}` : "background") : `${fmt(hval, 2)} ${unit}`}` : `${img.w} x ${img.h}${view.z > 1 ? `  zoom ${view.z.toFixed(1)}x` : ""}`}</span>
      </div>
    </div>
  );
}
