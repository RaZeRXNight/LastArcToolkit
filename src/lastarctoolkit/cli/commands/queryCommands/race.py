"""Commands for retrieving race entries from the database or a source PDF."""

from __future__ import annotations

import typer

races_app = typer.Typer(
    name="races",
    help="Retrieve and print race entries from the source PDF.",
    no_args_is_help=True,
)

__all__ = ["races_app"]
