"""Commands for retrieving technick entries from the database or a source PDF."""

from __future__ import annotations

import typer

technicks_app = typer.Typer(
    name="technicks",
    help="Retrieve and print technick entries from the source PDF.",
    no_args_is_help=True,
)

__all__ = ["technicks_app"]
