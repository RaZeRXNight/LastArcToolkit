"""Unified CLI command for querying game elements from the database or a source PDF."""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from enum import Enum
from pathlib import Path
from typing import Annotated, Any
from uuid import UUID

import typer

from lastarctoolkit.dataExtractors import pdfParserV1
from lastarctoolkit.shared.constants import (
    DEFAULT_QUERY_LIMIT,
    MAX_QUERY_LIMIT,
    MIN_QUERY_LIMIT,
    ElementType,
)
from lastarctoolkit.shared.database_query import (
    query_elements,
    resolve_element_type,
)


class SortOrder(str, Enum):
    """Sort order for CLI query commands."""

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
    element_type: ElementType | str,
    command_name: str | None = None,
    path: Path | None = None,
    as_json: bool = False,
    filters: Mapping[str, Any] | None = None,
    sort_by: str = "id",
    sort_order: str = SortOrder.asc.value,
    limit: int | None = None,
    offset: int | None = None,
    pdf_parser_cls: Callable[[str], Any] | None = None,
    summary_formatter: Callable[[Mapping[str, Any]], str] = format_entry_summary,
) -> list[dict[str, Any]]:
    """Run a CLI query command against a PDF or the local database via :func:`query_elements`."""

    resolved_command_name = command_name or f"query {element_type}"
    try:
        entries = query_elements(
            element_type,
            filters=filters,
            sort_by=sort_by,
            sort_order=sort_order,
            limit=limit,
            offset=offset,
            path=path,
            pdf_parser_cls=pdf_parser_cls,
        )
    except Exception as exc:
        typer.echo(f"Error running '{resolved_command_name}': {exc}")
        raise typer.Exit(code=1) from exc

    print_query_results(
        entries,
        as_json=as_json,
        summary_formatter=summary_formatter,
    )
    return entries


def query_command(
    element_type: Annotated[
        ElementType,
        typer.Argument(
            help="Type of element to query from the database or a source PDF.",
        ),
    ],
    path: PathOption = None,
    query: Annotated[
        str | None,
        typer.Option(
            "--query",
            "-q",
            help="Case-insensitive substring search across the element's text fields.",
        ),
    ] = None,
    name_filters: Annotated[
        str | None,
        typer.Option(
            "--name",
            "-n",
            help="Case-insensitive substring match on element name.",
        ),
    ] = None,
    source_id: Annotated[
        UUID | None,
        typer.Option(
            "--source-id",
            help="Filter by source Book UUID.",
        ),
    ] = None,
    cr: Annotated[
        str | None,
        typer.Option(
            "--cr",
            help="Case-insensitive exact match on monster challenge rating.",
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
            help="Case-insensitive substring match on monster alignment.",
        ),
    ] = None,
    level: Annotated[
        str | None,
        typer.Option(
            "--level",
            help="Case-insensitive exact match on monster level.",
        ),
    ] = None,
    class_tier: Annotated[
        str | None,
        typer.Option(
            "--class-tier",
            help="Case-insensitive exact match on class tier ('base' or 'advanced').",
        ),
    ] = None,
    target_class: Annotated[
        str | None,
        typer.Option(
            "--target-class",
            help="Case-insensitive substring match on supplemental talent tree target class.",
        ),
    ] = None,
    target_class_tier: Annotated[
        str | None,
        typer.Option(
            "--target-class-tier",
            help="Case-insensitive exact match on supplemental talent tree target class tier ('base', 'advanced', or 'general').",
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
    category: Annotated[
        str | None,
        typer.Option(
            "--category",
            "-c",
            help="Case-insensitive substring match on equipage category.",
        ),
    ] = None,
    availability: Annotated[
        str | None,
        typer.Option(
            "--availability",
            help="Case-insensitive exact match on equipage availability.",
        ),
    ] = None,
    cost: Annotated[
        str | None,
        typer.Option(
            "--cost",
            help="Case-insensitive exact match on equipage cost.",
        ),
    ] = None,
    bulk: Annotated[
        str | None,
        typer.Option(
            "--bulk",
            help="Case-insensitive substring match on equipage bulk.",
        ),
    ] = None,
    school: Annotated[
        str | None,
        typer.Option(
            "--school",
            help="Case-insensitive substring match on magick school.",
        ),
    ] = None,
    mp_cost: Annotated[
        int | None,
        typer.Option(
            "--mp-cost",
            help="Exact match on spell MP cost.",
        ),
    ] = None,
    time: Annotated[
        str | None,
        typer.Option(
            "--time",
            help="Case-insensitive substring match on spell casting time.",
        ),
    ] = None,
    target: Annotated[
        str | None,
        typer.Option(
            "--target",
            help="Case-insensitive substring match on spell target.",
        ),
    ] = None,
    attribute: Annotated[
        str | None,
        typer.Option(
            "--attribute",
            help="Case-insensitive exact match on skill attribute.",
        ),
    ] = None,
    trained_only: Annotated[
        bool | None,
        typer.Option(
            "--trained-only/--all-training",
            help="Filter skills by whether they are trained-only.",
        ),
    ] = None,
    armour_check_penalty: Annotated[
        bool | None,
        typer.Option(
            "--acp/--no-acp",
            help="Filter skills by whether armour check penalty applies.",
        ),
    ] = None,
    check: Annotated[
        str | None,
        typer.Option(
            "--check",
            help="Case-insensitive substring match on performance check.",
        ),
    ] = None,
    affinity: Annotated[
        str | None,
        typer.Option(
            "--affinity",
            help="Case-insensitive exact match on Aeon elemental affinity.",
        ),
    ] = None,
    idol_availability: Annotated[
        str | None,
        typer.Option(
            "--idol-availability",
            help="Case-insensitive exact match on Aeon idol availability.",
        ),
    ] = None,
    sort_by: Annotated[
        str,
        typer.Option(
            "--sort-by",
            help="Column to sort results by.",
        ),
    ] = "id",
    sort_order: SortOrderOption = SortOrder.asc,
    limit: Annotated[
        int | None,
        typer.Option(
            "--limit",
            "-l",
            min=MIN_QUERY_LIMIT,
            max=MAX_QUERY_LIMIT,
            help=(
                "Maximum number of entries to return "
                f"(default: {DEFAULT_QUERY_LIMIT}, max: {MAX_QUERY_LIMIT})."
            ),
        ),
    ] = None,
    offset: Annotated[
        int | None,
        typer.Option(
            "--offset",
            "-o",
            min=0,
            help="Number of entries to skip before returning results.",
        ),
    ] = None,
    as_json: Annotated[
        bool,
        typer.Option(
            "--json",
            "-j",
            help=(
                "Output full entries as pretty-printed JSON. "
                "If omitted, prints only each entry's name and summary."
            ),
        ),
    ] = False,
) -> list[dict[str, Any]]:
    """Retrieve and print game entries from the database or a source PDF."""

    resolved_type = resolve_element_type(element_type)
    sort_order_value = (
        sort_order.value if isinstance(sort_order, SortOrder) else str(sort_order)
    )

    return execute_query_command(
        element_type=resolved_type,
        command_name=f"query {resolved_type.value}",
        path=path,
        as_json=as_json,
        filters={
            "query": query,
            "name": name_filters,
            "source_id": source_id,
            "cr": cr,
            "monster_type": monster_type,
            "size": size,
            "alignment": alignment,
            "level": level,
            "class_tier": class_tier,
            "target_class": target_class,
            "target_class_tier": target_class_tier,
            "hit_points": hit_points,
            "mana_points": mana_points,
            "category": category,
            "availability": availability,
            "cost": cost,
            "bulk": bulk,
            "school": school,
            "mp_cost": mp_cost,
            "time": time,
            "target": target,
            "attribute": attribute,
            "trained_only": trained_only,
            "armour_check_penalty": armour_check_penalty,
            "check": check,
            "affinity": affinity,
            "idol_availability": idol_availability,
        },
        sort_by=sort_by,
        sort_order=sort_order_value,
        limit=limit,
        offset=offset,
        pdf_parser_cls=pdfParserV1,
    )


__all__ = [
    "ElementType",
    "PathOption",
    "SortOrder",
    "SortOrderOption",
    "execute_query_command",
    "format_entry_summary",
    "print_query_results",
    "query_command",
]
