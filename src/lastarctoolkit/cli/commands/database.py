"""Database-related CLI commands for parsing, importing, and resetting data."""

from typing import Any

from lastarctoolkit.cli.commands.base import Command
from lastarctoolkit.dataExtractors import pdfParserV1
from lastarctoolkit.database import (
    get_source_name,
    populate_database,
    reset_database,
)


class parseCommand(Command):
    """Extract all supported game-data sections from a Last Arc source PDF."""

    name: str = "parse"
    description: str = "Open a source PDF and extract all supported game-data sections."
    usage: str = "lastarctoolkit parse populate <path>"
    actions: dict[str, str] = {"populate": "populate"}

    def populate(self, path: str = "") -> dict[str, Any] | None:
        """Open a source PDF and extract all supported game-data sections.

        Instantiates :class:`~lastarctoolkit.dataExtractors.pdfParserV1`, runs
        each chapter parser against the source document, persists the extracted
        entries into the database, prints the extracted entries, and returns
        them keyed by section name. Fails gracefully if no path is provided or
        the PDF cannot be parsed.
        """

        if not path:
            self.handle_error(
                "A path to a source PDF is required.", action="populate"
            )
            return None

        try:
            parser = pdfParserV1(path)
            parsed_data = {
                "monsters": parser.parseMonsters(),
                "races": parser.parseRaces(),
                "classes": parser.parseClasses(),
                "equipage": parser.parseEquipage(),
                "technicks": parser.parseTechnicks(),
                "skills": parser.parseSkills(),
                "magick": parser.parseMagick(),
                "performances": parser.parsePerformances(),
            }
            populate_database(parsed_data, source_name=get_source_name(path))
        except Exception as exc:
            self.handle_error(exc, action="populate")
            return None

        for section_data in parsed_data.values():
            print(section_data)

        return parsed_data

    def execute(self, action: str = "", *args: Any, **kwargs: Any) -> Any:
        """Dispatch the requested parse action."""

        return self.dispatch_action(action, *args, **kwargs)


class databaseCommand(Command):
    """Manage and reset the local database."""

    name: str = "database"
    description: str = "[DANGEROUS] Drop all tables and reset the local database."
    usage: str = "lastarctoolkit database reset"
    dangerous: bool = True
    actions: dict[str, str] = {"reset": "reset"}

    def reset(self) -> bool:
        """[DANGEROUS] Drop all tables and reset the local database."""

        response = input(
            "WARNING: This is a dangerous operation that will permanently "
            "delete all data in the database. Continue? (y/n): "
        )
        if response.strip().casefold() not in {"y", "yes"}:
            print("Database reset cancelled.")
            return False

        reset_database()
        print("Database has been reset.")
        return True

    def execute(self, action: str = "", *args: Any, **kwargs: Any) -> Any:
        """Dispatch the requested database action."""

        return self.dispatch_action(action, *args, **kwargs)
