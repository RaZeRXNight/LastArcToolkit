"""Abstract base class for Last Arc Toolkit CLI commands."""

from abc import ABC, abstractmethod
from collections.abc import Callable, Mapping
from typing import Any


class Command(ABC):
    """Abstract base class that all CLI commands inherit from.

    Subclasses override :meth:`execute` with their command logic and define
    :attr:`name`, :attr:`description`, :attr:`usage`, and optional
    :attr:`actions` to describe how the command and its sub-actions are used.
    """

    name: str = ""
    description: str = ""
    usage: str = ""
    dangerous: bool = False
    actions: Mapping[str, str | Callable[..., Any] | "Command | type[Command]"] = {}

    def __init__(self) -> None:
        """Initialize the command metadata and action handlers from class attributes."""

        self.name = self.name or self.__class__.__name__
        self.description = self.description
        self.usage = self.usage
        self.dangerous = self.dangerous
        self.actions: dict[str, Callable[..., Any] | Command] = {}
        for action_name, target in dict(type(self).actions).items():
            if isinstance(target, str):
                self.actions[action_name] = getattr(self, target)
            elif isinstance(target, type) and issubclass(target, Command):
                self.actions[action_name] = target()
            else:
                self.actions[action_name] = target

    @abstractmethod
    def execute(self, *args: Any, **kwargs: Any) -> Any:
        """Run the command with the provided positional and keyword arguments."""

    def _get_action_description(self, action_name: str) -> str:
        """Return the summary description for ``action_name``."""

        handler = self.actions.get(action_name)
        if handler is None:
            return ""
        description = getattr(handler, "description", "")
        if not description and handler.__doc__:
            description = handler.__doc__.strip().splitlines()[0]
        return description or self.description

    def _get_action_usage(self, action_name: str) -> str:
        """Return the usage string for ``action_name``."""

        handler = self.actions.get(action_name)
        if handler is not None:
            usage = getattr(handler, "usage", "")
            if usage:
                return usage
        return self.usage

    def dispatch_action(
        self, action: str = "", *args: Any, **kwargs: Any
    ) -> Any:
        """Look up and execute ``action`` from :attr:`actions`.

        Prints a helpful error message and returns ``None`` if no action is
        provided or the requested action is not registered on this command.
        """

        if not action:
            available = ", ".join(sorted(self.actions))
            self.handle_error(
                f"An action is required for '{self.name}'. Available actions: {available}"
            )
            return None

        if action in ("--help", "-h") and not args and not kwargs:
            return self.help()

        if action not in self.actions:
            available = ", ".join(sorted(self.actions))
            self.handle_error(
                f"Unknown action '{action}' for '{self.name}'. Available actions: {available}"
            )
            return None

        if args in (("--help",), ("-h",)) and not kwargs:
            return self.help(action)

        handler = self.actions[action]
        try:
            return handler(*args, **kwargs)
        except Exception as exc:
            self.handle_error(exc, action=action)
            return None

    def help(self, action: str | None = None) -> str:
        """Build, print, and return the help message for this command or action."""

        command_name = self.name or self.__class__.__name__

        if action is not None and action in self.actions:
            handler = self.actions[action]
            if isinstance(handler, Command):
                return handler.help()
            summary = self._get_action_description(action)
            full_name = f"{command_name} {action}"
            lines = [f"{full_name}: {summary}" if summary else full_name]
            is_dangerous = getattr(handler, "dangerous", False) or self.dangerous
            if is_dangerous:
                lines.append("Warning: This command is dangerous and destructive.")
            usage = self._get_action_usage(action)
            if usage:
                lines.append(f"Usage: {usage}")
            message = "\n".join(lines)
            print(message)
            return message

        summary = self.description or (self.__doc__ or "").strip().splitlines()[0]
        lines = [f"{command_name}: {summary}" if summary else command_name]
        if self.dangerous:
            lines.append("Warning: This command is dangerous and destructive.")
        if self.actions:
            lines.append("Actions:")
            for action_name in self.actions:
                action_desc = self._get_action_description(action_name)
                lines.append(
                    f"  {action_name}: {action_desc}"
                    if action_desc
                    else f"  {action_name}"
                )
        if self.usage:
            lines.append(f"Usage: {self.usage}")

        message = "\n".join(lines)
        print(message)
        return message

    def handle_error(
        self, error: Exception | str, action: str | None = None
    ) -> None:
        """Print a user-friendly error message and usage information."""

        command_name = self.name or self.__class__.__name__
        label = f"{command_name} {action}" if action else command_name
        print(f"Error running '{label}': {error}")
        usage = self._get_action_usage(action) if action else self.usage
        if usage:
            print(f"Usage: {usage}")

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        """Invoke the command and handle runtime or argument errors gracefully."""

        if args in (("--help",), ("-h",)) and not kwargs:
            return self.help()

        if (
            len(args) == 2
            and isinstance(args[0], str)
            and args[0] in self.actions
            and args[1] in ("--help", "-h")
            and not kwargs
        ):
            return self.help(args[0])

        try:
            return self.execute(*args, **kwargs)
        except Exception as exc:
            self.handle_error(exc)
            return None
