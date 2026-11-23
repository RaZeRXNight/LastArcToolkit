"""
CLI sub-application exposing FastAPI CLI commands under ``lastarctoolkit web``.
"""

from __future__ import annotations

from pathlib import Path
import shutil
import subprocess

from fastapi_cli.cli import app as web_app
from fastapi_cli.cli import dev, run
import typer

from lastarctoolkit.shared.settings import Settings, settings

FRONTEND_DIR = Path(__file__).resolve().parents[2] / "web" / "frontend"


def configure_web_cli_defaults(active_settings: Settings = settings) -> None:
    """Apply ``app_host`` and ``app_port`` from settings as defaults for ``web dev`` and ``web run``."""

    for command_fn in (dev, run):
        if command_fn.__kwdefaults__ is not None:
            command_fn.__kwdefaults__["host"] = active_settings.app_host
            command_fn.__kwdefaults__["port"] = active_settings.app_port


@web_app.command("build")
def build() -> None:
    """Build the Svelte frontend bundle using ``npm run build``."""

    if not FRONTEND_DIR.is_dir():
        typer.echo(
            f"Error running 'web build': Frontend directory not found: {FRONTEND_DIR}"
        )
        raise typer.Exit(code=1)

    npm_executable = shutil.which("npm")
    if npm_executable is None:
        typer.echo("Error running 'web build': 'npm' executable not found in PATH.")
        raise typer.Exit(code=1)

    result = subprocess.run(
        [npm_executable, "run", "build"],
        cwd=FRONTEND_DIR,
        check=False,
    )
    if result.returncode != 0:
        raise typer.Exit(code=result.returncode)


configure_web_cli_defaults()

__all__ = ["FRONTEND_DIR", "build", "configure_web_cli_defaults", "web_app"]
