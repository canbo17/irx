# Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
"""FastAPI app: a thin wrapper around ``irx.service`` (skills.md Section 6). Keep logic out of here."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles

from irx import __version__, service
from irx._branding import APP_FULL_NAME, APP_NAME

STATIC = Path(__file__).resolve().parents[1] / "ui" / "static"


def create_app() -> FastAPI:
    app = FastAPI(title=APP_FULL_NAME, version=__version__)
    # a run result is a few MB of JSON (images as base64); gzip keeps it under Vercel's 4.5 MB limit
    app.add_middleware(GZipMiddleware, minimum_size=1000, compresslevel=5)

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {"app": APP_NAME, "version": __version__}

    @app.get("/api/info")
    def info() -> dict[str, Any]:
        return service.info()

    @app.post("/api/run")
    def run(cfg: dict[str, Any]) -> dict[str, Any]:
        try:
            return service.run(cfg)
        except (ValueError, RuntimeError) as e:
            raise HTTPException(422, str(e)) from None

    @app.get("/api/sam")
    def sam_status() -> dict[str, Any]:
        from irx.segment import sam

        return sam.status()

    @app.post("/api/sam/download")
    def sam_download() -> dict[str, Any]:
        """One-time model download (~44 MB, pinned + checksummed); refused where onnxruntime is absent (web)."""
        from irx.segment import sam

        try:
            return sam.download()
        except Exception as e:
            raise HTTPException(503, f"SAM download failed: {e}") from None

    if STATIC.is_dir():
        app.mount("/", StaticFiles(directory=STATIC, html=True), name="ui")
    return app
