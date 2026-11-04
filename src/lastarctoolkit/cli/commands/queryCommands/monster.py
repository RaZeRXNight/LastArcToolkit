"""
Commands for retrieving monster entries from the database or a source PDF.
"""

import json
from enum import Enum
from pathlib import Path
from typing import Annotated, Any

import typer

from lastarctoolkit.database import get_session, init_db
from lastarctoolkit.database.query.monster import get_monsters, monster_to_dict
from lastarctoolkit.dataExtractors import pdfParserV1


class MonsterSortField(str, Enum):
    """Columns supporting sorting for the ``monsters list`` command."""

    id = "id"
    name = "name"
    cr = "cr"
    xp = "xp"
    hp = "hp"
    mp = "mp"
    level = "level"
    size = "size"
    type_ = "type"
    alignment = "alignment"


class SortOrder(str, Enum):
    """Sort order for the ``monsters list`` command."""

    asc = "asc"
    desc = "desc"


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
            help=("Path to the source PDF. If omitted, queries the local database."),
        ),
    ] = None,
    query: Annotated[
        str | None,
        typer.Option(
            "--query",
            "-q",
            help=(
                "Case-insensitive substring search across monster name, "
                "type and description."
            ),
        ),
    ] = None,
    name_filters: Annotated[
        str | None,
        typer.Option(
            "--name",
            "-n",
            help="Case-insensitive substring match on monster name.",
        ),
    ] = None,
    cr: Annotated[
        str | None,
        typer.Option(
            "--cr",
            help="Case-insensitive exact match on challenge rating (e.g. '4').",
        ),
    ] = None,
    monster_type: Annotated[
        str | None,
        typer.Option(
            "--type",
            "-t",
            help="Case-insensitive substring match on monster type.",
        ),
    ] = None,
    size: Annotated[
        str | None,
        typer.Option(
            "--size",
            "-s",
            help="Case-insensitive exact match on monster size.",
        ),
    ] = None,
    alignment: Annotated[
        str | None,
        typer.Option(
            "--alignment",
            "-a",
            help="Case-insensitive substring match on alignment.",
        ),
    ] = None,
    mlevel: Annotated[
        str | None,
        typer.Option(
            "--level",
            help="Case-insensitive exact match on monster level.",
        ),
    ] = None,
    sort_by: Annotated[
        MonsterSortField,
        typer.Option(
            "--sort-by",
            help="Column to sort results by.",
        ),
    ] = MonsterSortField.id,
    sort_order: Annotated[
        SortOrder,
        typer.Option(
            "--sort-order",
            help="Sort order: ascending or descending.",
        ),
    ] = SortOrder.asc,
    limit: Annotated[
        int | None,
        typer.Option(
            "--limit",
            "-l",
            min=1,
            help="Maximum number of monsters to return.",
        ),
    ] = None,
    offset: Annotated[
        int | None,
        typer.Option(
            "--offset",
            "-o",
            min=0,
            help="Number of monsters to skip before returning results.",
        ),
    ] = None,
    as_json: Annotated[
        bool,
        typer.Option(
            "--json",
            "-j",
            help=(
                "Output full monster entries as pretty-printed JSON. "
                "If omitted, prints only each monster's name and description."
            ),
        ),
    ] = False,
) -> list[dict[str, Any]]:
    """Retrieve and print monster entries from the database or a source PDF.

    By default, queries the local database for stored monster records. When
    ``--path`` / ``-p`` is provided, creates a
    :class:`~lastarctoolkit.dataExtractors.pdfParserV1` instance for ``path``
    and parses the monster sections directly from the PDF.

    Database-only options (``--query``, ``--name``, ``--cr``, ``--type``,
    ``--size``, ``--alignment``, ``--level``, ``--sort-by``, ``--sort-order``,
    ``--limit`` and ``--offset``) cannot be combined with ``--path``.
    """

    db_options_provided = any(
        [
            query is not None,
            name_filters is not None,
            cr is not None,
            monster_type is not None,
            size is not None,
            alignment is not None,
            mlevel is not None,
            sort_by != MonsterSortField.id,
            sort_order != SortOrder.asc,
            limit is not None,
            offset is not None,
        ]
    )

    try:
        if path:
            if db_options_provided:
                raise ValueError(
                    "Querying, sorting, and pagination options are only "
                    "supported when querying the database "
                    "(cannot be combined with --path)."
                )
            parser = pdfParserV1(str(path))
            monsters = parser.parseMonsters()
        else:
            init_db()
            with get_session() as session:
                monsters = [
                    monster_to_dict(monster)
                    for monster in get_monsters(
                        session,
                        query=query,
                        name=name_filters,
                        cr=cr,
                        monster_type=monster_type,
                        size=size,
                        alignment=alignment,
                        level=mlevel,
                        sort_by=sort_by.value,
                        sort_order=sort_order.value,
                        limit=limit,
                        offset=offset,
                    )
                ]
    except Exception as exc:
        typer.echo(f"Error running 'monsters list': {exc}")
        raise typer.Exit(code=1) from exc

    if as_json:
        pretty_json = json.dumps(monsters, indent=4, sort_keys=True)
        typer.echo(pretty_json)
    else:
        for entry in monsters:
            name = entry.get("name", "")
            header = entry.get("header") or {}
            description = (
                header.get("description")
                if isinstance(header, dict) and "description" in header
                else entry.get("description")
            )
            if description:
                typer.echo(f"{name}: {description}")
            else:
                typer.echo(str(name))

    return monsters
