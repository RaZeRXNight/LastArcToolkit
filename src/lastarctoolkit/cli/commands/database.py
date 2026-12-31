"""Database-related CLI commands for parsing, importing, and resetting data."""

from pathlib import Path
from typing import Annotated, Any

import typer

from lastarctoolkit.database import (
    apply_postgres_trgm_indexes,
    apply_supabase_rls_lockdown,
    build_postgres_trgm_index_ddl,
    build_supabase_rls_lockdown_ddl,
    get_source_name,
    populate_database,
    reset_database,
)
from lastarctoolkit.dataExtractors import pdfParserV1

database_app = typer.Typer(
    name="database",
    help="Interact with the database.",
    no_args_is_help=True,
)


@database_app.command(
    name="populate",
    help="Open a source PDF and extract all supported game-data sections.",
    no_args_is_help=True,
)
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
        adv_fn = getattr(parser, "parseAdvancedClasses", None)
        supp_talents_fn = getattr(parser, "parseSupplementalTalents", None)
        aeons_fn = getattr(parser, "parseAeons", None)
        parsed_data = {
            "monsters": parser.parseMonsters(),
            "races": parser.parseRaces(),
            "classes": parser.parseClasses(),
            "advanced_classes": adv_fn() if callable(adv_fn) else [],
            "supplemental_talents": (
                supp_talents_fn() if callable(supp_talents_fn) else []
            ),
            "aeons": aeons_fn() if callable(aeons_fn) else [],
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


@database_app.command(
    name="harden-postgres",
    help="Apply (or print with --dry-run) PostgreSQL pg_trgm GIN indexes and Supabase RLS lockdown DDL.",
)
def harden_postgres(
    trgm: Annotated[
        bool,
        typer.Option(
            "--trgm/--no-trgm",
            help="Create concurrent pg_trgm GIN search indexes on Compendium text columns.",
        ),
    ] = True,
    rls: Annotated[
        bool,
        typer.Option(
            "--rls/--no-rls",
            help="Enable Row-Level Security and revoke anon/authenticated PostgREST privileges.",
        ),
    ] = False,
    dry_run: Annotated[
        bool,
        typer.Option(
            "--dry-run",
            help="Print the SQL DDL statements without executing them.",
        ),
    ] = False,
) -> list[str]:
    """Apply or preview PostgreSQL production hardening statements."""

    statements: list[str] = []
    if dry_run:
        if trgm:
            statements.extend(build_postgres_trgm_index_ddl())
        if rls:
            statements.extend(build_supabase_rls_lockdown_ddl())
        for stmt in statements:
            typer.echo(f"{stmt};")
        return statements

    if trgm:
        statements.extend(apply_postgres_trgm_indexes())
    if rls:
        statements.extend(apply_supabase_rls_lockdown())

    if not statements:
        typer.echo(
            "No PostgreSQL hardening statements executed (active engine is not PostgreSQL or all options disabled)."
        )
    else:
        typer.echo(f"Applied {len(statements)} PostgreSQL hardening statement(s).")
    return statements
