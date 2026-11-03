"""Commands for retrieving monster sections from the source PDF."""

from pathlib import Path
from typing import Annotated, Any

import typer

from lastarctoolkit.dataExtractors import pdfParserV1

monsters_app = typer.Typer(
    name="monsters",
    help="Retrieve and print monster entries from the source PDF.",
    no_args_is_help=True,
)


@monsters_app.command("list")
def list_monsters(
    path: Annotated[
        Path,
        typer.Argument(help="Path to the source PDF."),
    ],
) -> list[dict[str, Any]]:
    """Retrieve and print monster entries from the source PDF.

    Creates a :class:`~lastarctoolkit.dataExtractors.pdfParserV1` instance
    for ``path``, parses the monster sections, prints the results, and
    returns the parsed monster list.
    """

    pdf_path = str(path)
    try:
        parser = pdfParserV1(pdf_path)
        monsters = parser.parseMonsters()
    except Exception as exc:
        typer.echo(f"Error running 'monsters list': {exc}")
        raise typer.Exit(code=1) from exc

    typer.echo(monsters)
    return monsters
