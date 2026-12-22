"""Tests for extraction of Last Arc magick sections."""

import json

import pytest

from lastarctoolkit.dataExtractors.parsers.magickParser import magickParser


def test_parser_extracts_schools_spells_dc_effects_and_high_arcana() -> None:
    text = """Learning Spells
Magick is a powerful force wielded by spellcasters.
Schools of Magick
There are 5 different schools of magick, each represented
by a different colour, with each fulfilling a different role
and purpose.
\t◆Black Magick: Dark magick, used to inflict debilitating
status effects and dealing dark damage.
\t◆Green Magick: Terrestrial magick, used to
manipulate the terrain to one’s advantage and dealing
physical damage.
Spell Descriptions
The following list details each spell available to spellcasters.
Each spell includes the following information:
Spell Name (MP cost)
After the name of the spell, there will be a short
description of the spell’s function.
Time: The type of action required to cast the spell.
Target: The target(s) that will be affected by the spell.
Make a Spellcraft check. The effects and varying
outcomes of each spell will be determined by this roll.
Special: Additional rules unique to the spell are
listed here.
140
Black Magick
Aphasia (4)
You cast shadowy, black tendrils around the throat of
your victim, suppressing their ability to speak. Time:
Primary Action. Target: One creature within 12 squares
and line of sight.
Make a Spellcraft check. Should your check beat the
target’s Fort Defence, the target becomes silenced.
Special: Higher-level targets gain a +5 bonus to their
defence against this spell.
145
Magick
Green Magick
Boulder (6)
You manipulate the earth, creating a large boulder, before
launching it at your foe. Time: Primary Action. Target:
One creature within 6 squares and line of sight.
Make a Spellcraft check. The result of the check
determines the effect, if any.
\t◆DC 15: Should your check beat the target’s Ref Defence,
the target takes 2d6 blunt damage.
\t◆DC 20: As DC 15, except the target takes 3d6
blunt damage.
Special: The secondary effect of this spell is a stun.
Red Magick
Chain Lightning (16)
You unleash an arc of electricity that jumps from target to
target. Time: Primary Action. Targets: One creature within
6 squares and line of sight.
Make a Spellcraft check. The result of the check
determines the effect, if any.
\t◆DC 20: Should your check beat the target's Ref Defence,
the target takes 4d6 electric damage.
\t◆DC 25: As DC 20 but may target up to 4 creatures.
Special: This spell uses the same check against all targets
and cannot target the same creature more than once in a
single cast, nor can it ever target the caster.
Additionally, when this spell randomly selects targets, it
prioritizes creatures that are drenched or weak to electric
148
damage, even if another creature is closer, and cannot
target creatures immune to electric damage.
High Arcana
High Arcana are special abilities that powerful spellcasting
classes may unlock to further enhance their spells.
Adamant Spell
When casting an Adamant Spell, ignore Break Gauge
penalties to the Spellcraft check.
Multi-Spell
When you cast a Multi-Spell, you may target a number of
additional creatures equal to your Mnd modifier (min 1).
155
Magick
"""
    magick = magickParser(text).parse()

    assert magick == {
        "schools": [
            {
                "name": "Black Magick",
                "description": (
                    "Dark magick, used to inflict debilitating status effects "
                    "and dealing dark damage."
                ),
            },
            {
                "name": "Green Magick",
                "description": (
                    "Terrestrial magick, used to manipulate the terrain to "
                    "one’s advantage and dealing physical damage."
                ),
            },
        ],
        "spells": [
            {
                "name": "Aphasia",
                "school": "Black Magick",
                "mp_cost": 4,
                "description": (
                    "You cast shadowy, black tendrils around the throat of "
                    "your victim, suppressing their ability to speak."
                ),
                "time": "Primary Action",
                "target": "One creature within 12 squares and line of sight.",
                "check": (
                    "Make a Spellcraft check. Should your check beat the "
                    "target’s Fort Defence, the target becomes silenced."
                ),
                "dc_effects": [],
                "special": (
                    "Higher-level targets gain a +5 bonus to their defence "
                    "against this spell."
                ),
            },
            {
                "name": "Boulder",
                "school": "Green Magick",
                "mp_cost": 6,
                "description": (
                    "You manipulate the earth, creating a large boulder, "
                    "before launching it at your foe."
                ),
                "time": "Primary Action",
                "target": "One creature within 6 squares and line of sight.",
                "check": (
                    "Make a Spellcraft check. The result of the check "
                    "determines the effect, if any."
                ),
                "dc_effects": [
                    {
                        "dc": 15,
                        "description": (
                            "Should your check beat the target’s Ref Defence, "
                            "the target takes 2d6 blunt damage."
                        ),
                    },
                    {
                        "dc": 20,
                        "description": (
                            "As DC 15, except the target takes 3d6 blunt damage."
                        ),
                    },
                ],
                "special": "The secondary effect of this spell is a stun.",
            },
            {
                "name": "Chain Lightning",
                "school": "Red Magick",
                "mp_cost": 16,
                "description": (
                    "You unleash an arc of electricity that jumps from target "
                    "to target."
                ),
                "time": "Primary Action",
                "target": "One creature within 6 squares and line of sight.",
                "check": (
                    "Make a Spellcraft check. The result of the check "
                    "determines the effect, if any."
                ),
                "dc_effects": [
                    {
                        "dc": 20,
                        "description": (
                            "Should your check beat the target's Ref Defence, "
                            "the target takes 4d6 electric damage."
                        ),
                    },
                    {
                        "dc": 25,
                        "description": "As DC 20 but may target up to 4 creatures.",
                    },
                ],
                "special": (
                    "This spell uses the same check against all targets and "
                    "cannot target the same creature more than once in a "
                    "single cast, nor can it ever target the caster. "
                    "Additionally, when this spell randomly selects targets, "
                    "it prioritizes creatures that are drenched or weak to "
                    "electric damage, even if another creature is closer, and "
                    "cannot target creatures immune to electric damage."
                ),
            },
        ],
        "high_arcana": [
            {
                "name": "Adamant Spell",
                "description": (
                    "When casting an Adamant Spell, ignore Break Gauge "
                    "penalties to the Spellcraft check."
                ),
            },
            {
                "name": "Multi-Spell",
                "description": (
                    "When you cast a Multi-Spell, you may target a number of "
                    "additional creatures equal to your Mnd modifier (min 1)."
                ),
            },
        ],
    }
    assert json.loads(json.dumps(magick)) == magick


def test_parser_requires_text_input() -> None:
    with pytest.raises(TypeError, match="text must be a string"):
        magickParser(None)  # type: ignore[arg-type]


def test_parser_drops_magick_entries_without_description() -> None:
    magick = magickParser(
        """Schools of Magick
        ◆Black Magick:
        ◆White Magick: Restorative magick.
        Black Magick
        Aphasia (4)
        Cure (4)
        Restore hit points to an ally. Time: Primary Action. Target: One ally.
        High Arcana
        Adamant Spell
        Multi-Spell
        Target additional creatures.
        """
    ).parse()

    assert [s["name"] for s in magick["schools"]] == ["White Magick"]
    assert [s["name"] for s in magick["spells"]] == ["Cure"]
    assert [a["name"] for a in magick["high_arcana"]] == ["Multi-Spell"]


def test_parser_keeps_flavorless_spells_with_mechanics_and_isolates_schools() -> None:
    magick = magickParser(
        """Black Magick
        Aphasia (4)
        Time: Primary Action. Target: One creature within 12 squares.
        Make a Spellcraft check.
        ◆DC 15: The target becomes silenced.
        White Magick
        Intro note between school heading and first spell.
        Cure (6)
        Restore hit points. Time: Primary Action. Target: One ally.
        """
    ).parse()

    assert [s["name"] for s in magick["spells"]] == ["Aphasia", "Cure"]
    aphasia = magick["spells"][0]
    assert aphasia["description"] == ""
    assert aphasia["time"] == "Primary Action"
    assert aphasia["target"] == "One creature within 12 squares."
    assert aphasia["dc_effects"] == [
        {"dc": 15, "description": "The target becomes silenced."}
    ]
    assert "Intro note" not in aphasia["dc_effects"][0]["description"]
    assert magick["spells"][1]["school"] == "White Magick"

