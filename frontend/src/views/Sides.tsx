// Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
/** Side panels of the pipeline steps: Scene, Sensor, Pre-process, Detect, Segment (skills.md 2). */
import { ArrowDown, ArrowUp, Crosshair, Plus, Trash2, Upload } from "lucide-react";
import { useState, type ChangeEvent } from "react";
import { api, type Config, type DetectCfg, type Info, type Result, type SamStatus, type Stage, type TargetCfg } from "../api";
import { Collapse, Hint, Sel, Seg, Slider, Switch } from "../components/Ctl";
import { fmt } from "../lib/img";

export type Upd = (f: (c: Config) => Config) => void;
export interface SideProps { cfg: Config; upd: Upd; info: Info; res: Result | null }

const BG_LABEL: Record<string, string> = {
  sky: "Sky + clouds", mountain: "Mountains + near field", urban: "City skyline", sea: "Sea + horizon", road: "Road (forward-looking)", topdown: "Ground from above (nadir)",
};

// ------------------------------------------------------------------------------------- scene
export function SceneSide({ cfg, upd, info, res, pickTarget, setPickTarget, scenario, loadScenario }: SideProps & {
  pickTarget: number | null; setPickTarget: (i: number | null) => void; scenario: string; loadScenario: (id: string) => void;
}) {
  const sc = cfg.scene;
  const set = (p: Partial<typeof sc>) => upd((c) => ({ ...c, scene: { ...c.scene, ...p } }));
  const setT = (i: number, p: Partial<TargetCfg>) => set({ targets: sc.targets.map((t, k) => (k === i ? { ...t, ...p } : t)) });
  const sc0 = info.scenarios.find((s) => s.id === scenario);
  const onFile = (e: ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    if (!f) return;
    const rd = new FileReader();
    rd.onload = () => upd((c) => ({ ...c, source: "upload", frame: -1, upload: { data: String(rd.result), name: f.name, truth: [] }, detect: { ...c.detect, enhance: info.enhance.temporal.includes(c.detect.enhance) ? "mmsf" : c.detect.enhance } }));
    rd.readAsDataURL(f);
    e.target.value = "";
  };
  return (
    <>
      <Collapse id="scenario" title="Application scenario">
        <select className="wide" value={cfg.source === "upload" ? "" : scenario} onChange={(e) => loadScenario(e.target.value)}>
          {cfg.source === "upload" && <option value="">(your image)</option>}
          {info.scenarios.map((s) => <option key={s.id} value={s.id}>{s.domain}: {s.label}</option>)}
        </select>
        {cfg.source !== "upload" && sc0 && <Hint>{sc0.about}</Hint>}
        <Hint>A scenario loads a full pipeline (scene, sensor, processing). Every setting below stays editable.</Hint>
      </Collapse>
      <Collapse id="source" title="Image source">
        <Seg value={cfg.source} set={(v) => (v === "upload" && !cfg.upload?.data ? document.getElementById("irx-file")?.click() : upd((c) => ({ ...c, source: v })))}
          options={[{ id: "synthetic", label: "Synthetic scene" }, { id: "upload", label: "Your image" }]} />
        <label className="btn small file-btn"><Upload size={13} />Upload an image (PNG, JPEG, TIFF)<input id="irx-file" type="file" accept="image/png,image/jpeg,image/tiff" onChange={onFile} hidden /></label>
        {cfg.source === "upload" && (
          <>
            <Hint>{cfg.upload?.name ?? "image"}: single frame, no truth. Click the image to mark the real targets; the Evaluate step then scores against your marks. Videos are not supported yet.</Hint>
            <div className="row">
              <span className="hint">{cfg.upload?.truth.length ?? 0} marked</span>
              <button className={`btn small ${pickTarget === -1 ? "primary" : ""}`} onClick={() => setPickTarget(pickTarget === -1 ? null : -1)}><Crosshair size={13} />{pickTarget === -1 ? "marking: click the image" : "mark targets"}</button>
              <button className="btn small" disabled={!cfg.upload?.truth.length} onClick={() => upd((c) => ({ ...c, upload: c.upload && { ...c.upload, truth: [] } }))}>clear</button>
            </div>
          </>
        )}
      </Collapse>
      {cfg.source === "synthetic" && (
        <>
          <Collapse id="bg" title="Background and environment">
            <Sel label="Background" value={sc.background} set={(v) => set({ background: v })} options={info.backgrounds.map((b) => ({ id: b, label: BG_LABEL[b] ?? b }))} />
            <Slider label="Time of day" value={sc.hour} set={(v) => set({ hour: v })} min={0} max={23.5} step={0.5} unit="h" digits={1}
              hint="Solar loading: by day the ground and buildings warm up and clutter grows; at night natural backgrounds cool and smooth out (Kim et al. 2014, Fig. 12-13)" />
            <Slider label="Air temperature" value={sc.air_c} set={(v) => set({ air_c: v })} min={-30} max={45} step={1} unit="°C" digits={0} />
            <Slider label="Humidity" value={sc.humidity_pct} set={(v) => set({ humidity_pct: v })} min={5} max={100} step={1} unit="%" digits={0} hint="Water vapour absorbs LWIR: lower transmittance at range" />
            <Slider label="Visibility" value={sc.visibility_km} set={(v) => set({ visibility_km: v })} min={1} max={50} step={1} unit="km" digits={0} />
            <Slider label="Cloud cover" value={sc.cloud_cover} set={(v) => set({ cloud_cover: v })} min={0} max={0.95} step={0.05} digits={2} />
            <Slider label="Clutter strength" value={sc.clutter} set={(v) => set({ clutter: v })} min={0} max={3} step={0.1} unit="x" digits={1} />
            {sc.background !== "topdown" && <Slider label="Camera elevation" value={sc.elev_deg} set={(v) => set({ elev_deg: v })} min={-6} max={10} step={0.1} unit="°" digits={1} hint="Moves the horizon: positive looks up" />}
            <div className="row"><span className="hint">seed</span><input className="num" type="number" value={sc.seed} onChange={(e) => set({ seed: Math.max(0, Math.round(Number(e.target.value))) })} /><button className="btn small" onClick={() => set({ seed: (sc.seed % 9999) + 1 })}>new scene</button></div>
          </Collapse>
          <Collapse id="targets" title={`Targets (${sc.targets.length})`}>
            <Hint>Physical size, range and temperatures: a target smaller than a pixel becomes a dim point. Pick a target, then click the image to move it.</Hint>
            {sc.targets.map((t, i) => {
              const tr = res?.scene.truth.find((x) => x.id === i + 1);
              return (
                <div key={i} className={`tgt ${pickTarget === i ? "on" : ""}`}>
                  <div className="row">
                    <select value={t.kind} onChange={(e) => setT(i, { kind: e.target.value })}>{info.target_kinds.map((k) => <option key={k.id} value={k.id}>{k.label}</option>)}</select>
                    <button className={`icon-btn ${pickTarget === i ? "on" : ""}`} title="click the image to place" onClick={() => setPickTarget(pickTarget === i ? null : i)}><Crosshair size={13} /></button>
                    <button className="icon-btn" title="remove" onClick={() => set({ targets: sc.targets.filter((_, k) => k !== i) })}><Trash2 size={13} /></button>
                  </div>
                  <Slider label="Range" value={t.range_m} set={(v) => setT(i, { range_m: v })} min={10} max={20000} step={10} unit="m" digits={0} log />
                  <div className="ctl-grid">
                    <label>x px<input type="number" value={t.x} onChange={(e) => setT(i, { x: Number(e.target.value) })} /></label>
                    <label>y px<input type="number" value={t.y} onChange={(e) => setT(i, { y: Number(e.target.value) })} /></label>
                    <label>vx px/frame<input type="number" step={0.1} value={t.vx ?? 0} onChange={(e) => setT(i, { vx: Number(e.target.value) })} /></label>
                    <label>vy px/frame<input type="number" step={0.1} value={t.vy ?? 0} onChange={(e) => setT(i, { vy: Number(e.target.value) })} /></label>
                    <label>heading °<input type="number" step={5} value={t.heading_deg ?? 0} onChange={(e) => setT(i, { heading_deg: Number(e.target.value) })} /></label>
                    <label>signature x<input type="number" step={0.1} min={0} value={t.dt_scale ?? 1} onChange={(e) => setT(i, { dt_scale: Number(e.target.value) })} /></label>
                  </div>
                  {tr && <div className="hint mono">{tr.size_px.toFixed(1)} px long · {tr.area_px.toFixed(1)} px² · ΔT {tr.peak_dt_k.toFixed(1)} K · τ {tr.tau.toFixed(2)}</div>}
                </div>
              );
            })}
            <button className="btn small" onClick={() => set({ targets: [...sc.targets, { kind: "drone", x: Math.round(sc.width / 2), y: Math.round(sc.height / 3), range_m: 400, vx: 0, vy: 0, heading_deg: 0, dt_scale: 1 }] })}><Plus size={13} />Add target</button>
          </Collapse>
          <Collapse id="camera" title="Camera and sequence" start={false}>
            <Seg value={sc.band} set={(v) => set({ band: v })} options={Object.entries(info.bands).map(([k, v]) => ({ id: k, label: `${k.toUpperCase()} ${v[0]}-${v[1]} µm` }))} />
            <div className="ctl-grid">
              <label>width px<input type="number" step={32} value={sc.width} onChange={(e) => set({ width: Number(e.target.value) })} /></label>
              <label>height px<input type="number" step={32} value={sc.height} onChange={(e) => set({ height: Number(e.target.value) })} /></label>
              <label>pitch µm<input type="number" step={1} value={sc.pitch_um} onChange={(e) => set({ pitch_um: Number(e.target.value) })} /></label>
              <label>focal length mm<input type="number" step={1} value={sc.focal_mm} onChange={(e) => set({ focal_mm: Number(e.target.value) })} /></label>
              <label>F-number<input type="number" step={0.1} value={sc.f_number} onChange={(e) => set({ f_number: Number(e.target.value) })} /></label>
              <label>frames<input type="number" min={1} max={32} value={sc.frames} onChange={(e) => set({ frames: Math.max(1, Math.min(32, Math.round(Number(e.target.value)))) })} /></label>
              <label>frame rate Hz<input type="number" step={10} value={sc.fps} onChange={(e) => set({ fps: Number(e.target.value) })} /></label>
              <label>cloud drift px/frame<input type="number" step={0.1} value={sc.cloud_drift[0]} onChange={(e) => set({ cloud_drift: [Number(e.target.value), sc.cloud_drift[1]] })} /></label>
              <label>camera pan x px/frame<input type="number" step={0.1} value={sc.pan[0]} onChange={(e) => set({ pan: [Number(e.target.value), sc.pan[1]] })} /></label>
              <label>camera pan y px/frame<input type="number" step={0.1} value={sc.pan[1]} onChange={(e) => set({ pan: [sc.pan[0], Number(e.target.value)] })} /></label>
            </div>
            {res?.scene.info && (
              <div className="kv">
                <span>IFOV</span><b>{fmt(res.scene.info.ifov_mrad as number, 3)} mrad</b>
                <span>field of view</span><b>{((res.scene.info.fov_deg as number[]) ?? []).map((v) => v.toFixed(1)).join(" x ")} °</b>
                <span>optical sampling Q</span><b>{fmt(res.scene.info.q as number, 2)}</b>
                <span>attenuation γ</span><b>{fmt(res.scene.info.gamma_per_km as number, 3)} /km</b>
              </div>
            )}
          </Collapse>
        </>
      )}
    </>
  );
}

// ------------------------------------------------------------------------------------- sensor
const ZN = ["piston", "tilt x", "tilt y", "defocus", "astig 45°", "astig 0°", "coma y", "coma x"];
export function DegradeSide({ cfg, upd, res }: SideProps) {
  const d = cfg.degrade;
  const set = (p: Partial<typeof d>) => upd((c) => ({ ...c, degrade: { ...c.degrade, ...p } }));
  if (cfg.source === "upload") return <Collapse id="deg-up" title="Sensor"><Hint>Your image already carries its camera's blur and noise; this step applies to synthetic scenes only.</Hint></Collapse>;
  return (
    <>
      <Collapse id="optics" title="Optics blur (PSF)">
        <Seg value={d.psf} set={(v) => set({ psf: v })} options={[{ id: "gaussian", label: "Gaussian (PVF)" }, { id: "zernike", label: "Diffraction + Zernike" }, { id: "none", label: "None" }]} />
        {d.psf === "gaussian" && <Slider label="Sigma" value={d.sigma_px} set={(v) => set({ sigma_px: v })} min={0} max={4} step={0.05} unit="px" hint="Kim et al. 2014 model the point visibility factor (PVF) by Gaussian filtering" />}
        {d.psf === "zernike" && (
          <>
            <Hint>Pupil with Noll Zernike aberrations (waves RMS), computed by the psfEstimationTool code at this camera's sampling Q = λ F# / pitch{res?.scene.info.q ? ` (${(res.scene.info.q as number).toFixed(2)})` : ""}.</Hint>
            {[3, 4, 5, 6, 7].map((j) => (
              <Slider key={j} label={`Z${j + 1} ${ZN[j]}`} value={d.zernike[j] ?? 0} set={(v) => set({ zernike: d.zernike.map((z, k) => (k === j ? v : z)) })} min={-0.5} max={0.5} step={0.01} unit="waves" />
            ))}
          </>
        )}
      </Collapse>
      <Collapse id="smear" title="Smear and jitter">
        <Slider label="Motion smear" value={d.motion_px} set={(v) => set({ motion_px: v })} min={0} max={20} step={0.5} unit="px" digits={1} hint="Platform or line-of-sight motion during the integration time" />
        <Slider label="Smear direction" value={d.motion_deg} set={(v) => set({ motion_deg: v })} min={-90} max={90} step={5} unit="°" digits={0} />
        <Slider label="Jitter (per frame)" value={d.jitter_px} set={(v) => set({ jitter_px: v })} min={0} max={3} step={0.05} unit="px" />
      </Collapse>
      <Collapse id="noise" title="Detector noise">
        <Slider label="NETD" value={d.netd_mk} set={(v) => set({ netd_mk: v })} min={0} max={200} step={5} unit="mK" digits={0} hint="Temporal noise; cooled MWIR ~20 mK, uncooled LWIR ~40-60 mK" />
        <Slider label="FPN offset" value={d.fpn_offset_k} set={(v) => set({ fpn_offset_k: v })} min={0} max={2} step={0.05} unit="K" hint="Residual pixel offset non-uniformity (after factory NUC)" />
        <Slider label="FPN gain" value={d.fpn_gain_pct} set={(v) => set({ fpn_gain_pct: v })} min={0} max={5} step={0.1} unit="%" />
        <Slider label="Column stripes" value={d.column_k} set={(v) => set({ column_k: v })} min={0} max={2} step={0.05} unit="K" />
        <Slider label="Bad pixels" value={d.bad_pixel_pct} set={(v) => set({ bad_pixel_pct: v })} min={0} max={1} step={0.01} unit="%" />
        <div className="ctl-grid">
          <label>ADC bits<input type="number" min={8} max={16} value={d.bits} onChange={(e) => set({ bits: Number(e.target.value) })} /></label>
          <label>noise seed<input type="number" value={d.seed} onChange={(e) => set({ seed: Number(e.target.value) })} /></label>
        </div>
        {res?.scene.info.noise_counts !== undefined && <Hint>{`Temporal noise ${fmt(res.scene.info.noise_counts as number, 2)} counts (${fmt(res.scene.info.counts_per_k as number, 0)} counts per K).`}</Hint>}
      </Collapse>
    </>
  );
}

// ------------------------------------------------------------------------------------- pre-processing
const STAGE_INFO: Record<string, { label: string; hint: string; params: { k: string; label: string; min: number; max: number; step: number; unit?: string }[] }> = {
  badpixel: { label: "Bad-pixel replacement", hint: "De-speckle: pixels far from their 3x3 median are replaced (dead / hot pixels)", params: [{ k: "k", label: "threshold", min: 2, max: 20, step: 0.5, unit: "σ" }] },
  destripe: { label: "Column destriping (NUC)", hint: "Removes column offsets estimated from a horizontal high-pass", params: [{ k: "size", label: "window", min: 3, max: 63, step: 2, unit: "px" }] },
  median: { label: "Median filter", hint: "Impulse / speckle noise; keeps edges", params: [{ k: "size", label: "size", min: 3, max: 9, step: 2, unit: "px" }] },
  gaussian: { label: "Gaussian low-pass", hint: "Matched-filter-like smoothing for point targets (the paper's 3x3 Gaussian pre-filter)", params: [{ k: "sigma", label: "sigma", min: 0.3, max: 4, step: 0.1, unit: "px" }] },
  bilateral: { label: "Bilateral filter", hint: "Edge-preserving smoothing", params: [{ k: "sigma_s", label: "spatial σ", min: 0.5, max: 4, step: 0.25, unit: "px" }, { k: "sigma_r", label: "range σ", min: 1, max: 200, step: 1, unit: "counts" }] },
  lowpass: { label: "Butterworth low-pass", hint: "Frequency domain", params: [{ k: "cutoff", label: "cutoff", min: 0.02, max: 0.5, step: 0.01, unit: "cyc/px" }, { k: "order", label: "order", min: 1, max: 8, step: 1 }] },
  highpass: { label: "Butterworth high-pass", hint: "Removes slow background gradients (keeps the mean level)", params: [{ k: "cutoff", label: "cutoff", min: 0.005, max: 0.2, step: 0.005, unit: "cyc/px" }, { k: "order", label: "order", min: 1, max: 8, step: 1 }] },
  notch: { label: "Stripe notch (FFT)", hint: "Column stripes sit on the vertical-frequency = 0 axis of the spectrum", params: [{ k: "width", label: "notch width", min: 0.001, max: 0.03, step: 0.001, unit: "cyc/px" }, { k: "keep_low", label: "keep below", min: 0, max: 0.1, step: 0.005, unit: "cyc/px" }] },
  desmear: { label: "De-smear (deconvolution)", hint: "Richardson-Lucy or Wiener with the known PSF (synthetic) or a Gaussian guess (psfEstimationTool code)", params: [{ k: "iterations", label: "RL iterations", min: 1, max: 200, step: 1 }, { k: "sigma", label: "Gaussian guess σ", min: 0.3, max: 4, step: 0.1, unit: "px" }, { k: "nsr", label: "Wiener NSR", min: 0.0001, max: 0.2, step: 0.0001 }, { k: "tv", label: "RL TV weight", min: 0, max: 0.05, step: 0.001 }] },
};

export function PreSide({ cfg, upd, res, view, setViewStage }: SideProps & { view: number; setViewStage: (i: number) => void }) {
  const st = cfg.pre.stages;
  const setStages = (s: Stage[]) => upd((c) => ({ ...c, pre: { ...c.pre, stages: s } }));
  const setS = (i: number, p: Partial<Stage>) => setStages(st.map((s, k) => (k === i ? ({ ...s, ...p } as Stage) : s)));
  const move = (i: number, d: number) => { const j = i + d; if (j < 0 || j >= st.length) return; const s = [...st]; [s[i], s[j]] = [s[j], s[i]]; setStages(s); };
  const onIdx = st.map((s, i) => (s.on ? i : -1)).filter((i) => i >= 0);
  return (
    <>
      {res?.meta.source !== "upload" && (
        <Collapse id="pre-input" title="Input to pre-processing">
          <Seg value={cfg.pre.input ?? "camera"} set={(v) => upd((c) => ({ ...c, pre: { ...c.pre, input: v } }))} options={[
            { id: "ideal", label: "Perfect sensor", hint: "No blur, no noise: best case for detection" },
            { id: "optics", label: "After optics", hint: "Blur, smear and jitter only, no noise: isolates the optics" },
            { id: "camera", label: "Camera output", hint: "Realistic (default): blur + noise + FPN + stripes + bad pixels + ADC" },
          ]} />
          <Hint>Everything after this step (detection, segmentation, scores) runs on the chosen image. The camera output is the realistic case; the noise-free options are for studying one effect at a time.</Hint>
        </Collapse>
      )}
      <Collapse id="pre-chain" title="Filter chain (top to bottom)">
        <Hint>Switch filters on, reorder them, tune them. Each switched-on stage can be viewed and is scored against the noise-free image (synthetic scenes).</Hint>
        {st.map((s, i) => {
          const meta = STAGE_INFO[s.kind];
          const outIdx = onIdx.indexOf(i);
          const o = outIdx >= 0 ? res?.pre.stages[outIdx] : undefined;
          return (
            <div key={s.kind} className={`stage ${s.on ? "on" : ""} ${outIdx >= 0 && outIdx === view ? "viewing" : ""}`}>
              <div className="row stage-head">
                <Switch on={s.on} set={(v) => setS(i, { on: v })} label={<b title={meta?.hint}>{meta?.label ?? s.kind}</b>} />
                <span className="grow" />
                <button className="icon-btn" title="move up" onClick={() => move(i, -1)}><ArrowUp size={12} /></button>
                <button className="icon-btn" title="move down" onClick={() => move(i, 1)}><ArrowDown size={12} /></button>
              </div>
              {s.on && (
                <>
                  {s.kind === "desmear" && (
                    <div className="row">
                      <Seg value={String(s.method)} set={(v) => setS(i, { method: v })} options={[{ id: "rl", label: "Richardson-Lucy" }, { id: "wiener", label: "Wiener" }]} />
                      <Seg value={String(s.psf)} set={(v) => setS(i, { psf: v })} options={[{ id: "known", label: "true PSF" }, { id: "gaussian", label: "Gaussian guess" }]} />
                    </div>
                  )}
                  {meta?.params.filter((p) => s.kind !== "desmear" || (p.k === "iterations" || p.k === "tv" ? s.method === "rl" : p.k === "nsr" ? s.method === "wiener" : s.psf === "gaussian" || cfg.source === "upload")).map((p) => (
                    <Slider key={p.k} label={p.label} value={Number(s[p.k] ?? p.min)} set={(v) => setS(i, { [p.k]: v })} min={p.min} max={p.max} step={p.step} unit={p.unit} digits={p.step < 0.01 ? 4 : p.step < 1 ? 2 : 0} />
                  ))}
                  {o && (
                    <div className="row stage-out">
                      <span className="hint mono">noise {fmt(o.noise_sigma, 2)} · PSNR {fmt(o.psnr_blurred ?? null, 1)} dB · {o.ms} ms</span>
                      <button className={`btn small ${outIdx === view ? "primary" : ""}`} onClick={() => setViewStage(outIdx)}>view</button>
                    </div>
                  )}
                </>
              )}
            </div>
          );
        })}
      </Collapse>
    </>
  );
}

// ------------------------------------------------------------------------------------- detection
const ENH: Record<string, string> = {
  mmsf: "M-MSF: mean subtraction (Kim 2014)", median: "Median background subtraction", tophat: "Morphological top-hat",
  maxmedian: "Max-median filter", lcm: "Local contrast (LCM)", dog: "Difference of Gaussians", none: "None (image - median)",
  tcf: "TCF: temporal contrast (Kim 2014)", tvf: "TVF: temporal variance", diff: "Frame difference",
};
const THR: Record<string, string> = {
  hysteresis: "Hysteresis: contrast k1 + SCR k2 (Kim 2014)", otsu: "Otsu", kittler: "Kittler-Illingworth (min. error)", ksigma: "k-sigma (robust)", fixed: "Fixed value", cfar: "CFAR",
};

export function DetectSide({ cfg, upd, info, res }: SideProps) {
  const d = cfg.detect;
  const set = (p: Partial<DetectCfg>) => upd((c) => ({ ...c, detect: { ...c.detect, ...p } }));
  const t = d.threshold;
  const setT = (p: Partial<typeof t>) => set({ threshold: { ...t, ...p } });
  const nFrames = cfg.source === "upload" ? 1 : cfg.scene.frames;
  const temporal = info.enhance.temporal.includes(d.enhance);
  return (
    <>
      <Collapse id="det-enh" title="Target enhancement">
        <Seg value={d.polarity} set={(v) => set({ polarity: v })} options={[{ id: "hot", label: "hot targets", hint: "brighter than the background (white-hot)" }, { id: "cold", label: "cold targets" }, { id: "both", label: "both" }]} />
        <label className="sel"><span>Method</span>
          <select value={d.enhance} onChange={(e) => set({ enhance: e.target.value })}>
            <optgroup label="Spatial (one frame)">{info.enhance.spatial.map((m) => <option key={m} value={m}>{ENH[m] ?? m}</option>)}</optgroup>
            <optgroup label={`Temporal (needs frames: ${nFrames})`}>{info.enhance.temporal.map((m) => <option key={m} value={m} disabled={nFrames < 2}>{ENH[m] ?? m}</option>)}</optgroup>
          </select>
        </label>
        {(d.enhance === "mmsf" || d.enhance === "median") && <Slider label="Background window" value={d.bg_size} set={(v) => set({ bg_size: Math.round(v) | 1 })} min={3} max={81} step={2} unit="px" digits={0} hint="Paper: 11 x 11 moving average. Must be larger than the target" />}
        {(d.enhance === "mmsf" || d.enhance === "tcf") && <Slider label="Gaussian pre-filter" value={d.pre_sigma} set={(v) => set({ pre_sigma: v })} min={0} max={3} step={0.1} unit="px" />}
        {d.enhance === "tophat" && <Slider label="Structuring disk radius" value={d.radius} set={(v) => set({ radius: Math.round(v) })} min={1} max={20} step={1} unit="px" digits={0} />}
        {d.enhance === "maxmedian" && <Slider label="Window" value={d.size} set={(v) => set({ size: Math.round(v) | 1 })} min={3} max={31} step={2} unit="px" digits={0} />}
        {d.enhance === "dog" && <><Slider label="Inner σ" value={d.s1} set={(v) => set({ s1: v })} min={0.3} max={5} step={0.1} unit="px" /><Slider label="Outer σ" value={d.s2} set={(v) => set({ s2: v })} min={1} max={20} step={0.5} unit="px" /></>}
        {(d.enhance === "tcf" || d.enhance === "tvf") && <Slider label="Buffer K (frames)" value={d.buf} set={(v) => set({ buf: Math.round(v) })} min={2} max={16} step={1} digits={0} hint="Paper: K = 5" />}
        {d.enhance === "diff" && <Slider label="Lag" value={d.lag} set={(v) => set({ lag: Math.round(v) })} min={1} max={8} step={1} unit="frames" digits={0} />}
        {temporal && nFrames < 2 && <div className="err-box">Temporal methods need a sequence: set frames &gt; 1 in the Scene step.</div>}
      </Collapse>
      <Collapse id="det-score" title="Score map">
        <Seg value={d.score} set={(v) => set({ score: v })} options={[{ id: "scr", label: "SCR map" }, { id: "contrast", label: "contrast" }]} />
        <Hint>SCR = (contrast - ring mean) / ring std: every pixel is scored against its own local clutter (Kim et al. 2014, Eq. 10).</Hint>
        {d.score === "scr" && <><Slider label="Ring outer window" value={d.outer} set={(v) => set({ outer: Math.round(v) | 1 })} min={9} max={81} step={2} unit="px" digits={0} /><Slider label="Guard window" value={d.guard} set={(v) => set({ guard: Math.round(v) | 1 })} min={1} max={31} step={2} unit="px" digits={0} /></>}
      </Collapse>
      <Collapse id="det-thr" title="Binarization (foreground / background)">
        <Sel label="Method" value={t.method} set={(v) => setT({ method: v })} options={info.thresholds.map((m) => ({ id: m, label: THR[m] ?? m }))} />
        {t.method === "hysteresis" && <><Slider label="k1: candidate contrast" value={t.k1} set={(v) => setT({ k1: v })} min={0.5} max={10} step={0.1} unit="σ" digits={1} hint="Low threshold on the contrast (robust sigmas): finds candidate regions" /><Slider label="k2: region SCR" value={t.k2} set={(v) => setT({ k2: v })} min={1} max={30} step={0.5} digits={1} hint="A candidate region is a target if its peak score exceeds k2 (paper: 7)" /></>}
        {t.method === "ksigma" && <Slider label="k" value={t.k} set={(v) => setT({ k: v })} min={1} max={20} step={0.5} unit="σ" digits={1} />}
        {t.method === "fixed" && <Slider label="Threshold" value={t.value} set={(v) => setT({ value: v })} min={0} max={50} step={0.5} digits={1} />}
        {t.method === "cfar" && (
          <>
            <Seg value={t.variant} set={(v) => setT({ variant: v })} options={[{ id: "ca", label: "CA", hint: "cell averaging" }, { id: "go", label: "GO", hint: "greatest-of: clutter edges" }, { id: "so", label: "SO", hint: "smallest-of: close targets" }, { id: "os", label: "OS", hint: "ordered statistic: robust to outliers (slower)" }]} />
            <Slider label="Pfa" value={t.pfa} set={(v) => setT({ pfa: v })} min={1e-8} max={1e-1} step={0.1} log digits={8} hint="Probability of false alarm per pixel (Gaussian clutter assumption)" />
            <Slider label="Training window" value={t.train} set={(v) => setT({ train: Math.round(v) | 1 })} min={7} max={61} step={2} unit="px" digits={0} />
            <Slider label="Guard window" value={t.guard} set={(v) => setT({ guard: Math.round(v) | 1 })} min={1} max={25} step={2} unit="px" digits={0} />
            {t.variant === "os" && <Slider label="Order statistic" value={t.os_pct} set={(v) => setT({ os_pct: v })} min={50} max={95} step={1} unit="%" digits={0} />}
          </>
        )}
      </Collapse>
      <Collapse id="det-cl" title="Clustering (8-connected)">
        <Slider label="Min area" value={d.min_area} set={(v) => set({ min_area: Math.round(v) })} min={1} max={200} step={1} unit="px" digits={0} />
        <Slider label="Max area" value={d.max_area} set={(v) => set({ max_area: Math.round(v) })} min={5} max={20000} step={5} unit="px" digits={0} log hint="Small-target detection: big regions are clutter (cloud banks, buildings)" />
        {res && <Hint>{`${res.detect.detections.length} detections from ${res.detect.n_candidates_px} candidate pixels.`}</Hint>}
      </Collapse>
    </>
  );
}

// ------------------------------------------------------------------------------------- segmentation + post
function SamBox({ info }: { info: Info }) {
  const [st, setSt] = useState<SamStatus>(info.capabilities.sam);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  if (!st.runtime) return <Hint>SAM (Segment Anything) runs in the desktop app and on a local server only: the model is too large for the web version.</Hint>;
  if (st.models) return null;
  return (
    <div className="sam-box">
      <Hint>{`SAM needs the ${st.model} model (${st.size_mb} MB), downloaded once from Hugging Face and kept on this computer. Images are never sent anywhere.`}</Hint>
      <button className="btn" disabled={busy} onClick={async () => {
        setBusy(true); setErr(null);
        try { setSt(await api.samDownload()); info.capabilities.sam.models = true; } catch (e) { setErr((e as Error).message); } finally { setBusy(false); }
      }}>{busy ? "Downloading..." : `Download SAM model (${st.size_mb} MB)`}</button>
      {err && <div className="err-box">{err}</div>}
    </div>
  );
}

export function SegmentSide({ cfg, upd, info }: SideProps) {
  const s = cfg.segment, p = cfg.post;
  const sam = info.capabilities.sam;
  const samReady = sam.runtime && sam.models;
  const set = (q: Partial<typeof s>) => upd((c) => ({ ...c, segment: { ...c.segment, ...q } }));
  const setP = (q: Partial<typeof p>) => upd((c) => ({ ...c, post: { ...c.post, ...q } }));
  const setD = (q: Partial<typeof p.desmear>) => setP({ desmear: { ...p.desmear, ...q } });
  const LBL: Record<string, string> = { kmeans: "K-means", gmm: "Gaussian mixture (EM)", otsu: "Otsu (per chip)", grow: "Region growing", detection: "Detector mask (no segmentation)" };
  return (
    <>
      <Collapse id="seg" title="Segmentation (per detection)">
        <Hint>Each detection gets a chip; the chosen method separates target pixels from background inside it.</Hint>
        <Sel label="Method" value={s.method} set={(v) => set(v === "sam" ? { method: v, sam_coarse: s.method === "sam" ? s.sam_coarse : s.method } : { method: v })}
          options={[...info.segment.map((m) => ({ id: m, label: LBL[m] ?? m })), ...(samReady || s.method === "sam" ? [{ id: "sam", label: "SAM: Segment Anything (MobileSAM)" }] : [])]} />
        {s.method === "sam" && (
          <>
            <Hint>SAM outlines objects by shape (trained on ordinary photos). Each detection prompts it with its peak and the box of a classical mask. Small targets keep the classical method: SAM cannot resolve a few pixels.</Hint>
            <Sel label="Classical method (small targets, fallback)" value={s.sam_coarse ?? "grow"} set={(v) => set({ sam_coarse: v })} options={info.segment.filter((m) => m !== "detection").map((m) => ({ id: m, label: LBL[m] ?? m }))} />
            <Slider label="SAM from target size" value={s.sam_min_px ?? 8} set={(v) => set({ sam_min_px: Math.round(v) })} min={0} max={40} step={1} unit="px" digits={0} hint="Targets smaller than this (across) use the classical method" />
            <Seg value={s.sam_prompt ?? "coarse"} set={(v) => set({ sam_prompt: v })} options={[{ id: "coarse", label: "point + mask box", hint: "Default: box of the classical mask" }, { id: "det", label: "point + detection box" }, { id: "point", label: "point only" }]} />
          </>
        )}
        {(s.method === "kmeans" || s.method === "gmm" || (s.method === "sam" && (s.sam_coarse === "kmeans" || s.sam_coarse === "gmm"))) && <Slider label="Clusters k" value={s.k} set={(v) => set({ k: Math.round(v) })} min={2} max={6} step={1} digits={0} />}
        {(s.method === "grow" || (s.method === "sam" && (s.sam_coarse ?? "grow") === "grow")) && <Slider label="Level (share of peak)" value={s.frac} set={(v) => set({ frac: v })} min={0.1} max={0.9} step={0.05} hint="0.5 = full width at half maximum" />}
        <Slider label="Chip margin" value={s.pad} set={(v) => set({ pad: Math.round(v) })} min={2} max={30} step={1} unit="px" digits={0} />
        <Seg value={s.source} set={(v) => set({ source: v })} options={[{ id: "pre", label: "on pre-processed" }, { id: "raw", label: "on raw" }]} />
        <SamBox info={info} />
      </Collapse>
      <Collapse id="post" title="Post-processing">
        <Slider label="Opening radius" value={p.open} set={(v) => setP({ open: Math.round(v) })} min={0} max={5} step={1} unit="px" digits={0} hint="Removes thin spurs" />
        <Slider label="Closing radius" value={p.close} set={(v) => setP({ close: Math.round(v) })} min={0} max={5} step={1} unit="px" digits={0} hint="Bridges small gaps" />
        <Slider label="Dilate" value={p.dilate} set={(v) => setP({ dilate: Math.round(v) })} min={0} max={5} step={1} unit="px" digits={0} />
        <Switch on={p.fill} set={(v) => setP({ fill: v })} label="Fill holes" />
        <Switch on={p.largest} set={(v) => setP({ largest: v })} label="Keep the largest part" />
        <Slider label="Min area" value={p.min_area} set={(v) => setP({ min_area: Math.round(v) })} min={1} max={500} step={1} unit="px" digits={0} />
        <Slider label="Max aspect ratio (0 = off)" value={p.max_aspect} set={(v) => setP({ max_aspect: v })} min={0} max={10} step={0.5} digits={1} />
      </Collapse>
      <Collapse id="post-ds" title="De-smear and re-segment">
        <Hint>Deconvolve the image (Richardson-Lucy / Wiener, psfEstimationTool code), then segment again: blur makes targets look larger than they are.</Hint>
        <Switch on={p.desmear.on} set={(v) => setD({ on: v })} label="De-smear before segmenting" />
        {p.desmear.on && (
          <>
            <Seg value={p.desmear.method} set={(v) => setD({ method: v })} options={[{ id: "rl", label: "Richardson-Lucy" }, { id: "wiener", label: "Wiener" }]} />
            <Seg value={p.desmear.psf} set={(v) => setD({ psf: v })} options={[{ id: "known", label: "true PSF" }, { id: "gaussian", label: "Gaussian guess" }]} />
            {p.desmear.method === "rl" && <Slider label="Iterations" value={p.desmear.iterations} set={(v) => setD({ iterations: Math.round(v) })} min={1} max={200} step={1} digits={0} />}
            {(p.desmear.psf === "gaussian" || cfg.source === "upload") && <Slider label="Gaussian σ" value={p.desmear.sigma} set={(v) => setD({ sigma: v })} min={0.3} max={4} step={0.1} unit="px" />}
          </>
        )}
      </Collapse>
    </>
  );
}
