"""Extract technick records from PDF-extracted Last Arc source text."""

from __future__ import annotations

import re
from typing import Any, ClassVar

from lastarctoolkit.dataExtractors.labels.technick import (
    TechnickIntroHeadings,
    TechnickMetadata,
    TechnickNames,
)


class technickParser:
    """Parse the technick entries in ``Chapter 6: Technicks``.

    Each technick begins with its canonical heading from :data:`TechnickNames`,
    followed by its mechanical description and optional ``Prerequisites:`` and
    ``Special:`` fields in either order.
    """

    _labelled_line = re.compile(
        rf"^(?P<label>{'|'.join(map(re.escape, TechnickMetadata))})s?"
        r"\s*:\s*(?P<value>.*)$",
        re.IGNORECASE,
    )
    _furniture: ClassVar[tuple[re.Pattern[str], ...]] = (
        re.compile(r"^Chapter 6:?$", re.IGNORECASE),
        re.compile(r"^Technicks$", re.IGNORECASE),
        re.compile(r"^Continued\)$", re.IGNORECASE),
    )
    _canonical_names: ClassVar[dict[str, str]] = {
        name.casefold(): name for name in TechnickNames
    }
    _intro_headings: ClassVar[set[str]] = {
        heading.casefold() for heading in TechnickIntroHeadings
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

    @staticmethod
    def _split_values(value: str) -> list[str]:
        """Split a comma-separated list without splitting parenthesised choices."""

        values: list[str] = []
        item: list[str] = []
        depth = 0
        for character in value:
            if character == "(":
                depth += 1
            elif character == ")" and depth:
                depth -= 1

            if character == "," and depth == 0:
                cleaned = "".join(item).strip().rstrip(".")
                if cleaned:
                    values.append(cleaned)
                item = []
            else:
                item.append(character)

        cleaned = "".join(item).strip().rstrip(".")
        if cleaned:
            values.append(cleaned)
        return values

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

    @staticmethod
    def _new_technick(name: str) -> dict[str, Any]:
        return {
            "name": name,
            "description": "",
            "prerequisites": [],
            "special": "",
        }

    @classmethod
    def _parse_section(cls, name: str, section_lines: list[str]) -> dict[str, Any]:
        record = cls._new_technick(name)
        description_lines: list[str] = []
        prerequisite_lines: list[str] = []
        special_lines: list[str] = []
        active_field: str = "description"

        for line in section_lines:
            if line.casefold() in cls._intro_headings:
                break
            match = cls._labelled_line.fullmatch(line)
            if match is not None:
                label = match.group("label").casefold()
                value = match.group("value").strip()
                if label.startswith("prerequisite"):
                    active_field = "prerequisites"
                    if value:
                        prerequisite_lines.append(value)
                else:
                    active_field = "special"
                    if value:
                        special_lines.append(value)
                continue

            if active_field == "prerequisites":
                prerequisite_lines.append(line)
            elif active_field == "special":
                special_lines.append(line)
            else:
                description_lines.append(line)

        record["description"] = cls._join(description_lines)
        if prerequisite_lines:
            record["prerequisites"] = cls._split_values(
                cls._join(prerequisite_lines))
        record["special"] = cls._join(special_lines)
        return record

    def parse(self) -> list[dict[str, Any]]:
        """Return all technick entries found in this parser's source text."""

        lines = self._lines(self.text)
        headings = [
            (index, self._canonical_names[line.casefold()])
            for index, line in enumerate(lines)
            if line.casefold() in self._canonical_names
        ]

        technicks: list[dict[str, Any]] = []
        for pos, (start, name) in enumerate(headings):
            end = headings[pos + 1][0] if pos + \
                1 < len(headings) else len(lines)
            technicks.append(self._parse_section(name, lines[start + 1: end]))

        return technicks
