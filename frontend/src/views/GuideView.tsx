// Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
/** Guide: the method in plain language, one collapsible chapter per pipeline step, and the
 *  references for every method used. Keep it in step with irx (skills.md Section 10). */
import { ChevronRight } from "lucide-react";
import { useState, type ReactNode } from "react";
import { ab, GLOSSARY } from "../components/Abbr";
import { mem } from "../lib/mem";

function Chapter({ id, title, children, start = false }: { id: string; title: string; children: ReactNode; start?: boolean }) {
  const [open, setOpen] = useState(() => { const v = mem.getItem(`irx.guide.${id}`); return v === null ? start : v === "1"; });
  const toggle = () => { const v = !open; setOpen(v); mem.setItem(`irx.guide.${id}`, v ? "1" : "0"); };
  return (
    <section className={`chapter ${open ? "open" : ""}`}>
      <button className="chapter-head" onClick={toggle} aria-expanded={open}>
        <ChevronRight size={16} className="fold-chev" /><h3>{ab(title)}</h3>
      </button>
      {open && <div className="chapter-body">{ab(children)}</div>}
    </section>
  );
}

const Doi = ({ d }: { d: string }) => <a href={`https://doi.org/${d}`} target="_blank" rel="noopener">doi:{d}</a>;

export default function GuideView() {
  return (
    <div className="guide">
      <article>
        <h2>Guide</h2>
        <p className="muted">Click a chapter to open it. Dotted-underlined words explain themselves on hover.</p>

        <Chapter id="use" title="Using the tool" start>
          <ol>
            <li><b>Scene</b>: pick an application scenario (defense IRST, counter-UAS, maritime, automotive, drone overwatch...) or upload your own picture. Change the background, time of day, weather and targets. Every change re-runs the whole chain in about a second.</li>
            <li><b>Sensor</b>: the camera between the scene and the pixels: optics blur (Gaussian or a Zernike-aberrated pupil from psfEstimationTool), motion smear, jitter, noise, fixed-pattern noise, stripes, bad pixels, ADC.</li>
            <li><b>Pre-process</b>: a chain of filters you switch on, reorder and tune; each stage is scored against the noise-free image.</li>
            <li><b>Detect</b>: target enhancement, a signal-to-clutter score, binarization and clustering into detections.</li>
            <li><b>Segment</b>: target pixels inside each detection (K-means, Gaussian mixture, Otsu, region growing), post-processing, and optional de-smearing before segmenting.</li>
            <li><b>Evaluate</b>: detection rate, false alarms, position error, ROC curve, SCR gains and segmentation IoU against the truth.</li>
          </ol>
          <p>Images: mouse wheel zooms around the cursor, drag pans, double-click fits; both panels move together. Green dashed circles are the truth, orange boxes the detections, coloured outlines the masks. Colour maps: white-hot (the usual thermal display), black-hot, ironbow.</p>
        </Chapter>

        <Chapter id="chain" title="From heat to pixels: the IR imaging chain">
          <p>Everything above absolute zero radiates. A thermal camera sees the <b>in-band radiance</b> of the scene: Planck's law integrated over the band (LWIR 8-12 µm, MWIR 3-5 µm). Kim et al. (2014, Fig. 2) describe the chain this tool simulates:</p>
          <ol>
            <li><b>Radiation contrast</b> between target and background (a 450 °C plume, a 37 °C person, a sun-heated road).</li>
            <li><b>Atmosphere</b>: transmittance τ = exp(-γR) (Beer's law); water vapour and aerosols set γ. Part of the lost signal is replaced by the air's own radiance.</li>
            <li><b>Optics</b>: the point spread function (PSF) spreads a point's energy over neighbouring pixels. The paper's point visibility factor (PVF) is the share left in the centre pixel.</li>
            <li><b>Detector and ADC</b>: radiance becomes counts (here about 50 counts per kelvin around the air temperature, 14 bits), with noise.</li>
          </ol>
          <p>A target smaller than one pixel (IFOV = pitch / focal length; 0.68 mrad = 0.68 m at 1 km) fills only part of it, so its signal is diluted by its <b>pixel fill</b>: far targets become dim points. That is why range matters so much.</p>
        </Chapter>

        <Chapter id="scene" title="Synthetic scenes and the truth">
          <p>Backgrounds are built from fractal (1/f^β) textures, which match the statistics of natural clutter: sky with drifting clouds, mountains with a near field, a city skyline, sea with wave clutter and sun glint, a road seen from a car, ground seen from a drone. A simple <b>diurnal model</b> follows the paper's 24-hour measurements: the sun warms ground and buildings and raises the clutter by day; at night natural backgrounds cool and smooth out while heated buildings stay warm.</p>
          <p>Targets are built from simple parts with physical sizes and temperatures (missile body and plume, jet fuselage and exhaust, drone motors, a person's head and torso, a car's engine and tyres) and rendered with 8 x 8 sub-pixel sampling. The <b>truth</b> is exact: each target's position, footprint (the pixels at least half covered before blur), size, range, transmittance and apparent contrast.</p>
          <p>Your own image has no truth; mark the targets by clicking and the scores use your marks.</p>
        </Chapter>

        <Chapter id="sensor" title="Sensor effects (smear, noise, fixed pattern)">
          <ul>
            <li><b>Optics PSF</b>: a Gaussian (the paper's PVF model) or a diffraction-limited pupil with Zernike aberrations (defocus, astigmatism, coma), computed with the psfEstimationTool code at this camera's sampling Q = λ F# / pitch. Thermal cameras are usually <b>under-sampled</b> (Q &lt; 1).</li>
            <li><b>Motion smear</b>: the line of sight moves during the integration time; a line kernel. <b>Jitter</b>: random sub-pixel shifts per frame.</li>
            <li><b>Noise</b>: temporal noise from the NETD; fixed-pattern noise (pixel gain and offset differences after the factory NUC), column stripes and dead / hot pixels; ADC quantisation.</li>
          </ul>
        </Chapter>

        <Chapter id="pre" title="Pre-processing">
          <p>Clean the image before detection. Bad-pixel replacement (for sequences the bad-pixel map is found once on the temporal mean: deciding per frame makes pixels flicker and temporal filters then see them as targets). Column destriping and an FFT stripe notch remove non-uniformity. Median, Gaussian and bilateral filters trade noise for detail; Butterworth low / high-pass filters work in the frequency domain. De-smear deconvolves with the true PSF (synthetic) or a Gaussian guess: Richardson-Lucy or Wiener.</p>
          <p>Each stage reports its noise σ and its PSNR against the noise-free reference. Watch for the trade-off: smoothing lowers noise but also flattens small targets.</p>
        </Chapter>

        <Chapter id="detect" title="Detection: enhancement, SCR, thresholds">
          <p><b>Enhancement</b> suppresses the background so targets stand out. The paper's <b>M-MSF</b> subtracts an 11 x 11 moving average from a Gaussian-filtered image. The <b>top-hat</b> subtracts a morphological opening (anything smaller than the disk survives). The <b>max-median</b> filter takes the largest of four directional medians as background, so cloud and horizon edges do not leak through. <b>Local contrast</b> compares a centre cell with its eight neighbours. <b>Temporal</b> filters use the sequence: the paper's <b>TCF</b> subtracts the minimum of the previous K-1 frames, so a moving target stands out and static clutter cancels; TVF uses the temporal variance.</p>
          <p><b>SCR map</b> (paper Eq. 10): each pixel's contrast minus the mean of a ring around it, divided by the ring's standard deviation. A target is judged against its own neighbourhood, so one threshold works on sky and on ground.</p>
          <p><b>Binarization</b> separates foreground from background:</p>
          <ul>
            <li><b>Hysteresis</b> (paper Fig. 3): a low contrast threshold k1 finds candidate regions (8-connected clustering), a region is declared a target if its peak SCR exceeds k2.</li>
            <li><b>Otsu</b>: the threshold that best splits the histogram into two classes. <b>Kittler-Illingworth</b>: the minimum-error split for two Gaussians. Both assume many target pixels, so they suit large targets, not points.</li>
            <li><b>CFAR</b> (from radar): a per-pixel threshold from the statistics of a training ring outside a guard window, set for a chosen false-alarm probability. CA averages the ring; GO / SO take the greater / smaller half (clutter edges / close targets); OS uses a percentile (robust to other targets in the ring).</li>
          </ul>
          <p>Size limits matter: a small-target detector should ignore regions larger than a target can be.</p>
        </Chapter>

        <Chapter id="segment" title="Segmentation and post-processing">
          <p>Around each detection a chip is cut and its pixels are split into target and background. <b>K-means</b> groups pixel values into k clusters; the target is the peak's cluster and any hotter one. A <b>Gaussian mixture</b> fitted by expectation-maximisation gives each pixel a probability of belonging to each component. <b>Otsu</b> per chip and <b>region growing</b> from the peak (half maximum by default) are the simplest. Post-processing cleans the masks (opening, closing, hole filling, size and shape filters).</p>
          <p>Blur makes a target look larger than it is, so segmentation of a blurred image overestimates the footprint. <b>De-smear and re-segment</b> deconvolves first and usually raises the IoU; compare the rows in the Segment and Evaluate steps.</p>
          <p><b>Segment Anything (SAM)</b> is a promptable segmentation network trained on 11 million ordinary photos. Here it runs as MobileSAM (a small, fast version) in the desktop app and on a local server; the web version has no SAM because the model is too large for it. SAM does not detect: each detection prompts it with its peak point and the box of a classical mask, and SAM returns the object's outline. It follows shape rather than temperature, so it helps on extended targets (a pedestrian on hot asphalt, a car with a cool body and a hot engine). It cannot resolve point targets of a few pixels (its features are about 16 px cells on a 1024 px image), so targets below a set size keep the classical method. On the default scenes it raises the mean IoU of the hot-afternoon road from 0.74 to 0.84 and of the drone overwatch from 0.79 to 0.81, and matches the classical methods elsewhere.</p>
        </Chapter>

        <Chapter id="metrics" title="How results are scored">
          <ul>
            <li><b>Pd</b> (detection rate) and <b>false alarms per frame</b>: a detection matches a target if its centroid is within the gate (3 px or half the target size) or its region overlaps the target's footprint, one-to-one. <b>Position error</b>: centroid distance of the matches. Same measures as the paper's Table 5.</li>
            <li><b>ROC</b>: Pd against false alarms as one global threshold sweeps the score map; the diamond is your current setting.</li>
            <li><b>SCR, ISCR, BSF</b> at each target: how much each step raised the target above its local clutter.</li>
            <li><b>IoU / Dice</b>: overlap of the final mask with the truth footprint.</li>
            <li><b>PSNR</b>: each pre-processing stage against the noise-free image.</li>
          </ul>
        </Chapter>

        <Chapter id="refs" title="References and credits">
          <p>Methods are implemented natively from these publications; no third-party code is copied.</p>
          <ul className="refs">
            <li>S. Kim, S.-G. Sun, K.-T. Kim, "Analysis of infrared signature variation and robust filter-based supersonic target detection", The Scientific World Journal, 2014, 140930. <Doi d="10.1155/2014/140930" /> (open access, CC BY): imaging chain, M-MSF, SCR, hysteresis threshold, TCF, DR / FAR / PE, ISCR.</li>
            <li>N. Otsu, "A threshold selection method from gray-level histograms", IEEE Trans. Systems, Man, and Cybernetics 9(1), 1979. <Doi d="10.1109/TSMC.1979.4310076" /></li>
            <li>J. Kittler, J. Illingworth, "Minimum error thresholding", Pattern Recognition 19(1), 1986. <Doi d="10.1016/0031-3203(86)90030-0" /></li>
            <li>H. Rohling, "Radar CFAR thresholding in clutter and multiple target situations", IEEE Trans. Aerospace and Electronic Systems 19(4), 1983 (CA / GO / SO / OS CFAR). <Doi d="10.1109/TAES.1983.309350" /></li>
            <li>S. D. Deshpande et al., "Max-mean and max-median filters for detection of small targets", Proc. SPIE 3809, 1999.</li>
            <li>X. Bai, F. Zhou, "Analysis of new top-hat transformation and the application for infrared dim small target detection", Pattern Recognition 43(6), 2010. <Doi d="10.1016/j.patcog.2010.01.013" /></li>
            <li>C. L. P. Chen, H. Li, Y. Wei, T. Xia, Y. Y. Tang, "A local contrast method for small infrared target detection", IEEE Trans. Geoscience and Remote Sensing 52(1), 2014. <Doi d="10.1109/TGRS.2013.2242477" /></li>
            <li>J. Silverman et al., "Temporal filtering for point target detection in staring IR imagery: II. Recursive variance filter", Proc. SPIE 3373, 1998 (TVF).</li>
            <li>S. Lloyd, "Least squares quantization in PCM", IEEE Trans. Information Theory 28(2), 1982 (K-means). <Doi d="10.1109/TIT.1982.1056489" /></li>
            <li>A. P. Dempster, N. M. Laird, D. B. Rubin, "Maximum likelihood from incomplete data via the EM algorithm", J. Royal Statistical Society B 39(1), 1977 (Gaussian mixtures).</li>
            <li>A. Kirillov et al., "Segment Anything", ICCV 2023, arXiv:2304.02643.</li>
            <li>C. Zhang et al., "Faster Segment Anything: Towards Lightweight SAM for Mobile Applications" (MobileSAM), arXiv:2306.14289, 2023. Weights Apache-2.0; ONNX export by Acly (MIT), run with ONNX Runtime (MIT).</li>
            <li>W. H. Richardson, J. Opt. Soc. Am. 62(1), 1972; L. B. Lucy, Astron. J. 79, 1974 (Richardson-Lucy deconvolution, via psfEstimationTool).</li>
          </ul>
          <p>Software: NumPy, SciPy, Pillow, FastAPI (BSD / MIT); React, Vite, Plotly.js, lucide-react (MIT / ISC). Optics and deconvolution code shared with psfEstimationTool by CALE (same author).</p>
        </Chapter>

        <Chapter id="glossary" title="Glossary">
          <dl className="gloss">{Object.entries(GLOSSARY).map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
        </Chapter>
      </article>
    </div>
  );
}
