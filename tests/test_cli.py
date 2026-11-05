"""Tests for the Last Arc Toolkit Typer CLI."""

from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from lastarctoolkit import main
from lastarctoolkit.cli import app
from lastarctoolkit.cli.commands import class_, database, monster, race, skill, technick

runner = CliRunner()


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


def test_root_help_lists_all_subcommands() -> None:
    """Running --help on the root app displays available sub-apps and descriptions."""

    result = runner.invoke(app, ["--help"])

    assert result.exit_code == 0
    assert "Last Arc Toolkit CLI." in result.output
    assert "parse" in result.output
    assert "Open a source PDF and extract all supported game-data" in result.output
    assert "monsters" in result.output
    assert "Retrieve and print monster entries from the source PDF." in result.output
    assert "races" in result.output
    assert "classes" in result.output
    assert "skills" in result.output
    assert "technicks" in result.output
    assert "database" in result.output
    assert "[DANGEROUS] Drop all tables and reset the local database." in result.output


def test_no_args_displays_help() -> None:
    """Invoking the CLI with no arguments displays the help message."""

    result = runner.invoke(app, [])

    assert "Last Arc Toolkit CLI." in result.output
    assert "parse" in result.output
    assert "monsters" in result.output
    assert "database" in result.output


def test_subcommand_help_outputs() -> None:
    """Passing --help to subcommands and actions prints their usage and descriptions."""

    parse_help = runner.invoke(app, ["parse", "--help"])
    assert parse_help.exit_code == 0
    assert "populate" in parse_help.output

    populate_help = runner.invoke(app, ["parse", "populate", "--help"])
    assert populate_help.exit_code == 0
    assert "Path to the source PDF." in populate_help.output

    monsters_help = runner.invoke(app, ["monsters", "list", "--help"])
    assert monsters_help.exit_code == 0
    assert "Retrieve and print monster entries" in monsters_help.output

    database_help = runner.invoke(app, ["database", "reset", "--help"])
    assert database_help.exit_code == 0
    assert "[DANGEROUS] Drop all tables and reset the local database." in database_help.output


def test_parse_populate_command_runs_all_section_parsers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """parse populate instantiates pdfParserV1, extracts every supported section, and populates the database."""

    from lastarctoolkit.database import configure_database, get_session
    from lastarctoolkit.database.query.monster import get_monster_by_name

    configure_database("sqlite://")
    created_paths: list[str] = []

    def _factory(path: str) -> _StubParser:
        created_paths.append(path)
        return _StubParser(path)

    monkeypatch.setattr(database, "pdfParserV1", _factory)

    result = runner.invoke(app, ["parse", "populate", "demo.pdf"])

    assert result.exit_code == 0
    assert created_paths == ["demo.pdf"]
    assert "Goblin" in result.output
    assert "Mage's Ballad" in result.output

    with get_session() as session:
        stored_goblin = get_monster_by_name(session, "Goblin")
        assert stored_goblin is not None
        assert stored_goblin.source.name == "demo.pdf"


def test_parse_populate_direct_function_returns_parsed_data(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Calling populate directly returns the dictionary of extracted sections."""

    from lastarctoolkit.database import configure_database

    configure_database("sqlite://")
    monkeypatch.setattr(database, "pdfParserV1", _StubParser)

    parsed = database.populate(Path("demo.pdf"))

    assert parsed == {
        "monsters": [{"name": "Goblin"}],
        "races": [{"name": "Hume"}],
        "classes": [{"name": "Squire"}],
        "equipage": {"weapons": [{"name": "Broadsword"}]},
        "technicks": [{"name": "First Aid"}],
        "skills": [{"name": "Athletics"}],
        "magick": {"spells": [{"name": "Cure"}]},
        "performances": [{"name": "Mage's Ballad"}],
    }


def test_parse_populate_fails_when_path_missing_or_invalid(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """parse populate exits with a non-zero code on missing or invalid arguments."""

    missing_arg = runner.invoke(app, ["parse", "populate"])
    assert missing_arg.exit_code != 0

    def _failing_factory(path: str) -> _StubParser:
        raise FileNotFoundError(f"No such file: {path}")

    monkeypatch.setattr(database, "pdfParserV1", _failing_factory)

    bad_file = runner.invoke(app, ["parse", "populate", "missing.pdf"])
    assert bad_file.exit_code == 1
    assert "Error running 'parse populate': No such file: missing.pdf" in bad_file.output


def test_monsters_list_queries_db_by_default_and_parses_pdf_with_path_option(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """monsters list queries the database by default, or parses a PDF when --path/-p is passed."""

    import json

    from lastarctoolkit.database import configure_database, populate_database

    configure_database("sqlite://")
    populate_database(
        {
            "monsters": [
                {
                    "name": "Owlbear",
                    "header": {
                        "cr": "4",
                        "description": "A ferocious feathered beast.",
                    },
                }
            ]
        },
        source_name="demo.pdf",
    )

    db_result = runner.invoke(app, ["monsters", "list"])
    assert db_result.exit_code == 0
    assert db_result.output.strip() == "Owlbear: A ferocious feathered beast."

    json_result = runner.invoke(app, ["monsters", "list", "--json"])
    assert json_result.exit_code == 0
    assert json.loads(json_result.output) == [
        {
            "abilities": [],
            "defence": {},
            "header": {
                "cr": "4",
                "description": "A ferocious feathered beast.",
            },
            "name": "Owlbear",
            "offence": {"attacks": []},
            "statistics": {},
        }
    ]

    assert monster.list_monsters() == [
        {
            "name": "Owlbear",
            "header": {
                "cr": "4",
                "description": "A ferocious feathered beast.",
            },
            "defence": {},
            "offence": {"attacks": []},
            "statistics": {},
            "abilities": [],
        }
    ]

    created_paths: list[str] = []

    def _factory(path: str) -> _StubParser:
        created_paths.append(path)
        return _StubParser(path)

    monkeypatch.setattr(monster, "pdfParserV1", _factory)

    result = runner.invoke(app, ["monsters", "list", "--path", "demo.pdf"])
    assert result.exit_code == 0
    assert created_paths == ["demo.pdf"]
    assert "Goblin" in result.output

    short_result = runner.invoke(app, ["monsters", "list", "-p", "demo2.pdf"])
    assert short_result.exit_code == 0
    assert created_paths == ["demo.pdf", "demo2.pdf"]
    assert "Goblin" in short_result.output

    assert monster.list_monsters(Path("demo.pdf")) == [{"name": "Goblin"}]

    unknown_action = runner.invoke(app, ["monsters", "unknown"])
    assert unknown_action.exit_code != 0

    def _failing_factory(path: str) -> _StubParser:
        raise FileNotFoundError(f"No such file: {path}")

    monkeypatch.setattr(monster, "pdfParserV1", _failing_factory)
    bad_file = runner.invoke(app, ["monsters", "list", "--path", "missing.pdf"])
    assert bad_file.exit_code == 1
    assert "Error running 'monsters list': No such file: missing.pdf" in bad_file.output


def test_database_reset_requires_confirmation() -> None:
    """database reset prompts for y/n confirmation (or accepts --yes) before clearing data."""

    from lastarctoolkit.database import (
        configure_database,
        get_session,
        populate_database,
    )
    from lastarctoolkit.database.query.monster import get_monsters

    configure_database("sqlite://")
    populate_database({"monsters": [{"name": "Goblin"}]}, source_name="demo.pdf")

    cancel_result = runner.invoke(app, ["database", "reset"], input="n\n")
    assert cancel_result.exit_code == 0
    assert "cancelled" in cancel_result.output.lower()

    with get_session() as session:
        assert len(get_monsters(session)) == 1

    confirm_result = runner.invoke(app, ["database", "reset"], input="y\n")
    assert confirm_result.exit_code == 0
    assert "reset" in confirm_result.output.lower()

    with get_session() as session:
        assert get_monsters(session) == []

    populate_database({"monsters": [{"name": "Goblin"}]}, source_name="demo.pdf")
    yes_flag_result = runner.invoke(app, ["database", "reset", "--yes"])
    assert yes_flag_result.exit_code == 0
    assert "reset" in yes_flag_result.output.lower()

    with get_session() as session:
        assert get_monsters(session) == []


def test_unknown_command_exits_with_error() -> None:
    """Invoking an unknown top-level command exits with a non-zero status code."""

    result = runner.invoke(app, ["nonexistent"])
    assert result.exit_code != 0
    assert "No such command 'nonexistent'" in result.output


def test_main_dispatches_cli_arguments(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """main forwards argv to the Typer application."""

    monkeypatch.setattr(monster, "pdfParserV1", _StubParser)

    with pytest.raises(SystemExit) as exc_info:
        main(["monsters", "list", "--path", "demo.pdf"])

    assert exc_info.value.code == 0
    captured = capsys.readouterr()
    assert "Goblin" in captured.out


def test_monsters_list_cli_filtering_sorting_and_pagination() -> None:
    """monsters list supports filtering, sorting, pagination, and rejects DB options with --path."""

    import json

    from lastarctoolkit.database import configure_database, populate_database

    configure_database("sqlite://")
    populate_database(
        {
            "monsters": [
                {
                    "name": "Goblin Scout",
                    "header": {
                        "cr": "1/2",
                        "size": "Small",
                        "type": "humanoid",
                        "alignment": "chaotic evil",
                        "level": "1",
                        "description": "A sneaky cave dweller.",
                    },
                },
                {
                    "name": "Owlbear",
                    "header": {
                        "cr": "4",
                        "size": "Large",
                        "type": "magical beast",
                        "alignment": "neutral",
                        "level": "5",
                        "description": "A ferocious feathered predator.",
                    },
                },
                {
                    "name": "Skeleton Knight",
                    "header": {
                        "cr": "4",
                        "size": "Medium",
                        "type": "undead",
                        "alignment": "lawful evil",
                        "level": "4",
                        "description": "An armoured skeletal warrior.",
                    },
                },
            ]
        },
        source_name="demo.pdf",
    )

    # Default non-JSON output prints name and description
    default_res = runner.invoke(app, ["monsters", "list", "-q", "feathered"])
    assert default_res.exit_code == 0
    assert (
        default_res.output.strip()
        == "Owlbear: A ferocious feathered predator."
    )

    # --query / -q with --json
    q_res = runner.invoke(
        app, ["monsters", "list", "-q", "feathered", "--json"]
    )
    assert q_res.exit_code == 0
    assert [m["name"] for m in json.loads(q_res.output)] == ["Owlbear"]

    # Field filters (--name, --cr, --type, --size, --alignment, --level)
    cr_res = runner.invoke(
        app, ["monsters", "list", "--cr", "4", "--size", "Medium", "--json"]
    )
    assert cr_res.exit_code == 0
    assert [m["name"] for m in json.loads(cr_res.output)] == ["Skeleton Knight"]

    filter_res = runner.invoke(
        app,
        [
            "monsters",
            "list",
            "--name",
            "goblin",
            "--type",
            "humanoid",
            "--alignment",
            "evil",
            "--level",
            "1",
            "--json",
        ],
    )
    assert filter_res.exit_code == 0
    assert [m["name"] for m in json.loads(filter_res.output)] == ["Goblin Scout"]

    # Sorting (--sort-by, --sort-order)
    sort_res = runner.invoke(
        app,
        [
            "monsters",
            "list",
            "--sort-by",
            "name",
            "--sort-order",
            "desc",
            "--json",
        ],
    )
    assert sort_res.exit_code == 0
    assert [m["name"] for m in json.loads(sort_res.output)] == [
        "Skeleton Knight",
        "Owlbear",
        "Goblin Scout",
    ]

    # Pagination (--limit / -l, --offset / -o)
    page_res = runner.invoke(
        app, ["monsters", "list", "--limit", "1", "--offset", "1", "--json"]
    )
    assert page_res.exit_code == 0
    assert [m["name"] for m in json.loads(page_res.output)] == ["Owlbear"]

    # Combining --path with DB options exits with error code 1
    conflict_res = runner.invoke(
        app, ["monsters", "list", "--path", "demo.pdf", "--query", "goblin"]
    )
    assert conflict_res.exit_code == 1
    assert "cannot be combined with --path" in conflict_res.output


def test_races_classes_skills_technicks_cli_commands(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """races, classes, skills, and technicks list commands support DB querying, filtering, sorting, pagination, and --path."""

    import json

    from lastarctoolkit.database import configure_database, populate_database

    configure_database("sqlite://")
    populate_database(
        {
            "races": [
                {
                    "name": "Dwarven",
                    "metadata": {"attribute_adjustments": "+2 Vit, -2 Agi"},
                    "traits": [{"name": "Hardy", "description": "+1 to defences."}],
                },
                {
                    "name": "Hume",
                    "metadata": {"attribute_adjustments": "+2 Any"},
                    "traits": [{"name": "Versatile", "description": "Extra skill."}],
                },
            ],
            "classes": [
                {
                    "name": "Bard",
                    "description": "Support allies through song.",
                    "hit_points": "24+Vit modifier.",
                    "mana_points": "6+Mnd modifier.",
                    "initiative": "1d6.",
                },
                {
                    "name": "Warrior",
                    "description": "Frontline martial fighter.",
                    "hit_points": "30+Vit modifier.",
                    "mana_points": "2+Mnd modifier.",
                    "initiative": "1d8.",
                },
            ],
            "skills": [
                {
                    "name": "Acrobatics",
                    "attribute": "Agi",
                    "trained_only": False,
                    "armour_check_penalty": True,
                    "description": "Keep balance and tumble.",
                },
                {
                    "name": "Spellcraft",
                    "attribute": "Int",
                    "trained_only": True,
                    "armour_check_penalty": False,
                    "description": "Identify spells and magick.",
                },
            ],
            "technicks": [
                {
                    "name": "Cleave",
                    "description": "Strike an adjacent foe.",
                    "prerequisites": ["Power Attack"],
                    "special": "Once per round.",
                },
                {
                    "name": "Power Attack",
                    "description": "Trade accuracy for melee damage.",
                    "prerequisites": ["Str 13"],
                    "special": "Doubled with two-handed weapons.",
                },
            ],
        },
        source_name="demo.pdf",
    )

    # --- Races ---
    races_res = runner.invoke(app, ["races", "list"])
    assert races_res.exit_code == 0
    assert "Dwarven: +2 Vit, -2 Agi" in races_res.output
    assert "Hume: +2 Any" in races_res.output

    races_json = runner.invoke(
        app,
        [
            "races",
            "list",
            "--name",
            "dwar",
            "--sort-by",
            "name",
            "--sort-order",
            "desc",
            "--json",
        ],
    )
    assert races_json.exit_code == 0
    assert [r["name"] for r in json.loads(races_json.output)] == ["Dwarven"]

    monkeypatch.setattr(race, "pdfParserV1", _StubParser)
    races_pdf = runner.invoke(app, ["races", "list", "--path", "demo.pdf"])
    assert races_pdf.exit_code == 0
    assert "Hume" in races_pdf.output

    # --- Classes ---
    classes_res = runner.invoke(app, ["classes", "list", "-q", "song"])
    assert classes_res.exit_code == 0
    assert classes_res.output.strip() == "Bard: Support allies through song."

    classes_json = runner.invoke(
        app,
        [
            "classes",
            "list",
            "--hp",
            "30",
            "--json",
        ],
    )
    assert classes_json.exit_code == 0
    assert [c["name"] for c in json.loads(classes_json.output)] == ["Warrior"]

    monkeypatch.setattr(class_, "pdfParserV1", _StubParser)
    classes_pdf = runner.invoke(app, ["classes", "list", "-p", "demo.pdf"])
    assert classes_pdf.exit_code == 0
    assert "Squire" in classes_pdf.output

    # --- Skills ---
    skills_res = runner.invoke(
        app, ["skills", "list", "--attribute", "int", "--trained-only"]
    )
    assert skills_res.exit_code == 0
    assert (
        skills_res.output.strip()
        == "Spellcraft: Identify spells and magick."
    )

    skills_acp = runner.invoke(app, ["skills", "list", "--acp", "--json"])
    assert skills_acp.exit_code == 0
    assert [s["name"] for s in json.loads(skills_acp.output)] == ["Acrobatics"]

    monkeypatch.setattr(skill, "pdfParserV1", _StubParser)
    skills_pdf = runner.invoke(app, ["skills", "list", "--path", "demo.pdf"])
    assert skills_pdf.exit_code == 0
    assert "Athletics" in skills_pdf.output

    # --- Technicks ---
    tech_res = runner.invoke(
        app,
        [
            "technicks",
            "list",
            "-q",
            "two-handed",
            "--json",
        ],
    )
    assert tech_res.exit_code == 0
    assert [t["name"] for t in json.loads(tech_res.output)] == ["Power Attack"]

    tech_page = runner.invoke(
        app,
        [
            "technicks",
            "list",
            "--sort-by",
            "name",
            "--sort-order",
            "desc",
            "--limit",
            "1",
            "--offset",
            "1",
            "--json",
        ],
    )
    assert tech_page.exit_code == 0
    assert [t["name"] for t in json.loads(tech_page.output)] == ["Cleave"]

    monkeypatch.setattr(technick, "pdfParserV1", _StubParser)
    tech_pdf = runner.invoke(app, ["technicks", "list", "--path", "demo.pdf"])
    assert tech_pdf.exit_code == 0
    assert "First Aid" in tech_pdf.output

    conflict = runner.invoke(
        app, ["skills", "list", "--path", "demo.pdf", "--trained-only"]
    )
    assert conflict.exit_code == 1
    assert "cannot be combined with --path" in conflict.output


