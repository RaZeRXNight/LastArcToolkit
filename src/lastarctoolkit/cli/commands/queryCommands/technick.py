"""
Commands for retrieving technick entries from the database or a source PDF.
"""

from __future__ import annotations

from enum import Enum
from typing import Annotated, Any

import typer

from lastarctoolkit.database.query.technick import (
    get_technicks,
    technick_to_dict,
)
from lastarctoolkit.dataExtractors import pdfParserV1
from lastarctoolkit.shared.cli_query_commands import (
    PathOption,
    SortOrder,
    SortOrderOption,
    execute_query_command,
)


class TechnickSortField(str, Enum):
    """Columns supporting sorting for the ``technicks list`` command."""

    id = "id"
    SortName = "name"


technicks_app = typer.Typer(
    name="technicks",
    help="Retrieve and print technick entries from the source PDF.",
    no_args_is_help=True,
)


@technicks_app.command("list")
def list_technicks(
    path: PathOption = None,
    query: Annotated[
        str | None,
        typer.Option(
            "--query",
            "-q",
            help=(
                "Case-insensitive substring search across technick name, "
                "description, and special notes."
            ),
        ),
    ] = None,
    name_filters: Annotated[
        str | None,
        typer.Option(
            "--name",
            "-n",
            help="Case-insensitive substring match on technick name.",
        ),
    ] = None,
    sort_by: Annotated[
        TechnickSortField,
        typer.Option(
            "--sort-by",
            help="Column to sort results by.",
        ),
    ] = TechnickSortField.id,
    sort_order: SortOrderOption = SortOrder.asc,
    limit: Annotated[
        int | None,
        typer.Option(
            "--limit",
            "-l",
            min=1,
            help="Maximum number of technicks to return.",
        ),
    ] = None,
    offset: Annotated[
        int | None,
        typer.Option(
            "--offset",
            "-o",
            min=0,
            help="Number of technicks to skip before returning results.",
        ),
    ] = None,
    as_json: Annotated[
        bool,
        typer.Option(
            "--json",
            "-j",
            help=(
                "Output full technick entries as pretty-printed JSON. "
                "If omitted, prints only each technick's name and description."
            ),
        ),
    ] = False,
) -> list[dict[str, Any]]:
    """
    Retrieve and print technick entries from the database or a source PDF.
    """

    return execute_query_command(
        command_name="technicks list",
        path=path,
        as_json=as_json,
        pdf_extractor=lambda parser: parser.parseTechnicks(),
        db_query=get_technicks,
        serializer=technick_to_dict,
        filters={
            "query": query,
            "name": name_filters,
        },
        sort_by=sort_by.value,
        default_sort=TechnickSortField.id.value,
        sort_order=sort_order.value,
        limit=limit,
        offset=offset,
        pdf_parser_cls=pdfParserV1,
    )


__all__ = [
    "SortOrder",
    "TechnickSortField",
    "list_technicks",
    "technicks_app",
]
