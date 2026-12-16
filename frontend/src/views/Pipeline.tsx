// Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
/** One-line pipeline map shown above the images on every step: what feeds what, what is switched
 *  on, and which image pre-processing starts from. Click a block to go to its step. */
import { ChevronRight } from "lucide-react";
import { Fragment } from "react";
import type { Config, Result } from "../api";

interface Block { key: string; tab: string; title: string; detail: string; hint: string; dim?: boolean; feeds?: boolean }

export default function Pipeline({ cfg, res, tab, go }: { cfg: Config; res: Result | null; tab: string; go: (t: string) => void }) {
  const up = cfg.source === "upload";
  const inp = cfg.pre.input ?? "camera";
  const g = cfg.degrade;
  const noise = [g.netd_mk > 0 && `NETD ${g.netd_mk} mK`, (g.fpn_gain_pct > 0 || g.fpn_offset_k > 0) && "FPN", g.column_k > 0 && "stripes", g.bad_pixel_pct > 0 && "bad px", `${g.bits}-bit`].filter(Boolean).join(", ");
  const optics = [g.psf === "none" ? "no PSF" : g.psf === "zernike" ? "Zernike PSF" : `PSF ${g.sigma_px} px`, g.motion_px > 0 && `smear ${g.motion_px} px`, g.jitter_px > 0 && `jitter ${g.jitter_px} px`].filter(Boolean).join(", ");
  const stages = cfg.pre.stages.filter((s) => s.on).map((s) => s.kind);
  const d = cfg.detect;
  const nT = res?.scene.truth.length ?? (up ? cfg.upload?.truth.length ?? 0 : cfg.scene.targets.length);
  const truth: Block = { key: "truth", tab: "scene", title: "Truth", detail: up ? `${nT} marked target${nT === 1 ? "" : "s"}` : `${nT} target${nT === 1 ? "" : "s"}, exact pixels`, hint: up ? "Targets you clicked on your image: the answer key for the scores" : "Answer key from the scene generator: target pixels, centres, sizes. Every score compares against it." };
  // steps after the chosen pre-processing input are not used (greyed out)
  const blocks: Block[] = up
    ? [truth, { key: "img", tab: "scene", title: "Your image", detail: `${res?.meta.w ?? "?"} x ${res?.meta.h ?? "?"}`, hint: "Uploaded image, used as the camera output", feeds: true }]
    : [
        truth,
        { key: "ideal", tab: "scene", title: "Perfect sensor", detail: "scene radiance -> counts", hint: "Scene step: what a perfect camera would record (no blur, no noise)", feeds: inp === "ideal" },
        { key: "optics", tab: "sensor", title: "After optics", detail: optics, hint: "Sensor step, part 1: blur by the optics PSF, motion smear and jitter (noise-free)", feeds: inp === "optics", dim: inp === "ideal" },
        { key: "camera", tab: "sensor", title: "Camera output", detail: `+ ${noise}`, hint: "Sensor step, part 2: noise, fixed-pattern noise, stripes, bad pixels and the ADC added to the blurred image", feeds: inp === "camera", dim: inp !== "camera" },
      ];
  blocks.push(
    { key: "pre", tab: "pre", title: "Pre-process", detail: `from ${up ? "image" : inp === "camera" ? "camera" : inp === "optics" ? "after optics" : "perfect"}: ${stages.join(" > ") || "none"}`, hint: "Pre-process step: switched-on filters, in order. Its input is chosen on that step." },
    { key: "detect", tab: "detect", title: "Detect", detail: `${d.enhance} > ${d.score === "scr" ? "SCR" : "contrast"} > ${d.threshold.method}`, hint: "Detect step: enhancement, score map, threshold, clustering" },
    { key: "segment", tab: "segment", title: "Segment", detail: `${cfg.segment.method} + post${cfg.post.desmear.on ? " + de-smear" : ""}`, hint: "Segment step: per-detection masks and post-processing" },
    { key: "evaluate", tab: "evaluate", title: "Evaluate", detail: res?.eval.detection ? `Pd ${Math.round(res.eval.detection.pd * 100)} %, FA ${res.eval.detection.fp}` : "scores vs truth", hint: "All truth-based scores" },
  );
  return (
    <div className="pipeline" aria-label="processing pipeline">
      {blocks.map((b, i) => (
        <Fragment key={b.key}>
          {i > 0 && (b.key === "ideal" ? <span className="pl-sep" title="the truth is the answer key, not an input" /> : <ChevronRight size={13} className={`pl-arrow ${b.dim ? "dim" : ""}`} />)}
          <button className={`pl-block ${b.tab === tab && b.key !== "truth" ? "on" : ""} ${b.feeds ? "feeds" : ""} ${b.dim ? "dim" : ""} ${b.key === "truth" ? "truth" : ""}`} title={b.hint + (b.feeds ? " (feeds pre-processing)" : "") + (b.dim ? " (not used: pre-processing starts earlier)" : "")} onClick={() => go(b.tab)}>
            <b>{b.title}</b><span>{b.detail}</span>
          </button>
        </Fragment>
      ))}
    </div>
  );
}
