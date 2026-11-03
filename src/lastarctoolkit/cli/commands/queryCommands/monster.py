"""Commands for retrieving monster entries from the database or a source PDF."""

import json
from pathlib import Path
from typing import Annotated, Any

import typer

from lastarctoolkit.dataExtractors import pdfParserV1
from lastarctoolkit.database import get_session, init_db
from lastarctoolkit.database.query.monster import get_monsters, monster_to_dict

monsters_app = typer.Typer(
    name="monsters",
    help="Retrieve and print monster entries from the source PDF.",
    no_args_is_help=True,
)


@monsters_app.command("list")
def list_monsters(
    path: Annotated[
        Path | None,
        typer.Option(
            "--path",
            "-p",
            help=(
                "Path to the source PDF. If omitted, queries the local "
                "database."
            ),
        ),
    ] = None,
) -> list[dict[str, Any]]:
    """Retrieve and print monster entries from the database or a source PDF.

    By default, queries the local database for stored monster records. When
    ``--path`` / ``-p`` is provided, creates a
    :class:`~lastarctoolkit.dataExtractors.pdfParserV1` instance for ``path``
    and parses the monster sections directly from the PDF.
    """

    try:
        if path:
            parser = pdfParserV1(str(path))
            monsters = parser.parseMonsters()
        else:
            init_db()
            with get_session() as session:
                monsters = [
                    monster_to_dict(monster)
                    for monster in get_monsters(session)
                ]
    except Exception as exc:
        typer.echo(f"Error running 'monsters list': {exc}")
        raise typer.Exit(code=1) from exc

    pretty_json = json.dumps(monsters, indent=4, sort_keys=True)
    typer.echo(pretty_json)
    return monsters
