# Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
"""Vercel serverless entry: the same FastAPI app as `irx serve` (static UI served by Vercel)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from irx.api.app import create_app  # noqa: E402

app = create_app()
