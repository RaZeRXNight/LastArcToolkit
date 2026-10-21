"""Tests for the Last Arc Toolkit CLI dispatcher and Command classes."""

from typing import Any

import pytest

from lastarctoolkit import main
from lastarctoolkit.cli import COMMANDS, lastArcCLI
from lastarctoolkit.cli.commands import (
    Command,
    database,
    helpCommand,
    list_monsters,
    parsePDF,
)


class _StubParser:
    def __init__(self, path: str) -> None:
        self.path = path

    def parseMonsters(self) -> list[dict[str, str]]:
        return [{"name": "Goblin"}]

    def parseRaces(self) -> list[dict[str, str]]:
        return [{"name": "Hume"}]

    def parseClasses(self) -> list[dict[str, str]]:
        return [{"name": "Squire"}]

    def parseEquipage(self) -> dict[str, list[Any]]:
        return {"weapons": [{"name": "Broadsword"}]}

    def parseTechnicks(self) -> list[dict[str, str]]:
        return [{"name": "First Aid"}]

    def parseSkills(self) -> list[dict[str, str]]:
        return [{"name": "Athletics"}]

    def parseMagick(self) -> dict[str, list[Any]]:
        return {"spells": [{"name": "Cure"}]}

    def parsePerformances(self) -> list[dict[str, str]]:
        return [{"name": "Mage's Ballad"}]


def test_command_is_abstract() -> None:
    """Command cannot be instantiated without overriding execute."""

    with pytest.raises(TypeError):
        Command()  # type: ignore[abstract]


def test_all_registered_commands_define_description() -> None:
    """Every registered Command subclass defines a non-empty description."""

    assert hasattr(Command, "description")
    for name, command in COMMANDS.items():
        assert isinstance(command, Command), f"{name} should be a Command instance"
        assert isinstance(command.description, str) and command.description.strip()


def test_command_help_prints_and_returns_description_and_usage(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Command.help formats the command name, description, and usage."""

    command = parsePDF()
    help_text = command.help()
    captured = capsys.readouterr()

    assert (
        "parsePDF: Open a source PDF and extract all supported game-data sections."
        in help_text
    )
    assert "Usage: lastarctoolkit parsePDF <path>" in help_text
    assert captured.out.strip() == help_text


def test_help_command_lists_all_available_commands_and_descriptions(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """helpCommand iterates over available commands and prints their descriptions."""

    cli = lastArcCLI()
    output = cli.runCommand("help")
    captured = capsys.readouterr()

    assert "Available commands:" in output
    assert "help: List all available commands and their descriptions." in output
    assert (
        "parsePDF: Open a source PDF and extract all supported game-data sections."
        in output
    )
    assert (
        "list_monsters: Retrieve and print monster entries from the source PDF."
        in output
    )
    assert captured.out.strip() == output


def test_help_command_for_specific_command_prints_detailed_help(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """helpCommand can also show the help text for a single named command."""

    cli = lastArcCLI()
    output = cli.runCommand("help", "parsePDF")
    captured = capsys.readouterr()

    assert "Usage: lastarctoolkit parsePDF <path>" in output
    assert captured.out.strip() == output


def test_command_call_invokes_help_on_help_flag(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Passing --help to a Command invokes its help method."""

    command = parsePDF()
    help_text = command("--help")
    captured = capsys.readouterr()

    assert "Usage: lastarctoolkit parsePDF <path>" in help_text
    assert captured.out.strip() == help_text


def test_parse_pdf_command_runs_all_section_parsers(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """parsePDF instantiates pdfParserV1 and extracts every supported section."""

    created_paths: list[str] = []

    def _factory(path: str) -> _StubParser:
        created_paths.append(path)
        return _StubParser(path)

    monkeypatch.setattr(database, "pdfParserV1", _factory)

    command = parsePDF()
    result = command.execute("demo.pdf")
    captured = capsys.readouterr()

    assert created_paths == ["demo.pdf"]
    assert result == {
        "monsters": [{"name": "Goblin"}],
        "races": [{"name": "Hume"}],
        "classes": [{"name": "Squire"}],
        "equipage": {"weapons": [{"name": "Broadsword"}]},
        "technicks": [{"name": "First Aid"}],
        "skills": [{"name": "Athletics"}],
        "magick": {"spells": [{"name": "Cure"}]},
        "performances": [{"name": "Mage's Ballad"}],
    }
    assert "Goblin" in captured.out
    assert "Mage's Ballad" in captured.out


def test_last_arc_cli_registers_default_command_instances() -> None:
    """lastArcCLI registers Command instances for help, parsePDF, and list_monsters."""

    cli = lastArcCLI()
    assert "help" in COMMANDS
    assert "parsePDF" in COMMANDS
    assert isinstance(cli.commands["help"], helpCommand)
    assert isinstance(cli.commands["parsePDF"], parsePDF)
    assert isinstance(cli.commands["list_monsters"], list_monsters)


def test_run_command_dispatches_to_command_subclass_and_instance() -> None:
    """runCommand supports both Command subclasses and Command instances."""

    received: list[tuple[tuple[Any, ...], dict[str, Any]]] = []

    class SampleCommand(Command):
        name: str = "sample"
        description: str = "Sample test command."

        def execute(self, *args: Any, **kwargs: Any) -> str:
            received.append((args, kwargs))
            return "ok"

    cli = lastArcCLI(
        commands={
            "by_instance": SampleCommand(),
            "by_class": SampleCommand,
        }
    )

    assert cli.runCommand("by_instance", "first.pdf", flag=True) == "ok"
    assert cli.runCommand("by_class", "second.pdf") == "ok"
    assert received == [
        (("first.pdf",), {"flag": True}),
        (("second.pdf",), {}),
    ]


def test_run_command_raises_for_unknown_command() -> None:
    """runCommand raises a clear ValueError when given an unmapped command."""

    cli = lastArcCLI()
    with pytest.raises(ValueError, match="Unknown command 'missing'"):
        cli.runCommand("missing")


def test_main_dispatches_cli_arguments(monkeypatch: pytest.MonkeyPatch) -> None:
    """main forwards the command name and remaining arguments to runCommand."""

    calls: list[tuple[str, tuple[Any, ...]]] = []

    def _fake_run_command(self: lastArcCLI, command: str, *args: Any) -> None:
        calls.append((command, args))

    monkeypatch.setattr(lastArcCLI, "runCommand", _fake_run_command)

    main(["parsePDF", "demo.pdf"])

    assert calls == [("parsePDF", ("demo.pdf",))]


def test_main_with_no_arguments_runs_help(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """main runs the help command when invoked without arguments."""

    main([])
    captured = capsys.readouterr()

    assert "Available commands:" in captured.out
    assert "parsePDF:" in captured.out
