"""Command-line interface application for Last Arc Toolkit."""

import typer

from lastarctoolkit.cli.commands import (
    classes_app,
    database_app,
    monsters_app,
    parse_app,
    races_app,
    skills_app,
    technicks_app,
)

app = typer.Typer(
    name="lastarctoolkit",
    help="Last Arc Toolkit CLI.",
    no_args_is_help=True,
)

app.add_typer(parse_app, name="parse")
app.add_typer(monsters_app, name="monsters")
app.add_typer(races_app, name="races")
app.add_typer(classes_app, name="classes")
app.add_typer(skills_app, name="skills")
app.add_typer(technicks_app, name="technicks")
app.add_typer(database_app, name="database")

__all__ = ["app"]
