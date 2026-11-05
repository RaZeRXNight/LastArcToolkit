"""Commands for retrieving race entries from the database or a source PDF."""

from __future__ import annotations

from enum import Enum
from typing import Annotated, Any

import typer

from lastarctoolkit.database.query.race import get_races, race_to_dict
from lastarctoolkit.dataExtractors import pdfParserV1
from lastarctoolkit.shared.cli_query_commands import (
    PathOption,
    SortOrder,
    SortOrderOption,
    execute_query_command,
)


class RaceSortField(str, Enum):
    """Columns supporting sorting for the ``races list`` command."""

    id = "id"
    SortName = "name"


races_app = typer.Typer(
    name="races",
    help="Retrieve and print race entries from the source PDF.",
    no_args_is_help=True,
)


@races_app.command("list")
def list_races(
    path: PathOption = None,
    query: Annotated[
        str | None,
        typer.Option(
            "--query",
            "-q",
            help="Case-insensitive substring search across race name.",
        ),
    ] = None,
    name_filters: Annotated[
        str | None,
        typer.Option(
            "--name",
            "-n",
            help="Case-insensitive substring match on race name.",
        ),
    ] = None,
    sort_by: Annotated[
        RaceSortField,
        typer.Option(
            "--sort-by",
            help="Column to sort results by.",
        ),
    ] = RaceSortField.id,
    sort_order: SortOrderOption = SortOrder.asc,
    limit: Annotated[
        int | None,
        typer.Option(
            "--limit",
            "-l",
            min=1,
            help="Maximum number of races to return.",
        ),
    ] = None,
    offset: Annotated[
        int | None,
        typer.Option(
            "--offset",
            "-o",
            min=0,
            help="Number of races to skip before returning results.",
        ),
    ] = None,
    as_json: Annotated[
        bool,
        typer.Option(
            "--json",
            "-j",
            help=(
                "Output full race entries as pretty-printed JSON. "
                "If omitted, prints each race's name and summary."
            ),
        ),
    ] = False,
) -> list[dict[str, Any]]:
    """Retrieve and print race entries from the database or a source PDF."""

    return execute_query_command(
        command_name="races list",
        path=path,
        as_json=as_json,
        pdf_extractor=lambda parser: parser.parseRaces(),
        db_query=get_races,
        serializer=race_to_dict,
        filters={
            "query": query,
            "name": name_filters,
        },
        sort_by=sort_by.value,
        default_sort=RaceSortField.id.value,
        sort_order=sort_order.value,
        limit=limit,
        offset=offset,
        pdf_parser_cls=pdfParserV1,
    )


__all__ = [
    "RaceSortField",
    "SortOrder",
    "list_races",
    "races_app",
]
