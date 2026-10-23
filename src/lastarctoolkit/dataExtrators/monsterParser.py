"""Extract monster stat blocks from text extracted from a PDF."""

from __future__ import annotations

import re
from typing import Any

from lastarctoolkit.labelCatalogue import (
    MonsterDefenseData,
    MonsterMetaData,
    monsterLeader,
)

_MONSTER_METADATA = set(MonsterMetaData)
_SIZES = {
    "Fine",
    "Diminutive",
    "Tiny",
    "Small",
    "Medium",
    "Large",
    "Huge",
    "Gargantuan",
    "Colossal",
}
_SECTION_NAMES = {
    "defence": "Defence",
    "defense": "Defence",
    "offence": "Offence",
    "offense": "Offence",
    "statistics": "Statistics",
    "abilities": "Abilities",
    "items": "Items",
}


def _starts_with_label(line: str, label: str) -> bool:
    """Return whether *line* starts with a complete, case-insensitive label."""

    return re.match(rf"^{re.escape(label)}(?:\s|:|$)", line, re.IGNORECASE) is not None


def _label_value(line: str, labels: set[str]) -> tuple[str, str] | None:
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


def _parse_header_traits(lines: list[str], header: dict[str, Any]) -> None:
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
        (index for index, token in enumerate(tokens) if token.rstrip(",") in _SIZES),
        None,
    )
    if size_index is None or size_index + 2 > len(tokens):
        return

    # A level is always the final token.  It is intentionally kept as text so
    # fractional levels such as 1/2 remain intact.
    type_tokens = tokens[size_index + 1 : -1]
    if not type_tokens:
        return

    alignment = " ".join(tokens[:size_index]).strip()
    if alignment:
        header["alignment"] = alignment
    header["size"] = tokens[size_index].rstrip(",")
    header["type"] = " ".join(type_tokens)
    header["level"] = tokens[-1].rstrip(",")


def _parse_comma_values(value: str) -> list[str]:
    """Return non-empty comma-separated values with surrounding space removed."""

    return [item.strip() for item in value.split(",") if item.strip()]


def _parse_defence_line(line: str, defence: dict[str, Any]) -> bool:
    """Parse one line from the Defence section."""

    parsed = _label_value(line, set(MonsterDefenseData))
    if parsed is not None:
        label, value = parsed
        key = label.lower()

        if key in {"immunity", "weakness"}:
            defence[key] = _parse_comma_values(value)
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

    # Ref/Fort/Will and similar lines contain several comma-separated pairs.
    # Splitting each pair only once preserves parenthetical modifiers.
    if re.match(r"^(?:AC|Ref|Fort|Will)\s+", line, re.IGNORECASE):
        for part in line.split(","):
            name, separator, value = part.strip().partition(" ")
            if separator and value.strip():
                defence[name.lower()] = value.strip()
        return True

    return False


def _parse_semicolon_pairs(value: str, target: dict[str, Any]) -> None:
    """Parse ``Key value; Key value`` pairs into *target*."""

    for part in value.split(";"):
        key, separator, item = part.strip().partition(" ")
        if separator and item.strip():
            target[key.lower()] = item.strip()


def _parse_offence_line(line: str, offence: dict[str, Any]) -> bool:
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
        _parse_semicolon_pairs(line, offence)
        # A single ``Space`` or ``Reach`` line has no semicolon and is still
        # useful as a simple key/value pair.
        if ";" not in line:
            key, _, item = line.partition(" ")
            offence[key.lower()] = item.strip()
        return True

    return False


def _parse_stat_pairs(value: str) -> dict[str, str]:
    """Parse comma-separated ``Name value`` entries using the final space."""

    result: dict[str, str] = {}
    for item in _parse_comma_values(value):
        try:
            name, number = item.rsplit(" ", 1)
        except ValueError:
            continue
        result[name.strip().lower()] = number.strip()
    return result


def _parse_statistics_line(line: str, statistics: dict[str, Any]) -> str | None:
    """Parse Attributes, Technicks, or Skills from the Statistics section."""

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
        statistics.setdefault(key, []).extend(_parse_comma_values(value))
    else:
        statistics.setdefault(key, {}).update(_parse_stat_pairs(value))
    return key


def _parse_ability_line(line: str, abilities: list[dict[str, str]]) -> None:
    """Add an ability definition or its wrapped prose to *abilities*."""

    match = re.match(r"^([^:]+):\s*(.*)$", line)
    if match:
        name, description = match.groups()
        abilities.append({"name": name.strip(), "description": description.strip()})
    elif abilities:
        description = abilities[-1]["description"]
        abilities[-1]["description"] = " ".join(
            part for part in (description, line) if part
        )


def _new_monster(name: str) -> dict[str, Any]:
    """Create the stable nested output shape used by :func:`MonsterParser`."""

    return {
        "name": name,
        "header": {},
        "defence": {},
        "offence": {"attacks": []},
        "statistics": {},
        "abilities": [],
    }


from lastarctoolkit.dataExtractors.parsers.monsterParser import monsterParser


def MonsterParser(text: str) -> list[dict[str, Any]]:
    """Backward-compatible wrapper around :class:`monsterParser`."""

    return monsterParser(text).parse()

