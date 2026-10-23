"""Extract base-class records from PDF-extracted Last Arc source text."""

from __future__ import annotations

import re
from typing import Any, ClassVar

from lastarctoolkit.dataExtractors.labels.class_ import (
    BaseClasses,
    ClassSections,
    ClassTraitBullets,
)


class classParser:
    """Parse the class entries in ``Chapter 3: Base Classes``.

    The source PDF uses columns, so text extraction does not always retain the
    visual order of sections.  Sections are consequently located by their
    headings instead of being parsed as one state machine.
    """

    _class_heading = re.compile(
        rf"^The (?P<name>{'|'.join(map(re.escape, BaseClasses))})$",
        re.IGNORECASE,
    )
    _tree_heading = re.compile(r"^(?P<name>.+?)\s+Talent Tree\s*$", re.IGNORECASE)
    _skills_heading = re.compile(
        r"^Class Skills\s*\(Trained in\s+(.+?)\)\s*:?$", re.IGNORECASE
    )
    _prerequisites = re.compile(r"^Prerequisites?\s*:\s*(.*)$", re.IGNORECASE)
    _furniture: ClassVar[tuple[re.Pattern[str], ...]] = (
        re.compile(r"^Chapter 3:?$", re.IGNORECASE),
        re.compile(r"^Base Classes$", re.IGNORECASE),
    )
    _canonical_names: ClassVar[dict[str, str]] = {
        name.casefold(): name for name in BaseClasses
    }

    def __init__(self, text: str):
        if not isinstance(text, str):
            raise TypeError("text must be a string")
        self.text = text

    @classmethod
    def _lines(cls, text: str) -> list[str]:
        lines: list[str] = []
        expected_level: int | None = None
        for raw_line in text.splitlines():
            line = raw_line.strip()
            if not line or any(pattern.fullmatch(line) for pattern in cls._furniture):
                continue
            if line.casefold() == "class features":
                expected_level = 1
            elif line.isdigit():
                # Preserve the 1-20 progression sequence, while discarding
                # standalone PDF page numbers retained by ``parseClasses``.
                if expected_level is None or int(line) != expected_level:
                    continue
                expected_level = expected_level + 1 if expected_level < 20 else None
            elif expected_level is not None and (
                cls._is_section_heading(line)
                or cls._class_heading.fullmatch(line) is not None
                or line.casefold() in cls._canonical_names
                or "." in line
            ):
                expected_level = None
            lines.append(line)
        return lines

    @staticmethod
    def _join(lines: list[str]) -> str:
        return " ".join(line.strip() for line in lines if line.strip())

    @staticmethod
    def _new_class(name: str) -> dict[str, Any]:
        return {
            "name": name,
            "description": "",
            "progression": [],
            "class_skills": {"trained": "", "skills": []},
            "hit_points": "",
            "mana_points": "",
            "defence_bonuses": "",
            "initiative": "",
            "starting_technicks": [],
            "talent_trees": [],
            "bonus_technicks": [],
            "starting_gold": "",
        }

    @classmethod
    def _is_section_heading(cls, line: str) -> bool:
        return (
            any(line.casefold() == heading.casefold() for heading in ClassSections)
            or cls._skills_heading.fullmatch(line) is not None
            or cls._tree_heading.fullmatch(line) is not None
        )

    @classmethod
    def _section_end(cls, lines: list[str], start: int) -> int:
        for index in range(start, len(lines)):
            if cls._is_section_heading(lines[index]):
                return index
        return len(lines)

    @staticmethod
    def _split_values(value: str) -> list[str]:
        return [item.strip() for item in value.split(",") if item.strip()]

    @classmethod
    def _bullet_values(cls, lines: list[str]) -> list[str]:
        values: list[str] = []
        for line in lines:
            stripped = line.lstrip()
            if re.match(r"^\*\s*Only if\b", stripped, re.IGNORECASE):
                continue
            if stripped and stripped[0] in ClassTraitBullets:
                values.append(stripped.lstrip(ClassTraitBullets).strip())
            elif values and line.startswith("("):
                values[-1] = f"{values[-1]} {line}"
        return values

    def _preamble_before_heading(
        self, lines: list[str], heading_index: int, name: str
    ) -> tuple[int, str]:
        """Return the start index and prose placed before a class heading."""

        title_index = heading_index - 1
        while title_index >= 0 and lines[title_index].casefold() != name.casefold():
            if self._class_heading.fullmatch(lines[title_index]):
                return heading_index, ""
            title_index -= 1
        if title_index < 0:
            return heading_index, ""

        start = title_index
        while start > 0:
            previous = lines[start - 1]
            if "gold pieces." in previous.casefold() or self._class_heading.fullmatch(previous):
                break
            start -= 1
        preamble = lines[start:title_index]
        # Introductory chapter tables can precede the first class title.
        if any(self._is_section_heading(line) for line in preamble):
            # Two-column extraction can place the preceding class's final
            # talent immediately before this prose. Class introductions name
            # their class, allowing the final paragraph to be recovered.
            tail_start = max(start, title_index - 10)
            tail = lines[tail_start:title_index]
            class_name = re.compile(
                rf"\b{re.escape(name)}(?:s|es)?\b", re.IGNORECASE
            )
            for index, line in enumerate(tail):
                if class_name.search(line):
                    return tail_start + index, self._join(tail[index:])
            boundary = title_index if title_index == heading_index - 1 else heading_index
            return boundary, ""
        return start, self._join(preamble)

    def _description_before_heading(
        self, lines: list[str], heading_index: int, name: str
    ) -> str:
        """Recover prose placed before a class heading by PDF column order."""

        _, description = self._preamble_before_heading(lines, heading_index, name)
        return description

    @classmethod
    def _is_progression_boundary(cls, line: str) -> bool:
        return (
            cls._is_section_heading(line)
            or cls._class_heading.fullmatch(line) is not None
            or line.casefold() in cls._canonical_names
            or "." in line
        )

    @classmethod
    def _has_next_level(
        cls, lines: list[str], start: int, next_level: int
    ) -> bool:
        if next_level > 20:
            return False
        target = str(next_level)
        for index in range(start, len(lines)):
            line = lines[index]
            if line == target:
                return True
            if re.fullmatch(r"(?:[1-9]|1\d|20)", line) or cls._is_progression_boundary(line):
                return False
        return False

    def _parse_progression(self, lines: list[str], record: dict[str, Any]) -> int:
        try:
            start = next(
                index
                for index in range(len(lines) - 1)
                if lines[index].casefold() == "level"
                and lines[index + 1].casefold() == "class features"
            )
        except StopIteration:
            return 0

        index = start + 2
        while index + 1 < len(lines) and re.fullmatch(r"(?:[1-9]|1\d|20)", lines[index]):
            level = int(lines[index])
            feature_lines = [lines[index + 1]]
            index += 2
            has_next = self._has_next_level(lines, index, level + 1)
            while index < len(lines) and not self._is_progression_boundary(lines[index]):
                if re.fullmatch(r"(?:[1-9]|1\d|20)", lines[index]):
                    break
                if not has_next and not feature_lines[-1].rstrip().endswith(","):
                    break
                feature_lines.append(lines[index])
                index += 1
            record["progression"].append(
                {
                    "level": level,
                    "features": self._split_values(self._join(feature_lines)),
                }
            )
        return index

    def _parse_skills(self, lines: list[str], record: dict[str, Any]) -> None:
        for index, line in enumerate(lines):
            match = self._skills_heading.fullmatch(line)
            if match is None:
                continue
            end = self._section_end(lines, index + 1)
            record["class_skills"] = {
                "trained": match.group(1).strip(),
                "skills": self._split_values(self._join(lines[index + 1:end])),
            }
            return

    def _parse_text_section(
        self, lines: list[str], heading: str, *, sentence_end: str | None = None
    ) -> str:
        for index, line in enumerate(lines):
            if line.casefold() != heading.casefold():
                continue
            end = self._section_end(lines, index + 1)
            value = self._join(lines[index + 1:end])
            if sentence_end:
                match = re.search(sentence_end, value, re.IGNORECASE)
                if match:
                    value = value[: match.end()]
            return value
        return ""

    def _parse_list_section(self, lines: list[str], heading: str) -> list[str]:
        for index, line in enumerate(lines):
            if line.casefold() == heading.casefold():
                end = self._section_end(lines, index + 1)
                return self._bullet_values(lines[index + 1:end])
        return []

    def _parse_talent_trees(self, lines: list[str]) -> list[dict[str, Any]]:
        trees: list[dict[str, Any]] = []
        indices = [
            index for index, line in enumerate(lines) if self._tree_heading.fullmatch(line)
        ]
        for position, start in enumerate(indices):
            heading = self._tree_heading.fullmatch(lines[start])
            assert heading is not None
            next_tree = indices[position + 1] if position + 1 < len(indices) else len(lines)
            end = next_tree
            for index in range(start + 1, next_tree):
                if self._is_section_heading(lines[index]):
                    end = index
                    break

            tree: dict[str, Any] = {
                "name": heading.group("name").strip(),
                "description": "",
                "talents": [],
            }
            description: list[str] = []
            talent: dict[str, Any] | None = None
            prerequisite_lines: list[str] | None = None

            def finish_prerequisites() -> None:
                nonlocal prerequisite_lines
                if talent is not None and prerequisite_lines is not None:
                    talent["prerequisites"] = self._split_values(
                        self._join(prerequisite_lines)
                    )
                prerequisite_lines = None

            for line in lines[start + 1:end]:
                stripped = line.lstrip()
                if stripped and stripped[0] in ClassTraitBullets:
                    finish_prerequisites()
                    name, separator, text = stripped.lstrip(ClassTraitBullets).partition(":")
                    talent = {
                        "name": name.strip(),
                        "description": text.strip() if separator else "",
                        "prerequisites": [],
                    }
                    tree["talents"].append(talent)
                    continue
                prerequisite = self._prerequisites.fullmatch(line)
                if prerequisite and talent is not None:
                    finish_prerequisites()
                    prerequisite_lines = [prerequisite.group(1)]
                elif prerequisite_lines is not None:
                    if line.casefold() in self._canonical_names:
                        finish_prerequisites()
                        break
                    prev_prereq = prerequisite_lines[-1].rstrip()
                    if (
                        prev_prereq.endswith(",")
                        or re.search(r"\b(?:Trained|in)$", prev_prereq, re.IGNORECASE)
                        or "." not in line
                    ):
                        prerequisite_lines.append(line)
                    else:
                        finish_prerequisites()
                        if talent is not None:
                            talent["description"] = self._join(
                                [talent["description"], line]
                            )
                elif talent is not None:
                    if line.casefold() in self._canonical_names:
                        break
                    talent["description"] = self._join([talent["description"], line])
                else:
                    description.append(line)
            finish_prerequisites()
            tree["description"] = self._join(description)
            trees.append(tree)
        return trees

    def _parse_chunk(
        self, lines: list[str], name: str, external_description: str
    ) -> dict[str, Any]:
        record = self._new_class(name)
        progression_end = self._parse_progression(lines, record)

        # Bard prose follows its progression table; other class prose is
        # commonly emitted before the ``The <Class>`` heading.
        internal_description: list[str] = []
        if progression_end:
            index = progression_end
            while index < len(lines) and lines[index].casefold() != name.casefold():
                if self._is_section_heading(lines[index]):
                    break
                internal_description.append(lines[index])
                index += 1
        record["description"] = external_description or self._join(internal_description)

        self._parse_skills(lines, record)
        record["hit_points"] = self._parse_text_section(
            lines, "Hit Points", sentence_end=r"At every level thereafter,.*?\."
        )
        record["mana_points"] = self._parse_text_section(
            lines, "Mana Points", sentence_end=r"At every level thereafter,.*?\."
        )
        record["defence_bonuses"] = self._parse_text_section(lines, "Defence Bonuses")
        record["initiative"] = self._parse_text_section(
            lines, "Initiative", sentence_end=r"\d+d\d+\."
        )
        record["starting_technicks"] = self._parse_list_section(
            lines, "Starting Technicks"
        )
        record["talent_trees"] = self._parse_talent_trees(lines)
        record["bonus_technicks"] = self._parse_list_section(lines, "Bonus Technicks")
        record["starting_gold"] = self._parse_text_section(
            lines, "Starting Gold", sentence_end=r"gold pieces\."
        )
        return record

    def parse(self) -> list[dict[str, Any]]:
        """Return all base classes found in this parser's source text."""

        lines = self._lines(self.text)
        headings = [
            (index, match)
            for index, line in enumerate(lines)
            if (match := self._class_heading.fullmatch(line)) is not None
        ]
        preambles = [
            self._preamble_before_heading(
                lines,
                start,
                self._canonical_names[heading.group("name").casefold()],
            )
            for start, heading in headings
        ]
        classes: list[dict[str, Any]] = []
        for position, (start, heading) in enumerate(headings):
            end = (
                preambles[position + 1][0]
                if position + 1 < len(headings)
                else len(lines)
            )
            name = self._canonical_names[heading.group("name").casefold()]
            description = preambles[position][1]
            classes.append(self._parse_chunk(lines[start:end], name, description))
        return classes
