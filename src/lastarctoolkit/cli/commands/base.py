"""Abstract base class for Last Arc Toolkit CLI commands."""

from abc import ABC, abstractmethod
from typing import Any


class Command(ABC):
    """Abstract base class that all CLI commands inherit from.

    Subclasses override :meth:`execute` with their command logic and define
    :attr:`name`, :attr:`description`, and :attr:`usage` to describe how the
    command is used.
    """

    name: str = ""
    description: str = ""
    usage: str = ""
    dangerous: bool = False

    def __init__(self) -> None:
        """Initialize the command metadata from class attributes."""

        self.name = self.name or self.__class__.__name__
        self.description = self.description
        self.usage = self.usage
        self.dangerous = self.dangerous

    @abstractmethod
    def execute(self, *args: Any, **kwargs: Any) -> Any:
        """Run the command with the provided positional and keyword arguments."""

    def help(self) -> str:
        """Build, print, and return the help message for this command."""

        command_name = self.name or self.__class__.__name__
        summary = self.description or (self.__doc__ or "").strip().splitlines()[0]
        lines = [f"{command_name}: {summary}" if summary else command_name]
        if self.dangerous:
            lines.append("Warning: This command is dangerous and destructive.")
        if self.usage:
            lines.append(f"Usage: {self.usage}")

        message = "\n".join(lines)
        print(message)
        return message

    def handle_error(self, error: Exception | str) -> None:
        """Print a user-friendly error message and usage information."""

        command_name = self.name or self.__class__.__name__
        print(f"Error running '{command_name}': {error}")
        if self.usage:
            print(f"Usage: {self.usage}")

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        """Invoke the command and handle runtime or argument errors gracefully."""

        if args in (("--help",), ("-h",)) and not kwargs:
            return self.help()

        try:
            return self.execute(*args, **kwargs)
        except Exception as exc:
            self.handle_error(exc)
            return None
