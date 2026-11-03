"""Package entry point for Last Arc Toolkit."""

from collections.abc import Sequence

from lastarctoolkit.cli import app


def main(argv: Sequence[str] | None = None) -> None:
    """Parse command-line arguments and dispatch the requested CLI command."""

    app(args=list(argv) if argv is not None else None)
