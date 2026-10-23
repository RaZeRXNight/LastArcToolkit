"""Integration boundaries between PDF sections and specialised parsers."""

from lastarctoolkit.dataExtractors import pdfParserV1


class _Page:
    def __init__(self, text: str) -> None:
        self._text = text

    def get_text(self) -> str:
        return self._text


class _Document:
    def __init__(self, pages: list[_Page]) -> None:
        self._pages = pages

    def pages(self, start: int, end: int) -> list[_Page]:
        return self._pages[start:end]


def test_parse_races_uses_the_chapter_two_range() -> None:
    parser = pdfParserV1.__new__(pdfParserV1)
    parser.doc = _Document(
        [
            _Page("Ignored Racial Traits\nAdaptable: This is not parsed."),
            _Page("Human Racial Traits\nAttribute Caps: Str 20\n"),
            _Page("Adaptable: Humans learn quickly."),
            _Page("Ignored Racial Traits\nAdaptable: This is not parsed."),
        ]
    )
    parser.createSectionHashMap = lambda: {"chapter 2: races": (1, 3)}

    assert parser.parseRaces() == [
        {
            "name": "Human",
            "metadata": {"attribute_caps": "Str 20"},
            "traits": [
                {"name": "Adaptable", "description": "Humans learn quickly."}
            ],
        }
    ]


def test_parse_classes_uses_the_chapter_three_range() -> None:
    parser = pdfParserV1.__new__(pdfParserV1)
    parser.doc = _Document(
        [
            _Page("The Rogue\nLevel\nClass Features\n1\nTalent"),
            _Page("The Bard\nLevel\nClass Features\n1\nTalent"),
            _Page("Starting Gold\nA bard begins with 750 gold pieces."),
            _Page("The Warrior\nLevel\nClass Features\n1\nTalent"),
        ]
    )
    parser.createSectionHashMap = lambda: {"chapter 3: base classes": (1, 3)}

    classes = parser.parseClasses()

    assert [record["name"] for record in classes] == ["Bard"]
    assert classes[0]["progression"] == [{"level": 1, "features": ["Talent"]}]


def test_parse_skills_uses_the_chapter_five_range() -> None:
    parser = pdfParserV1.__new__(pdfParserV1)
    parser.doc = _Document(
        [
            _Page(
                "Stealth (Agi)\nArmour Check Penalty\n"
                "Creep past a guard without being heard."
            ),
            _Page(
                "Alchemy (Int)\nArmour Check Penalty\n"
                "You must be trained in this skill to use it.\n"
                "Craft poisons, potions, accessories, and other magickal items."
            ),
            _Page(
                "Identify Item: Make a DC 15 Alchemy check against an item.\n"
                "Alchemy Additional: You may Take 10 but you can’t take 20.\n"
                "Time: Crafting items with Alchemy requires 8 days.\n"
                "Retry: You may attempt to redo Alchemy checks."
            ),
            _Page("Survival (Mnd)\nForage, hunt, or guide a group safely."),
        ]
    )
    parser.createSectionHashMap = lambda: {"chapter 5: skills": (1, 3)}

    assert parser.parseSkills() == [
        {
            "name": "Alchemy",
            "attribute": "Int",
            "trained_only": True,
            "armour_check_penalty": True,
            "classes": [],
            "description": (
                "Craft poisons, potions, accessories, and other magickal items."
            ),
            "actions": [
                {
                    "name": "Identify Item",
                    "trained_only": False,
                    "description": "Make a DC 15 Alchemy check against an item.",
                }
            ],
            "additional": "You may Take 10 but you can’t take 20.",
            "time": "Crafting items with Alchemy requires 8 days.",
            "retry": "You may attempt to redo Alchemy checks.",
        }
    ]


def test_parse_technicks_uses_the_chapter_six_range() -> None:
    parser = pdfParserV1.__new__(pdfParserV1)
    parser.doc = _Document(
        [
            _Page("Dodge\nAvoid a successful attack.\nPrerequisites: Agility 13"),
            _Page(
                "Mighty Strikes\nTake a penalty to melee attacks to gain damage.\n"
                "Special: Two-handed weapons add double the bonus."
            ),
            _Page("Prerequisites: Strength 13"),
            _Page("Trip\nKnock a grappled target prone."),
        ]
    )
    parser.createSectionHashMap = lambda: {"chapter 6: technicks": (1, 3)}

    assert parser.parseTechnicks() == [
        {
            "name": "Mighty Strikes",
            "description": "Take a penalty to melee attacks to gain damage.",
            "prerequisites": ["Strength 13"],
            "special": "Two-handed weapons add double the bonus.",
        }
    ]


def test_parse_equipage_uses_the_chapter_seven_range() -> None:
    parser = pdfParserV1.__new__(pdfParserV1)
    parser.doc = _Document(
        [
            _Page(
                "AXES\nName\nCost\nAtk Bonus\nDamage\nType\nSize\nAvailability\n"
                "Stone Hatchet\n50\n-\n2d6-1\nSlashing\nSmall\nCommon"
            ),
            _Page(
                "SHIELDS\nName\nCost\nAtk Bonus\nSize\nAvailability\n"
                "Targe\n300\n-\nSmall\nCommon"
            ),
            _Page("Targe\nA round shield, larger than a buckler.\nSmithing: DC 15"),
            _Page(
                "MOUNTS\nName\nCost\nSize\nAvailability\n"
                "Horse\n200\nLarge\nCommon"
            ),
        ]
    )
    parser.createSectionHashMap = lambda: {"chapter 7: equipage": (1, 3)}

    assert parser.parseEquipage() == [
        {
            "name": "Targe",
            "category": "Shields",
            "cost": "300",
            "attack_bonus": "-",
            "size": "Small",
            "availability": "Common",
            "description": "A round shield, larger than a buckler.",
            "crafting": "Smithing: DC 15",
        }
    ]


def test_parse_magick_uses_the_chapter_eight_range() -> None:
    parser = pdfParserV1.__new__(pdfParserV1)
    parser.doc = _Document(
        [
            _Page(
                "Black Magick\nAphasia (4)\nYou silence your target. "
                "Time: Primary Action. Target: One creature.\n"
                "Make a Spellcraft check."
            ),
            _Page(
                "Schools of Magick\n"
                "◆White Magick: Holy magick, used to restore the vitality of allies.\n"
                "White Magick\nCure (6)\nYou restore the vitality of a nearby ally. "
                "Time: Primary Action. Target: You, or a single living creature.\n"
                "Make a Spellcraft check. The result of the check determines the effect.\n"
                "◆DC 15: The target is healed 5+ your character level."
            ),
            _Page(
                "High Arcana\nDistant Spell\n"
                "When casting a Distant Spell, double the spell’s range."
            ),
            _Page(
                "Red Magick\nEmber (6)\nYou throw a small bolt of fire. "
                "Time: Primary Action. Target: One creature.\n"
                "Make a Spellcraft check."
            ),
        ]
    )
    parser.createSectionHashMap = lambda: {"chapter 8: magick": (1, 3)}

    assert parser.parseMagick() == {
        "schools": [
            {
                "name": "White Magick",
                "description": "Holy magick, used to restore the vitality of allies.",
            }
        ],
        "spells": [
            {
                "name": "Cure",
                "school": "White Magick",
                "mp_cost": 6,
                "description": "You restore the vitality of a nearby ally.",
                "time": "Primary Action",
                "target": "You, or a single living creature.",
                "check": (
                    "Make a Spellcraft check. The result of the check "
                    "determines the effect."
                ),
                "dc_effects": [
                    {
                        "dc": 15,
                        "description": "The target is healed 5+ your character level.",
                    }
                ],
                "special": "",
            }
        ],
        "high_arcana": [
            {
                "name": "Distant Spell",
                "description": (
                    "When casting a Distant Spell, double the spell’s range."
                ),
            }
        ],
    }


def test_parse_performances_uses_the_chapter_nine_range() -> None:
    parser = pdfParserV1.__new__(pdfParserV1)
    parser.doc = _Document(
        [
            _Page(
                "Beau Capriccio\nAn elegant tune.\n"
                "Make a Perform check. Allies use your check for Will Defence."
            ),
            _Page(
                "Mage’s Ballad\nA magickal melody that empowers spellcasters.\n"
                "Make a Perform check. The result of the check determines "
                "the effect, if any.\n"
                "DC 15: Allies gain a +1 bonus to all Spellcraft checks."
            ),
            _Page("DC 20: As DC 15, but the bonus is +2."),
            _Page(
                "Vigil’s Overture\nA song that fortifies your ally’s constitution.\n"
                "Make a Perform check. Allies use your check for Fort defence."
            ),
        ]
    )
    parser.createSectionHashMap = lambda: {"chapter 9: performances": (1, 3)}

    assert parser.parsePerformances() == [
        {
            "name": "Mage’s Ballad",
            "description": "A magickal melody that empowers spellcasters.",
            "check": (
                "Make a Perform check. The result of the check determines "
                "the effect, if any."
            ),
            "dc_effects": [
                {
                    "dc": 15,
                    "description": (
                        "Allies gain a +1 bonus to all Spellcraft checks."
                    ),
                },
                {
                    "dc": 20,
                    "description": "As DC 15, but the bonus is +2.",
                },
            ],
            "special": "",
        }
    ]


def test_sanitize_removes_demo_and_purchaser_lines() -> None:
    parser = pdfParserV1.__new__(pdfParserV1)
    parser.doc = _Document(
        [
            _Page(
                "33\nChapter 2:\nRaces\nDemo v.02 6/26/2026\n"
                "Demo version\nName Here (Order #0217831)"
            )
        ]
    )

    assert parser.sanitize(0, 1) == ""
