"""Commands for retrieving skill entries from the database or a source PDF."""

from __future__ import annotations

from enum import Enum
from typing import Annotated, Any

import typer

from lastarctoolkit.database.query.skill import get_skills, skill_to_dict
from lastarctoolkit.dataExtractors import pdfParserV1
from lastarctoolkit.shared.cli_query_commands import (
    PathOption,
    SortOrder,
    SortOrderOption,
    execute_query_command,
)


class SkillSortField(str, Enum):
    """Columns supporting sorting for the ``skills list`` command."""

    id = "id"
    SortName = "name"
    attribute = "attribute"
    trained_only = "trained_only"


skills_app = typer.Typer(
    name="skills",
    help="Retrieve and print skill entries from the source PDF.",
    no_args_is_help=True,
)


@skills_app.command("list")
def list_skills(
    path: PathOption = None,
    query: Annotated[
        str | None,
        typer.Option(
            "--query",
            "-q",
            help=(
                "Case-insensitive substring search across skill name, "
                "attribute, and description."
            ),
        ),
    ] = None,
    name_filters: Annotated[
        str | None,
        typer.Option(
            "--name",
            "-n",
            help="Case-insensitive substring match on skill name.",
        ),
    ] = None,
    attribute: Annotated[
        str | None,
        typer.Option(
            "--attribute",
            "-a",
            help="Case-insensitive exact match on skill attribute (e.g. 'Agi').",
        ),
    ] = None,
    trained_only: Annotated[
        bool | None,
        typer.Option(
            "--trained-only/--all-training",
            help="Filter by whether the skill is trained-only.",
        ),
    ] = None,
    armour_check_penalty: Annotated[
        bool | None,
        typer.Option(
            "--acp/--no-acp",
            help="Filter by whether armour check penalty applies.",
        ),
    ] = None,
    sort_by: Annotated[
        SkillSortField,
        typer.Option(
            "--sort-by",
            help="Column to sort results by.",
        ),
    ] = SkillSortField.id,
    sort_order: SortOrderOption = SortOrder.asc,
    limit: Annotated[
        int | None,
        typer.Option(
            "--limit",
            "-l",
            min=1,
            help="Maximum number of skills to return.",
        ),
    ] = None,
    offset: Annotated[
        int | None,
        typer.Option(
            "--offset",
            "-o",
            min=0,
            help="Number of skills to skip before returning results.",
        ),
    ] = None,
    as_json: Annotated[
        bool,
        typer.Option(
            "--json",
            "-j",
            help=(
                "Output full skill entries as pretty-printed JSON. "
                "If omitted, prints only each skill's name and description."
            ),
        ),
    ] = False,
) -> list[dict[str, Any]]:
    """Retrieve and print skill entries from the database or a source PDF."""

    return execute_query_command(
        command_name="skills list",
        path=path,
        as_json=as_json,
        pdf_extractor=lambda parser: parser.parseSkills(),
        db_query=get_skills,
        serializer=skill_to_dict,
        filters={
            "query": query,
            "name": name_filters,
            "attribute": attribute,
            "trained_only": trained_only,
            "armour_check_penalty": armour_check_penalty,
        },
        sort_by=sort_by.value,
        default_sort=SkillSortField.id.value,
        sort_order=sort_order.value,
        limit=limit,
        offset=offset,
        pdf_parser_cls=pdfParserV1,
    )


__all__ = [
    "SkillSortField",
    "SortOrder",
    "list_skills",
    "skills_app",
]
