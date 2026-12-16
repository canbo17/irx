# Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
"""Command line: ``irx serve`` (local web app) and ``irx run`` (one pipeline run -> summary / JSON)."""

from __future__ import annotations

import argparse
import json
import sys

from irx import __version__
from irx._branding import APP_NAME, APP_SLUG

DEFAULT_PORT = 8795  # InSAR Studio 8765, psfest 8775, kfnav 8785: all can run side by side


def _exit_with_parent(pid: int) -> None:
    """Started by the desktop launcher: stop when it is gone (also after a force quit)."""
    import os
    import threading
    import time

    def watch() -> None:
        while True:
            time.sleep(2)
            if os.getppid() != pid:
                os._exit(0)

    threading.Thread(target=watch, name="parent-watch", daemon=True).start()


def _serve(a: argparse.Namespace) -> None:
    import os

    import uvicorn

    if os.environ.get("IRX_PARENT_PID", "").isdigit():
        _exit_with_parent(int(os.environ["IRX_PARENT_PID"]))

    from irx.api.app import create_app

    host = "0.0.0.0" if a.lan else a.host
    if a.lan:
        print(f"{APP_NAME}: listening on ALL interfaces (LAN access enabled) port {a.port}")
    uvicorn.run(create_app(), host=host, port=a.port, log_level="info")


def _run(a: argparse.Namespace) -> None:
    from pathlib import Path

    from irx import presets, service

    cfg = json.loads(Path(a.config).read_text()) if a.config else presets.scenario_config(a.scenario)
    res = service.run(cfg)
    m, ev = res["meta"], res["eval"]
    print(f"{m['w']}x{m['h']} frame {m['frame'] + 1}/{m['frames']}: {m['n_detections']} detections, "
          f"timing {m['timing_ms']}")
    if ev.get("detection"):
        d = ev["detection"]
        print(f"Pd {d['pd']:.2f}  false alarms {d['fp']}  PE {d['pe_px']}")
    for n in m["notes"]:
        print("note:", n)
    if a.output:
        Path(a.output).write_text(json.dumps(res))


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog=APP_SLUG, description=f"{APP_NAME} command line")
    p.add_argument("--version", action="version", version=f"{APP_NAME} {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("serve", help="run the local web app")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=DEFAULT_PORT)
    s.add_argument("--lan", action="store_true", help="listen on all interfaces (home network)")
    s.set_defaults(func=_serve)
    r = sub.add_parser("run", help="run the pipeline once and print a summary")
    r.add_argument("--config", help="JSON config file (as sent by the web app)")
    r.add_argument("--scenario", default="air_defense", help="preset id (see /api/info)")
    r.add_argument("-o", "--output", help="write the full result as JSON")
    r.set_defaults(func=_run)
    return p


def main(argv: list[str] | None = None) -> None:
    a = build_parser().parse_args(argv)
    a.func(a)


if __name__ == "__main__":
    main(sys.argv[1:])
