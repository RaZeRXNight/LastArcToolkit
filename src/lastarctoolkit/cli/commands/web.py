"""
CLI sub-application exposing FastAPI CLI commands under ``lastarctoolkit web``.
"""

from __future__ import annotations

from fastapi_cli.cli import app as web_app
from fastapi_cli.cli import dev, run

from lastarctoolkit.shared.settings import Settings, settings


def configure_web_cli_defaults(active_settings: Settings = settings) -> None:
    """Apply ``app_host`` and ``app_port`` from settings as defaults for ``web dev`` and ``web run``."""

    for command_fn in (dev, run):
        if command_fn.__kwdefaults__ is not None:
            command_fn.__kwdefaults__["host"] = active_settings.app_host
            command_fn.__kwdefaults__["port"] = active_settings.app_port


configure_web_cli_defaults()

__all__ = ["configure_web_cli_defaults", "web_app"]
