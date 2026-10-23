"""Commands for retrieving monster sections from the source PDF."""

from typing import Any

from lastarctoolkit.cli.commands.base import Command
from lastarctoolkit.dataExtractors import pdfParserV1


class monstersCommand(Command):
    """Retrieve the monsters from a source PDF."""

    name: str = "monsters"
    description: str = "Retrieve and print monster entries from the source PDF."
    usage: str = "lastarctoolkit monsters list <path>"
    actions: dict[str, str] = {"list": "list"}

    def list(self, path: str = "") -> list[dict[str, Any]] | None:
        """Retrieve and print monster entries from the source PDF.

        Creates a :class:`~lastarctoolkit.dataExtractors.pdfParserV1` instance
        for ``path``, parses the monster sections, prints the results, and
        returns the parsed monster list. Fails gracefully if ``path`` is
        missing or cannot be parsed.
        """

        if not path:
            self.handle_error(
                "A path to a source PDF is required.", action="list"
            )
            return None

        try:
            parser = pdfParserV1(path)
            monsters = parser.parseMonsters()
        except Exception as exc:
            self.handle_error(exc, action="list")
            return None

        print(monsters)
        return monsters

    def execute(self, action: str = "", *args: Any, **kwargs: Any) -> Any:
        """Dispatch the requested monsters action."""

        return self.dispatch_action(action, *args, **kwargs)
