# Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
"""Package the compiled release as a macOS app and disk image.

    envs/irx-build/bin/python tools/make_macos_app.py

Needs the compiled engine from tools/build_release.py (dist/irExploitTool-<version>/...dist) and
Apple's command line tools (swiftc, iconutil, codesign, hdiutil). Produces

    dist/irExploitTool.app                       the application (engine inside Resources/engine)
    dist/irExploitTool-<version>-macOS-arm64.dmg   the download: app + Applications link + licence

The app is signed ad hoc only (no Apple developer certificate yet), so on first open macOS asks
the user to confirm in System Settings > Privacy & Security > Open Anyway.
"""

from __future__ import annotations

import plistlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
sys.path.insert(0, str(ROOT / "tools"))
from build_release import VERSION, macos_tools_env  # noqa: E402

APP_NAME = "irExploitTool"
BUNDLE_ID = "org.calefamily.irexploittool"
MIN_MACOS = "12.0"


def sh(cmd: list[str], **kw: object) -> None:
    print("$", " ".join(map(str, cmd)), flush=True)
    subprocess.run(cmd, check=True, env=macos_tools_env(), **kw)  # type: ignore[call-overload]


def icon(dest: Path) -> None:
    """App icon (tools/macos/AppIcon.png, 1024 px: CALE mark + "IR", so it differs from
    other CALE apps in the Dock) in all macOS icon sizes."""
    canvas = Image.open(ROOT / "tools" / "macos" / "AppIcon.png").convert("RGBA")
    with tempfile.TemporaryDirectory() as t:
        iconset = Path(t) / "AppIcon.iconset"
        iconset.mkdir()
        for s in (16, 32, 128, 256, 512):
            canvas.resize((s, s), Image.Resampling.LANCZOS).save(iconset / f"icon_{s}x{s}.png")
            canvas.resize((2 * s, 2 * s), Image.Resampling.LANCZOS).save(
                iconset / f"icon_{s}x{s}@2x.png")
        sh(["iconutil", "-c", "icns", str(iconset), "-o", str(dest)])


def info_plist() -> dict[str, object]:
    return {
        "CFBundleName": APP_NAME,
        "CFBundleDisplayName": APP_NAME,
        "CFBundleIdentifier": BUNDLE_ID,
        "CFBundleExecutable": "irExploitTool",
        "CFBundleIconFile": "AppIcon",
        "CFBundlePackageType": "APPL",
        "CFBundleShortVersionString": VERSION,
        "CFBundleVersion": VERSION,
        "LSMinimumSystemVersion": MIN_MACOS,
        "LSApplicationCategoryType": "public.app-category.developer-tools",
        "NSHighResolutionCapable": True,
        "NSHumanReadableCopyright": "© 2026 Ali Can Bakir. All rights reserved.",
        # the launcher talks to its own engine on 127.0.0.1 over plain http
        "NSAppTransportSecurity": {"NSAllowsLocalNetworking": True},
    }


def app(engine_dist: Path) -> Path:
    bundle = DIST / f"{APP_NAME}.app"
    if bundle.exists():
        shutil.rmtree(bundle)
    contents = bundle / "Contents"
    (contents / "MacOS").mkdir(parents=True)
    res = contents / "Resources"
    res.mkdir()
    sh(["xcrun", "swiftc", "-O", "-target", f"arm64-apple-macos{MIN_MACOS}",
        str(ROOT / "tools" / "macos" / "Launcher.swift"),
        "-o", str(contents / "MacOS" / "irExploitTool")])
    icon(res / "AppIcon.icns")
    (contents / "Info.plist").write_bytes(plistlib.dumps(info_plist()))
    shutil.copytree(engine_dist, res / "engine", symlinks=True)
    shutil.copy2(ROOT / "LICENSE", res / "LICENSE.txt")
    # ad-hoc signature: seals the bundle (without it a downloaded copy is reported "damaged")
    sh(["codesign", "--force", "--deep", "--sign", "-", str(bundle)])
    sh(["codesign", "--verify", "--deep", "--strict", str(bundle)])
    return bundle


README = """irExploitTool {v} by CALE: infrared image exploitation, desktop version

Install
  1. Drag "irExploitTool" onto the Applications folder.
  2. Open it from Applications. This release is not signed with an Apple developer
     certificate, so the first time macOS refuses to open it:
       - click Done (do not move it to the Bin),
       - open System Settings > Privacy & Security, scroll down and click "Open Anyway"
         next to irExploitTool, then confirm with your password.
     (On macOS 14 and older you can instead right-click the app and choose Open.)
  3. A small window shows "Starting..."; then irExploitTool opens in its own window.
     The first start can take up to a minute.

Using it
  - Everything runs on this computer: synthetic scenes, your uploaded images and all
    processing stay local; nothing is sent anywhere.
  - Closing the window quits irExploitTool.
  - File > Open in Browser shows the same interface in your web browser, if you prefer.

Terms
  Demonstration and education tool, free of charge: public methods only, not an operational
  system, not for targeting or for surveillance of people. Do not redistribute without prior
  written permission. See LICENSE.txt.

Questions: alicanbakir@calefamily.org
(c) 2026 Ali Can Bakir. All rights reserved.
"""


def dmg(bundle: Path) -> Path:
    out = DIST / f"irExploitTool-{VERSION}-macOS-arm64.dmg"
    out.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory() as t:
        stage = Path(t) / "stage"
        stage.mkdir()
        shutil.copytree(bundle, stage / bundle.name, symlinks=True)
        (stage / "Applications").symlink_to("/Applications")
        (stage / "Read me first.txt").write_text(README.format(v=VERSION))
        shutil.copy2(ROOT / "LICENSE", stage / "LICENSE.txt")
        sh(["hdiutil", "create", "-volname", f"{APP_NAME} {VERSION}", "-srcfolder", str(stage),
            "-fs", "HFS+", "-format", "ULFO", "-ov", str(out)])
    sh(["codesign", "--force", "--sign", "-", str(out)])
    return out


def main() -> None:
    engines = sorted(DIST.glob(f"irExploitTool-{VERSION}/*.dist"))
    if not engines or not (engines[0] / "irexploittool").is_file():
        raise SystemExit("compiled engine not found: run tools/build_release.py first")
    bundle = app(engines[0])
    image = dmg(bundle)
    mb = lambda p: sum(f.stat().st_size for f in p.rglob("*") if f.is_file()) / 1e6  # noqa: E731
    print(f"app: {bundle} ({mb(bundle):.0f} MB)")
    print(f"disk image: {image} ({image.stat().st_size / 1e6:.0f} MB)")


if __name__ == "__main__":
    main()
