"""Commands for retrieving base class entries from the database or a source PDF."""

from __future__ import annotations

import typer

classes_app = typer.Typer(
    name="classes",
    help="Retrieve and print base class entries from the source PDF.",
    no_args_is_help=True,
)

__all__ = ["classes_app"]
