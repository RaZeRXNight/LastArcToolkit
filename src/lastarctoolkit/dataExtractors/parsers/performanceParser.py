"""Extract bardic performance records from PDF-extracted Last Arc source text."""

from __future__ import annotations

import re
from typing import Any, ClassVar

from lastarctoolkit.dataExtractors.labels.performance import (
    PerformanceIntroHeadings,
    PerformanceNames,
    PerformanceTraitBullets,
)


class performanceParser:
    """Parse the bardic performance entries in ``Chapter 9: Performances``."""

    _dc_line = re.compile(
        rf"^[{re.escape(PerformanceTraitBullets)}]?\s*DC\s*(?P<dc>\d+)\s*:\s*"
        r"(?P<description>.*)$",
        re.IGNORECASE,
    )
    _special_line = re.compile(
        r"^Special\s*:\s*(?P<description>.*)$",
        re.IGNORECASE,
    )
    _check_split = re.compile(
        r"^(?:(?P<description>.*?)\s+)?"
        r"(?P<check>Make a Perform check\..*)$",
        re.IGNORECASE,
    )
    _furniture: ClassVar[tuple[re.Pattern[str], ...]] = (
        re.compile(r"^Chapter 9:?$", re.IGNORECASE),
        re.compile(r"^Performances$", re.IGNORECASE),
        re.compile(r"^Continued\)$", re.IGNORECASE),
    )

    @staticmethod
    def _normalise_key(value: str) -> str:
        return value.replace("’", "'").casefold()

    _canonical_names: ClassVar[dict[str, str]] = {
        name.replace("’", "'").casefold(): name for name in PerformanceNames
    }
    _intro_headings: ClassVar[set[str]] = {
        heading.casefold() for heading in PerformanceIntroHeadings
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
    def _lines(cls, text: str) -> list[str]:
        lines: list[str] = []
        for raw_line in text.splitlines():
            line = re.sub(r"\s+", " ", raw_line.replace("\xa0", " ")).strip()
            if (
                not line
                or line.isdigit()
                or any(pattern.fullmatch(line) for pattern in cls._furniture)
            ):
                continue
            lines.append(line)
        return lines

    @classmethod
    def _parse_section(cls, name: str, section_lines: list[str]) -> dict[str, Any]:
        preamble_lines: list[str] = []
        dc_effects: list[dict[str, Any]] = []
        current_dc: dict[str, Any] | None = None
        current_dc_lines: list[str] = []
        special_lines: list[str] = []
        state = "preamble"

        def flush_dc() -> None:
            nonlocal current_dc, current_dc_lines
            if current_dc is not None:
                current_dc["description"] = cls._join(current_dc_lines)
                dc_effects.append(current_dc)
                current_dc = None
                current_dc_lines = []

        for line in section_lines:
            if line.casefold() in cls._intro_headings:
                break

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

        preamble = cls._join(preamble_lines)
        description = preamble
        check = ""
        check_match = cls._check_split.fullmatch(preamble)
        if check_match is not None:
            description = (check_match.group("description") or "").strip()
            check = check_match.group("check").strip()

        return {
            "name": name,
            "description": description,
            "check": check,
            "dc_effects": dc_effects,
            "special": cls._join(special_lines),
        }

    def parse(self) -> list[dict[str, Any]]:
        """Return all bardic performance entries found in this source text."""

        lines = self._lines(self.text)
        headings = [
            (index, self._canonical_names[self._normalise_key(line)])
            for index, line in enumerate(lines)
            if self._normalise_key(line) in self._canonical_names
        ]

        performances: list[dict[str, Any]] = []
        for pos, (start, name) in enumerate(headings):
            end = (
                headings[pos + 1][0]
                if pos + 1 < len(headings)
                else len(lines)
            )
            performances.append(
                self._parse_section(name, lines[start + 1 : end])
            )

        return performances
