// Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
/** Landing page: what the tool does, the steps, application areas, limits of this website,
 *  disclaimers, privacy, terms of use and contact (same structure as kfNavTool / psfest).
 *  "Try the tool" opens the Scene step. */
import { Aperture, ArrowRight, BookOpen, Filter, Gauge, Image as ImageIcon, Puzzle, ScanSearch } from "lucide-react";
import Copyright from "../components/Copyright";
import { APP_NAME, CONTACT_EMAIL, OWNER, OWNER_URL } from "../lib/brand";

const Mail = () => <a href={`mailto:${CONTACT_EMAIL}`}>{CONTACT_EMAIL}</a>;

export default function HomeView({ onTry, onGuide }: { onTry: () => void; onGuide: () => void }) {
  return (
    <main className="home-view">
      <div className="home-inner">
        <section className="home-hero">
          <img className="home-mark" src="/brand/cale-mark.png" alt="" />
          <p className="home-kicker">{APP_NAME} by CALE</p>
          <h1>Finding Targets in Infrared Images</h1>
          <p className="home-lead">
            Build a thermal scene with known targets, pass it through a realistic camera, then find the targets again:
            clean the image, enhance the targets against their clutter, separate foreground from background, segment
            each target, and score every step against the truth. Upload your own thermal picture to try the same chain on it.
          </p>
          <div className="home-cta">
            <button className="btn primary big" onClick={onTry}>Try the tool<ArrowRight size={16} /></button>
            <button className="btn big" onClick={onGuide}><BookOpen size={15} />Read the guide</button>
          </div>
          <p className="home-built">Built by <a href={OWNER_URL} target="_blank" rel="noopener">{OWNER}</a> · <a href={OWNER_URL} target="_blank" rel="noopener">alicanbakir.calefamily.org</a></p>
        </section>

        <section className="home-steps six">
          <div className="card home-step"><ImageIcon size={18} /><h3>1. Scene</h3><p>Sky, sea, city, road or terrain; day or night; missiles, aircraft, drones, boats, people, cars. Or your own image.</p></div>
          <div className="card home-step"><Aperture size={18} /><h3>2. Sensor</h3><p>Optics blur and aberrations, motion smear, jitter, NETD, fixed-pattern noise, stripes, bad pixels.</p></div>
          <div className="card home-step"><Filter size={18} /><h3>3. Pre-process</h3><p>Bad pixels, destriping, spatial and frequency filters, de-smearing; each stage scored.</p></div>
          <div className="card home-step"><ScanSearch size={18} /><h3>4. Detect</h3><p>Background suppression, signal-to-clutter maps, Otsu, CFAR and hysteresis thresholds, temporal filters.</p></div>
          <div className="card home-step"><Puzzle size={18} /><h3>5. Segment</h3><p>K-means, Gaussian mixtures, region growing, morphology, and de-smear before segmenting.</p></div>
          <div className="card home-step"><Gauge size={18} /><h3>6. Evaluate</h3><p>Detection rate, false alarms, position error, ROC, SCR gain and segmentation IoU against the truth.</p></div>
        </section>

        <section className="card home-sec">
          <h2>Where this applies</h2>
          <ul>
            <li><b>Air and missile defense</b>: infrared search and track of small, distant, fast targets in cloud clutter (the starting point is the open-access paper by Kim, Sun and Kim, 2014).</li>
            <li><b>Counter-drone and security</b>: small, low-contrast drones against skylines and warm buildings.</li>
            <li><b>Maritime</b>: boats near the horizon among waves and sun glint.</li>
            <li><b>Autonomous vehicles</b>: pedestrians and cars in thermal driving cameras, by night and on hot afternoons.</li>
            <li><b>Drones and search and rescue</b>: people and vehicles seen from above.</li>
          </ul>
        </section>

        <section className="card home-sec">
          <h2>Usage limits on this website</h2>
          <ul>
            <li><b>Computed on demand.</b> Every change re-runs the whole chain on the server, usually in under a second, longer for image sequences or the first run after a quiet period.</li>
            <li><b>Size.</b> Images up to 1024 px per side; uploads are reduced to 640 px on the long side. Single images only: video is not supported yet.</li>
            <li><b>Nothing is kept.</b> Settings and results exist only in your browser tab; they are gone when you reload.</li>
            <li><b>Availability.</b> The site may be slow, changed or offline without notice.</li>
          </ul>
        </section>

        <section className="card home-sec">
          <h2>Disclaimers</h2>
          <ul>
            <li><b>Research and education only.</b> This is a teaching and test tool, not a product. Scenes, targets, sensors and atmosphere are simplified models with illustrative numbers; they do not describe any real weapon, aircraft, vehicle, camera or system.</li>
            <li><b>Not for operational use.</b> Do not use the output for surveillance of people, targeting, fire control, navigation, driving, safety-critical or any operational purpose.</li>
            <li><b>Public methods only.</b> Every algorithm comes from openly published literature (cited in the Guide). No controlled, classified or proprietary information is used or provided.</li>
            <li><b>Your images.</b> Upload only images you have the right to use, and do not upload images of identifiable people without their consent.</li>
            <li><b>No warranty.</b> The website and the tool are provided "as is", without warranty of any kind. To the extent permitted by law, {OWNER} is not liable for any damage arising from their use.</li>
          </ul>
        </section>

        <section className="card home-sec">
          <h2>Privacy</h2>
          <p>
            No accounts, no cookies, no analytics, no advertising trackers. An uploaded image is sent to the server with each
            computation, processed in memory and not stored; it stays in your browser tab until you reload. Like any website,
            the hosting provider keeps standard access logs (IP address, time, page requested).
          </p>
        </section>

        <section className="card home-sec" id="terms">
          <h2>Terms of use</h2>
          <p>
            By using this website you agree to these terms. The {APP_NAME} software, its documentation, and all content
            of this website, including text, screenshots, images, figures, layout and design, as well as the CALE name and logo,
            are the intellectual property of {OWNER}. All rights reserved.
          </p>
          <p>Without prior written permission it is not allowed to:</p>
          <ul>
            <li>copy, reproduce, publish or distribute any part of this website or its content, including screenshots;</li>
            <li>copy, modify, reverse-engineer or redistribute the software, or build derivative works from it;</li>
            <li>use the {APP_NAME} or CALE names or logo;</li>
            <li>use the website for commercial purposes, automated or bulk processing, or to provide services to others.</li>
          </ul>
          <p>
            Third-party software and publications are credited in the Guide and remain under their own licences; nothing here
            limits rights granted by those licences. These terms may be updated; the current version is always on this page.
            Last updated 16 December 2026.
          </p>
        </section>

        <section className="card home-sec">
          <h2>Contact</h2>
          <p>
            Questions, permission requests or feedback: <Mail />. More projects:{" "}
            <a href={OWNER_URL} target="_blank" rel="noopener">alicanbakir.calefamily.org</a>.
          </p>
        </section>

        <Copyright full />
      </div>
    </main>
  );
}
