"""Help command for listing available Last Arc Toolkit CLI commands."""

from collections.abc import Callable, Mapping
from typing import Any

from lastarctoolkit.cli.commands.base import Command

CommandEntry = Command | type[Command] | Callable[..., Any]


class helpCommand(Command):
    """List all available CLI commands and their descriptions."""

    name: str = "help"
    description: str = "List all available commands and their descriptions."
    usage: str = "lastarctoolkit help [command]"

    def __init__(
        self, commands: Mapping[str, CommandEntry] | None = None
    ) -> None:
        """Initialize the help command with an optional command registry."""

        super().__init__()
        self._commands = commands

    def _get_commands(self) -> Mapping[str, CommandEntry]:
        """Return the command registry to inspect."""

        if self._commands is not None:
            return self._commands

        from lastarctoolkit.cli import COMMANDS

        return COMMANDS

    def execute(self, command_name: str | None = None) -> str:
        """Print and return descriptions for all registered commands.

        If ``command_name`` is provided, displays the detailed help for that
        specific command; otherwise iterates through every registered command
        and formats its name and ``description``.
        """

        commands = self._get_commands()

        if command_name is not None:
            if command_name not in commands:
                available = ", ".join(sorted(commands))
                raise ValueError(
                    f"Unknown command '{command_name}'. Available commands: {available}"
                )
            entry = commands[command_name]
            instance = (
                entry()
                if isinstance(entry, type) and issubclass(entry, Command)
                else entry
            )
            if isinstance(instance, Command):
                return instance.help()
            description = getattr(instance, "description", "") or (
                instance.__doc__ or ""
            ).strip()
            message = f"{command_name}: {description}" if description else command_name
            print(message)
            return message

        lines = ["Available commands:"]
        for name, entry in commands.items():
            description = getattr(entry, "description", "")
            if not description and entry.__doc__:
                description = entry.__doc__.strip().splitlines()[0]
            lines.append(f"  {name}: {description}" if description else f"  {name}")

        message = "\n".join(lines)
        print(message)
        return message
