"""Database-related CLI commands for parsing and importing source PDFs."""

from typing import Any

from lastarctoolkit.cli.commands.base import Command
from lastarctoolkit.dataExtractors import pdfParserV1
from lastarctoolkit.database import get_source_name, populate_database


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
        monster entries into the database, prints the extracted entries, and
        returns them keyed by section name. Fails gracefully if no path is
        provided or the PDF cannot be parsed.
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
