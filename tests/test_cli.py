"""Tests for the Last Arc Toolkit Typer CLI."""

from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from lastarctoolkit import main
from lastarctoolkit.cli import app
from lastarctoolkit.cli.commands import database, query, web
from lastarctoolkit.shared.database_query import ElementType, query_elements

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

    def parseAdvancedClasses(self) -> list[dict[str, str]]:
        return [{"name": "Archmage", "class_tier": "advanced"}]

    def parseSupplementalTalents(self) -> list[dict[str, Any]]:
        return [
            {
                "name": "Stargazer",
                "target_class": "Mage",
                "target_class_tier": "base",
                "description": "Celestial scholars.",
                "talents": [
                    {
                        "name": "Antapex",
                        "description": "Bend reality.",
                        "prerequisites": [],
                    }
                ],
            }
        ]

    def parseAeons(self) -> list[dict[str, Any]]:
        return [
            {
                "name": "Sirius",
                "title": "The Raging Flame",
                "category": "primal",
                "affinity": "Fire",
            }
        ]

    def parseEquipage(self) -> dict[str, list[Any]]:
        return {"weapons": [{"name": "Broadsword"}]}

    def parseTechnicks(self) -> list[dict[str, str]]:
        return [{"name": "First Aid"}]

    def parseSkills(self) -> list[dict[str, str]]:
        return [{"name": "Athletics"}]

    def parseMagick(self) -> dict[str, list[Any]]:
        return {
            "schools": [{"name": "White Magick", "description": "Healing arts."}],
            "spells": [{"name": "Cure"}],
            "high_arcana": [{"name": "Adamant Spell", "description": "Unstoppable."}],
        }

    def parsePerformances(self) -> list[dict[str, str]]:
        return [{"name": "Mage's Ballad"}]


def test_no_args_displays_help() -> None:
    """Invoking the CLI with no arguments displays the help message."""

    result = runner.invoke(app, [])

    assert "Last Arc Toolkit CLI." in result.output
    assert "query" in result.output
    assert "database" in result.output


def test_subcommand_help_outputs() -> None:
    """Passing --help to subcommands and actions prints their usage and descriptions."""

    populate_help = runner.invoke(app, ["database", "populate", "--help"])
    assert populate_help.exit_code == 0
    assert "Path to the source PDF." in populate_help.output

    query_help = runner.invoke(app, ["query", "--help"])
    assert query_help.exit_code == 0
    assert "Retrieve and print game entries" in query_help.output
    assert "monsters" in query_help.output
    assert "equipage" in query_help.output

    database_help = runner.invoke(app, ["database", "reset", "--help"])
    assert database_help.exit_code == 0
    assert (
        "[DANGEROUS] Drop all tables and reset the local database."
        in database_help.output
    )

    web_help = runner.invoke(app, ["web", "--help"])
    assert web_help.exit_code == 0
    assert "dev" in web_help.output
    assert "run" in web_help.output
    assert "build" in web_help.output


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

    result = runner.invoke(app, ["database", "populate", "demo.pdf"])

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
        "advanced_classes": [{"name": "Archmage", "class_tier": "advanced"}],
        "supplemental_talents": [
            {
                "name": "Stargazer",
                "target_class": "Mage",
                "target_class_tier": "base",
                "description": "Celestial scholars.",
                "talents": [
                    {
                        "name": "Antapex",
                        "description": "Bend reality.",
                        "prerequisites": [],
                    }
                ],
            }
        ],
        "aeons": [
            {
                "name": "Sirius",
                "title": "The Raging Flame",
                "category": "primal",
                "affinity": "Fire",
            }
        ],
        "equipage": {"weapons": [{"name": "Broadsword"}]},
        "technicks": [{"name": "First Aid"}],
        "skills": [{"name": "Athletics"}],
        "magick": {
            "schools": [{"name": "White Magick", "description": "Healing arts."}],
            "spells": [{"name": "Cure"}],
            "high_arcana": [{"name": "Adamant Spell", "description": "Unstoppable."}],
        },
        "performances": [{"name": "Mage's Ballad"}],
    }


def test_parse_populate_fails_when_path_missing_or_invalid(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """parse populate exits with a non-zero code on missing or invalid arguments."""

    missing_arg = runner.invoke(app, ["database", "populate"])
    assert missing_arg.exit_code != 0

    def _failing_factory(path: str) -> _StubParser:
        raise FileNotFoundError(f"No such file: {path}")

    monkeypatch.setattr(database, "pdfParserV1", _failing_factory)

    bad_file = runner.invoke(app, ["database", "populate", "missing.pdf"])
    assert bad_file.exit_code == 1
    assert (
        "Error running 'parse populate': No such file: missing.pdf" in bad_file.output
    )


def test_query_monsters_queries_db_by_default_and_parses_pdf_with_path_option(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """query monsters queries the database by default, or parses a PDF when --path/-p is passed."""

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

    db_result = runner.invoke(app, ["query", "monsters"])
    assert db_result.exit_code == 0
    assert db_result.output.strip() == "Owlbear: A ferocious feathered beast."

    json_result = runner.invoke(app, ["query", "monsters", "--json"])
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

    assert query.query_command(ElementType.monsters) == [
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

    assert query_elements("monsters") == [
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

    monkeypatch.setattr(query, "pdfParserV1", _factory)

    result = runner.invoke(app, ["query", "monsters", "--path", "demo.pdf"])
    assert result.exit_code == 0
    assert created_paths == ["demo.pdf"]
    assert "Goblin" in result.output

    short_result = runner.invoke(app, ["query", "monsters", "-p", "demo2.pdf"])
    assert short_result.exit_code == 0
    assert created_paths == ["demo.pdf", "demo2.pdf"]
    assert "Goblin" in short_result.output

    assert query.query_command(ElementType.monsters, path=Path("demo.pdf")) == [
        {"name": "Goblin"}
    ]

    unknown_type = runner.invoke(app, ["query", "unknown"])
    assert unknown_type.exit_code != 0

    def _failing_factory(path: str) -> _StubParser:
        raise FileNotFoundError(f"No such file: {path}")

    monkeypatch.setattr(query, "pdfParserV1", _failing_factory)
    bad_file = runner.invoke(
        app, ["query", "monsters", "--path", "missing.pdf"])
    assert bad_file.exit_code == 1
    assert (
        "Error running 'query monsters': No such file: missing.pdf" in bad_file.output
    )


def test_database_reset_requires_confirmation() -> None:
    """database reset prompts for y/n confirmation (or accepts --yes) before clearing data."""

    from lastarctoolkit.database import (
        configure_database,
        get_session,
        populate_database,
    )
    from lastarctoolkit.database.query.monster import get_monsters

    configure_database("sqlite://")
    populate_database(
        {"monsters": [{"name": "Goblin"}]}, source_name="demo.pdf")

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

    populate_database(
        {"monsters": [{"name": "Goblin"}]}, source_name="demo.pdf")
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

    monkeypatch.setattr(query, "pdfParserV1", _StubParser)

    with pytest.raises(SystemExit) as exc_info:
        main(["query", "monsters", "--path", "demo.pdf"])

    assert exc_info.value.code == 0
    captured = capsys.readouterr()
    assert "Goblin" in captured.out


def test_query_monsters_filtering_sorting_and_pagination() -> None:
    """query monsters supports filtering, sorting, pagination, and rejects DB options with --path."""

    import json

    from lastarctoolkit.database import configure_database, populate_database

    configure_database("sqlite://")
    book = populate_database(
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
    default_res = runner.invoke(app, ["query", "monsters", "-q", "feathered"])
    assert default_res.exit_code == 0
    assert default_res.output.strip() == "Owlbear: A ferocious feathered predator."

    # --query / -q with --json
    q_res = runner.invoke(
        app, ["query", "monsters", "-q", "feathered", "--json"])
    assert q_res.exit_code == 0
    assert [m["name"] for m in json.loads(q_res.output)] == ["Owlbear"]

    # Field filters (--name, --cr, --type, --size, --alignment, --level)
    cr_res = runner.invoke(
        app, ["query", "monsters", "--cr", "4", "--size", "Medium", "--json"]
    )
    assert cr_res.exit_code == 0
    assert [m["name"] for m in json.loads(cr_res.output)] == [
        "Skeleton Knight"]

    filter_res = runner.invoke(
        app,
        [
            "query",
            "monsters",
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
    assert [m["name"] for m in json.loads(filter_res.output)] == [
        "Goblin Scout"]

    # Sorting (--sort-by, --sort-order)
    sort_res = runner.invoke(
        app,
        [
            "query",
            "monsters",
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

    # Pagination (--limit / -l, --offset / -o) and --source-id
    page_res = runner.invoke(
        app,
        [
            "query",
            "monsters",
            "--source-id",
            str(book.uuid),
            "--limit",
            "1",
            "--offset",
            "1",
            "--json",
        ],
    )
    assert page_res.exit_code == 0
    assert [m["name"] for m in json.loads(page_res.output)] == ["Owlbear"]

    # Combining --path with DB options exits with error code 1
    conflict_res = runner.invoke(
        app, ["query", "monsters", "--path", "demo.pdf", "--query", "goblin"]
    )
    assert conflict_res.exit_code == 1
    assert "cannot be combined with --path" in conflict_res.output

    # Passing a filter that does not belong to monsters exits with error code 1
    invalid_filter = runner.invoke(
        app, ["query", "monsters", "--category", "axes"])
    assert invalid_filter.exit_code == 1
    assert "Unsupported filter(s) for 'monsters'" in invalid_filter.output

    # Passing a limit exceeding MAX_QUERY_LIMIT (15) exits with non-zero error code
    exceed_limit = runner.invoke(app, ["query", "monsters", "--limit", "16"])
    assert exceed_limit.exit_code != 0


def test_races_classes_skills_technicks_cli_commands(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """query supports races, classes, skills, and technicks DB querying, filtering, sorting, pagination, and --path."""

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

    monkeypatch.setattr(query, "pdfParserV1", _StubParser)

    # --- Races ---
    races_res = runner.invoke(app, ["query", "races"])
    assert races_res.exit_code == 0
    assert "Dwarven: +2 Vit, -2 Agi" in races_res.output
    assert "Hume: +2 Any" in races_res.output

    races_json = runner.invoke(
        app,
        [
            "query",
            "races",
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

    races_pdf = runner.invoke(app, ["query", "races", "--path", "demo.pdf"])
    assert races_pdf.exit_code == 0
    assert "Hume" in races_pdf.output

    # --- Classes ---
    classes_res = runner.invoke(app, ["query", "classes", "-q", "song"])
    assert classes_res.exit_code == 0
    assert classes_res.output.strip() == "Bard: Support allies through song."

    classes_json = runner.invoke(
        app,
        [
            "query",
            "classes",
            "--hp",
            "30",
            "--json",
        ],
    )
    assert classes_json.exit_code == 0
    assert [c["name"] for c in json.loads(classes_json.output)] == ["Warrior"]

    classes_pdf = runner.invoke(app, ["query", "classes", "-p", "demo.pdf"])
    assert classes_pdf.exit_code == 0
    assert "Squire" in classes_pdf.output

    # --- Skills ---
    skills_res = runner.invoke(
        app, ["query", "skills", "--attribute", "int", "--trained-only"]
    )
    assert skills_res.exit_code == 0
    assert skills_res.output.strip() == "Spellcraft: Identify spells and magick."

    skills_acp = runner.invoke(app, ["query", "skills", "--acp", "--json"])
    assert skills_acp.exit_code == 0
    assert [s["name"] for s in json.loads(skills_acp.output)] == ["Acrobatics"]

    skills_pdf = runner.invoke(app, ["query", "skills", "--path", "demo.pdf"])
    assert skills_pdf.exit_code == 0
    assert "Athletics" in skills_pdf.output

    # --- Technicks ---
    tech_res = runner.invoke(
        app,
        [
            "query",
            "technicks",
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
            "query",
            "technicks",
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

    tech_pdf = runner.invoke(app, ["query", "technicks", "--path", "demo.pdf"])
    assert tech_pdf.exit_code == 0
    assert "First Aid" in tech_pdf.output

    conflict = runner.invoke(
        app, ["query", "skills", "--path", "demo.pdf", "--trained-only"]
    )
    assert conflict.exit_code == 1
    assert "cannot be combined with --path" in conflict.output


def test_equipage_magick_performances_cli_commands(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """query supports equipage, magick, magick_schools, high_arcana, and performances."""

    import json

    from lastarctoolkit.database import configure_database, populate_database

    configure_database("sqlite://")
    populate_database(
        {
            "equipage": [
                {
                    "name": "Battleaxe",
                    "category": "Axes",
                    "cost": "400",
                    "availability": "Common",
                    "description": "A heavy war axe.",
                    "crafting": "Smithing: DC 15",
                    "bulk": "Takes up 1 bulk",
                    "damage": "2d8",
                },
                {
                    "name": "Elixir",
                    "category": "Alchemical Items",
                    "cost": "1000",
                    "availability": "Rare",
                    "description": "Restores HP and MP.",
                    "crafting": "Alchemy: DC 25",
                },
            ],
            "magick": {
                "schools": [
                    {
                        "name": "Green Magick",
                        "description": "Terrestrial magick.",
                    },
                    {
                        "name": "White Magick",
                        "description": "Restorative magick.",
                    },
                ],
                "spells": [
                    {
                        "name": "Boulder",
                        "school": "Green Magick",
                        "mp_cost": 6,
                        "description": "Hurl a boulder.",
                        "time": "Primary Action",
                        "target": "One creature.",
                        "check": "Make a Spellcraft check.",
                        "dc_effects": [{"dc": 15, "description": "2d6 blunt damage."}],
                        "special": "Stuns on secondary effect.",
                    },
                    {
                        "name": "Cure",
                        "school": "White Magick",
                        "mp_cost": 4,
                        "description": "Restore hit points.",
                        "time": "Primary Action",
                        "target": "One ally.",
                        "check": "Make a Spellcraft check.",
                        "dc_effects": [{"dc": 15, "description": "Heal 2d6 HP."}],
                        "special": "",
                    },
                ],
                "high_arcana": [
                    {
                        "name": "Adamant Spell",
                        "description": "Ignore Break Gauge penalties.",
                    }
                ],
            },
            "performances": [
                {
                    "name": "Mage's Ballad",
                    "description": "Restore allies' MP.",
                    "check": "Make a Perform check.",
                    "dc_effects": [{"dc": 15, "description": "1 MP restored."}],
                    "special": "Mind effect.",
                },
                {
                    "name": "Savage Scherzo",
                    "description": "A blustering tune.",
                    "check": "Make a Perform check vs Will.",
                    "dc_effects": [{"dc": 20, "description": "1d4 unaspected damage."}],
                    "special": "Sonic effect.",
                },
            ],
        },
        source_name="demo.pdf",
    )

    monkeypatch.setattr(query, "pdfParserV1", _StubParser)

    # --- Equipage ---
    eq_res = runner.invoke(
        app,
        ["query", "equipage", "--category", "axes", "--availability", "common"],
    )
    assert eq_res.exit_code == 0
    assert eq_res.output.strip() == "Battleaxe: A heavy war axe."

    eq_json = runner.invoke(
        app,
        ["query", "equipage", "--cost", "1000", "--json"],
    )
    assert eq_json.exit_code == 0
    assert [i["name"] for i in json.loads(eq_json.output)] == ["Elixir"]

    eq_pdf = runner.invoke(app, ["query", "equipage", "--path", "demo.pdf"])
    assert eq_pdf.exit_code == 0
    assert "Broadsword" in eq_pdf.output

    # --- Magick (magick, magick_schools, high_arcana) ---
    mag_res = runner.invoke(
        app, ["query", "magick", "--school", "green", "--mp-cost", "6"]
    )
    assert mag_res.exit_code == 0
    assert mag_res.output.strip() == "Boulder: Hurl a boulder."

    mag_sort = runner.invoke(
        app,
        [
            "query",
            "magick",
            "--sort-by",
            "mp_cost",
            "--sort-order",
            "asc",
            "--json",
        ],
    )
    assert mag_sort.exit_code == 0
    assert [m["name"] for m in json.loads(mag_sort.output)] == [
        "Cure",
        "Boulder",
    ]

    schools_res = runner.invoke(
        app, ["query", "magick_schools", "-q", "restorative"])
    assert schools_res.exit_code == 0
    assert schools_res.output.strip() == "White Magick: Restorative magick."

    arcana_res = runner.invoke(
        app, ["query", "high_arcana", "--name", "adamant", "--json"]
    )
    assert arcana_res.exit_code == 0
    assert [a["name"] for a in json.loads(arcana_res.output)] == [
        "Adamant Spell"]

    mag_pdf = runner.invoke(app, ["query", "magick", "--path", "demo.pdf"])
    assert mag_pdf.exit_code == 0
    assert "Cure" in mag_pdf.output

    schools_pdf = runner.invoke(
        app, ["query", "magick_schools", "--path", "demo.pdf"])
    assert schools_pdf.exit_code == 0
    assert "White Magick" in schools_pdf.output

    arcana_pdf = runner.invoke(
        app, ["query", "high_arcana", "--path", "demo.pdf"])
    assert arcana_pdf.exit_code == 0
    assert "Adamant Spell" in arcana_pdf.output

    # --- Performances ---
    perf_res = runner.invoke(app, ["query", "performances", "--check", "will"])
    assert perf_res.exit_code == 0
    assert perf_res.output.strip() == "Savage Scherzo: A blustering tune."

    perf_json = runner.invoke(
        app,
        [
            "query",
            "performances",
            "-q",
            "sonic",
            "--json",
        ],
    )
    assert perf_json.exit_code == 0
    assert [p["name"] for p in json.loads(perf_json.output)] == [
        "Savage Scherzo"]

    perf_pdf = runner.invoke(
        app, ["query", "performances", "--path", "demo.pdf"])
    assert perf_pdf.exit_code == 0
    assert "Mage's Ballad" in perf_pdf.output


def test_web_build_command_runs_npm_build_in_frontend_dir(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """web build executes `npm run build` inside the frontend directory and propagates errors."""

    import subprocess

    calls: list[tuple[list[str], Path]] = []

    def _fake_run(cmd: list[str], cwd: Path, check: bool = False) -> subprocess.CompletedProcess[str]:
        calls.append((cmd, cwd))
        return subprocess.CompletedProcess(args=cmd, returncode=0)

    monkeypatch.setattr(web.shutil, "which", lambda name: "/usr/bin/npm")
    monkeypatch.setattr(web.subprocess, "run", _fake_run)

    result = runner.invoke(app, ["web", "build"])
    assert result.exit_code == 0
    assert calls == [(["/usr/bin/npm", "run", "build"], web.FRONTEND_DIR)]

    # Non-zero exit code from npm run build propagates
    monkeypatch.setattr(
        web.subprocess,
        "run",
        lambda cmd, cwd, check=False: subprocess.CompletedProcess(args=cmd, returncode=2),
    )
    failed_build = runner.invoke(app, ["web", "build"])
    assert failed_build.exit_code == 2

    # Missing npm executable exits with code 1
    monkeypatch.setattr(web.shutil, "which", lambda name: None)
    missing_npm = runner.invoke(app, ["web", "build"])
    assert missing_npm.exit_code == 1
    assert "'npm' executable not found" in missing_npm.output

    # Missing frontend directory exits with code 1
    monkeypatch.setattr(web, "FRONTEND_DIR", tmp_path / "missing_frontend")
    missing_dir = runner.invoke(app, ["web", "build"])
    assert missing_dir.exit_code == 1
    assert "Frontend directory not found" in missing_dir.output
