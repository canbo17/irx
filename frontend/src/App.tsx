// Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
import { Aperture, BookOpen, Filter, Gauge, Home, Image as ImageIcon, Pause, Play, Puzzle, ScanSearch } from "lucide-react";
import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { Analytics } from "@vercel/analytics/react";
import { api, type Config, type Info, type Result } from "./api";
import BrandName from "./components/BrandName";
import ImageView, { FIT, type Disp, type View } from "./components/ImageView";
import { Seg } from "./components/Ctl";
import EvaluateView from "./views/EvaluateView";
import GuideView from "./views/GuideView";
import HomeView from "./views/HomeView";
import { DetectStrip, DegradeStrip, PreStrip, SceneStrip, SegmentStrip } from "./views/Strips";
import Pipeline from "./views/Pipeline";
import { available, defaults, image, label, LAYER, STEP_ORDER, type LayerId, type StepTab } from "./lib/layers";
import { DegradeSide, DetectSide, PreSide, SceneSide, SegmentSide } from "./views/Sides";

type Tab = "home" | "scene" | "sensor" | "pre" | "detect" | "segment" | "evaluate" | "guide";
const TABS: { id: Tab; label: string; icon: ReactNode }[] = [
  { id: "home", label: "Home", icon: <Home size={15} /> },
  { id: "scene", label: "1 Scene", icon: <ImageIcon size={15} /> },
  { id: "sensor", label: "2 Sensor", icon: <Aperture size={15} /> },
  { id: "pre", label: "3 Pre-process", icon: <Filter size={15} /> },
  { id: "detect", label: "4 Detect", icon: <ScanSearch size={15} /> },
  { id: "segment", label: "5 Segment", icon: <Puzzle size={15} /> },
  { id: "evaluate", label: "6 Evaluate", icon: <Gauge size={15} /> },
  { id: "guide", label: "Guide", icon: <BookOpen size={15} /> },
];
const isTab = (x: string): x is Tab => TABS.some((t) => t.id === x);
const CMAPS = [{ id: "gray", label: "white-hot" }, { id: "gray-r", label: "black-hot" }, { id: "ironbow", label: "ironbow" }, { id: "turbo", label: "rainbow" }, { id: "viridis", label: "viridis" }];

export default function App() {
  const [tab, setTabState] = useState<Tab>(() => { const h = location.hash.slice(1); return isTab(h) ? h : "home"; });
  const setTab = useCallback((t: Tab) => { setTabState(t); history.replaceState(null, "", `#${t}`); }, []);
  const [info, setInfo] = useState<Info | null>(null);
  const [offline, setOffline] = useState(false);
  const [scenario, setScenario] = useState("");
  const [cfg, setCfg] = useState<Config | null>(null);
  const [res, setRes] = useState<Result | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [cmap, setCmap] = useState("gray");
  const [disp, setDisp] = useState<Disp>({ cmap: "gray", reverse: false, stretch: "auto", truth: true, dets: true, mask: true });
  const [view, setView] = useState<View>(FIT);
  const [pick, setPick] = useState<number | null>(null);
  const [preView, setPreView] = useState(-1);
  const [sel, setSel] = useState<Partial<Record<StepTab, { L: LayerId; R: LayerId }>>>({});
  const [playing, setPlaying] = useState(false);
  const seq = useRef(0);
  const ctl = useRef<AbortController | null>(null);

  const upd = useCallback((f: (c: Config) => Config) => setCfg((c) => (c ? f(c) : c)), []);
  const loadScenario = useCallback((id: string, i: Info | null = info) => {
    if (!i) return;
    setScenario(id); setView(FIT); setPick(null); setPreView(-1); setSel({});
    setCfg(structuredClone(i.configs[id]));
  }, [info]);

  useEffect(() => {
    api.info().then((i) => { setInfo(i); loadScenario(i.default_scenario, i); }).catch(() => setOffline(true));
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  // every config change re-runs the pipeline (debounced; a newer run aborts the older one)
  useEffect(() => {
    if (!cfg) return;
    const id = window.setTimeout(async () => {
      const my = ++seq.current;
      ctl.current?.abort();
      const ac = new AbortController(); ctl.current = ac;
      setBusy(true);
      try {
        const r = await api.run(cfg, ac.signal);
        if (my !== seq.current) return;
        setRes(r); setError(null);
      } catch (e) {
        if (my === seq.current && (e as Error).name !== "AbortError") setError((e as Error).message);
      } finally { if (my === seq.current) setBusy(false); }
    }, 180);
    return () => clearTimeout(id);
  }, [cfg]);

  // sequence playback: step the frame while playing (each step is a cached, fast run)
  useEffect(() => {
    if (!playing || !res || !cfg || busy) return;
    const id = window.setTimeout(() => upd((c) => ({ ...c, frame: (res.meta.frame + 1) % res.meta.frames })), 120);
    return () => clearTimeout(id);
  }, [playing, res, busy]); // eslint-disable-line react-hooks/exhaustive-deps

  const onPick = (x: number, y: number) => {
    if (!cfg || pick === null) return;
    const px = Math.round(x - 0.5), py = Math.round(y - 0.5);
    if (pick === -1) upd((c) => ({ ...c, upload: c.upload && { ...c.upload, truth: [...c.upload.truth, { x: px, y: py, r: 3 }] } }));
    else { upd((c) => ({ ...c, scene: { ...c.scene, targets: c.scene.targets.map((t, k) => (k === pick ? { ...t, x: px, y: py } : t)) } })); setPick(null); }
  };

  const d: Disp = { ...disp, cmap: cmap === "gray-r" ? "gray" : cmap, reverse: cmap === "gray-r" };
  const sideProps = cfg && info ? { cfg, upd, info, res } : null;
  const side = (() => {
    if (!sideProps) return null;
    switch (tab) {
      case "scene": return <SceneSide {...sideProps} pickTarget={pick} setPickTarget={setPick} scenario={scenario} loadScenario={(id) => loadScenario(id)} />;
      case "sensor": return <DegradeSide {...sideProps} />;
      case "pre": return <PreSide {...sideProps} view={preView} setViewStage={setPreView} />;
      case "detect": return <DetectSide {...sideProps} />;
      case "segment": return <SegmentSide {...sideProps} />;
      default: return null;
    }
  })();

  const truth = res?.scene.truth;
  const dets = res?.detect.detections;
  const step = (STEP_ORDER as string[]).includes(tab) ? (tab as StepTab) : null;
  const panels = (() => {
    if (!res || !step) return null;
    const avail = available(step, res, preView);
    const ok = (id: LayerId | undefined) => id !== undefined && avail.some((l) => l.id === id);
    const def = defaults(step, res);
    const pickL = sel[step]?.L, pickR = sel[step]?.R;
    const L = ok(pickL) ? pickL! : ok(def.L) ? def.L : avail[0].id;
    const R = ok(pickR) ? pickR! : ok(def.R) ? def.R : avail[avail.length - 1].id;
    const setSide = (side: "L" | "R", id: LayerId) => setSel((s) => ({ ...s, [step]: { ...(s[step] ?? def), [side]: id } }));
    const panel = (side: "L" | "R", id: LayerId) => {
      const img = image(id, res, preView)!;
      const isLab = !!LAYER[id].labels;
      // detections and final masks are shown on every step (toolbar toggles), so you can see
      // where the end result lands on each intermediate image; Detect shows its own candidate regions
      const mask = isLab ? null : step === "detect" ? res.detect.labels : res.post.labels;
      const head = (
        <div className="layer-btns" role="group" aria-label={side === "L" ? "input layer" : "output layer"}>
          {avail.map((l, i) => (
            <button key={l.id} data-gap={i > 0 && avail[i - 1].step !== l.step ? "" : undefined} className={l.id === id ? "on" : ""} title={`${label(l.id, res)}: ${l.hint}`} onClick={() => setSide(side, l.id)}>
              {res.meta.source === "upload" && l.id === "camera" ? "Image" : l.short}
            </button>
          ))}
        </div>
      );
      return (
        <ImageView key={side} img={img} disp={d} view={view} setView={setView}
          title={<><span className={`role ${side}`}>{side === "L" ? "In" : "Out"}</span></>} extra={head}
          footer={<span className="layer-name">{label(id, res)}{id === "pre" && res.pre.stages.length ? `: after ${res.pre.stages[preView >= 0 && preView < res.pre.stages.length ? preView : res.pre.stages.length - 1].kind}` : id === "pre" ? ": no filter on (= input)" : ""}</span>}
          labels={isLab} unit={id === "score" ? (res.detect.score_name === "SCR" ? "" : "counts") : isLab ? "" : "counts"}
          truth={truth} dets={dets} mask={mask} maskStyle={step === "detect" ? "fill" : "outline"}
          onPick={step === "scene" && pick !== null ? onPick : undefined} />
      );
    };
    return [panel("L", L), panel("R", R)];
  })();
  const strip = (() => {
    if (!res || !cfg) return null;
    switch (tab) {
      case "scene": return <SceneStrip res={res} />;
      case "sensor": return <DegradeStrip res={res} />;
      case "pre": return <PreStrip res={res} />;
      case "detect": return <DetectStrip res={res} cfg={cfg} />;
      case "segment": return <SegmentStrip res={res} />;
      default: return null;
    }
  })();
  const nF = res?.meta.frames ?? 1;
  const frameCtl = nF > 1 && res ? (
    <span className="frame-ctl">
      <button className="icon-btn" title={playing ? "pause" : "play the sequence"} onClick={() => setPlaying(!playing)}>{playing ? <Pause size={13} /> : <Play size={13} />}</button>
      <input type="range" min={0} max={nF - 1} value={res.meta.frame} onChange={(e) => { setPlaying(false); upd((c) => ({ ...c, frame: Number(e.target.value) })); }} />
      <span className="mono small">frame {res.meta.frame + 1}/{nF}</span>
    </span>
  ) : null;

  return (
    <div className="shell">
      <header className="topbar">
        <div className="brand"><img src="/brand/cale-mark.png" alt="" /><BrandName /></div>
        <nav className="tabs">
          {TABS.map((t) => <button key={t.id} className={tab === t.id ? "on" : ""} onClick={() => setTab(t.id)}>{t.icon}{t.label}</button>)}
        </nav>
        <div className="top-right muted small">{busy ? "computing..." : res ? `${res.meta.timing_ms.total} ms` : ""} {info ? `v${info.version}` : ""}</div>
      </header>
      {tab === "home" ? (
        <HomeView onTry={() => setTab("scene")} onGuide={() => setTab("guide")} />
      ) : tab === "guide" ? (
        <GuideView />
      ) : offline ? (
        <div className="empty big">Backend not reachable. Start it with <code>irx serve</code> and reload.</div>
      ) : !cfg || !info ? (
        <div className="empty">Loading...</div>
      ) : tab === "evaluate" ? (
        res ? (
          <div className="eval-wrap">
            <div className="pipe-row"><Pipeline cfg={cfg} res={res} tab={tab} go={(t) => setTab(t as Tab)} /></div>
            {frameCtl && <div className="toolbar">{frameCtl}<span className="hint">scores, ROC and tables are for the frame shown; play steps through the sequence</span></div>}
            <EvaluateView res={res} cfg={cfg} error={error} />
          </div>
        ) : <div className="empty">Computing...</div>
      ) : (
        <div className="split">
          <aside className="side">{error && <div className="err-box">Last change failed: {error}</div>}{side}</aside>
          <main className="work">
            <Pipeline cfg={cfg} res={res} tab={tab} go={(t) => setTab(t as Tab)} />
            <div className="toolbar">
              <Seg value={cmap} set={setCmap} options={CMAPS} />
              <Seg value={disp.stretch} set={(v) => setDisp({ ...disp, stretch: v })} options={[{ id: "auto", label: "auto stretch", hint: "0.5-99.5 percentile" }, { id: "full", label: "full range" }]} />
              <label className="chk"><input type="checkbox" checked={disp.truth} onChange={(e) => setDisp({ ...disp, truth: e.target.checked })} /><i className="sw truth" />truth</label>
              <label className="chk"><input type="checkbox" checked={disp.dets} onChange={(e) => setDisp({ ...disp, dets: e.target.checked })} /><i className="sw det" />detections</label>
              <label className="chk"><input type="checkbox" checked={disp.mask} onChange={(e) => setDisp({ ...disp, mask: e.target.checked })} /><i className="sw mask" />masks</label>
              {frameCtl}
              <span className="grow" />
              <span className="hint">left = step input, right = step output · wheel: zoom · drag: pan · double-click: fit{pick !== null ? " · click: place" : ""}</span>
            </div>
            {res ? (
              <>
                <div className="panels">{panels}</div>
                <div className="strip">{strip}</div>
              </>
            ) : <div className="empty">{busy ? "Computing the first run..." : error ?? ""}</div>}
          </main>
        </div>
      )}
      <Analytics />
    </div>
  );
}
