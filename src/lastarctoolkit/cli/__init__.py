"""Command-line interface application for Last Arc Toolkit."""

import typer

from lastarctoolkit.cli.commands import database_app, parse_app, query_command, web_app

app = typer.Typer(
    name="lastarctoolkit",
    help="Last Arc Toolkit CLI.",
    no_args_is_help=True,
)

app.add_typer(parse_app, name="parse")
app.command("query")(query_command)
app.add_typer(database_app, name="database")
app.add_typer(web_app, name="web")

__all__ = ["app"]
