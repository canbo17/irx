// Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
/** Every image the pipeline produces, in pipeline order, and the step (tab) where it first exists.
 *  Panels on every tab offer the layers available up to that step: left = the step's input,
 *  right = the step's output by default. */
import type { Img, Result } from "../api";

export type StepTab = "scene" | "sensor" | "pre" | "detect" | "segment";
export const STEP_ORDER: StepTab[] = ["scene", "sensor", "pre", "detect", "segment"];

export type LayerId = "ideal" | "truth" | "optics" | "camera" | "pre" | "contrast" | "score" | "binary" | "thrmap" | "restored" | "masks";

export interface LayerDef { id: LayerId; short: string; label: string; step: StepTab; hint: string; labels?: boolean; unit?: string }

export const LAYERS: LayerDef[] = [
  { id: "truth", short: "Truth", label: "Truth footprints", step: "scene", hint: "Target pixels only, one colour per target (at least half covered before blur; best pixel for sub-pixel targets): what the scores compare against", labels: true },
  { id: "ideal", short: "Perfect", label: "Perfect sensor", step: "scene", hint: "The scene as a perfect camera would see it: no blur, no noise" },
  { id: "optics", short: "Optics", label: "After optics", step: "sensor", hint: "Perfect sensor blurred by the PSF, motion smear and jitter; still noise-free" },
  { id: "camera", short: "Camera", label: "Camera output", step: "sensor", hint: "After optics + temporal noise (NETD), fixed-pattern noise, stripes, bad pixels and the ADC" },
  { id: "pre", short: "Pre", label: "Pre-processed", step: "pre", hint: "Output of the switched-on filter chain (the 'view' button in the side panel picks a stage)" },
  { id: "contrast", short: "Enh", label: "Enhanced (contrast)", step: "detect", hint: "Background suppressed: target enhancement output", unit: "counts" },
  { id: "score", short: "Score", label: "Score map", step: "detect", hint: "SCR map (or the contrast) that the threshold is applied to", unit: "" },
  { id: "thrmap", short: "Thr", label: "CFAR threshold map", step: "detect", hint: "Per-pixel threshold (CFAR only)" },
  { id: "binary", short: "Binary", label: "Binary (foreground)", step: "detect", hint: "Pixels above the threshold", labels: true },
  { id: "restored", short: "Desmear", label: "De-smeared", step: "segment", hint: "Deconvolved image used for re-segmentation (Segment step, de-smear on)" },
  { id: "masks", short: "Masks", label: "Final masks", step: "segment", hint: "Segmented and post-processed target masks", labels: true },
];
export const LAYER = Object.fromEntries(LAYERS.map((l) => [l.id, l])) as Record<LayerId, LayerDef>;

export const PRE_INPUT_LAYER: Record<string, LayerId> = { camera: "camera", optics: "optics", ideal: "ideal" };

const isUpload = (res: Result) => res.meta.source === "upload";

/** the step a layer first exists in (an uploaded image is the scene itself) */
const stepOf = (l: LayerDef, res: Result): StepTab => (isUpload(res) && l.id === "camera" ? "scene" : l.step);

export function label(id: LayerId, res: Result): string {
  return isUpload(res) && id === "camera" ? "Your image" : LAYER[id].label;
}

/** default (left = step input, right = step output) */
export function defaults(tab: StepTab, res: Result): { L: LayerId; R: LayerId } {
  const inp = PRE_INPUT_LAYER[res.pre.input] ?? "camera";
  switch (tab) {
    case "scene": return isUpload(res) ? { L: "truth", R: "camera" } : { L: "truth", R: "ideal" };
    case "sensor": return { L: isUpload(res) ? "camera" : "ideal", R: "camera" };
    case "pre": return { L: inp, R: "pre" };
    case "detect": return { L: "pre", R: "score" };
    case "segment": return { L: res.post.restored ? "restored" : "pre", R: "masks" };
  }
}

export function image(id: LayerId, res: Result, preView: number): Img | null {
  const s = res.pre.stages;
  switch (id) {
    case "ideal": return res.scene.ideal;
    case "truth": return res.scene.truth_mask;
    case "optics": return res.scene.blurred;
    case "camera": return res.scene.counts;
    case "pre": return s.length ? s[preView >= 0 && preView < s.length ? preView : s.length - 1].img : res.pre.output;
    case "contrast": return res.detect.contrast;
    case "score": return res.detect.score;
    case "thrmap": return res.detect.threshold_map;
    case "binary": return res.detect.binary;
    case "restored": return res.post.restored;
    case "masks": return res.post.labels;
  }
}

/** layers that exist on this tab for this result */
export function available(tab: StepTab, res: Result, preView: number): LayerDef[] {
  const upto = STEP_ORDER.indexOf(tab);
  return LAYERS.filter((l) => STEP_ORDER.indexOf(stepOf(l, res)) <= upto && image(l.id, res, preView) !== null
    && !(isUpload(res) && (l.id === "optics" || l.id === "ideal")));
}
