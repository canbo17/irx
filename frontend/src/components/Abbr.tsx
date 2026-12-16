// Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
/** Acronym hints: <Ab> walks its children and wraps every known acronym in a hover tooltip. */
import { Children, cloneElement, isValidElement, type ReactElement, type ReactNode } from "react";

export const GLOSSARY: Record<string, string> = {
  IR: "Infrared: thermal radiation; every object above absolute zero emits it",
  LWIR: "Long-wave infrared, about 8-12 µm: thermal cameras (uncooled microbolometers, cooled HgCdTe)",
  MWIR: "Mid-wave infrared, about 3-5 µm: cooled cameras, strong for hot plumes and exhausts",
  SWIR: "Short-wave infrared, about 1-1.7 µm: mostly reflected light, not heat",
  IRST: "Infrared Search and Track: passive detection and tracking of air targets",
  NETD: "Noise-Equivalent Temperature Difference: the temperature change that equals the noise (lower is better)",
  FPN: "Fixed-Pattern Noise: pixel-to-pixel gain and offset differences that stay the same from frame to frame",
  NUC: "Non-Uniformity Correction: removing fixed-pattern noise",
  PSF: "Point Spread Function: the image of a point source; how the optics blur",
  PVF: "Point Visibility Factor (Kim et al. 2014): the share of a point target's energy that lands in its centre pixel",
  IFOV: "Instantaneous Field Of View: the angle one pixel sees",
  SCR: "Signal-to-Clutter Ratio: (target peak - local background mean) / local background standard deviation",
  ISCR: "Improvement of SCR: SCR after a filter divided by SCR before it",
  BSF: "Background Suppression Factor: background std before a filter divided by after it",
  TCF: "Temporal Contrast Filter (Kim et al. 2014): current frame minus the minimum of the previous frames",
  TVF: "Temporal Variance Filter: per-pixel variance over the last frames",
  "M-MSF": "Modified Mean Subtraction Filter (Kim et al. 2014): Gaussian pre-filter minus a moving-average background",
  CFAR: "Constant False Alarm Rate: a threshold set from the local background so false alarms stay at a chosen rate",
  Pfa: "Probability of false alarm per pixel",
  Pd: "Probability of detection: share of real targets found",
  ROC: "Receiver Operating Characteristic: detection rate vs false alarms as the threshold changes",
  IoU: "Intersection over Union: overlap of the segmented and true target areas (1 = perfect)",
  GMM: "Gaussian Mixture Model: the pixel values modelled as a sum of Gaussians, fitted by expectation-maximisation",
  EM: "Expectation-Maximisation: the iterative fit of a Gaussian mixture",
  SAM: "Segment Anything Model (Meta AI, 2023): a large promptable segmentation network",
  PSNR: "Peak Signal-to-Noise Ratio against the noise-free reference, in dB (higher is better)",
  RL: "Richardson-Lucy: iterative deconvolution for a known PSF",
  ADC: "Analog-to-Digital Converter: turns the detector voltage into counts",
  UAV: "Uncrewed Aerial Vehicle",
  UAS: "Uncrewed Aircraft System",
  mrad: "milliradian: 1 m across per km of range",
};

const RE = new RegExp(`(?<![\\w-])(${Object.keys(GLOSSARY).map((k) => k.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|")})(?![\\w-])`, "g");
const SKIP = new Set(["option", "select", "textarea", "input", "abbr", "svg"]);

function split(s: string, key: string): ReactNode {
  const parts = s.split(RE);
  if (parts.length === 1) return s;
  return parts.map((p, i) => (i % 2 === 1 ? <abbr key={`${key}-${i}`} className="ab" data-tip={GLOSSARY[p]}>{p}</abbr> : p));
}

export function ab(node: ReactNode, key = "a"): ReactNode {
  if (typeof node === "string") return split(node, key);
  if (Array.isArray(node)) return Children.map(node, (c, i) => ab(c, `${key}.${i}`));
  if (isValidElement(node)) {
    const el = node as ReactElement<{ children?: ReactNode }>;
    if (typeof el.type === "string" && SKIP.has(el.type)) return el;
    if (el.props.children === undefined) return el;
    return cloneElement(el, undefined, ab(el.props.children, key));
  }
  return node;
}

export default function Ab({ children }: { children: ReactNode }) {
  return <>{ab(children)}</>;
}
