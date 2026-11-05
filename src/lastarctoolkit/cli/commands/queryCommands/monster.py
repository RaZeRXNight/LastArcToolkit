"""
Commands for retrieving monster entries from the database or a source PDF.
"""

from __future__ import annotations

from enum import Enum
from typing import Annotated, Any

import typer

from lastarctoolkit.database.query.monster import get_monsters, monster_to_dict
from lastarctoolkit.dataExtractors import pdfParserV1
from lastarctoolkit.shared.cli_query_commands import (
    PathOption,
    SortOrder,
    SortOrderOption,
    execute_query_command,
)


class MonsterSortField(str, Enum):
    """Columns supporting sorting for the ``monsters list`` command."""

    id = "id"
    SortName = "name"
    cr = "cr"
    xp = "xp"
    hp = "hp"
    mp = "mp"
    level = "level"
    size = "size"
    type_ = "type"
    alignment = "alignment"


monsters_app = typer.Typer(
    name="monsters",
    help="Retrieve and print monster entries from the source PDF.",
    no_args_is_help=True,
)


@monsters_app.command("list")
def list_monsters(
    path: PathOption = None,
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
            help="Case-insensitive exact match on challenge rating (e.g. '4')",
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
    sort_order: SortOrderOption = SortOrder.asc,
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

    return execute_query_command(
        command_name="monsters list",
        path=path,
        as_json=as_json,
        pdf_extractor=lambda parser: parser.parseMonsters(),
        db_query=get_monsters,
        serializer=monster_to_dict,
        filters={
            "query": query,
            "name": name_filters,
            "cr": cr,
            "monster_type": monster_type,
            "size": size,
            "alignment": alignment,
            "level": mlevel,
        },
        sort_by=sort_by.value,
        default_sort=MonsterSortField.id.value,
        sort_order=sort_order.value,
        limit=limit,
        offset=offset,
        pdf_parser_cls=pdfParserV1,
    )


__all__ = [
    "MonsterSortField",
    "SortOrder",
    "list_monsters",
    "monsters_app",
]
