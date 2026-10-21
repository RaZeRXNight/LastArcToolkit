"""Command-line interface dispatcher for Last Arc Toolkit."""

from collections.abc import Callable
from typing import Any

from lastarctoolkit.cli.commands import (
    Command,
    helpCommand,
    list_monsters,
    parsePDF,
)

CommandEntry = Command | type[Command] | Callable[..., Any]

COMMANDS: dict[str, CommandEntry] = {
    "help": helpCommand(),
    "parsePDF": parsePDF(),
    "list_monsters": list_monsters(),
}


class lastArcCLI:
    """Command dispatcher that maps CLI command names to Command objects."""

    def __init__(self, commands: dict[str, CommandEntry] | None = None) -> None:
        """Initialize the CLI with a dictionary of command names to commands."""

        self.commands: dict[str, CommandEntry] = (
            dict(COMMANDS) if commands is None else dict(commands)
        )
        if "help" in self.commands and isinstance(self.commands["help"], helpCommand):
            self.commands["help"] = helpCommand(self.commands)

    def _resolve_command(self, command: str) -> Command | Callable[..., Any]:
        """Look up ``command`` and instantiate it if registered as a class."""

        if command not in self.commands:
            available = ", ".join(sorted(self.commands))
            raise ValueError(
                f"Unknown command '{command}'. Available commands: {available}"
            )

        entry = self.commands[command]
        if isinstance(entry, type) and issubclass(entry, Command):
            if issubclass(entry, helpCommand):
                return entry(self.commands)
            return entry()
        return entry

    def runCommand(self, command: str, *args: Any, **kwargs: Any) -> Any:
        """Look up ``command`` in the command dictionary and execute it.

        Resolves the registered :class:`~lastarctoolkit.cli.commands.Command`
        (or callable), forwards all positional and keyword arguments to it, or
        raises :class:`ValueError` if the command name is not registered.
        """

        handler = self._resolve_command(command)
        return handler(*args, **kwargs)
