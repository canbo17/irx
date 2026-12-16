// Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
/** Side-panel controls shared by every step (adapted from kfNavTool's SensorSides). */
import { ChevronRight } from "lucide-react";
import { useState, type ReactNode } from "react";
import { ab } from "./Abbr";
import NumberField from "./NumberField";
import { mem } from "../lib/mem";

/** A side-panel section that folds; open/closed is remembered for this page load. */
export function Collapse({ id, title, badge, children, start = true }: { id: string; title: ReactNode; badge?: ReactNode; children: ReactNode; start?: boolean }) {
  const [open, setOpen] = useState(() => { const v = mem.getItem(`irx.fold.${id}`); return v === null ? start : v === "1"; });
  const toggle = () => { const v = !open; setOpen(v); mem.setItem(`irx.fold.${id}`, v ? "1" : "0"); };
  return (
    <section className={`fold ${open ? "open" : ""}`}>
      <button className="fold-head" onClick={toggle} aria-expanded={open}>
        <ChevronRight size={14} className="fold-chev" /><h4>{ab(title)}</h4>{badge}
      </button>
      {open && <div className="fold-body">{ab(children)}</div>}
    </section>
  );
}

export function Switch({ on, set, label, hint }: { on: boolean; set: (v: boolean) => void; label: ReactNode; hint?: string }) {
  return (
    <label className="toggle" title={hint}>
      <span>{label}</span>
      <span className="switch"><input type="checkbox" checked={on} onChange={(e) => set(e.target.checked)} /><span /></span>
    </label>
  );
}

/** Slider + exact number field. `log`: the slider moves in log10 (for Pfa and similar). */
export function Slider({ label, value, set, min, max, step, unit, digits = 2, hint, log }: {
  label: ReactNode; value: number; set: (v: number) => void; min: number; max: number; step: number; unit?: string; digits?: number; hint?: string; log?: boolean;
}) {
  const tv = log ? Math.log10(Math.max(value, 1e-300)) : value;
  return (
    <div className="sl" title={hint}>
      <div className="sl-top">
        <span>{label}</span>
        <span className="sl-num"><NumberField value={value} onChange={set} digits={digits} min={min} max={log ? undefined : max} label={String(label)} />{unit && <i>{unit}</i>}</span>
      </div>
      <input type="range" min={log ? Math.log10(min) : min} max={log ? Math.log10(max) : max} step={log ? 0.1 : step} value={tv}
        onChange={(e) => { const v = Number(e.target.value); set(log ? Number((10 ** v).toPrecision(2)) : v); }} />
    </div>
  );
}

export function Sel<T extends string>({ label, value, set, options, hint }: { label: ReactNode; value: T; set: (v: T) => void; options: { id: T; label: string }[]; hint?: string }) {
  return (
    <label className="sel" title={hint}>
      <span>{label}</span>
      <select value={value} onChange={(e) => set(e.target.value as T)}>
        {options.map((o) => <option key={o.id} value={o.id}>{o.label}</option>)}
      </select>
    </label>
  );
}

export function Seg<T extends string>({ value, set, options, small = true }: { value: T; set: (v: T) => void; options: { id: T; label: string; hint?: string }[]; small?: boolean }) {
  return (
    <div className={`seg ${small ? "small" : ""}`}>
      {options.map((o) => <button key={o.id} className={value === o.id ? "on" : ""} title={o.hint} onClick={() => set(o.id)}>{o.label}</button>)}
    </div>
  );
}

export const Hint = ({ children }: { children: ReactNode }) => <p className="hint">{ab(children)}</p>;
