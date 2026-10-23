"""Command-line interface dispatcher for Last Arc Toolkit."""

from collections.abc import Callable
from typing import Any

from lastarctoolkit.cli.commands import (
    Command,
    helpCommand,
    list_monsters,
    parsePDF,
    reset_db,
)

CommandEntry = Command | type[Command] | Callable[..., Any]

COMMANDS: dict[str, CommandEntry] = {
    "help": helpCommand(),
    "parsePDF": parsePDF(),
    "list_monsters": list_monsters(),
    "reset_db": reset_db(),
}


class lastArcCLI:
    """Command dispatcher that maps CLI command names to Command objects."""

    def __init__(self, commands: dict[str, CommandEntry] | None = None) -> None:
        """Initialize the CLI with a dictionary of command names to commands."""

        self.commands: dict[str, CommandEntry] = (
            dict(COMMANDS) if commands is None else dict(commands)
        )
        if "help" in self.commands and isinstance(
            self.commands["help"], helpCommand
        ):
            self.commands["help"] = helpCommand(self.commands)

    def _resolve_command(
        self, command: str
    ) -> Command | Callable[..., Any] | None:
        """Look up ``command`` and instantiate it if registered as a class.

        Returns ``None`` and prints a helpful error message if ``command`` is
        not found in the registered commands dictionary.
        """

        if command not in self.commands:
            available = ", ".join(sorted(self.commands))
            print(
                f"Unknown command '{command}'. Available commands: {available}"
            )
            return None

        entry = self.commands[command]
        if isinstance(entry, type) and issubclass(entry, Command):
            if issubclass(entry, helpCommand):
                return entry(self.commands)
            return entry()
        return entry

    def runCommand(self, command: str, *args: Any, **kwargs: Any) -> Any:
        """Look up ``command`` in the command dictionary and execute it.

        Resolves the registered :class:`~lastarctoolkit.cli.commands.Command`
        (or callable) and forwards all positional and keyword arguments to it.
        Fails gracefully by printing an error message and returning ``None`` if
        the command is unknown or raises an unexpected exception.
        """

        handler = self._resolve_command(command)
        if handler is None:
            return None

        try:
            return handler(*args, **kwargs)
        except Exception as exc:
            if isinstance(handler, Command):
                handler.handle_error(exc)
            else:
                print(f"Error running '{command}': {exc}")
            return None
