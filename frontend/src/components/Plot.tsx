// Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
import { mem } from "../lib/mem";
import Plotly from "plotly.js-dist-min";
import { useEffect, useRef, useState } from "react";

export const DARK: Partial<Plotly.Layout> = {
  paper_bgcolor: "rgba(0,0,0,0)",
  plot_bgcolor: "rgba(0,0,0,0)",
  font: { color: "#c9d4de", size: 11, family: "Inter, system-ui, sans-serif" },
  margin: { l: 54, r: 18, t: 12, b: 36 },
  xaxis: { gridcolor: "#263241", zerolinecolor: "#33414f" },
  yaxis: { gridcolor: "#263241", zerolinecolor: "#33414f" },
  legend: { orientation: "h", x: 0, y: 1.12, font: { size: 10 }, bgcolor: "rgba(0,0,0,0)" },
  hoverlabel: { bgcolor: "#0f172a", bordercolor: "#334155", font: { color: "#e2e8f0" } },
};

interface Props {
  data: unknown[];
  layout?: Partial<Plotly.Layout>;
  className?: string;
  onClick?: (pt: { customdata?: unknown; x?: unknown; y?: unknown; curveNumber: number; pointIndex: number }) => void;
  config?: Partial<Plotly.Config>;
  onRelayout?: (e: Record<string, unknown>) => void;
  onReady?: (div: HTMLDivElement) => void;
  onHover?: (pt: { customdata?: unknown; curveNumber: number; pointIndex: number }) => void;
  onUnhover?: () => void;
  /** a click that did not hit a data point (e.g. to clear a selection); drags are ignored */
  onBackgroundClick?: () => void;
  /** don't redraw while the user drags / zooms (3D: a redraw mid-drag resets the camera);
   *  the latest data are drawn as soon as the interaction ends */
  holdWhileDragging?: boolean;
}

export default function Plot({ data, layout, className, onClick, config, onRelayout, onReady, onHover, onUnhover, onBackgroundClick, holdWhileDragging }: Props) {
  const el = useRef<HTMLDivElement>(null);
  const busy = useRef({ down: false, until: 0, pending: false, timer: 0 });
  const [zoomed, setZoomed] = useState(false);
  const [legOff, setLegOff] = useState(() => mem.getItem("psfest.plotlegend") === "1");
  const latest = useRef({ data, layout, config, legOff });
  latest.current = { data, layout, config, legOff };
  const hasLegend = layout?.showlegend === true || (layout?.showlegend !== false && data.length > 1);
  const clickRef = useRef(onClick);
  clickRef.current = onClick;
  const relayoutRef = useRef(onRelayout);
  relayoutRef.current = onRelayout;
  const hoverRef = useRef({ onHover, onUnhover, onBackgroundClick });
  hoverRef.current = { onHover, onUnhover, onBackgroundClick };

  const draw = () => {
    const d = el.current;
    if (!d) return;
    const { data, layout, config, legOff } = latest.current;
    busy.current.pending = false;
    const merged = {
      ...DARK,
      ...layout,
      xaxis: { ...(DARK.xaxis as object), ...((layout?.xaxis as object) ?? {}) },
      yaxis: { ...(DARK.yaxis as object), ...((layout?.yaxis as object) ?? {}) },
      ...(legOff ? { showlegend: false } : {}),
      // keep the user's zoom across redraws (hover, selection); "reset zoom" or a double-click
      // goes back to the ranges given here
      uirevision: (layout as { uirevision?: unknown } | undefined)?.uirevision ?? "keep",
    };
    // Plotly writes zoom ranges back into the layout it is given: hand it a copy, so the
    // caller's ranges (often shared, memoised arrays) stay the full view
    Plotly.react(d, data as Plotly.Data[], structuredClone(merged) as Partial<Plotly.Layout>, {
      displaylogo: false,
      responsive: true,
      modeBarButtonsToRemove: ["select2d", "lasso2d", "autoScale2d"],
      ...config,
    });
  };
  useEffect(() => {
    const b = busy.current;
    if (holdWhileDragging && (b.down || Date.now() < b.until)) { b.pending = true; return; }
    draw();
  }, [data, layout, config, legOff]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    const d = el.current;
    if (!d || !holdWhileDragging) return;
    const b = busy.current;
    const flush = () => { if (b.pending && !b.down && Date.now() >= b.until) draw(); };
    const onDown = () => { b.down = true; };
    const onUp = () => { if (!b.down) return; b.down = false; b.until = Date.now() + 250; clearTimeout(b.timer); b.timer = window.setTimeout(flush, 260); };
    const onWheel = () => { b.until = Date.now() + 400; clearTimeout(b.timer); b.timer = window.setTimeout(flush, 410); };
    d.addEventListener("pointerdown", onDown, true);
    window.addEventListener("pointerup", onUp, true);
    d.addEventListener("wheel", onWheel, { capture: true, passive: true });
    return () => {
      d.removeEventListener("pointerdown", onDown, true);
      window.removeEventListener("pointerup", onUp, true);
      d.removeEventListener("wheel", onWheel, true);
      clearTimeout(b.timer);
    };
  }, [holdWhileDragging]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    const d = el.current as (HTMLDivElement & { on?: (ev: string, fn: (e: unknown) => void) => void }) | null;
    if (!d) return;
    let lastPoint = 0;
    let down: [number, number] | null = null;
    const handler = (e: unknown) => {
      const pt = (e as { points?: { customdata?: unknown; x?: unknown; y?: unknown; curveNumber: number; pointIndex: number }[] }).points?.[0];
      lastPoint = Date.now();
      if (pt && clickRef.current) clickRef.current(pt);
    };
    const onDown = (ev: MouseEvent) => { down = [ev.clientX, ev.clientY]; };
    const onNativeClick = (ev: MouseEvent) => {
      const moved = down ? Math.hypot(ev.clientX - down[0], ev.clientY - down[1]) > 4 : false;
      // plotly_click fires on mouseup, before the browser's click event
      setTimeout(() => { if (!moved && Date.now() - lastPoint > 150) hoverRef.current.onBackgroundClick?.(); }, 0);
    };
    d.addEventListener("mousedown", onDown);
    d.addEventListener("click", onNativeClick);
    // plotly attaches .on after the first react
    const t = setTimeout(() => {
      d.on?.("plotly_click", handler);
      d.on?.("plotly_relayout", (e) => {
        const ks = Object.keys((e as Record<string, unknown>) ?? {});
        if (ks.some((k) => /axis\d*\.range/.test(k))) setZoomed(true);
        else if (ks.some((k) => k.endsWith("autorange"))) setZoomed(false);
        relayoutRef.current?.(e as Record<string, unknown>);
      });
      d.on?.("plotly_hover", (e) => {
        const pt = (e as { points?: { customdata?: unknown; curveNumber: number; pointIndex: number }[] }).points?.[0];
        if (pt) hoverRef.current.onHover?.(pt);
      });
      d.on?.("plotly_unhover", () => hoverRef.current.onUnhover?.());
      if (onReady) onReady(d);
    }, 0);
    const ro = new ResizeObserver(() => { if (d.offsetParent !== null) void Promise.resolve(Plotly.Plots.resize(d)).catch(() => {}); }); // skip while hidden
    ro.observe(d);
    return () => {
      d.removeEventListener("mousedown", onDown);
      d.removeEventListener("click", onNativeClick);
      clearTimeout(t);
      ro.disconnect();
      Plotly.purge(d);
    };
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  /** back to the ranges of the layout (or autorange where the layout sets none) */
  const resetZoom = () => {
    const d = el.current as (HTMLDivElement & { _fullLayout?: Record<string, unknown> }) | null;
    if (!d?._fullLayout) return;
    const lay = (latest.current.layout ?? {}) as Record<string, { range?: unknown } | undefined>;
    const upd: Record<string, unknown> = {};
    for (const k of Object.keys(d._fullLayout).filter((x) => /^[xy]axis\d*$/.test(x))) {
      const r = lay[k]?.range;
      if (r) upd[`${k}.range`] = r; else upd[`${k}.autorange`] = true;
    }
    Plotly.relayout(d, upd);
    setZoomed(false);
  };

  return (
    <div className={`${className ?? "plot"} plot-wrap`}>
      <div ref={el} className="plot-inner" />
      {zoomed && <button className="plot-zoombtn" title="zoom back out to the full plot" onClick={(e) => { e.stopPropagation(); resetZoom(); }}>reset zoom</button>}
      {hasLegend && (
        <button className={`plot-legbtn ${legOff ? "off" : ""}`} title={legOff ? "show the legend" : "hide the legend (more room for the curves)"}
          onClick={(e) => { e.stopPropagation(); const v = !legOff; setLegOff(v); mem.setItem("psfest.plotlegend", v ? "1" : "0"); }}>
          {legOff ? "+ legend" : "− legend"}</button>
      )}
    </div>
  );
}
