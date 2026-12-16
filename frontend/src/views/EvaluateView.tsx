// Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
/** Evaluate step: every truth-based score of the current run on one page. */
import { Fragment } from "react";
import type { Config, Result } from "../api";
import { ab } from "../components/Abbr";
import Plot, { DARK } from "../components/Plot";
import { fmt } from "../lib/img";
import { PreStrip, SegTable } from "./Strips";

export default function EvaluateView({ res, cfg, error }: { res: Result; cfg: Config; error: string | null }) {
  const ev = res.eval;
  const d = ev.detection;
  const roc = ev.roc;
  return (
    <main className="eval-view">
      {error && <div className="err-box">Last change failed: {error}</div>}
      {!ev.has_truth && <div className="card warn">No truth for this image: {res.meta.source === "upload" ? "mark the targets on the Scene step (mark targets, then click the image)." : "add targets on the Scene step."}</div>}
      <div className="eval-grid">
        {d && (
          <div className="card">
            <div className="card-head"><h3>Detection</h3><span className="hint">{ab(`gate ${cfg.eval.gate_px} px or overlap with the truth footprint`)}</span></div>
            <div className="big-nums">
              <div><b>{fmt(d.pd * 100, 0)}%</b><span>{ab("Pd")} ({d.tp}/{d.n_truth})</span></div>
              <div><b className={d.fp ? "warn" : ""}>{d.fp}</b><span>false alarms / frame</span></div>
              <div><b>{fmt(d.pe_px, 2)}</b><span>position error px</span></div>
              <div><b>{fmt(d.f1, 2)}</b><span>F1</span></div>
            </div>
            <p className="hint">{ab(`Kim et al. 2014 report DR (= Pd), FAR and PE the same way (Table 5). Chain: ${cfg.detect.enhance.toUpperCase()} -> ${res.detect.score_name} -> ${cfg.detect.threshold.method}.`)}</p>
          </div>
        )}
        {roc && (
          <div className="card">
            <div className="card-head"><h3>{ab("ROC: global threshold sweep on the score map")}</h3></div>
            <Plot className="eval-plot" data={[
              { type: "scatter", mode: "lines+markers", x: roc.fa.map((f) => f + 0.5), y: roc.pd, text: roc.threshold.map((t) => `threshold ${t.toFixed(2)}`), line: { color: "#38bdf8", shape: "hv" }, marker: { size: 4 }, name: "sweep", hovertemplate: "%{text}<br>Pd %{y:.2f}, FA %{customdata}<extra></extra>", customdata: roc.fa },
              ...(d ? [{ type: "scatter", mode: "markers", x: [d.fp + 0.5], y: [d.pd], marker: { size: 11, color: "#fb923c", symbol: "diamond" }, name: "current settings", hovertemplate: "current: Pd %{y:.2f}<extra></extra>" }] : []),
            ]} layout={{ ...DARK, margin: { l: 48, r: 12, t: 8, b: 40 }, xaxis: { ...(DARK.xaxis as object), type: "log", title: { text: "false alarms per frame (+0.5)" } }, yaxis: { ...(DARK.yaxis as object), range: [-0.03, 1.05], title: { text: "Pd" } } }} />
          </div>
        )}
        {ev.scr && ev.scr.length > 0 && (
          <div className="card">
            <div className="card-head"><h3>{ab("Filtering gain at each target (SCR, ISCR, BSF)")}</h3></div>
            <table className="score">
              <thead><tr><th>target</th><th>SCR input</th><th>SCR pre-processed</th><th>SCR enhanced</th><th>ISCR</th><th>BSF</th></tr></thead>
              <tbody>{ev.scr.map((r) => (
                <tr key={String(r.truth)}><td>{String(r.truth)} {String(r.kind)}</td><td>{fmt(r.input as number, 1)}</td><td>{fmt(r.pre as number, 1)}</td><td>{fmt(r.enhanced as number, 1)}</td><td>{fmt(r.iscr as number, 2)}</td><td>{fmt(r.bsf as number, 2)}</td></tr>
              ))}</tbody>
            </table>
            <p className="hint">{ab("SCR = (target peak - ring mean) / ring std, ring around the target outside a 3 px guard. ISCR = SCR enhanced / SCR input; BSF = ring std input / ring std enhanced.")}</p>
          </div>
        )}
        {ev.segmentation && (
          <div className="card">
            <div className="card-head"><h3>{ab("Segmentation (IoU vs truth footprint)")}</h3></div>
            <SegTable s={ev.segmentation.post_desmear ?? ev.segmentation.post} label={ev.segmentation.post_desmear ? "final: de-smeared + post-processed" : "final: post-processed"} />
            <p className="hint">Segmentation only: mean IoU {fmt(ev.segmentation.segment.mean_iou, 2)}; after post-processing: {fmt(ev.segmentation.post.mean_iou, 2)}{ev.segmentation.post_desmear ? `; with de-smear: ${fmt(ev.segmentation.post_desmear.mean_iou, 2)}` : ""}.</p>
          </div>
        )}
        <PreStrip res={res} />
        <div className="card">
          <div className="card-head"><h3>Run</h3></div>
          <div className="kv">
            {Object.entries(res.meta.timing_ms).map(([k, v]) => <Fragment key={k}><span>{k}</span><b>{v} ms</b></Fragment>)}
            <span>image</span><b>{res.meta.w} x {res.meta.h}, frame {res.meta.frame + 1}/{res.meta.frames}</b>
          </div>
          {res.meta.notes.map((n, i) => <p key={i} className="hint warn-text">{n}</p>)}
        </div>
      </div>
    </main>
  );
}
