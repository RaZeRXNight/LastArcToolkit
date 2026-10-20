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
