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

# These fields appear in the header alongside the catalogue metadata.  Keep
# them here because the catalogue currently only records the fields shared by
# every extraction layout.
_HEADER_METADATA = (*MonsterMetaData, "Languages")


class BaseMonsterParser(ABC):
    """Shared parsing helpers for text-based monster stat-block parsers."""

    def __init__(self, text: str):
        if not isinstance(text, str):
            raise TypeError("text must be a string")
        self.text = text

    @abstractmethod
    def parse(self) -> list[dict[str, Any]]:
        """Parse this parser's source text into monster records."""

    def _starts_with_label(self, line: str, label: str) -> bool:
        """Return whether *line* starts with a complete matching label."""

        return re.match(
            rf"^{re.escape(label)}(?:\s|:|$)", line, re.IGNORECASE
        ) is not None

    def _label_value(
        self, line: str, labels: Collection[str]
    ) -> tuple[str, str] | None:
        """Split a labelled line into its canonical label and value."""

        for label in labels:
            match = re.match(
                rf"^{re.escape(label)}(?:\s*:\s*|\s+)(.*)$",
                line,
                re.IGNORECASE,
            )
            if match:
                return label, match.group(1).strip()

        return None


    def _parse_header_traits(
        self, lines: list[str], header: dict[str, Any]
    ) -> None:
        """Parse the classification and behavior line before XP."""

        trait_text = " ".join(line.strip() for line in lines if line.strip())
        if not trait_text:
            return

        parts = re.split(r"\s*;\s*", trait_text, maxsplit=1)
        classification = parts[0].strip()
        if len(parts) == 2 and parts[1].strip():
            header["behavior"] = parts[1].strip()

        tokens = classification.split()
        size_index = next(
            (
                index
                for index, token in enumerate(tokens)
                if token.rstrip(",") in MonsterSizes
            ),
            None,
        )
        if size_index is None or size_index + 2 > len(tokens):
            return

        # A level is always the final token. It is intentionally kept as text
        # fractional levels such as 1/2 remain intact.
        type_tokens = tokens[size_index + 1: -1]
        if not type_tokens:
            return

        alignment = " ".join(tokens[:size_index]).strip()
        if alignment:
            header["alignment"] = alignment
        header["size"] = tokens[size_index].rstrip(",")
        header["type"] = " ".join(type_tokens)
        header["level"] = tokens[-1].rstrip(",")


    def _parse_comma_values(self, value: str) -> list[str]:
        """Return comma-separated values without splitting parenthesised text."""

        values: list[str] = []
        item: list[str] = []
        depth = 0
        for character in value.replace("\xa0", " "):
            if character == "(":
                depth += 1
            elif character == ")" and depth:
                depth -= 1

            if character == "," and depth == 0:
                cleaned = "".join(item).strip()
                if cleaned:
                    values.append(cleaned)
                item = []
            else:
                item.append(character)

        cleaned = "".join(item).strip()
        if cleaned:
            values.append(cleaned)
        return values


    def _parse_defence_line(self, line: str, defence: dict[str, Any]) -> bool:
        """Parse one line from the Defence section."""

        parsed = self._label_value(line, set(MonsterDefenseData))
        if parsed is not None:
            label, value = parsed
            key = label.lower()

            if key in {"immunity", "weakness"}:
                defence[key] = self._parse_comma_values(value)
                return True

            if key == "dr":
                parts = value.split(";")
                if parts[0].strip():
                    defence["dr"] = parts[0].strip()
                for part in parts[1:]:
                    name, separator, part_value = part.strip().partition(" ")
                    if separator and part_value.strip():
                        defence[name.lower()] = part_value.strip()
                return True

        # Ref/Fort/Will and related lines contain comma-separated pairs.
        # Splitting each pair only once preserves parenthetical modifiers.
        if re.match(r"^(?:AC|Ref|Fort|Will)\s+", line, re.IGNORECASE):
            for part in line.split(","):
                name, separator, value = part.strip().partition(" ")
                if separator and value.strip():
                    defence[name.lower()] = value.strip()
            return True

        return False


    def _parse_semicolon_pairs(
        self, value: str, target: dict[str, Any]
    ) -> None:
        """Parse ``Key value; Key value`` pairs into *target*."""

        for part in value.split(";"):
            key, separator, item = part.strip().partition(" ")
            if separator and item.strip():
                target[key.lower()] = item.strip()


    def _parse_offence_line(self, line: str, offence: dict[str, Any]) -> bool:
        """Parse one line from the Offence section."""

        attack_match = re.match(
            r"^(Melee|Ranged)\s+(.+?)\s+([+-]\d+)\s+\((.+?)\)$",
            line,
            re.IGNORECASE,
        )
        if attack_match:
            attack_type, name, bonus, damage = attack_match.groups()
            offence.setdefault("attacks", []).append(
                {
                    "type": attack_type,
                    "name": name,
                    "bonus": bonus,
                    "damage": damage,
                }
            )
            return True

        if re.match(r"^(?:Space|Reach)\s+", line, re.IGNORECASE):
            self._parse_semicolon_pairs(line, offence)
            # A single ``Space`` or ``Reach`` line has no semicolon but remains
            # useful as a simple key/value pair.
            if ";" not in line:
                key, _, item = line.partition(" ")
                offence[key.lower()] = item.strip()
            return True

        return False


    def _parse_stat_pairs(self, value: str) -> dict[str, str]:
        """Parse comma-separated ``Name value`` entries."""

        result: dict[str, str] = {}
        for item in self._parse_comma_values(value):
            try:
                name, number = item.rsplit(" ", 1)
            except ValueError:
                continue
            result[name.strip().lower()] = number.strip()
        return result


    def _parse_statistics_line(
        self, line: str, statistics: dict[str, Any]
    ) -> str | None:
        """Parse attributes, technicks, or skills in the statistics section."""

        match = re.match(
            r"^(Attributes|Technicks|Skills)(?:\s*:\s*|\s+)(.*)$",
            line,
            re.IGNORECASE,
        )
        if not match:
            return None

        key = match.group(1).lower()
        value = match.group(2).strip()
        if not value:
            return None

        if key == "technicks":
            statistics.setdefault(key, []).extend(
                self._parse_comma_values(value)
            )
        else:
            statistics.setdefault(key, {}).update(
                self._parse_stat_pairs(value)
            )
        return key


    def _parse_ability_line(
        self, line: str, abilities: list[dict[str, str]]
    ) -> None:
        """Add an ability definition or its wrapped prose to *abilities*."""

        match = re.match(r"^([^:]+):\s*(.*)$", line)
        if match:
            name, description = match.groups()
            abilities.append(
                {"name": name.strip(), "description": description.strip()})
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
        has already been processed as part of the previous section.
        """

        lines = [
            line.strip() for line in self.text.splitlines() if line.strip()
        ]
        monsters: list[dict[str, Any]] = []
        monster: dict[str, Any] | None = None
        current_section = ""
        header_traits: list[str] = []
        header_description: list[str] = []
        after_xp = False
        last_statistics_key: str | None = None
        statistics_values: list[str] = []

        def finish_statistics_value() -> None:
            """Parse an accumulated, possibly PDF-wrapped statistics value."""

            nonlocal last_statistics_key, statistics_values
            if monster is None or last_statistics_key is None:
                return

            value = " ".join(statistics_values)
            if last_statistics_key == "technicks":
                monster["statistics"].setdefault("technicks", []).extend(
                    self._parse_comma_values(value)
                )
            else:
                monster["statistics"].setdefault(
                    last_statistics_key, {}
                ).update(self._parse_stat_pairs(value))
            last_statistics_key = None
            statistics_values = []

        def finish_monster() -> None:
            if monster is None:
                return
            finish_statistics_value()
            header = monster["header"]
            if header_description:
                header["description"] = " ".join(header_description)
            monsters.append(monster)

        index = 0
        while index < len(lines):
            line = lines[index]

            # Catch the boundary on the name line, not on the CR line.
            # the name can be appended to the previous monster's last section.
            if index + 1 < len(lines) and self._starts_with_label(
                lines[index + 1], monsterLeader
            ):
                finish_monster()
                monster = self._new_monster(line)
                current_section = "Header"
                header_traits = []
                header_description = []
                after_xp = False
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
                    cr_value = line[len(monsterLeader):].strip(" :")
                    if cr_value:
                        header["cr"] = cr_value
                elif self._starts_with_label(line, "XP"):
                    parsed = self._label_value(line, _HEADER_METADATA)
                    if parsed:
                        header[parsed[0].lower()] = parsed[1]
                    self._parse_header_traits(header_traits, header)
                    header_traits = []
                    after_xp = True
                elif line.casefold() in SectionNames:
                    current_section = SectionNames[line.casefold()]
                elif after_xp:
                    parsed = self._label_value(line, _HEADER_METADATA)
                    if parsed:
                        header[parsed[0].lower()] = parsed[1]
                    else:
                        header_description.append(line)
                else:
                    header_traits.append(line)

            elif line.casefold() in SectionNames:
                finish_statistics_value()
                current_section = SectionNames[line.casefold()]

            elif current_section == "Defence":
                if not self._parse_defence_line(line, monster["defence"]):
                    # Metadata can appear after the section heading in
                    # alternate PDF layouts; keep it rather than discarding it.
                    parsed = self._label_value(line, _HEADER_METADATA)
                    if parsed:
                        header[parsed[0].lower()] = parsed[1]

            elif current_section == "Offence":
                self._parse_offence_line(line, monster["offence"])

            elif current_section == "Statistics":
                # Some PDF text extraction splits ``Attributes`` as ``Attri`` /
                # ``butes``.  Other extraction layouts put the label and values
                # on separate lines.  Join both forms before parsing.
                if line.casefold() == "attri" and index + 1 < len(lines):
                    next_line = lines[index + 1]
                    if next_line.casefold().startswith("butes"):
                        line = "Attributes" + next_line[5:]
                        index += 1

                if re.fullmatch(
                    r"(?:Attributes|Technicks|Skills)", line, re.IGNORECASE
                ) and index + 1 < len(lines):
                    line = f"{line} {lines[index + 1]}"
                    index += 1

                parsed = re.match(
                    r"^(Attributes|Technicks|Skills)(?:\s*:\s*|\s+)(.*)$",
                    line,
                    re.IGNORECASE,
                )
                if parsed:
                    finish_statistics_value()
                    last_statistics_key = parsed.group(1).lower()
                    statistics_values = [parsed.group(2).strip()]
                elif last_statistics_key:
                    statistics_values.append(line)

            elif current_section == "Abilities":
                self._parse_ability_line(line, monster["abilities"])

            index += 1

        finish_monster()
        return monsters
