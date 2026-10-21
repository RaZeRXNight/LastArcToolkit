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

    def __init__(self) -> None:
        """Initialize the command metadata from class attributes."""

        self.name = self.name or self.__class__.__name__
        self.description = self.description
        self.usage = self.usage

    @abstractmethod
    def execute(self, *args: Any, **kwargs: Any) -> Any:
        """Run the command with the provided positional and keyword arguments."""

    def help(self) -> str:
        """Build, print, and return the help message for this command."""

        command_name = self.name or self.__class__.__name__
        summary = self.description or (self.__doc__ or "").strip().splitlines()[0]
        lines = [f"{command_name}: {summary}" if summary else command_name]
        if self.usage:
            lines.append(f"Usage: {self.usage}")

        message = "\n".join(lines)
        print(message)
        return message

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        """Allow command instances to be invoked directly like functions."""

        if args in (("--help",), ("-h",)) and not kwargs:
            return self.help()
        return self.execute(*args, **kwargs)
