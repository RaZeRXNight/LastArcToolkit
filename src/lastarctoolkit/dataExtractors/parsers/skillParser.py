"""Extract skill records from PDF-extracted Last Arc source text."""

from __future__ import annotations

import re
from typing import Any, ClassVar

from lastarctoolkit.dataExtractors.labels.skill import (
    SkillAttributes,
    SkillClasses,
    SkillEmbeddedTableHeadings,
    SkillFooterLabels,
    SkillHeaderFlags,
    SkillInlineLabels,
    SkillNames,
    SkillTableAliases,
    WeaponSkillNames,
)


class skillParser:
    """Parse the skill summary table and skill entries in ``Chapter 5: Skills``.

    The source PDF embeds a chapter-wide summary table inside the ``Acrobatics``
    entry and groups the five weapon skills beneath a shared ``Weapon Skills``
    heading at the end of the chapter.  The summary table is extracted first so
    its lines do not interrupt ``Acrobatics`` prose, and its class-skill and
    header metadata are merged into the parsed skill records.
    """

    _skill_heading = re.compile(
        rf"^(?P<name>.+?)\s*\("
        rf"(?P<attribute>{'|'.join(map(re.escape, SkillAttributes))})\)$",
        re.IGNORECASE,
    )
    _labelled_line = re.compile(r"^(?P<label>[^:]+):\s*(?P<value>.*)$")
    _trained_only_suffix = re.compile(
        r"\s*\(Trained Only\)\s*$", re.IGNORECASE)
    _parenthetical_suffix = re.compile(r"\s*\([^)]+\)\s*$")
    _action_word = re.compile(
        r"^(?:[A-Z0-9][A-Za-z0-9'-]*(?:/[A-Z0-9][A-Za-z0-9'-]*)*"
        r"|of|or|and|in|to|a|an|from|with|for|on|at|by|when)$"
    )
    _untrained_cell = re.compile(r"^(?:Yes|No)(?:\*{1,2}|†)?$", re.IGNORECASE)
    _acp_cell = re.compile(r"^(?:Yes|No)$", re.IGNORECASE)
    _class_cell = re.compile(r"^(?:C|-)$", re.IGNORECASE)
    _furniture: ClassVar[tuple[re.Pattern[str], ...]] = (
        re.compile(r"^Chapter 5:?$", re.IGNORECASE),
        re.compile(r"^Continued\)$", re.IGNORECASE),
    )
    _canonical_names: ClassVar[dict[str, str]] = {
        name.casefold(): name for name in SkillNames
    }
    _canonical_attributes: ClassVar[dict[str, str]] = {
        attr.casefold(): attr for attr in SkillAttributes
    }
    _weapon_skills: ClassVar[set[str]] = {
        name.casefold() for name in WeaponSkillNames}
    _header_flags: ClassVar[set[str]] = {
        flag.casefold() for flag in SkillHeaderFlags}
    _footer_labels: ClassVar[set[str]] = {
        label.casefold() for label in SkillFooterLabels
    }
    _inline_labels: ClassVar[set[str]] = {
        label.casefold() for label in SkillInlineLabels
    }
    _embedded_tables: ClassVar[set[str]] = {
        heading.casefold() for heading in SkillEmbeddedTableHeadings
    }

    def __init__(self, text: str):
        if not isinstance(text, str):
            raise TypeError("text must be a string")
        self.text = text

    @staticmethod
    def _join(lines: list[str]) -> str:
        return " ".join(
            re.sub(r"\s+", " ", line.replace("\xa0", " ")).strip()
            for line in lines
            if line.strip()
        )

    @classmethod
    def _normalise_name(cls, raw_name: str) -> str:
        cleaned = re.sub(r"\s+", " ", raw_name.replace("\xa0", " ")).strip()
        key = cleaned.casefold()
        if key in SkillTableAliases:
            return SkillTableAliases[key]
        return cls._canonical_names.get(key, cleaned)

    @classmethod
    def _normalise_attribute(cls, raw_attr: str) -> str:
        cleaned = raw_attr.strip()
        return cls._canonical_attributes.get(cleaned.casefold(), cleaned)

    @classmethod
    def _is_footer_label(cls, label: str, skill_name: str) -> str | None:
        cleaned = label.strip().casefold()
        skill_prefix = f"{skill_name.casefold()} additional"
        if (
            cleaned == skill_prefix
            or cleaned in {"additional", "special"}
            or cleaned.endswith(" additional")
        ):
            return "additional"
        if cleaned == "time":
            return "time"
        if cleaned == "retry":
            return "retry"
        return None

    @classmethod
    def _is_action_label(cls, label: str, value: str, skill_name: str) -> bool:
        if not value.strip():
            return False
        if cls._is_footer_label(label, skill_name) is not None:
            return False
        base_label = cls._parenthetical_suffix.sub("", label.strip()).strip()
        if not base_label or base_label.casefold() in cls._inline_labels:
            return False
        words = base_label.split()
        if not words or len(words) > 6 or not words[0][0].isupper():
            return False
        return all(cls._action_word.fullmatch(word) is not None for word in words)

    @classmethod
    def _lines(cls, text: str) -> list[str]:
        raw_lines = [
            re.sub(r"\s+", " ", raw.replace("\xa0", " ")).strip()
            for raw in text.splitlines()
        ]
        non_empty = [line for line in raw_lines if line]

        lines: list[str] = []
        in_dc_table = False
        for index, line in enumerate(non_empty):
            if any(pattern.fullmatch(line) for pattern in cls._furniture):
                continue

            next_line = non_empty[index + 1] if index + \
                1 < len(non_empty) else ""
            if line.casefold() == "skills":
                if next_line.casefold() == "skill (attribute)":
                    lines.append(line)
                continue

            if line.casefold() == "dc":
                in_dc_table = True
                lines.append(line)
                continue

            if line.isdigit():
                number = int(line)
                if (
                    next_line.casefold() == "skills"
                    or not in_dc_table
                    or number > 40
                    or number % 5 != 0
                ):
                    continue
                lines.append(line)
                continue

            if in_dc_table and (
                cls._skill_heading.fullmatch(line) is not None
                or line.casefold() == "weapon skills"
                or line.startswith("*")
                or (
                    (labelled := cls._labelled_line.fullmatch(line)) is not None
                    and bool(labelled.group("value").strip())
                )
            ):
                in_dc_table = False

            lines.append(line)
        return lines

    @classmethod
    def _match_summary_table(cls, lines: list[str], index: int) -> int | None:
        """Return the first row index if *index* starts the Skills summary table."""

        cursor = index
        if lines[cursor].casefold() == "skills":
            cursor += 1
        if cursor >= len(lines) or lines[cursor].casefold() != "skill (attribute)":
            return None

        for end_header in range(cursor + 1, min(cursor + 15, len(lines))):
            if lines[end_header].casefold() == SkillClasses[-1].casefold():
                return end_header + 1
        return None

    @classmethod
    def _parse_summary_table(
        cls, lines: list[str]
    ) -> tuple[dict[str, dict[str, Any]], list[str], list[tuple[int, int]]]:
        summary: dict[str, dict[str, Any]] = {}
        order: list[str] = []
        spans: list[tuple[int, int]] = []
        num_classes = len(SkillClasses)

        index = 0
        while index < len(lines):
            row_start = cls._match_summary_table(lines, index)
            if row_start is None:
                index += 1
                continue

            cursor = row_start
            while cursor + 2 + num_classes <= len(lines):
                heading = cls._skill_heading.fullmatch(lines[cursor])
                if heading is None:
                    break
                untrained = lines[cursor + 1]
                acp = lines[cursor + 2]
                class_cells = lines[cursor + 3: cursor + 3 + num_classes]
                if (
                    cls._untrained_cell.fullmatch(untrained) is None
                    or cls._acp_cell.fullmatch(acp) is None
                    or not all(cls._class_cell.fullmatch(cell) for cell in class_cells)
                ):
                    break

                name = cls._normalise_name(heading.group("name"))
                attribute = cls._normalise_attribute(
                    heading.group("attribute"))
                classes = [
                    class_name
                    for class_name, marker in zip(SkillClasses, class_cells)
                    if marker.upper() == "C"
                ]
                key = name.casefold()
                summary[key] = {
                    "name": name,
                    "attribute": attribute,
                    "trained_only": untrained.upper().startswith("NO"),
                    "armour_check_penalty": acp.casefold() == "yes",
                    "classes": classes,
                }
                if key not in order:
                    order.append(key)
                cursor += 3 + num_classes

            while cursor < len(lines) and (
                lines[cursor].startswith("*")
                or lines[cursor].startswith("†")
                or lines[cursor].upper().startswith("C:")
            ):
                cursor += 1

            spans.append((index, cursor))
            index = cursor

        return summary, order, spans

    @staticmethod
    def _new_skill(
        name: str,
        attribute: str,
        summary_entry: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        return {
            "name": name,
            "attribute": attribute,
            "trained_only": bool(
                summary_entry["trained_only"] if summary_entry else False
            ),
            "armour_check_penalty": bool(
                summary_entry["armour_check_penalty"] if summary_entry else False
            ),
            "classes": list(summary_entry["classes"]) if summary_entry else [],
            "description": "",
            "actions": [],
            "additional": "",
            "time": "",
            "retry": "",
        }

    @classmethod
    def _parse_weapon_preamble(cls, lines: list[str]) -> tuple[bool, str]:
        armour_check_penalty = False
        additional_lines: list[str] = []
        in_taking_10 = False

        for line in lines:
            if line.casefold() in cls._header_flags and "penalty" in line.casefold():
                armour_check_penalty = True
                continue
            labelled = cls._labelled_line.fullmatch(line)
            if labelled is not None:
                label = labelled.group("label").strip()
                value = labelled.group("value").strip()
                if label.casefold() == "taking 10 or 20":
                    in_taking_10 = True
                    if value:
                        additional_lines.append(value)
                    continue
                if in_taking_10 and value:
                    in_taking_10 = False
            elif in_taking_10:
                additional_lines.append(line)

        return armour_check_penalty, cls._join(additional_lines)

    @classmethod
    def _parse_skill_section(
        cls,
        name: str,
        attribute: str,
        section_lines: list[str],
        summary_entry: dict[str, Any] | None = None,
        *,
        inherited_acp: bool = False,
        inherited_additional: str = "",
    ) -> dict[str, Any]:
        record = cls._new_skill(name, attribute, summary_entry)
        if inherited_acp:
            record["armour_check_penalty"] = True

        cursor = 0
        while cursor < len(section_lines):
            candidate = section_lines[cursor].casefold()
            if candidate not in cls._header_flags:
                break
            if "penalty" in candidate:
                record["armour_check_penalty"] = True
            if "trained" in candidate:
                record["trained_only"] = True
            cursor += 1

        description_lines: list[str] = []
        skip_embedded_table = False
        current_action: dict[str, Any] | None = None
        current_footer: str | None = None
        footer_lines: dict[str, list[str]] = {
            "additional": [],
            "time": [],
            "retry": [],
        }

        for line in section_lines[cursor:]:
            labelled = cls._labelled_line.fullmatch(line)
            if labelled is not None:
                raw_label = labelled.group("label").strip()
                value = labelled.group("value").strip()

                footer_key = cls._is_footer_label(raw_label, name)
                if footer_key is not None:
                    current_footer = footer_key
                    current_action = None
                    skip_embedded_table = False
                    if value:
                        footer_lines[footer_key].append(value)
                    continue

                if current_footer is None and cls._is_action_label(
                    raw_label, value, name
                ):
                    trained_only = (
                        cls._trained_only_suffix.search(raw_label) is not None
                    )
                    action_name = cls._trained_only_suffix.sub(
                        "", raw_label).strip()
                    current_action = {
                        "name": action_name,
                        "trained_only": trained_only,
                        "description": value,
                    }
                    record["actions"].append(current_action)
                    skip_embedded_table = False
                    continue

            if current_footer is not None:
                footer_lines[current_footer].append(line)
            elif current_action is not None:
                current_action["description"] = cls._join(
                    [current_action["description"], line]
                )
            else:
                if line.casefold() in cls._embedded_tables:
                    skip_embedded_table = True
                    continue
                if not skip_embedded_table:
                    description_lines.append(line)

        record["description"] = cls._join(description_lines)
        record["additional"] = (
            cls._join(footer_lines["additional"]) or inherited_additional
        )
        record["time"] = cls._join(footer_lines["time"])
        record["retry"] = cls._join(footer_lines["retry"])
        return record

    def parse(self) -> list[dict[str, Any]]:
        """Return all skill entries found in this parser's source text."""

        lines = self._lines(self.text)
        summary, summary_order, table_spans = self._parse_summary_table(lines)

        in_table = [False] * len(lines)
        for start, end in table_spans:
            for idx in range(start, min(end, len(lines))):
                in_table[idx] = True

        prose_lines = [line for idx, line in enumerate(
            lines) if not in_table[idx]]

        markers: list[tuple[int, str, str | None, str | None]] = []
        for idx, line in enumerate(prose_lines):
            if line.casefold() == "weapon skills":
                markers.append((idx, "weapon_group", None, None))
                continue
            match = self._skill_heading.fullmatch(line)
            if match is not None:
                name = self._normalise_name(match.group("name"))
                attribute = self._normalise_attribute(match.group("attribute"))
                markers.append((idx, "skill", name, attribute))

        skills: list[dict[str, Any]] = []
        weapon_acp = False
        weapon_additional = ""

        for pos, (start, kind, name, attribute) in enumerate(markers):
            end = markers[pos + 1][0] if pos + \
                1 < len(markers) else len(prose_lines)
            section = prose_lines[start + 1: end]
            if kind == "weapon_group":
                weapon_acp, weapon_additional = self._parse_weapon_preamble(
                    section)
                continue

            assert name is not None and attribute is not None
            is_weapon = name.casefold() in self._weapon_skills
            skills.append(
                self._parse_skill_section(
                    name,
                    attribute,
                    section,
                    summary.get(name.casefold()),
                    inherited_acp=weapon_acp if is_weapon else False,
                    inherited_additional=weapon_additional if is_weapon else "",
                )
            )

        if not skills and summary_order:
            for key in summary_order:
                entry = summary[key]
                skills.append(self._new_skill(
                    entry["name"], entry["attribute"], entry))

        return skills
