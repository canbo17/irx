// Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
/** The only place the UI talks to the computation (FastAPI: `irx serve` locally, Vercel online). */

export interface Img { w: number; h: number; bits: 8 | 16; lo: number; hi: number; p_lo?: number; p_hi?: number; b64: string }
export interface Frames { n: number; w: number; h: number; lo: number; hi: number; b64: string }

export interface TargetCfg {
  kind: string; x: number; y: number; range_m: number; heading_deg?: number; vx?: number; vy?: number;
  range_rate_mps?: number; dt_scale?: number; size_scale?: number;
}
export interface SceneCfg {
  background: string; width: number; height: number; frames: number; fps: number; seed: number; band: string;
  hour: number; air_c: number; humidity_pct: number; visibility_km: number; cloud_cover: number; clutter: number;
  elev_deg: number; cloud_drift: [number, number]; pan: [number, number]; pitch_um: number; focal_mm: number;
  f_number: number; targets: TargetCfg[];
}
export interface DegradeCfg {
  psf: "gaussian" | "zernike" | "none"; sigma_px: number; zernike: number[]; motion_px: number; motion_deg: number;
  jitter_px: number; netd_mk: number; fpn_gain_pct: number; fpn_offset_k: number; column_k: number;
  bad_pixel_pct: number; bits: number; seed: number;
}
export type Stage = { kind: string; on: boolean } & Record<string, number | string | boolean>;
export interface ThresholdCfg { method: string; k1: number; k2: number; k: number; value: number; variant: string; train: number; guard: number; pfa: number; os_pct: number }
export interface DetectCfg {
  enhance: string; bg_size: number; pre_sigma: number; radius: number; size: number; s1: number; s2: number; buf: number; lag: number;
  polarity: "hot" | "cold" | "both"; score: "scr" | "contrast"; outer: number; guard: number; threshold: ThresholdCfg;
  min_area: number; max_area: number;
}
export interface SegmentCfg { method: string; k: number; pad: number; frac: number; source: "pre" | "raw"; sam_coarse?: string; sam_min_px?: number; sam_prompt?: string }
export interface PostCfg {
  open: number; close: number; fill: boolean; largest: boolean; dilate: number; min_area: number; max_area: number; max_aspect: number;
  desmear: { on: boolean; method: string; iterations: number; psf: "known" | "gaussian"; sigma: number };
}
export interface TruthPoint { x: number; y: number; r: number }
export interface Config {
  source: "synthetic" | "upload";
  frame: number;
  scene: SceneCfg;
  upload?: { data: string; name?: string; truth: TruthPoint[] };
  degrade: DegradeCfg;
  pre: { input?: string; stages: Stage[] };
  detect: DetectCfg;
  segment: SegmentCfg;
  post: PostCfg;
  eval: { gate_px: number; roc: boolean };
  send_frames?: boolean;
}

export interface Truth { id: number; kind: string; x: number; y: number; range_m: number; size_px: number; area_px: number; bbox: [number, number, number, number]; peak_dt_k: number; tau: number; visible: boolean }
export interface Det { id: number; x: number; y: number; area: number; bbox: [number, number, number, number]; peak: number; px: number; py: number }
export interface SegScore { per_target: { truth: number; kind: string; det: number | null; iou: number; dice: number; precision: number; recall: number; truth_px: number; seg_px: number }[]; mean_iou: number | null; mean_dice: number | null; pixel_iou: number | null }
export interface StageOut { kind: string; ms: number; noise_sigma: number; img: Img; psnr_blurred?: number | null; psnr_ideal?: number | null }

export interface Result {
  meta: { version: string; w: number; h: number; frames: number; frame: number; timing_ms: Record<string, number>; notes: string[]; source: string; n_detections: number };
  scene: {
    counts: Img; ideal: Img | null; blurred: Img | null; truth: Truth[]; truth_mask: Img | null;
    kernel: { size: [number, number]; values: number[] } | null; regions: string[]; horizon_row: number | null;
    info: Record<string, unknown>; frames?: Frames; truth_frames?: { id: number; x: number; y: number; visible: boolean }[][];
  };
  pre: { stages: StageOut[]; input: string; output: Img; input_noise_sigma: number; input_psnr_blurred: number | null; input_psnr_ideal: number | null };
  detect: {
    contrast: Img; score: Img; score_name: string; binary: Img; labels: Img; threshold: number | null; threshold_map: Img | null;
    hist: { counts: number[]; edges: number[] }; detections: Det[]; n_candidates_px: number;
  };
  segment: { labels: Img };
  post: { labels: Img; labels_plain: Img | null; restored: Img | null };
  eval: {
    has_truth: boolean;
    detection?: { tp: number; fp: number; fn: number; pd: number; precision: number; f1: number; fa_per_frame: number; pe_px: number | null; matches: { truth: number; det: number; dist: number }[]; n_truth: number };
    segmentation?: { segment: SegScore; post: SegScore; post_desmear?: SegScore };
    scr?: Record<string, number | string | null>[];
    roc?: { threshold: number[]; pd: number[]; fa: number[] };
  };
}

export interface Scenario { id: string; label: string; domain: string; about: string }
export interface SamStatus { runtime: boolean; models: boolean; downloading: boolean; error: string | null; size_mb: number; model: string; folder: string }

export interface Info {
  version: string; scenarios: Scenario[]; default_scenario: string; configs: Record<string, Config>;
  target_kinds: { id: string; label: string; length_m: number }[]; backgrounds: string[]; bands: Record<string, [number, number]>;
  pre_stages: string[]; enhance: { spatial: string[]; temporal: string[] }; thresholds: string[]; segment: string[];
  capabilities: { sam: SamStatus };
}

async function j<T>(r: Response): Promise<T> {
  if (!r.ok) {
    let msg = `${r.status} ${r.statusText}`;
    try { const b = await r.json(); if (b?.detail) msg = typeof b.detail === "string" ? b.detail : JSON.stringify(b.detail); } catch { /* not json */ }
    throw new Error(msg);
  }
  return r.json() as Promise<T>;
}

export const api = {
  info: () => fetch("/api/info").then((r) => j<Info>(r)),
  run: (cfg: Config, signal?: AbortSignal) =>
    fetch("/api/run", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(cfg), signal }).then((r) => j<Result>(r)),
  samDownload: () => fetch("/api/sam/download", { method: "POST" }).then((r) => j<SamStatus>(r)),
};
