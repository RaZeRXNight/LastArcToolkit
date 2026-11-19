"""
CLI sub-application exposing FastAPI CLI commands under ``lastarctoolkit web``.
"""

from __future__ import annotations

from fastapi_cli.cli import app as web_app

__all__ = ["web_app"]
