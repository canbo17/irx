// Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
// Minimal typing for the prebuilt Plotly bundle (no @types for plotly.js-dist-min).
declare module "plotly.js-dist-min" {
  namespace Plotly {
    type Layout = Record<string, unknown>;
    type Data = Record<string, unknown>;
    type Config = Record<string, unknown>;
  }
  const Plotly: {
    react(el: HTMLElement, data: unknown[], layout?: Partial<Plotly.Layout>, config?: object): Promise<void>;
    restyle(el: HTMLElement, update: Record<string, unknown>, traces?: number[]): Promise<void>;
    relayout(el: HTMLElement, update: Record<string, unknown>): Promise<void>;
    purge(el: HTMLElement): void;
    toImage(el: HTMLElement, opts: { format: "png" | "svg" | "jpeg"; width?: number; height?: number; scale?: number }): Promise<string>;
    Plots: { resize(el: HTMLElement): void };
  };
  export default Plotly;
}
