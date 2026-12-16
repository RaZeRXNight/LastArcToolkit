"""Extract monster stat blocks from text extracted from a PDF."""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from collections.abc import Collection
from typing import Any

from lastarctoolkit.dataExtractors.labels.monster import (
    MonsterDefenseData,
    MonsterMetaData,
    MonsterSizes,
    SectionNames,
    monsterLeader,
)
from lastarctoolkit.shared.parser import split_comma_values

# These fields appear in the header alongside the catalogue metadata.  Keep
# them here because the catalogue currently only records the fields shared by
# every extraction layout.
_HEADER_METADATA = (
    *MonsterMetaData,
    "Special Senses",
    "Sense",
    "Languages",
    "Language",
)

_ALIGNMENT_WORDS = {
    "pure",
    "corrupt",
    "neutral",
    "good",
    "evil",
    "lawful",
    "chaotic",
}

_ATTACK_START = re.compile(
    r"^(Melee|Ranged|Shield\s+Bash)\b", re.IGNORECASE
)
_ATTACK_LINE = re.compile(
    r"^(?P<type>Melee|Ranged|Shield\s+Bash)\s+"
    r"(?P<name>.+?)\s*"
    r"(?P<bonus>[+-]\s*\d+(?:/[+-]?\s*\d+)*[†*]{0,2})\s+"
    r"\((?P<damage>[^)]+)\)[†*]{0,2}"
    r"(?:\s+(?P<notes>(?:with|while)\s+.+?))?"
    r"(?:,?\s+or,?)?$",
    re.IGNORECASE,
)
_CONTINUED_SUFFIX = re.compile(r"\s*\(continued\)\s*$", re.IGNORECASE)
_SPELLS_START = re.compile(r"^Spells\b", re.IGNORECASE)
_HIGH_ARCANA_START = re.compile(r"^High\s+Arcana\b", re.IGNORECASE)
_PERFORMANCES_START = re.compile(r"^Performances\b", re.IGNORECASE)
_SPACE_REACH_START = re.compile(r"^(?:Space|Reach)\b", re.IGNORECASE)
_STATISTICS_LABEL = re.compile(
    r"^(Attributes|Class\s+Features|Talents|Technicks|Skills)(?:\s*:\s*|\s+)(.*)$",
    re.IGNORECASE,
)
_STATISTICS_BARE_LABEL = re.compile(
    r"^(?:Attributes|Class\s+Features|Talents|Technicks|Skills)$",
    re.IGNORECASE,
)


class BaseMonsterParser(ABC):
    """Shared parsing helpers for text-based monster stat-block parsers."""

    def __init__(self, text: str):
        if not isinstance(text, str):
            raise TypeError("text must be a string")
        self.text = text

    @abstractmethod
    def parse(self) -> list[dict[str, Any]]:
        """Parse this parser's source text into monster records."""

    @staticmethod
    def _clean_text(value: str) -> str:
        """Normalise non-breaking/en spaces and collapse runs of whitespace."""

        return re.sub(r"\s+", " ", value.replace("\xa0", " ").replace("\u2002", " ")).strip()

    def _starts_with_label(self, line: str, label: str) -> bool:
        """Return whether *line* starts with a complete matching label."""

        return (
            re.match(
                rf"^{re.escape(label)}(?:\s|:|;|$)", line, re.IGNORECASE
            )
            is not None
        )

    def _label_value(
        self, line: str, labels: Collection[str]
    ) -> tuple[str, str] | None:
        """Split a labelled line into its canonical label and value."""

        for label in labels:
            match = re.match(
                rf"^{re.escape(label)}(?:\s*[:;]\s*|,?\s+)(.*)$",
                line,
                re.IGNORECASE,
            )
            if match:
                canonical = label.lower()
                if canonical == "language":
                    canonical = "languages"
                elif canonical in {"sense", "special senses"}:
                    canonical = "senses"
                elif canonical == "resistant":
                    canonical = "resistance"
                elif canonical == "weak":
                    canonical = "weakness"
                return canonical, self._clean_text(match.group(1))

        return None

    def _parse_header_traits(
        self, lines: list[str], header: dict[str, Any]
    ) -> None:
        """Parse the classification and behavior line before XP."""

        trait_text = self._clean_text(" ".join(lines))
        if not trait_text:
            return

        parts = re.split(r"\s*;\s*", trait_text, maxsplit=1)
        classification = parts[0].strip()
        if len(parts) == 2 and parts[1].strip():
            header["behavior"] = parts[1].strip()

        tokens = classification.split()
        if len(tokens) < 2:
            return

        size_index = next(
            (
                index
                for index, token in enumerate(tokens)
                if token.rstrip(",") in MonsterSizes
            ),
            None,
        )
        if size_index is not None:
            if size_index + 2 > len(tokens):
                return
            type_tokens = list(tokens[size_index + 1 : -1])
            if type_tokens and type_tokens[-1].casefold() == "cr":
                type_tokens.pop()
            if not type_tokens:
                return
            align_tokens = list(tokens[:size_index])
            if align_tokens and align_tokens[-1].casefold() == "legendary":
                type_tokens.insert(0, align_tokens.pop())
            alignment = " ".join(align_tokens).strip()
            if alignment:
                header["alignment"] = alignment
            header["size"] = tokens[size_index].rstrip(",")
            header["type"] = " ".join(type_tokens)
            header["level"] = tokens[-1].rstrip(",")
            return

        # Fallback for stat blocks that omit the size token (for example,
        # ``Neutral Good Human Mage 4``).
        align_end = 0
        while (
            align_end < len(tokens) - 2
            and tokens[align_end].rstrip(",").casefold() in _ALIGNMENT_WORDS
        ):
            align_end += 1
        type_tokens = tokens[align_end:-1]
        if not type_tokens:
            return
        alignment = " ".join(tokens[:align_end]).strip()
        if alignment:
            header["alignment"] = alignment
        header["type"] = " ".join(type_tokens)
        header["level"] = tokens[-1].rstrip(",")

    def _parse_defence_segment(
        self, segment: str, defence: dict[str, Any]
    ) -> tuple[bool, str | None]:
        """Parse one semicolon-delimited segment from the Defence section."""

        segment = self._clean_text(segment)
        if not segment:
            return False, None

        parsed = self._label_value(segment, set(MonsterDefenseData))
        if parsed is not None:
            key, value = parsed
            if key in {"immunity", "resistance", "weakness"}:
                defence.setdefault(key, []).extend(
                    split_comma_values(value)
                )
                return True, key
            defence[key] = value
            return True, key

        fast_healing = re.match(
            r"^Fast\s+Healing(?:\s*:\s*|\s+)(.+)$", segment, re.IGNORECASE
        )
        if fast_healing:
            defence["fast_healing"] = fast_healing.group(1).strip()
            return True, "fast_healing"

        if re.match(r"^(?:Ref|Fort|Will)\s+", segment, re.IGNORECASE):
            for part in segment.split(","):
                name, separator, value = part.strip().partition(" ")
                if separator and value.strip():
                    defence[name.lower()] = value.strip()
            return True, None

        return False, None

    def _parse_defence_line(self, line: str, defence: dict[str, Any]) -> bool:
        """Parse one line from the Defence section."""

        matched = False
        last_list_key: str | None = None
        segments = re.split(
            r";|,\s*(?=(?:DR|Threshold|Block|Parry|Dodge|Fast\s+Healing)\b)",
            line,
            flags=re.IGNORECASE,
        )
        for segment in segments:
            ok, key = self._parse_defence_segment(segment, defence)
            if ok:
                matched = True
                if key in {"immunity", "resistance", "weakness"}:
                    last_list_key = key
            elif last_list_key is not None and segment.strip():
                defence.setdefault(last_list_key, []).extend(
                    split_comma_values(segment)
                )
                matched = True
        return matched

    def _parse_semicolon_pairs(
        self, value: str, target: dict[str, Any]
    ) -> None:
        """Parse ``Key value; Key value`` pairs into *target*."""

        for part in value.split(";"):
            key, separator, item = self._clean_text(part).partition(" ")
            if separator and item.strip():
                target[key.lower()] = item.strip()

    def _parse_offence_line(self, line: str, offence: dict[str, Any]) -> bool:
        """Parse one logical line from the Offence section."""

        cleaned = self._clean_text(line)
        attack_match = _ATTACK_LINE.match(cleaned)
        if attack_match:
            attack_type = self._clean_text(attack_match.group("type"))
            name = self._clean_text(attack_match.group("name"))
            bonus = re.sub(r"\s+", "", attack_match.group("bonus"))
            damage = self._clean_text(attack_match.group("damage"))
            notes = attack_match.group("notes")
            entry: dict[str, str] = {
                "type": attack_type,
                "name": name,
                "bonus": bonus,
                "damage": damage,
            }
            if notes:
                entry["notes"] = self._clean_text(notes)
            offence.setdefault("attacks", []).append(entry)
            return True

        if _SPACE_REACH_START.match(cleaned):
            self._parse_semicolon_pairs(cleaned, offence)
            if ";" not in cleaned:
                key, _, item = cleaned.partition(" ")
                offence[key.lower()] = item.strip()
            return True

        spells_match = re.match(
            r"^Spells(?:\s*\((?P<check>[^)]+)\))?(?:\s*:\s*|\s+)(?P<list>.+)$",
            cleaned,
            re.IGNORECASE,
        )
        if spells_match:
            offence["spells"] = split_comma_values(
                spells_match.group("list")
            )
            if spells_match.group("check"):
                offence["spell_check"] = self._clean_text(
                    spells_match.group("check")
                )
            return True

        high_arcana_match = re.match(
            r"^High\s+Arcana(?:\s*:\s*|\s+)(?P<list>.+)$",
            cleaned,
            re.IGNORECASE,
        )
        if high_arcana_match:
            offence["high_arcana"] = split_comma_values(
                high_arcana_match.group("list")
            )
            return True

        perf_match = re.match(
            r"^Performances(?:\s*\((?P<check>[^)]+)\))?(?:\s*:\s*|\s+)(?P<list>.+)$",
            cleaned,
            re.IGNORECASE,
        )
        if perf_match:
            offence["performances"] = split_comma_values(
                perf_match.group("list")
            )
            if perf_match.group("check"):
                offence["performance_check"] = self._clean_text(
                    perf_match.group("check")
                )
            return True

        return False

    def _parse_stat_pairs(self, value: str) -> dict[str, str]:
        """Parse comma-separated ``Name value`` entries."""

        result: dict[str, str] = {}
        for item in split_comma_values(value):
            for match in re.finditer(
                r"(?P<name>[A-Za-z0-9'’-]+?[A-Za-z'’]"
                r"(?:\s+[A-Za-z'’-]*[A-Za-z'’])*"
                r"(?:\s*\([^)]+\))?[†*]*)"
                r"\s*(?P<mod>(?:[+-]\s*\d+|\b\d+)"
                r"(?:\s*/\s*[+-]?\s*\d+)*[†*]*)",
                item,
            ):
                name = match.group("name").strip().lower()
                modifier = re.sub(r"\s+", "", match.group("mod"))
                result[name] = modifier
        return result

    def _parse_ability_line(
        self, line: str, abilities: list[dict[str, str]]
    ) -> None:
        """Add an ability definition or its wrapped prose to *abilities*."""

        match = re.match(r"^([^:]+):\s*(.*)$", line)
        if match:
            name, description = match.groups()
            abilities.append(
                {"name": name.strip(), "description": description.strip()}
            )
        elif abilities:
            description = abilities[-1]["description"]
            abilities[-1]["description"] = " ".join(
                part for part in (description, line) if part
            )

    def _new_monster(self, name: str) -> dict[str, Any]:
        """Create the stable output shape used by :class:`monsterParser`."""

        return {
            "name": name,
            "header": {},
            "defence": {},
            "offence": {"attacks": []},
            "statistics": {},
            "abilities": [],
        }


class monsterParser(BaseMonsterParser):
    """Parse monster stat blocks from PDF-extracted text."""

    def parse(self) -> list[dict[str, Any]]:
        """Parse monster stat blocks from PDF-extracted *text*.

        The returned schema keeps the name at the top level and groups the rest
        of the stat block by section::

            {
                "name": str,
                "header": dict,
                "defence": dict,
                "offence": {"attacks": list, ...},
                "statistics": dict,
                "abilities": [{"name": str, "description": str}, ...],
            }

        A new monster is detected on the name line by looking ahead for the
        next ``CR`` line. This is important: waiting until the CR line means
        the name has already been processed as part of the previous section.
        """

        lines = [
            self._clean_text(line)
            for line in self.text.splitlines()
            if line.strip()
        ]
        monsters: list[dict[str, Any]] = []
        monster: dict[str, Any] | None = None
        current_section = ""
        header_traits: list[str] = []
        header_description: list[str] = []
        after_xp = False
        last_header_key: str | None = None
        last_defence_list_key: str | None = None
        offence_entries: list[str] = []
        last_statistics_key: str | None = None
        statistics_values: list[str] = []

        def finish_offence() -> None:
            nonlocal offence_entries
            if monster is None or not offence_entries:
                return
            for entry in offence_entries:
                self._parse_offence_line(entry, monster["offence"])
            offence_entries = []

        def finish_statistics_value() -> None:
            """Parse an accumulated, possibly PDF-wrapped statistics value."""

            nonlocal last_statistics_key, statistics_values
            if monster is None or last_statistics_key is None:
                return

            value = " ".join(statistics_values)
            if last_statistics_key in {
                "technicks",
                "talents",
                "class_features",
            }:
                monster["statistics"].setdefault(
                    last_statistics_key, []
                ).extend(split_comma_values(value))
            else:
                monster["statistics"].setdefault(
                    last_statistics_key, {}
                ).update(self._parse_stat_pairs(value))
            last_statistics_key = None
            statistics_values = []

        def finish_monster() -> None:
            if monster is None:
                return
            finish_offence()
            finish_statistics_value()
            header = monster["header"]
            if header_description:
                header["description"] = " ".join(header_description)
            monsters.append(monster)

        index = 0
        while index < len(lines):
            line = lines[index]

            if line.casefold() == "continued":
                index += 1
                continue

            # Catch the boundary on the name line, not on the CR line.
            # Otherwise the name can be appended to the previous monster's last section.
            if (
                index + 1 < len(lines)
                and self._starts_with_label(lines[index + 1], monsterLeader)
                and re.match(
                    rf"^{re.escape(monsterLeader)}\s*:?\s*(?:\d|[-—–])",
                    lines[index + 1],
                    re.IGNORECASE,
                )
            ):
                base_name = _CONTINUED_SUFFIX.sub("", line).strip()
                if (
                    monster is not None
                    and base_name.casefold() == monster["name"].casefold()
                ):
                    # Multi-page legendary stat blocks repeat the ``Name`` + ``CR``
                    # header at the top of the continuation page.
                    index += 2
                    continue
                finish_monster()
                monster = self._new_monster(base_name or line)
                current_section = "Header"
                header_traits = []
                header_description = []
                after_xp = False
                last_header_key = None
                last_defence_list_key = None
                offence_entries = []
                last_statistics_key = None
                statistics_values = []
                index += 1
                continue

            if monster is None:
                index += 1
                continue

            header = monster["header"]

            if current_section == "Header":
                if self._starts_with_label(line, monsterLeader):
                    cr_value = line[len(monsterLeader) :].strip(" :")
                    if cr_value:
                        header["cr"] = cr_value
                elif self._starts_with_label(line, "XP"):
                    # Handle bare ``XP`` lines where the number is on the next line.
                    parsed = self._label_value(line, _HEADER_METADATA)
                    if parsed and parsed[1]:
                        header[parsed[0]] = parsed[1]
                        last_header_key = parsed[0]
                    elif index + 1 < len(lines) and re.fullmatch(
                        r"[\d,]+", lines[index + 1]
                    ):
                        header["xp"] = lines[index + 1]
                        last_header_key = "xp"
                        index += 1
                    self._parse_header_traits(header_traits, header)
                    header_traits = []
                    after_xp = True
                elif line.casefold() in SectionNames:
                    current_section = SectionNames[line.casefold()]
                    last_header_key = None
                elif after_xp:
                    if re.fullmatch(r"Senses?", line, re.IGNORECASE):
                        last_header_key = "senses"
                        index += 1
                        continue

                    parsed = self._label_value(line, _HEADER_METADATA)
                    if parsed:
                        header[parsed[0]] = parsed[1]
                        last_header_key = parsed[0]
                    elif (
                        last_header_key in {"languages", "senses"}
                        and header.get(last_header_key, "").endswith((",", ";"))
                    ):
                        header[last_header_key] = (
                            f"{header[last_header_key]} {line}".strip()
                        )
                    elif (
                        last_header_key == "senses"
                        and re.match(r"^Perception\b", line, re.IGNORECASE)
                    ) or re.match(
                        r"^Passive\s+Perception\b", line, re.IGNORECASE
                    ):
                        existing = header.get("senses", "")
                        header["senses"] = (
                            f"{existing} {line}".strip() if existing else line
                        )
                        last_header_key = "senses"
                    else:
                        header_description.append(line)
                        last_header_key = None
                else:
                    header_traits.append(line)

            elif line.casefold() in SectionNames:
                finish_offence()
                finish_statistics_value()
                last_defence_list_key = None
                current_section = SectionNames[line.casefold()]

            elif current_section == "Defence":
                while (
                    index + 1 < len(lines)
                    and re.match(
                        r"^(?:Ref|Fort|Will)\b", line, re.IGNORECASE
                    )
                    and re.search(
                        r"(?:,|(?:\b(?:Ref|Fort|Will)))\s*$",
                        line,
                        re.IGNORECASE,
                    )
                ):
                    line = f"{line} {lines[index + 1]}"
                    index += 1

                if re.fullmatch(
                    r"(?:Immunity|Resistance|Resistant|Weakness|Weak)",
                    line,
                    re.IGNORECASE,
                ):
                    canonical_key = line.lower()
                    if canonical_key == "resistant":
                        canonical_key = "resistance"
                    elif canonical_key == "weak":
                        canonical_key = "weakness"
                    last_defence_list_key = canonical_key
                    index += 1
                    continue

                if re.match(r"^&\s*Adversaries\b", line, re.IGNORECASE):
                    index += 1
                    continue

                if self._parse_defence_line(line, monster["defence"]):
                    # Track whether this line started a multi-line immunity /
                    # resistance / weakness list.
                    parsed_def = self._label_value(
                        line,
                        {"Immunity", "Resistance", "Resistant", "Weakness", "Weak"},
                    )
                    last_defence_list_key = (
                        parsed_def[0] if parsed_def is not None else None
                    )
                else:
                    parsed = self._label_value(line, _HEADER_METADATA)
                    if parsed:
                        header[parsed[0]] = parsed[1]
                        last_defence_list_key = None
                    elif last_defence_list_key is not None:
                        target_list = monster["defence"].setdefault(
                            last_defence_list_key, []
                        )
                        continued_values = split_comma_values(line)
                        if (
                            target_list
                            and continued_values
                            and (
                                (
                                    continued_values[0].casefold() == "effects"
                                    and target_list[-1].casefold()
                                    in {"death", "fear", "mind"}
                                )
                                or continued_values[0].casefold().startswith("of ")
                            )
                        ):
                            target_list[-1] = (
                                f"{target_list[-1]} {continued_values[0]}"
                            )
                            continued_values = continued_values[1:]
                        target_list.extend(continued_values)

            elif current_section == "Offence":
                if (
                    _ATTACK_START.match(line)
                    or _SPACE_REACH_START.match(line)
                    or _SPELLS_START.match(line)
                    or _HIGH_ARCANA_START.match(line)
                    or _PERFORMANCES_START.match(line)
                ):
                    offence_entries.append(line)
                elif offence_entries:
                    offence_entries[-1] = f"{offence_entries[-1]} {line}"

            elif current_section == "Statistics":
                # Some PDF text extraction splits ``Attributes`` as ``Attri`` /
                # ``butes``.  Other extraction layouts put the label and values
                # on separate lines.  Join both forms before parsing.
                if line.casefold() == "attri" and index + 1 < len(lines):
                    next_line = lines[index + 1]
                    if next_line.casefold().startswith("butes"):
                        line = "Attributes" + next_line[5:]
                        index += 1

                if _STATISTICS_BARE_LABEL.fullmatch(line) and index + 1 < len(
                    lines
                ):
                    line = f"{line} {lines[index + 1]}"
                    index += 1

                parsed = _STATISTICS_LABEL.match(line)
                if parsed:
                    finish_statistics_value()
                    last_statistics_key = re.sub(
                        r"\s+", "_", parsed.group(1).strip().lower()
                    )
                    statistics_values = [parsed.group(2).strip()]
                elif last_statistics_key:
                    statistics_values.append(line)

            elif current_section == "Abilities":
                if line.startswith("*") or line.casefold() == "bestiary":
                    current_section = "Footer"
                else:
                    self._parse_ability_line(line, monster["abilities"])

            index += 1

        finish_monster()
        return monsters
