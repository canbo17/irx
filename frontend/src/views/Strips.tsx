// Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
/** Cards under the image panels of each step: numbers and plots for what the step did. */
import type { Config, Result, SegScore } from "../api";
import { ab } from "../components/Abbr";
import Plot, { DARK } from "../components/Plot";
import { fmt } from "../lib/img";

const Card = ({ title, children, wide }: { title: string; children: React.ReactNode; wide?: boolean }) => (
  <div className={`card ${wide ? "wide" : ""}`}><div className="card-head"><h3>{ab(title)}</h3></div>{ab(children)}</div>
);

export function TruthTable({ res }: { res: Result }) {
  const t = res.scene.truth;
  if (!t.length) return <p className="hint">No truth: {res.meta.source === "upload" ? "mark the targets on the Scene step to score the results." : "add targets on the Scene step."}</p>;
  const synth = res.meta.source !== "upload";
  return (
    <table className="score">
      <thead><tr><th>target</th>{synth && <th>range</th>}<th>size px</th><th>area px²</th>{synth && <th>ΔT at sensor</th>}{synth && <th>τ</th>}<th>x</th><th>y</th></tr></thead>
      <tbody>{t.map((x) => (
        <tr key={x.id} className={x.visible ? "" : "dim"}><td>{x.id} {x.kind}</td>{synth && <td>{x.range_m >= 1000 ? `${(x.range_m / 1000).toFixed(2)} km` : `${x.range_m.toFixed(0)} m`}</td>}<td>{fmt(x.size_px, 1)}</td><td>{fmt(x.area_px, 1)}</td>{synth && <td>{fmt(x.peak_dt_k, 1)} K</td>}{synth && <td>{fmt(x.tau, 2)}</td>}<td>{fmt(x.x, 1)}</td><td>{fmt(x.y, 1)}</td></tr>
      ))}</tbody>
    </table>
  );
}

export function SceneStrip({ res }: { res: Result }) {
  const i = res.scene.info;
  return (
    <>
      <Card title="Truth targets (this frame)" wide><TruthTable res={res} /></Card>
      {res.meta.source !== "upload" && (
        <Card title="Scene">
          <div className="kv">
            <span>band</span><b>{String(i.band).toUpperCase()} {(i.band_um as number[])?.join("-")} µm</b>
            <span>air</span><b>{fmt((i.t_air_k as number) - 273.15, 1)} °C</b>
            <span>solar loading</span><b>{fmt(i.solar as number, 2)}</b>
            <span>attenuation γ</span><b>{fmt(i.gamma_per_km as number, 3)} /km</b>
            <span>IFOV</span><b>{fmt(i.ifov_mrad as number, 3)} mrad</b>
            <span>regions</span><b>{res.scene.regions.join(", ") || "—"}</b>
          </div>
        </Card>
      )}
    </>
  );
}

export function DegradeStrip({ res }: { res: Result }) {
  const k = res.scene.kernel;
  const i = res.scene.info;
  return (
    <>
      {k && (
        <Card title="Total blur kernel (PSF and smear)">
          <Plot className="mini-plot" data={[{ type: "heatmap", z: Array.from({ length: k.size[0] }, (_, r) => k.values.slice(r * k.size[1], (r + 1) * k.size[1])), colorscale: "Viridis", showscale: false }]}
            layout={{ ...DARK, margin: { l: 28, r: 8, t: 6, b: 24 }, yaxis: { ...(DARK.yaxis as object), autorange: "reversed", scaleanchor: "x" } }} />
          <p className="hint">{k.size[0]} x {k.size[1]} px; centre pixel holds {fmt(Math.max(...k.values) * 100, 1)} % of a point's energy (PVF).</p>
        </Card>
      )}
      <Card title="Noise">
        <div className="kv">
          <span>temporal (NETD)</span><b>{fmt(i.noise_counts as number, 2)} counts</b>
          <span>gain</span><b>{fmt(i.counts_per_k as number, 0)} counts / K</b>
          <span>measured in image</span><b>{fmt(res.pre.input_noise_sigma, 2)} counts</b>
          <span>PSNR vs blurred, noise-free</span><b>{fmt(res.pre.input_psnr_blurred, 1)} dB</b>
          <span>PSNR vs perfect sensor</span><b>{fmt(res.pre.input_psnr_ideal, 1)} dB</b>
        </div>
      </Card>
      <Card title="Truth targets" wide><TruthTable res={res} /></Card>
    </>
  );
}

export function PreStrip({ res }: { res: Result }) {
  const p = res.pre;
  return (
    <Card title="Stage by stage" wide>
      <table className="score">
        <thead><tr><th>stage</th><th>noise σ (counts)</th><th>PSNR vs blurred, noise-free</th><th>PSNR vs perfect sensor</th><th>time</th></tr></thead>
        <tbody>
          <tr><td>input</td><td>{fmt(p.input_noise_sigma, 2)}</td><td>{fmt(p.input_psnr_blurred, 2)} dB</td><td>{fmt(p.input_psnr_ideal, 2)} dB</td><td /></tr>
          {p.stages.map((s, i) => <tr key={i}><td>{i + 1}. {s.kind}</td><td>{fmt(s.noise_sigma, 2)}</td><td>{fmt(s.psnr_blurred ?? null, 2)} dB</td><td>{fmt(s.psnr_ideal ?? null, 2)} dB</td><td>{s.ms} ms</td></tr>)}
        </tbody>
      </table>
      <p className="hint">Noise σ is measured in the image (robust, from a 3x3 median residual). PSNR needs the noise-free reference, so it exists for synthetic scenes only. De-smearing is scored against the perfect sensor.</p>
    </Card>
  );
}

export function DetectStrip({ res, cfg }: { res: Result; cfg: Config }) {
  const h = res.detect.hist;
  const x = h.edges.slice(0, -1).map((e, i) => 0.5 * (e + h.edges[i + 1]));
  const thr = res.detect.threshold;
  const matched = new Map(res.eval.detection?.matches.map((m) => [m.det, m.truth]) ?? []);
  return (
    <>
      <Card title={`${res.detect.score_name} histogram`}>
        <Plot className="mini-plot" data={[{ type: "bar", x, y: h.counts.map((c) => Math.max(c, 0.5)), marker: { color: "#38bdf8" }, hovertemplate: "%{x:.2f}: %{y}<extra></extra>" }]}
          layout={{ ...DARK, margin: { l: 40, r: 8, t: 6, b: 28 }, bargap: 0, yaxis: { ...(DARK.yaxis as object), type: "log", title: { text: "pixels" } },
            shapes: thr !== null ? [{ type: "line", x0: thr, x1: thr, yref: "paper", y0: 0, y1: 1, line: { color: "#fb923c", width: 2 } }] : [] }} />
        <p className="hint">{thr !== null ? `Threshold ${fmt(thr, 2)} (orange)${cfg.detect.threshold.method === "hysteresis" ? ": the k2 level on region peaks" : ""}.` : "CFAR: the threshold changes per pixel."}</p>
      </Card>
      <Card title={`Detections (${res.detect.detections.length})`} wide>
        <div className="scroll-y">
          <table className="score">
            <thead><tr><th>#</th><th>x</th><th>y</th><th>area px</th><th>peak {res.detect.score_name}</th><th>truth</th></tr></thead>
            <tbody>{res.detect.detections.slice(0, 60).map((d) => (
              <tr key={d.id}><td>{d.id}</td><td>{fmt(d.x, 1)}</td><td>{fmt(d.y, 1)}</td><td>{d.area}</td><td>{fmt(d.peak, 1)}</td>
                <td className={res.eval.has_truth ? (matched.has(d.id) ? "ok" : "warn") : ""}>{res.eval.has_truth ? (matched.has(d.id) ? `target ${matched.get(d.id)}` : "false alarm") : "—"}</td></tr>
            ))}</tbody>
          </table>
        </div>
      </Card>
      {res.eval.detection && (
        <Card title="Score">
          <div className="kv">
            <span>Pd</span><b>{fmt(res.eval.detection.pd * 100, 0)} % ({res.eval.detection.tp}/{res.eval.detection.n_truth})</b>
            <span>false alarms</span><b className={res.eval.detection.fp ? "warn" : ""}>{res.eval.detection.fp}</b>
            <span>position error</span><b>{fmt(res.eval.detection.pe_px, 2)} px</b>
          </div>
        </Card>
      )}
    </>
  );
}

export function SegTable({ s, label }: { s: SegScore; label?: string }) {
  return (
    <>
      {label && <p className="sub-h">{label}</p>}
      <table className="score">
        <thead><tr><th>target</th><th>IoU</th><th>Dice</th><th>precision</th><th>recall</th><th>truth px</th><th>segmented px</th></tr></thead>
        <tbody>
          {s.per_target.map((r) => <tr key={r.truth}><td>{r.truth} {r.kind}{r.det ? "" : " (missed)"}</td><td>{fmt(r.iou, 2)}</td><td>{fmt(r.dice, 2)}</td><td>{fmt(r.precision, 2)}</td><td>{fmt(r.recall, 2)}</td><td>{r.truth_px}</td><td>{r.seg_px}</td></tr>)}
          <tr className="grp"><td>mean IoU {fmt(s.mean_iou, 2)} · mean Dice {fmt(s.mean_dice, 2)} · all-pixel IoU {fmt(s.pixel_iou, 2)}</td><td colSpan={6} /></tr>
        </tbody>
      </table>
    </>
  );
}

export function SegmentStrip({ res }: { res: Result }) {
  const s = res.eval.segmentation;
  if (!s) return <Card title="Segmentation" wide><p className="hint">No truth to score against.</p></Card>;
  return (
    <>
      <Card title="Segmentation vs truth footprint" wide>
        <SegTable s={s.segment} label="segmentation only" />
        <SegTable s={s.post} label="after post-processing" />
        {s.post_desmear && <SegTable s={s.post_desmear} label="de-smeared, re-segmented, post-processed (final)" />}
      </Card>
      <Card title="About the truth footprint">
        <p className="hint">The truth mask is the target's geometric footprint before blur: pixels at least half covered (or the best-covered pixel of a sub-pixel target). Blur spreads a target over more pixels, so segmenting a blurred image overestimates its size; de-smearing pulls it back.</p>
      </Card>
    </>
  );
}
