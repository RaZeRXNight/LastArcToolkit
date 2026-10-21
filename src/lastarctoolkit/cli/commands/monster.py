"""Commands for retrieving monster sections from the source PDF."""

from typing import Any

from lastarctoolkit.cli.commands.base import Command
from lastarctoolkit.dataExtractors import pdfParserV1


class list_monsters(Command):
    """Retrieve the monsters from a source PDF."""

    name: str = "list_monsters"
    description: str = "Retrieve and print monster entries from the source PDF."
    usage: str = "lastarctoolkit list_monsters <parser> <section>"

    def execute(self, parser: pdfParserV1, section: str = "") -> list[dict[str, Any]]:
        """Retrieve the monsters in *section* from ``parser``'s PDF."""

        monsters = parser.parseMonsters()
        print(monsters)
        return monsters
