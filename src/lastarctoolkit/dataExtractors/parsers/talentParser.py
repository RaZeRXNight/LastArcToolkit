"""Extract standalone supplemental talent trees (e.g. Atlas & Gazetteer)."""

from __future__ import annotations

import re
from typing import Any, ClassVar

from lastarctoolkit.dataExtractors.labels.class_ import ClassTraitBullets
from lastarctoolkit.dataExtractors.labels.talent import (
    SupplementalTalentFurniture,
    SupplementalTalentStopHeadings,
)
from lastarctoolkit.shared.parser import join_lines, split_comma_values


class talentParser:
    """Parse supplemental talent trees introduced by ``New <Class> Talents`` headings.

    Unlike :class:`classParser` and :class:`advancedClassParser`, this parser
    only extracts supplemental talent trees that expand existing classes from
    another source book (such as *Atlas & Gazetteer* Chapters 2 and 3), so
    running it against a core rulebook with full class entries returns ``[]``
    without duplicating class-embedded trees.
    """

    _new_talents_heading = re.compile(
        r"^New\s+(?P<target_class>[A-Z][A-Za-z'’ -]+?)\s+Talents\s*$"
    )
    _tree_heading = re.compile(
        r"^(?P<name>[A-Z][A-Za-z'’ -]+?)\s+Talent Tree\s*$"
    )
    _lead_sentence = re.compile(
        r"^The\s+following\s+talent\s+trees?\s+(?:is|are)\s+intended\s+for\s+use\s+by\s+the\s+"
        r"(?P<target_class>[A-Za-z'’ -]+?)\s+(?P<tier>advanced\s+)?class\.?$",
        re.IGNORECASE,
    )
    _prerequisites = re.compile(r"^Prerequisites?\s*:\s*(.*)$", re.IGNORECASE)
    _art_placeholder = re.compile(
        r"^\([A-Za-z0-9\s'’-]+\s+Art\)$", re.IGNORECASE
    )
    _chapter_heading = re.compile(r"^Chapter\s+\d+:?$", re.IGNORECASE)
    _stop_headings: ClassVar[frozenset[str]] = frozenset(
        h.casefold() for h in SupplementalTalentStopHeadings
    )
    _furniture: ClassVar[frozenset[str]] = frozenset(
        h.casefold() for h in SupplementalTalentFurniture
    )

    def __init__(self, text: str, *, default_class_tier: str = "base") -> None:
        if not isinstance(text, str):
            raise TypeError("text must be a string")
        self.text = text
        normalized_tier = str(default_class_tier or "base").strip().lower()
        self.default_class_tier = (
            normalized_tier
            if normalized_tier in {"base", "advanced", "general"}
            else "base"
        )

    @classmethod
    def _clean_lines(cls, text: str) -> list[str]:
        """Normalize whitespace and drop PDF furniture, art tags, and page numbers."""

        cleaned: list[str] = []
        for raw_page in text.split("\f"):
            for raw_line in raw_page.splitlines():
                line = re.sub(
                    r"[ \t]+",
                    " ",
                    raw_line.replace("\xa0", " ").replace("\u2002", " "),
                ).strip()
                if not line:
                    continue
                if line.isdigit():
                    continue
                if cls._art_placeholder.fullmatch(line):
                    continue
                if cls._chapter_heading.fullmatch(line):
                    continue
                if line.casefold() in cls._furniture:
                    continue
                cleaned.append(line)
        return cleaned

    def parse(self) -> list[dict[str, Any]]:
        """Extract all supplemental talent trees from *self.text*."""

        lines = self._clean_lines(self.text)
        trees: list[dict[str, Any]] = []

        active_target_class: str | None = None
        active_tier: str = self.default_class_tier
        lead_buffer: list[str] = []
        current_tree: dict[str, Any] | None = None
        tree_description: list[str] = []
        current_talent: dict[str, Any] | None = None
        prereq_lines: list[str] | None = None

        def finish_prerequisites() -> None:
            nonlocal prereq_lines
            if current_talent is not None and prereq_lines is not None:
                current_talent["prerequisites"] = split_comma_values(
                    join_lines(prereq_lines)
                )
            prereq_lines = None

        def finish_tree() -> None:
            nonlocal current_tree, tree_description, current_talent
            finish_prerequisites()
            if current_tree is not None:
                current_tree["description"] = join_lines(tree_description)
                trees.append(current_tree)
            current_tree = None
            tree_description = []
            current_talent = None

        def resolve_lead_tier() -> None:
            nonlocal active_target_class, active_tier, lead_buffer
            if not lead_buffer:
                return
            lead_text = join_lines(lead_buffer)
            lead_match = self._lead_sentence.fullmatch(lead_text)
            if lead_match is not None:
                lead_class = re.sub(
                    r"\s+", " ", lead_match.group("target_class")
                ).strip()
                if lead_class and not active_target_class:
                    active_target_class = lead_class
                active_tier = (
                    "advanced" if lead_match.group("tier") else "base"
                )
            elif "advanced class" in lead_text.casefold():
                active_tier = "advanced"
            lead_buffer = []

        for line in lines:
            low = line.casefold()
            if low in self._stop_headings:
                finish_tree()
                active_target_class = None
                lead_buffer = []
                continue

            new_match = self._new_talents_heading.fullmatch(line)
            if new_match is not None:
                finish_tree()
                active_target_class = re.sub(
                    r"\s+", " ", new_match.group("target_class")
                ).strip()
                active_tier = self.default_class_tier
                lead_buffer = []
                continue

            if active_target_class is None:
                continue

            tree_match = self._tree_heading.fullmatch(line)
            if tree_match is not None:
                resolve_lead_tier()
                finish_tree()
                current_tree = {
                    "name": re.sub(r"\s+", " ", tree_match.group("name")).strip(),
                    "target_class": active_target_class,
                    "target_class_tier": active_tier,
                    "description": "",
                    "talents": [],
                }
                continue

            if current_tree is None:
                lead_buffer.append(line)
                continue

            stripped = line.lstrip()
            if stripped and stripped[0] in ClassTraitBullets:
                finish_prerequisites()
                t_name, sep, t_text = stripped.lstrip(ClassTraitBullets).partition(
                    ":"
                )
                current_talent = {
                    "name": t_name.strip(),
                    "description": t_text.strip() if sep else "",
                    "prerequisites": [],
                }
                current_tree["talents"].append(current_talent)
                continue

            prereq_match = self._prerequisites.fullmatch(line)
            if prereq_match is not None and current_talent is not None:
                finish_prerequisites()
                prereq_lines = [prereq_match.group(1).strip()]
                continue

            if prereq_lines is not None:
                prev_prereq = prereq_lines[-1].rstrip()
                if (
                    prev_prereq.endswith(",")
                    or re.search(r"\b(?:Trained|in)$", prev_prereq, re.IGNORECASE)
                    or "." not in line
                ):
                    prereq_lines.append(line)
                else:
                    finish_prerequisites()
                    if current_talent is not None:
                        current_talent["description"] = join_lines(
                            [current_talent["description"], line]
                        )
            elif current_talent is not None:
                current_talent["description"] = join_lines(
                    [current_talent["description"], line]
                )
            else:
                tree_description.append(line)

        finish_tree()
        return trees


__all__ = ["talentParser"]
