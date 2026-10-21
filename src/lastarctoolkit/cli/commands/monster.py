"""Commands for retrieving monster sections from the source PDF."""

from typing import Any

from lastarctoolkit.cli.commands.base import Command
from lastarctoolkit.dataExtractors import pdfParserV1


class list_monsters(Command):
    """Retrieve the monsters from a source PDF."""

    name: str = "list_monsters"
    description: str = "Retrieve and print monster entries from the source PDF."
    usage: str = "lastarctoolkit list_monsters <path>"

    def execute(self, path: str = "") -> list[dict[str, Any]] | None:
        """Open the PDF at ``path`` and retrieve its monster entries.

        Creates a :class:`~lastarctoolkit.dataExtractors.pdfParserV1` instance
        for ``path``, parses the monster sections, prints the results, and
        returns the parsed monster list. Fails gracefully if ``path`` is
        missing or cannot be parsed.
        """

        if not path:
            self.handle_error("A path to a source PDF is required.")
            return None

        try:
            parser = pdfParserV1(path)
            monsters = parser.parseMonsters()
        except Exception as exc:
            self.handle_error(exc)
            return None

        print(monsters)
        return monsters
