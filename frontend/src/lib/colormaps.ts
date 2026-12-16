// Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
// Colour stops matching the server-side (matplotlib) colormaps, low -> high.
const STOPS: Record<string, string[]> = {
  rdbu: ["#67001f", "#b2182b", "#d6604d", "#f4a582", "#fddbc7", "#f7f7f7", "#d1e5f0", "#92c5de", "#4393c3", "#2166ac", "#053061"],
  puor: ["#7f3b08", "#b35806", "#e08214", "#fdb863", "#fee0b6", "#f7f7f7", "#d8daeb", "#b2abd2", "#8073ac", "#542788", "#2d004b"],
  twilight: ["#e2d9e2", "#a8bfcf", "#7393c6", "#5e5bb0", "#4b2b7a", "#2f1436", "#5d1d43", "#8e3a49", "#b56751", "#cb9e86", "#e2d9e2"],
  gray: ["#000000", "#ffffff"],
  ironbow: ["#000000", "#1b0a5a", "#5c0b8a", "#a3128a", "#d73c4f", "#f2731f", "#fbb030", "#fde67a", "#ffffff"],
  magma: ["#000004", "#1c1044", "#4f127b", "#812581", "#b5367a", "#e55064", "#fb8761", "#fec287", "#fcfdbf"],
  viridis: ["#440154", "#482878", "#3e4a89", "#31688e", "#26828e", "#1f9e89", "#35b779", "#6ece58", "#b5de2b", "#fde725"],
  cividis: ["#00224e", "#35456c", "#666970", "#948e77", "#c8b866", "#fee838"],
  terrain: ["#333399", "#0294fa", "#00cc66", "#99eb85", "#fefe98", "#cbb47e", "#80604f", "#a58d87", "#fefefe"],
  blues: ["#f7fbff", "#deebf7", "#c6dbef", "#9ecae1", "#6baed6", "#4292c6", "#2171b5", "#08519c", "#08306b"],
  ylorrd: ["#ffffcc", "#ffeda0", "#fed976", "#feb24c", "#fd8d3c", "#fc4e2a", "#e31a1c", "#bd0026", "#800026"],
  purples: ["#fcfbfd", "#efedf5", "#dadaeb", "#bcbddc", "#9e9ac8", "#807dba", "#6a51a3", "#54278f", "#3f007d"],
  turbo: ["#30123b", "#4662d7", "#36aaf9", "#1ae4b6", "#72fe5e", "#c8ef34", "#faba39", "#f66b19", "#ca2a04", "#7a0403"],
};

export const CMAPS = Object.keys(STOPS);

export function stops(name: string): string[] {
  return STOPS[name] ?? STOPS.viridis;
}

export function cssGradient(name: string): string {
  return `linear-gradient(90deg, ${stops(name).join(", ")})`;
}

/** Plotly colorscale [[0, c0], ..., [1, cN]]. */
export function plotlyScale(name: string): [number, string][] {
  const s = stops(name);
  return s.map((c, k) => [k / (s.length - 1), c]);
}

/** Plotly colorscale, optionally reversed (e.g. rdbu reversed: negative blue, positive red). */
export function plotlyScaleDir(name: string, reverse = false): [number, string][] {
  const s = reverse ? [...stops(name)].reverse() : stops(name);
  return s.map((c, k) => [k / (s.length - 1), c]);
}

const hex = (c: string) => [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16));
const LUTS = new Map<string, Uint8ClampedArray>();

/** 256-entry RGB lookup table, linear between the stops. */
export function lut(name: string, reverse = false): Uint8ClampedArray {
  const key = `${name}:${reverse}`;
  const hit = LUTS.get(key);
  if (hit) return hit;
  const s = (reverse ? [...stops(name)].reverse() : stops(name)).map(hex);
  const out = new Uint8ClampedArray(256 * 3);
  for (let i = 0; i < 256; i++) {
    const t = (i / 255) * (s.length - 1);
    const k = Math.min(Math.floor(t), s.length - 2);
    const f = t - k;
    for (let c = 0; c < 3; c++) out[i * 3 + c] = s[k][c] + (s[k + 1][c] - s[k][c]) * f;
  }
  LUTS.set(key, out);
  return out;
}
