"""Commands for retrieving base class entries from the database or a source PDF."""

from __future__ import annotations

from enum import Enum
from typing import Annotated, Any

import typer

from lastarctoolkit.database.query.class_ import class_to_dict, get_classes
from lastarctoolkit.dataExtractors import pdfParserV1
from lastarctoolkit.shared.cli_query_commands import (
    PathOption,
    SortOrder,
    SortOrderOption,
    execute_query_command,
)


class ClassSortField(str, Enum):
    """Columns supporting sorting for the ``classes list`` command."""

    id = "id"
    name = "name"
    hit_points = "hit_points"
    mana_points = "mana_points"
    initiative = "initiative"


classes_app = typer.Typer(
    name="classes",
    help="Retrieve and print base class entries from the source PDF.",
    no_args_is_help=True,
)


@classes_app.command("list")
def list_classes(
    path: PathOption = None,
    query: Annotated[
        str | None,
        typer.Option(
            "--query",
            "-q",
            help=(
                "Case-insensitive substring search across class name "
                "and description."
            ),
        ),
    ] = None,
    name_filters: Annotated[
        str | None,
        typer.Option(
            "--name",
            "-n",
            help="Case-insensitive substring match on class name.",
        ),
    ] = None,
    hit_points: Annotated[
        str | None,
        typer.Option(
            "--hit-points",
            "--hp",
            help="Case-insensitive substring match on class hit points.",
        ),
    ] = None,
    mana_points: Annotated[
        str | None,
        typer.Option(
            "--mana-points",
            "--mp",
            help="Case-insensitive substring match on class mana points.",
        ),
    ] = None,
    sort_by: Annotated[
        ClassSortField,
        typer.Option(
            "--sort-by",
            help="Column to sort results by.",
        ),
    ] = ClassSortField.id,
    sort_order: SortOrderOption = SortOrder.asc,
    limit: Annotated[
        int | None,
        typer.Option(
            "--limit",
            "-l",
            min=1,
            help="Maximum number of classes to return.",
        ),
    ] = None,
    offset: Annotated[
        int | None,
        typer.Option(
            "--offset",
            "-o",
            min=0,
            help="Number of classes to skip before returning results.",
        ),
    ] = None,
    as_json: Annotated[
        bool,
        typer.Option(
            "--json",
            "-j",
            help=(
                "Output full class entries as pretty-printed JSON. "
                "If omitted, prints only each class's name and description."
            ),
        ),
    ] = False,
) -> list[dict[str, Any]]:
    """Retrieve and print base class entries from the database or a source PDF."""

    return execute_query_command(
        command_name="classes list",
        path=path,
        as_json=as_json,
        pdf_extractor=lambda parser: parser.parseClasses(),
        db_query=get_classes,
        serializer=class_to_dict,
        filters={
            "query": query,
            "name": name_filters,
            "hit_points": hit_points,
            "mana_points": mana_points,
        },
        sort_by=sort_by.value,
        default_sort=ClassSortField.id.value,
        sort_order=sort_order.value,
        limit=limit,
        offset=offset,
        pdf_parser_cls=pdfParserV1,
    )


__all__ = [
    "ClassSortField",
    "SortOrder",
    "classes_app",
    "list_classes",
]
