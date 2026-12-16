# Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
"""Release build of irExploitTool: one folder with a native engine and the web interface, no
source code.

Steps (each can be skipped with its flag):
  1. frontend: ``npm run build`` -> minified bundle in irx/ui/static (no source maps)
  2. tests:    ``pytest -q``
  3. engine:   Nuitka compiles the ``irx`` package to a standalone native program
               (``--standalone``: no .py / .pyc of irx in the output)
  4. check:    the output contains no irx source, no source maps, no project data and none
               of the private files listed in EXCLUDE

Usage (in the build environment, see envs/README.md):
  envs/irx-build/bin/python tools/build_release.py [--skip-frontend] [--skip-tests]
  envs/irx-build/bin/python tools/build_release.py --check-only DIR

tools/make_macos_app.py wraps this folder in a macOS app and .dmg (as InSAR Studio).
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import sysconfig
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
VERSION = next(line.split("=")[1].strip().strip('"')
               for line in (ROOT / "irx" / "__init__.py").read_text().splitlines()
               if line.startswith("__version__"))

# never shipped: development files, third-party documents
EXCLUDE = ["references", "tests", "frontend", "tools", "envs", "api", "CLAUDE.md", "skills.md",
           "DESIGN.md", "irx.egg-info", "environment.yml", "vercel.json"]

# libraries that load parts of themselves at run time (string imports, plug-ins)
DYNAMIC_PACKAGES = ["uvicorn", "PIL", "fastapi", "starlette", "anyio", "h11", "onnxruntime"]


SITE = Path(sysconfig.get_paths()["purelib"])


def run(cmd: list[str], cwd: Path = ROOT, env: dict[str, str] | None = None) -> None:
    print("$", " ".join(cmd), flush=True)
    subprocess.run(cmd, cwd=cwd, check=True, env=env)


def macos_tools_env() -> dict[str, str]:
    """macOS: Apple's strip / codesign / clang first on PATH. The conda cctools 'strip' of a
    base Anaconda prints a 'fake signature' warning that Nuitka treats as fatal."""
    env = dict(os.environ)
    if sys.platform == "darwin":
        env["PATH"] = "/usr/bin:/bin:" + env.get("PATH", "")
    return env


def frontend() -> None:
    run(["npm", "run", "build"], ROOT / "frontend")
    maps = list((ROOT / "irx" / "ui" / "static").rglob("*.map"))
    if maps:
        raise SystemExit(f"source maps in the bundle: {maps[:3]}")


def engine(out: Path) -> Path:
    try:
        import nuitka  # noqa: F401
    except ImportError:
        raise SystemExit("Nuitka is not in this Python: run the build with "
                         "envs/irx-build/bin/python (see envs/README.md)") from None
    out.mkdir(parents=True, exist_ok=True)
    run([sys.executable, "-m", "nuitka", "--standalone", "--assume-yes-for-downloads",
         f"--output-dir={out}", "--output-filename=irexploittool",
         "--include-package=irx",
         *(f"--include-package={p}" for p in DYNAMIC_PACKAGES),
         f"--include-data-dir={ROOT / 'irx' / 'ui' / 'static'}=irx/ui/static",
         "--nofollow-import-to=pytest,IPython,matplotlib,numpy.tests,scipy.tests,skimage,sklearn,mypy,ruff",
         f"--product-version={VERSION}", "--company-name=CALE",
         "--product-name=irExploitTool", "--copyright=(c) 2026 Ali Can Bakir",
         str(ROOT / "tools" / "irx_main.py")], env=macos_tools_env())
    dist = next(out.glob("irx_main.dist"))
    for f in ("LICENSE", "THIRD_PARTY_NOTICES.md"):
        shutil.copy2(ROOT / f, dist / f)
    return dist


def prune(dist: Path) -> None:
    """Remove the libraries' own test suites and sample data: not needed to run the app."""
    gone = 0
    for d in sorted(dist.rglob("*"), key=lambda q: len(q.parts)):
        if d.is_dir() and d.name in ("tests", "test") and d.exists():
            gone += sum(f.stat().st_size for f in d.rglob("*") if f.is_file())
            shutil.rmtree(d)
    print(f"pruned library tests: {gone / 1e6:.0f} MB")


def check(dist: Path) -> None:
    bad: list[str] = []
    for p in dist.rglob("*"):
        rel = p.relative_to(dist).as_posix()
        if p.suffix in (".py", ".pyc", ".pyx") and "irx" in rel:
            bad.append(f"source: {rel}")
        if p.suffix == ".map":
            bad.append(f"source map: {rel}")
        # project files would sit at the top of the release; libraries may have a "data" folder
        top_level_private = p.parent == dist and p.name in EXCLUDE
        if p.suffix in (".key", ".pdf") or top_level_private:
            bad.append(f"private or data file: {rel}")
    if bad:
        raise SystemExit("release check failed:\n  " + "\n  ".join(bad[:40]))
    size = sum(f.stat().st_size for f in dist.rglob("*") if f.is_file())
    print(f"release check passed: {dist} ({size / 1e6:.0f} MB), no source, no data")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-frontend", action="store_true")
    ap.add_argument("--skip-tests", action="store_true")
    ap.add_argument("--check-only", type=Path, help="prune and check an existing release")
    a = ap.parse_args()
    if a.check_only:
        prune(a.check_only)
        check(a.check_only)
        return
    if not a.skip_frontend:
        frontend()
    if not a.skip_tests:
        run([sys.executable, "-m", "pytest", "-q"])
    dist = engine(DIST / f"irExploitTool-{VERSION}")
    prune(dist)
    check(dist)


if __name__ == "__main__":
    main()
