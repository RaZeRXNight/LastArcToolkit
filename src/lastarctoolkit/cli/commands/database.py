"""Database-related CLI commands for parsing, importing, and resetting data."""

from typing import Any

from lastarctoolkit.cli.commands.base import Command
from lastarctoolkit.dataExtractors import pdfParserV1
from lastarctoolkit.database import (
    get_source_name,
    populate_database,
    reset_database,
)


class parsePDF(Command):
    """Extract all supported game-data sections from a Last Arc source PDF."""

    name: str = "parsePDF"
    description: str = (
        "Open a source PDF and extract all supported game-data sections."
    )
    usage: str = "lastarctoolkit parsePDF <path>"

    def execute(self, path: str = "") -> dict[str, Any] | None:
        """Open the PDF at ``path`` and extract all supported game-data sections.

        Instantiates :class:`~lastarctoolkit.dataExtractors.pdfParserV1`, runs
        each chapter parser against the source document, persists the extracted
        entries into the database, prints the extracted entries, and returns
        them keyed by section name. Fails gracefully if no path is provided or
        the PDF cannot be parsed.
        """

        if not path:
            self.handle_error("A path to a source PDF is required.")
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
            self.handle_error(exc)
            return None

        for section_data in parsed_data.values():
            print(section_data)

        return parsed_data


class resetDB(Command):
    """Drop and recreate all database tables after interactive confirmation."""

    name: str = "reset_db"
    description: str = (
        "[DANGEROUS] Drop all tables and reset the local database."
    )
    usage: str = "lastarctoolkit reset_db"
    dangerous: bool = True

    def execute(self) -> bool:
        """Prompt the user for y/n confirmation and reset the database if confirmed."""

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


reset_db = resetDB
