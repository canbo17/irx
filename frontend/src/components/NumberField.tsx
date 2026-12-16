// Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
import { useEffect, useState } from "react";

interface Props {
  value: number;
  onChange: (v: number) => void;
  digits?: number;
  min?: number;
  max?: number;
  step?: number;
  label: string;
  disabled?: boolean;
  className?: string;
}

/** Number input that keeps what is being typed ("-", "0.") and commits valid numbers. */
export default function NumberField({ value, onChange, digits = 3, min, max, step, label, disabled, className }: Props) {
  const [draft, setDraft] = useState<string | null>(null);
  useEffect(() => { setDraft(null); }, [value]);
  const shown = draft ?? (Number.isFinite(value) ? Number(value.toFixed(digits)).toString() : "");
  const commit = (t: string) => {
    const v = Number(t);
    if (t.trim() === "" || !Number.isFinite(v)) return;
    const c = Math.min(max ?? Infinity, Math.max(min ?? -Infinity, v));
    onChange(c);
  };
  return (
    <input className={`num ${className ?? ""}`} type="number" inputMode="decimal" aria-label={label} disabled={disabled}
      value={shown} step={step ?? 10 ** -digits} min={min} max={max}
      onChange={(e) => { setDraft(e.target.value); commit(e.target.value); }}
      onBlur={() => setDraft(null)} />
  );
}
