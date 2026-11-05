"""Commands for retrieving skill entries from the database or a source PDF."""

from __future__ import annotations

import typer

skills_app = typer.Typer(
    name="skills",
    help="Retrieve and print skill entries from the source PDF.",
    no_args_is_help=True,
)

__all__ = ["skills_app"]
