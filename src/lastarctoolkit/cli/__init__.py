"""Command-line interface application for Last Arc Toolkit."""

import typer

from lastarctoolkit.cli.commands import database_app, monsters_app, parse_app

app = typer.Typer(
    name="lastarctoolkit",
    help="Last Arc Toolkit CLI.",
    no_args_is_help=True,
)

app.add_typer(parse_app, name="parse")
app.add_typer(monsters_app, name="monsters")
app.add_typer(database_app, name="database")

__all__ = ["app"]
