"""Extract magick schools, spells, and High Arcana from Last Arc source text."""

from __future__ import annotations

import re
from typing import Any, ClassVar

from lastarctoolkit.dataExtractors.labels.magick import (
    HighArcanaNames,
    MagickIntroHeadings,
    MagickSchools,
    MagickSpellNames,
    MagickTraitBullets,
)
from lastarctoolkit.shared.parser import clean_lines, join_lines


class magickParser:
    """Parse ``Chapter 8: Magick`` schools, spell descriptions, and High Arcana."""

    _spell_heading = re.compile(
        r"^(?P<name>[A-Z][A-Za-z'’-]*(?:\s+[A-Z][A-Za-z'’-]*)*)\s*"
        r"\((?P<mp_cost>\d+)\)$"
    )
    _school_bullet = re.compile(
        rf"^[{re.escape(MagickTraitBullets)}]?\s*"
        rf"(?P<name>{'|'.join(map(re.escape, MagickSchools))})\s*:\s*"
        r"(?P<description>.*)$",
        re.IGNORECASE,
    )
    _dc_line = re.compile(
        rf"^[{re.escape(MagickTraitBullets)}]?\s*DC\s*(?P<dc>\d+)\s*:\s*"
        r"(?P<description>.*)$",
        re.IGNORECASE,
    )
    _special_line = re.compile(
        r"^Special\s*:\s*(?P<description>.*)$",
        re.IGNORECASE,
    )
    _header_metadata = re.compile(
        r"^(?:(?P<description>.*?)\s+)?"
        r"Time\s*:\s*(?P<time>.*?)\.\s*"
        r"Targets?\s*:\s*(?P<target>.*?\.)"
        r"(?:\s*(?P<check>.*))?$",
        re.IGNORECASE,
    )
    _furniture: ClassVar[tuple[re.Pattern[str], ...]] = (
        re.compile(r"^Chapter 8:?$", re.IGNORECASE),
        re.compile(r"^Magick$", re.IGNORECASE),
        re.compile(r"^Continued\)$", re.IGNORECASE),
    )
    _canonical_schools: ClassVar[dict[str, str]] = {
        school.casefold(): school for school in MagickSchools
    }
    _canonical_spells: ClassVar[dict[str, str]] = {
        spell.casefold(): spell for spell in MagickSpellNames
    }
    _canonical_high_arcana: ClassVar[dict[str, str]] = {
        arcana.casefold(): arcana for arcana in HighArcanaNames
    }
    _intro_headings: ClassVar[set[str]] = {
        heading.casefold() for heading in MagickIntroHeadings
    }

    def __init__(self, text: str):
        if not isinstance(text, str):
            raise TypeError("text must be a string")
        self.text = text

    @classmethod
    def _parse_schools(cls, lines: list[str]) -> list[dict[str, str]]:
        schools: list[dict[str, str]] = []
        current_school: dict[str, str] | None = None
        desc_lines: list[str] = []

        def flush_school() -> None:
            nonlocal current_school, desc_lines
            if current_school is not None:
                description = join_lines(desc_lines)
                if description:
                    current_school["description"] = description
                    schools.append(current_school)
                current_school = None
                desc_lines = []

        for line in lines:
            folded = line.casefold()
            if (
                folded in cls._intro_headings
                or folded in cls._canonical_schools
                or cls._spell_heading.fullmatch(line) is not None
            ):
                flush_school()
                if folded == "spell descriptions" or folded in cls._canonical_schools:
                    break
                continue

            bullet_match = cls._school_bullet.fullmatch(line)
            if bullet_match is not None:
                flush_school()
                school_name = cls._canonical_schools[
                    bullet_match.group("name").casefold()
                ]
                current_school = {"name": school_name, "description": ""}
                first_desc = bullet_match.group("description").strip()
                if first_desc:
                    desc_lines.append(first_desc)
                continue

            if current_school is not None:
                desc_lines.append(line)

        flush_school()
        return schools

    @classmethod
    def _parse_spell_section(
        cls,
        name: str,
        school: str,
        mp_cost: int,
        section_lines: list[str],
    ) -> dict[str, Any]:
        preamble_lines: list[str] = []
        dc_effects: list[dict[str, Any]] = []
        current_dc: dict[str, Any] | None = None
        current_dc_lines: list[str] = []
        special_lines: list[str] = []
        state = "preamble"

        def flush_dc() -> None:
            nonlocal current_dc, current_dc_lines
            if current_dc is not None:
                current_dc["description"] = join_lines(current_dc_lines)
                dc_effects.append(current_dc)
                current_dc = None
                current_dc_lines = []

        for line in section_lines:
            dc_match = cls._dc_line.fullmatch(line)
            if dc_match is not None:
                flush_dc()
                state = "dc"
                current_dc = {
                    "dc": int(dc_match.group("dc")),
                    "description": "",
                }
                first_text = dc_match.group("description").strip()
                if first_text:
                    current_dc_lines.append(first_text)
                continue

            special_match = cls._special_line.fullmatch(line)
            if special_match is not None:
                flush_dc()
                state = "special"
                first_special = special_match.group("description").strip()
                if first_special:
                    special_lines.append(first_special)
                continue

            if state == "dc":
                current_dc_lines.append(line)
            elif state == "special":
                special_lines.append(line)
            else:
                preamble_lines.append(line)

        flush_dc()

        preamble = join_lines(preamble_lines)
        description = preamble
        time_value = ""
        target_value = ""
        check_value = ""

        meta_match = cls._header_metadata.fullmatch(preamble)
        if meta_match is not None:
            description = (meta_match.group("description") or "").strip()
            time_value = meta_match.group("time").strip()
            target_value = meta_match.group("target").strip()
            check_value = (meta_match.group("check") or "").strip()

        return {
            "name": name,
            "school": school,
            "mp_cost": mp_cost,
            "description": description,
            "time": time_value,
            "target": target_value,
            "check": check_value,
            "dc_effects": dc_effects,
            "special": join_lines(special_lines),
        }

    @staticmethod
    def _has_spell_content(record: dict[str, Any]) -> bool:
        return bool(
            record["description"]
            or record["time"]
            or record["target"]
            or record["check"]
            or record["dc_effects"]
            or record["special"]
        )

    @classmethod
    def _parse_spells(cls, lines: list[str]) -> list[dict[str, Any]]:
        current_school = ""
        spell_entries: list[tuple[str, str, int, list[str]]] = []
        active_lines: list[str] | None = None

        for line in lines:
            folded = line.casefold()
            if folded == "high arcana" or folded in cls._canonical_high_arcana:
                break
            if folded in cls._canonical_schools:
                current_school = cls._canonical_schools[folded]
                active_lines = None
                continue
            if folded in cls._intro_headings:
                active_lines = None
                continue

            spell_match = cls._spell_heading.fullmatch(line)
            if spell_match is not None:
                raw_name = spell_match.group("name").strip()
                name = cls._canonical_spells.get(raw_name.casefold(), raw_name)
                mp_cost = int(spell_match.group("mp_cost"))
                active_lines = []
                spell_entries.append((name, current_school, mp_cost, active_lines))
                continue

            if active_lines is not None:
                active_lines.append(line)

        spells: list[dict[str, Any]] = []
        for name, school, mp_cost, section_lines in spell_entries:
            record = cls._parse_spell_section(
                name, school, mp_cost, section_lines
            )
            if cls._has_spell_content(record):
                spells.append(record)
        return spells

    @classmethod
    def _parse_high_arcana(cls, lines: list[str]) -> list[dict[str, str]]:
        start_index = 0
        for index, line in enumerate(lines):
            if line.casefold() == "high arcana":
                start_index = index + 1
                break

        arcana_lines = lines[start_index:]
        headings = [
            (index, cls._canonical_high_arcana[line.casefold()])
            for index, line in enumerate(arcana_lines)
            if line.casefold() in cls._canonical_high_arcana
        ]

        high_arcana: list[dict[str, str]] = []
        for pos, (start, name) in enumerate(headings):
            end = (
                headings[pos + 1][0]
                if pos + 1 < len(headings)
                else len(arcana_lines)
            )
            description = join_lines(arcana_lines[start + 1 : end])
            if description:
                high_arcana.append(
                    {
                        "name": name,
                        "description": description,
                    }
                )
        return high_arcana

    def parse(self) -> dict[str, list[dict[str, Any]]]:
        """Return schools, spells, and High Arcana found in this source text."""

        lines = clean_lines(self.text, self._furniture)
        return {
            "schools": self._parse_schools(lines),
            "spells": self._parse_spells(lines),
            "high_arcana": self._parse_high_arcana(lines),
        }
