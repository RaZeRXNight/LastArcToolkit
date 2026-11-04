"""Database-related CLI commands for parsing, importing, and resetting data."""

from pathlib import Path
from typing import Annotated, Any

import typer

from lastarctoolkit.database import (
    get_source_name,
    populate_database,
    reset_database,
)
from lastarctoolkit.dataExtractors import pdfParserV1

parse_app = typer.Typer(
    name="parse",
    help="Open a source PDF and extract all supported game-data sections.",
    no_args_is_help=True,
)

database_app = typer.Typer(
    name="database",
    help="[DANGEROUS] Drop all tables and reset the local database.",
    no_args_is_help=True,
)


@parse_app.command("populate")
def populate(
    path: Annotated[
        Path,
        typer.Argument(help="Path to the source PDF."),
    ],
) -> dict[str, Any]:
    """Open a source PDF and extract all supported game-data sections.

    Instantiates :class:`~lastarctoolkit.dataExtractors.pdfParserV1`, runs
    each chapter parser against the source document, persists the extracted
    entries into the database, prints the extracted entries, and returns
    them keyed by section name.
    """

    pdf_path = str(path)
    try:
        parser = pdfParserV1(pdf_path)
        parsed_data = {
            "monsters": parser.parseMonsters(),
            "races": parser.parseRaces(),
            "classes": parser.parseClasses(),
            "equipage": parser.parseEquipage(),
            "technicks": parser.parseTechnicks(),
            "skills": parser.parseSkills(),
            "magick": parser.parseMagick(),
            "performances": parser.parsePerformances(),
        }
        populate_database(parsed_data, source_name=get_source_name(pdf_path))
    except Exception as exc:
        typer.echo(f"Error running 'parse populate': {exc}")
        raise typer.Exit(code=1) from exc

    for section_data in parsed_data.values():
        typer.echo(section_data)

    return parsed_data


@database_app.command("reset")
def reset(
    yes: Annotated[
        bool,
        typer.Option(
            "--yes",
            "-y",
            help="Confirm resetting the database without prompting.",
        ),
    ] = False,
) -> bool:
    """[DANGEROUS] Drop all tables and reset the local database."""

    if not yes:
        confirmed = typer.confirm(
            "WARNING: This is a dangerous operation that will permanently "
            "delete all data in the database. Continue?"
        )
        if not confirmed:
            typer.echo("Database reset cancelled.")
            return False

    reset_database()
    typer.echo("Database has been reset.")
    return True
