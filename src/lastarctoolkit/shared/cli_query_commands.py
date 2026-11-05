"""Shared CLI helpers and common options for query subcommands."""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable, Mapping
from enum import Enum
from pathlib import Path
from typing import Annotated, Any, TypeVar

import typer
from sqlalchemy.orm import Session

from lastarctoolkit.database import get_session, init_db

TModel = TypeVar("TModel")


class SortOrder(str, Enum):
    """Sort order for CLI ``list`` subcommands."""

    asc = "asc"
    desc = "desc"


PathOption = Annotated[
    Path | None,
    typer.Option(
        "--path",
        "-p",
        help="Path to the source PDF. If omitted, queries the local database.",
    ),
]

SortOrderOption = Annotated[
    SortOrder,
    typer.Option(
        "--sort-order",
        help="Sort order: ascending or descending.",
    ),
]


def format_entry_summary(entry: Mapping[str, Any]) -> str:
    """Format a single parsed/serialized entry for non-JSON CLI output."""

    name = entry.get("name", "")
    header = entry.get("header") or {}
    metadata = entry.get("metadata") or {}

    description = None
    if isinstance(header, Mapping) and "description" in header:
        description = header.get("description")
    elif "description" in entry and entry.get("description"):
        description = entry.get("description")
    elif isinstance(metadata, Mapping) and metadata.get("description"):
        description = metadata.get("description")
    elif isinstance(metadata, Mapping) and metadata.get("attribute_adjustments"):
        description = metadata.get("attribute_adjustments")

    if description:
        return f"{name}: {description}"
    return str(name)


def print_query_results(
    entries: list[dict[str, Any]],
    *,
    as_json: bool = False,
    summary_formatter: Callable[[Mapping[str, Any]], str] = format_entry_summary,
) -> None:
    """Print *entries* as pretty JSON or formatted summary lines."""

    if as_json:
        pretty_json = json.dumps(entries, indent=4, sort_keys=True)
        typer.echo(pretty_json)
    else:
        for entry in entries:
            typer.echo(summary_formatter(entry))


def execute_query_command(
    *,
    command_name: str,
    path: Path | None,
    as_json: bool,
    pdf_extractor: Callable[[Any], list[dict[str, Any]]],
    db_query: Callable[..., Iterable[TModel]],
    serializer: Callable[[TModel], dict[str, Any]],
    filters: Mapping[str, Any] | None = None,
    sort_by: str = "id",
    default_sort: str = "id",
    sort_order: str = SortOrder.asc.value,
    limit: int | None = None,
    offset: int | None = None,
    pdf_parser_cls: Callable[[str], Any] | None = None,
    summary_formatter: Callable[[Mapping[str, Any]], str] = format_entry_summary,
) -> list[dict[str, Any]]:
    """Run a CLI ``list`` query command against a PDF or the local database."""

    active_filters = dict(filters or {})
    db_options_provided = any(
        [
            *(value is not None for value in active_filters.values()),
            sort_by != default_sort,
            sort_order != SortOrder.asc.value,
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
            if pdf_parser_cls is None:
                from lastarctoolkit.dataExtractors import pdfParserV1

                pdf_parser_cls = pdfParserV1
            parser = pdf_parser_cls(str(path))
            entries = pdf_extractor(parser)
        else:
            init_db()
            with get_session() as session:
                entries = [
                    serializer(record)
                    for record in db_query(
                        session,
                        **active_filters,
                        sort_by=sort_by,
                        sort_order=sort_order,
                        limit=limit,
                        offset=offset,
                    )
                ]
    except Exception as exc:
        typer.echo(f"Error running '{command_name}': {exc}")
        raise typer.Exit(code=1) from exc

    print_query_results(
        entries,
        as_json=as_json,
        summary_formatter=summary_formatter,
    )
    return entries


__all__ = [
    "PathOption",
    "SortOrder",
    "SortOrderOption",
    "execute_query_command",
    "format_entry_summary",
    "print_query_results",
]
