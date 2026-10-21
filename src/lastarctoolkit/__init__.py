"""Package entry point for Last Arc Toolkit."""

import sys
from collections.abc import Sequence

from lastarctoolkit.cli import lastArcCLI


def main(argv: Sequence[str] | None = None) -> None:
    """Parse command-line arguments and dispatch the requested CLI command."""

    args = list(sys.argv[1:] if argv is None else argv)
    cli = lastArcCLI()

    if not args:
        cli.runCommand("help")
        return

    command, *command_args = args
    cli.runCommand(command, *command_args)
