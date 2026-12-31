"""Extract advanced-class records from PDF-extracted Last Arc source text."""

from __future__ import annotations

import re
from typing import Any, ClassVar

from lastarctoolkit.dataExtractors.labels.class_ import (
    AdvancedClassExtraSections,
    AdvancedClassNameAliases,
    AdvancedClassSections,
    ClassTraitBullets,
)
from lastarctoolkit.shared.parser import join_lines, split_comma_values


class advancedClassParser:
    """Parse advanced classes from Rules Cyclopedia and Atlas & Gazetteer text.

    Handles both multi-page ``\\f``-delimited input (produced by
    :meth:`~lastarctoolkit.dataExtractors.pdfParserV1.parseAdvancedClasses`)
    and plain concatenated text for unit tests.
    """

    _table_heading = re.compile(r"^The\s+(?P<name>[A-Z][A-Za-z'’ -]{1,35})$")
    _qualify_pattern = re.compile(
        r"^To qualify to become an?\s+(?P<name>[A-Za-z'’ -]+?),\s+a character must",
        re.IGNORECASE,
    )
    _tree_heading = re.compile(r"^(?P<name>[A-Z][A-Za-z'’ -]+?)\s+Talent Tree\s*$")
    _prerequisites = re.compile(r"^Prerequisites?\s*:\s*(.*)$", re.IGNORECASE)
    _art_placeholder = re.compile(r"^\([A-Za-z0-9\s'’-]+\s+Art\)$", re.IGNORECASE)
    _furniture: ClassVar[tuple[re.Pattern[str], ...]] = (
        re.compile(r"^Adv\.?\s+Classes$", re.IGNORECASE),
        re.compile(r"^Advanced\s+Classes$", re.IGNORECASE),
        re.compile(r"^New\s+Advanced\s+Classes$", re.IGNORECASE),
        re.compile(r"^Chapter\s+\d+:?$", re.IGNORECASE),
    )
    _extra_headings: ClassVar[frozenset[str]] = frozenset(
        h.casefold() for h in AdvancedClassExtraSections
    )
    _section_headings: ClassVar[frozenset[str]] = frozenset(
        h.casefold() for h in AdvancedClassSections
    )
    _req_label_pattern = re.compile(
        r"^(?P<label>[A-Z][A-Za-z0-9'’ ()-]{1,40}):\s*(?P<value>.*)$"
    )
    _referenced_tree_pattern = re.compile(
        r"\b(?:the\s+)?(?P<name>[A-Z][A-Za-z'’]+(?:\s+[A-Z][A-Za-z'’]+)?)\s+talent\s+tree\b",
        re.IGNORECASE,
    )
    _level_number_pattern = re.compile(r"^(?:[1-9]|10)$")
    _captains_orders_levels: ClassVar[frozenset[str]] = frozenset(
        {"1", "3", "5", "7", "9"}
    )

    def __init__(self, text: str):
        if not isinstance(text, str):
            raise TypeError("text must be a string")
        self.text = text

    @classmethod
    def _canonical_name(cls, raw_name: str) -> str:
        cleaned = re.sub(r"\s+", " ", raw_name.replace("\xa0", " ")).strip()
        return AdvancedClassNameAliases.get(cleaned.casefold(), cleaned)

    @classmethod
    def _clean_page_lines(cls, text: str) -> list[str]:
        """Normalize lines while stripping PDF furniture and stray page numbers."""

        raw_lines = [
            re.sub(r"[ \t]+", " ", raw.replace("\xa0", " ")).strip()
            for raw in text.splitlines()
        ]
        cleaned: list[str] = []
        in_progression = False
        expected_level: int | None = None
        in_captains_orders = False

        for line in raw_lines:
            if not line:
                continue
            if cls._art_placeholder.fullmatch(line):
                continue
            if any(p.fullmatch(line) for p in cls._furniture):
                continue

            low = line.casefold()
            if low == "class features" and cleaned and cleaned[-1].casefold() == "level":
                in_progression = True
                expected_level = 1
                in_captains_orders = False
            elif low in ("captain's orders", "captain’s orders"):
                in_captains_orders = True
                in_progression = False
                expected_level = None
            elif line.isdigit():
                num = int(line)
                if in_progression and expected_level is not None and num == expected_level:
                    expected_level = num + 1 if num < 10 else None
                    if expected_level is None:
                        in_progression = False
                elif (
                    not in_progression
                    and expected_level is None
                    and in_captains_orders
                    and line in cls._captains_orders_levels
                ):
                    pass
                else:
                    # Standalone page number (e.g., 23, 26, 180) — discard.
                    continue
            elif in_progression and (
                cls._is_section_boundary(line)
                or "." in line
            ):
                in_progression = False
                expected_level = None

            cleaned.append(line)
        return cleaned

    @classmethod
    def _is_extra_heading(cls, line: str) -> bool:
        return line.casefold() in cls._extra_headings

    @classmethod
    def _is_section_boundary(cls, line: str) -> bool:
        low = line.casefold()
        return (
            low in cls._section_headings
            or low in cls._extra_headings
            or cls._tree_heading.fullmatch(line) is not None
        )

    @classmethod
    def _detect_class_name_in_lines(cls, lines: list[str]) -> str | None:
        """Return the canonical Advanced Class name if *lines* begin a class entry."""

        # Prefer "The <Name>" directly followed by "Level" + "Class Features".
        for idx in range(len(lines) - 2):
            match = cls._table_heading.fullmatch(lines[idx])
            if (
                match is not None
                and lines[idx + 1].casefold() == "level"
                and lines[idx + 2].casefold() == "class features"
            ):
                return cls._canonical_name(match.group("name"))

        # Fallback: "To qualify to become a(n) <Name>, a character must..."
        joined = join_lines(lines[:40])
        q_match = re.search(
            r"To qualify to become an?\s+([A-Za-z'’ -]+?),\s+a character must",
            joined,
            re.IGNORECASE,
        )
        if q_match:
            return cls._canonical_name(q_match.group(1).title())
        return None

    @classmethod
    def _split_into_class_chunks(cls, text: str) -> list[tuple[str, list[str]]]:
        """Group lines into ``(class_name, lines)`` chunks."""

        if "\f" in text:
            chunks: list[tuple[str, list[str]]] = []
            current_name: str | None = None
            current_lines: list[str] = []

            for page_text in text.split("\f"):
                page_lines = cls._clean_page_lines(page_text)
                if not page_lines:
                    continue
                detected = cls._detect_class_name_in_lines(page_lines)
                if detected is not None:
                    if current_name is not None:
                        chunks.append((current_name, current_lines))
                    current_name = detected
                    current_lines = list(page_lines)
                elif current_name is not None:
                    current_lines.extend(page_lines)

            if current_name is not None:
                chunks.append((current_name, current_lines))
            return chunks

        # Plain-text mode (no \f separators): split at each class anchor.
        all_lines = cls._clean_page_lines(text)
        anchors: list[tuple[int, str]] = []
        for idx, line in enumerate(all_lines):
            if (
                idx + 2 < len(all_lines)
                and (match := cls._table_heading.fullmatch(line)) is not None
                and all_lines[idx + 1].casefold() == "level"
                and all_lines[idx + 2].casefold() == "class features"
            ):
                name = cls._canonical_name(match.group("name"))
                # Walk back to include the Requirements section and intro prose.
                start = idx
                while start > 0:
                    prev = all_lines[start - 1]
                    if anchors and start - 1 <= anchors[-1][0]:
                        break
                    prev_low = prev.casefold()
                    if prev_low == "requirements":
                        start -= 1
                        # Walk back over the class title + short intro paragraph.
                        while start > 0:
                            before = all_lines[start - 1]
                            if (
                                cls._is_section_boundary(before)
                                or before.lstrip()[:1] in ClassTraitBullets
                                or cls._prerequisites.fullmatch(before) is not None
                            ):
                                break
                            start -= 1
                        break
                    if (
                        cls._is_extra_heading(prev)
                        or prev.lstrip()[:1] in ClassTraitBullets
                        or cls._prerequisites.fullmatch(prev) is not None
                    ):
                        break
                    start -= 1
                anchors.append((start, name))

        chunks = []
        for pos, (start, name) in enumerate(anchors):
            end = anchors[pos + 1][0] if pos + 1 < len(anchors) else len(all_lines)
            chunks.append((name, all_lines[start:end]))
        return chunks

    @classmethod
    def _clean_class_lines_with_progression(cls, lines: list[str]) -> list[str]:
        """Re-filter progression numbers across page breaks (e.g. Magnate 8 -> 9)."""

        # Already cleaned per page, but if a progression table wraps onto page 2
        # (like Magnate levels 9 and 10), standalone 9/10 at the start of page 2
        # were stripped by single-page _clean_page_lines unless we clean across
        # the merged class chunk. See parse() which runs clean on raw chunks!
        return lines

    @classmethod
    def _split_raw_pages_into_chunks(cls, text: str) -> list[tuple[str, str]]:
        """Group raw pages (before number stripping) so multi-page tables stay intact."""

        if "\f" not in text:
            return []

        raw_chunks: list[tuple[str, list[str]]] = []
        current_name: str | None = None
        current_pages: list[str] = []

        for page_text in text.split("\f"):
            probe_lines = cls._clean_page_lines(page_text)
            if not probe_lines:
                continue
            detected = cls._detect_class_name_in_lines(probe_lines)
            if detected is not None:
                if current_name is not None:
                    raw_chunks.append((current_name, current_pages))
                current_name = detected
                current_pages = [page_text]
            elif current_name is not None:
                current_pages.append(page_text)

        if current_name is not None:
            raw_chunks.append((current_name, current_pages))
        return [(name, "\n".join(pages)) for name, pages in raw_chunks]

    @staticmethod
    def _new_advanced_class(name: str) -> dict[str, Any]:
        return {
            "name": name,
            "class_tier": "advanced",
            "description": "",
            "requirements": {
                "min_level": None,
                "trained_skills": [],
                "technicks": [],
                "talents": "",
                "special": [],
                "raw": [],
            },
            "progression": [],
            "class_features": [],
            "class_skills": {"trained": "", "skills": []},
            "hit_points": "",
            "mana_points": "",
            "defence_bonuses": "",
            "initiative": "",
            "starting_technicks": [],
            "available_talent_trees": [],
            "talent_trees": [],
            "bonus_technicks": [],
            "starting_gold": "",
            "extra_sections": [],
        }

    @classmethod
    def _is_table_heading_at(cls, lines: list[str], index: int) -> bool:
        return (
            index + 2 < len(lines)
            and cls._table_heading.fullmatch(lines[index]) is not None
            and lines[index + 1].casefold() == "level"
            and lines[index + 2].casefold() == "class features"
        )

    @classmethod
    def _parse_description(cls, lines: list[str], name: str) -> str:
        """Extract the introductory flavor description before Requirements / table."""

        name_variants = {name.casefold()}
        for alias, canon in AdvancedClassNameAliases.items():
            if canon.casefold() == name.casefold():
                name_variants.add(alias.casefold())

        desc_lines: list[str] = []
        for idx, line in enumerate(lines):
            low = line.casefold()
            if (
                low == "requirements"
                or cls._is_table_heading_at(lines, idx)
                or cls._is_section_boundary(line)
            ):
                break
            if low in name_variants:
                continue
            desc_lines.append(line)
        return join_lines(desc_lines)

    @classmethod
    def _parse_requirements(cls, lines: list[str]) -> dict[str, Any]:
        req: dict[str, Any] = {
            "min_level": None,
            "trained_skills": [],
            "technicks": [],
            "talents": "",
            "special": [],
            "raw": [],
        }
        start_idx = next(
            (i for i, line in enumerate(lines) if line.casefold() == "requirements"),
            None,
        )
        if start_idx is None:
            return req

        end_idx = len(lines)
        for idx in range(start_idx + 1, len(lines)):
            if cls._is_table_heading_at(lines, idx) or cls._is_section_boundary(lines[idx]):
                end_idx = idx
                break

        section_lines = lines[start_idx + 1 : end_idx]
        entries: list[tuple[str, list[str]]] = []
        for line in section_lines:
            match = cls._req_label_pattern.fullmatch(line)
            if match is not None:
                entries.append((match.group("label").strip(), [match.group("value").strip()]))
            elif entries:
                entries[-1][1].append(line)

        for label, value_parts in entries:
            value = join_lines([p for p in value_parts if p]).strip()
            raw_line = f"{label}: {value}" if value else label
            req["raw"].append(raw_line)
            label_low = label.casefold()
            if "minimum character level" in label_low or label_low == "level":
                lvl_match = re.search(r"\d+", value)
                if lvl_match:
                    req["min_level"] = int(lvl_match.group(0))
            elif label_low in ("trained skills", "trained skill", "skills"):
                cleaned_val = value.rstrip(".")
                req["trained_skills"] = [
                    item.rstrip(".").strip()
                    for item in split_comma_values(cleaned_val)
                    if item.rstrip(".").strip()
                ]
            elif label_low in ("technicks", "technick"):
                # Fix known PDF comma typo "Armour, Proficiency (heavy)"
                fixed_val = re.sub(
                    r"\bArmour,\s*Proficiency\b",
                    "Armour Proficiency",
                    value.rstrip("."),
                    flags=re.IGNORECASE,
                )
                req["technicks"] = [
                    re.sub(
                        r"^and\s+(?=either\b)",
                        "",
                        item.rstrip(".").strip(),
                        flags=re.IGNORECASE,
                    ).strip()
                    for item in split_comma_values(fixed_val)
                    if item.rstrip(".").strip()
                ]
                # Capitalize leading "either " after stripping leading "and "
                req["technicks"] = [
                    (t[0].upper() + t[1:]) if t.casefold().startswith("either ") else t
                    for t in req["technicks"]
                ]
            elif label_low in ("talents", "talent"):
                req["talents"] = value
            else:
                req["special"].append({"name": label, "description": value})
        return req

    @classmethod
    def _has_next_level(cls, lines: list[str], start: int, next_level: int) -> bool:
        if next_level > 10:
            return False
        target = str(next_level)
        for index in range(start, len(lines)):
            line = lines[index]
            if line == target:
                return True
            if cls._level_number_pattern.fullmatch(line) or cls._is_section_boundary(line):
                return False
        return False

    @classmethod
    def _parse_progression(cls, lines: list[str]) -> list[dict[str, Any]]:
        start = next(
            (
                idx
                for idx in range(len(lines) - 1)
                if lines[idx].casefold() == "level"
                and lines[idx + 1].casefold() == "class features"
            ),
            None,
        )
        if start is None:
            return []

        progression: list[dict[str, Any]] = []
        index = start + 2
        while index + 1 < len(lines) and cls._level_number_pattern.fullmatch(lines[index]):
            level = int(lines[index])
            feature_lines = [lines[index + 1]]
            index += 2
            has_next = cls._has_next_level(lines, index, level + 1)
            while index < len(lines) and not cls._is_section_boundary(lines[index]):
                if cls._level_number_pattern.fullmatch(lines[index]):
                    break
                if not has_next and not feature_lines[-1].rstrip().endswith(","):
                    # Check if next line is a wrapped continuation of the final feature
                    # (e.g. "Moneybags" / "10,000gp" on Magnate level 10).
                    if not (
                        len(feature_lines[-1].split()) <= 2
                        and re.match(r"^[\d,+]", lines[index])
                    ):
                        break
                feature_lines.append(lines[index])
                index += 1
            raw_features = join_lines(feature_lines)
            # Keep thousands-separated gold amounts intact (e.g., "Moneybags 2,000gp")
            protected = re.sub(r"(\d),(\d{3})", r"\1__COMMA__\2", raw_features)
            features = [
                f.replace("__COMMA__", ",").strip()
                for f in split_comma_values(protected)
                if f.strip()
            ]
            progression.append({"level": level, "features": features})
        return progression

    @classmethod
    def _parse_text_section(cls, lines: list[str], *headings: str) -> str:
        wanted = {h.casefold() for h in headings}
        for idx, line in enumerate(lines):
            if line.casefold() not in wanted:
                continue
            end = len(lines)
            for cursor in range(idx + 1, len(lines)):
                if cls._is_table_heading_at(lines, cursor) or cls._is_section_boundary(lines[cursor]):
                    end = cursor
                    break
            return join_lines(lines[idx + 1 : end])
        return ""

    @classmethod
    def _expected_feature_names(cls, progression: list[dict[str, Any]]) -> set[str]:
        """Derive normalized class feature base names from the 1-10 progression table."""

        ignored = {"talent", "defence bonus", "defence bonuses", "defences bonuses"}
        names: set[str] = set()
        for entry in progression:
            for raw_feat in entry.get("features") or []:
                for part in raw_feat.split("/"):
                    cleaned = part.strip()
                    # Strip trailing tier numbers/bonuses/rates/dice/gp:
                    # e.g. "Arcane Acumen 1", "Dosado +1", "Cursebearer 1/encounter",
                    # "Moneybags 2,000gp", "Mathmagician 1d4", "Hireling II"
                    cleaned = re.sub(
                        r"\s+(?:(?:\+?\d+(?:,\d+)*(?:gp|d\d+|/encounter)?)|(?:I{1,3}|IV|V))$",
                        "",
                        cleaned,
                        flags=re.IGNORECASE,
                    ).strip()
                    if cleaned and cleaned.casefold() not in ignored:
                        names.add(cleaned.casefold())
        # Also handle "Benefic 1/Malefic 1" where split("/") yields "Benefic 1" & "Malefic 1"
        return names

    @classmethod
    def _parse_class_features(
        cls, lines: list[str], progression: list[dict[str, Any]]
    ) -> list[dict[str, str]]:
        """Extract named class feature descriptions from the Class Features section."""

        # Find the prose "Class Features" heading (not the table header after "Level").
        start_idx: int | None = None
        for idx, line in enumerate(lines):
            if line.casefold() != "class features":
                continue
            if idx > 0 and lines[idx - 1].casefold() == "level":
                continue
            start_idx = idx
            break
        if start_idx is None:
            return []

        expected_names = cls._expected_feature_names(progression)
        features: list[dict[str, str]] = []
        current_name: str | None = None
        current_body: list[str] = []

        def flush() -> None:
            nonlocal current_name, current_body
            if current_name is not None:
                features.append(
                    {
                        "name": current_name,
                        "description": join_lines(current_body),
                    }
                )
            current_name = None
            current_body = []

        idx = start_idx + 1
        while idx < len(lines):
            line = lines[idx]
            # Stop at Talents, Extra Sections, or other top-level sections.
            if cls._is_section_boundary(line):
                break
            # Skip an interleaved "The <Class> / Level / Class Features / 1..10" table
            # (occurs in Necromancer where Living Dead precedes the table and Army of Darkness follows it).
            if cls._is_table_heading_at(lines, idx):
                idx += 3
                while idx < len(lines) and not cls._is_section_boundary(lines[idx]):
                    if lines[idx].casefold() in expected_names:
                        break
                    idx += 1
                continue

            if (
                current_name is None
                and re.match(
                    r"^The\s+.+\s+gains?\s+the\s+following\s+class\s+features?",
                    line,
                    re.IGNORECASE,
                )
            ):
                idx += 1
                continue

            if line.casefold() in expected_names:
                flush()
                current_name = line
                idx += 1
                continue

            # Fallback for a feature name slightly differing from table spelling (e.g., typo)
            if (
                current_name is None
                and len(line.split()) <= 4
                and "." not in line
                and not line.endswith(",")
                and line[:1].isupper()
            ):
                current_name = line
                idx += 1
                continue

            if current_name is not None:
                current_body.append(line)
            idx += 1

        flush()
        return features

    @classmethod
    def _parse_talents_section(
        cls, lines: list[str]
    ) -> tuple[list[str], list[dict[str, Any]]]:
        """Extract referenced shared talent trees and class-exclusive talent trees."""

        available_trees: list[str] = []
        talents_idx = next(
            (i for i, line in enumerate(lines) if line.casefold() == "talents"),
            None,
        )
        if talents_idx is not None:
            intro_end = len(lines)
            for cursor in range(talents_idx + 1, len(lines)):
                if cls._tree_heading.fullmatch(lines[cursor]) or cls._is_section_boundary(
                    lines[cursor]
                ):
                    intro_end = cursor
                    break
            intro_text = join_lines(lines[talents_idx + 1 : intro_end])
            seen_refs: set[str] = set()
            for match in cls._referenced_tree_pattern.finditer(intro_text):
                ref_name = match.group("name").strip()
                if ref_name.casefold() in ("following", "a", "the"):
                    continue
                if ref_name.casefold() not in seen_refs:
                    seen_refs.add(ref_name.casefold())
                    available_trees.append(ref_name)

        tree_search_start = talents_idx + 1 if talents_idx is not None else 0
        tree_indices = [
            idx
            for idx in range(tree_search_start, len(lines))
            if cls._tree_heading.fullmatch(lines[idx])
        ]
        trees: list[dict[str, Any]] = []

        for pos, start in enumerate(tree_indices):
            heading = cls._tree_heading.fullmatch(lines[start])
            assert heading is not None
            next_tree = (
                tree_indices[pos + 1] if pos + 1 < len(tree_indices) else len(lines)
            )
            end = next_tree
            for cursor in range(start + 1, next_tree):
                if cls._is_section_boundary(lines[cursor]) or cls._is_table_heading_at(
                    lines, cursor
                ):
                    end = cursor
                    break

            tree: dict[str, Any] = {
                "name": heading.group("name").strip(),
                "description": "",
                "talents": [],
            }
            description: list[str] = []
            talent: dict[str, Any] | None = None
            prereq_lines: list[str] | None = None

            def finish_prerequisites() -> None:
                nonlocal prereq_lines
                if talent is not None and prereq_lines is not None:
                    talent["prerequisites"] = split_comma_values(
                        join_lines(prereq_lines)
                    )
                prereq_lines = None

            for line in lines[start + 1 : end]:
                stripped = line.lstrip()
                if stripped and stripped[0] in ClassTraitBullets:
                    finish_prerequisites()
                    t_name, sep, t_text = stripped.lstrip(ClassTraitBullets).partition(":")
                    talent = {
                        "name": t_name.strip(),
                        "description": t_text.strip() if sep else "",
                        "prerequisites": [],
                    }
                    tree["talents"].append(talent)
                    continue

                prereq = cls._prerequisites.fullmatch(line)
                if prereq and talent is not None:
                    finish_prerequisites()
                    prereq_lines = [prereq.group(1)]
                elif prereq_lines is not None:
                    prev_prereq = prereq_lines[-1].rstrip()
                    if (
                        prev_prereq.endswith(",")
                        or re.search(r"\b(?:Trained|in)$", prev_prereq, re.IGNORECASE)
                        or "." not in line
                    ):
                        prereq_lines.append(line)
                    else:
                        finish_prerequisites()
                        if talent is not None:
                            talent["description"] = join_lines(
                                [talent["description"], line]
                            )
                elif talent is not None:
                    talent["description"] = join_lines([talent["description"], line])
                else:
                    description.append(line)

            finish_prerequisites()
            tree["description"] = join_lines(description)
            trees.append(tree)

        return available_trees, trees

    @classmethod
    def _parse_extra_sections(cls, lines: list[str]) -> list[dict[str, str]]:
        """Capture sidebars and reference tables (e.g. Captain's Orders, Knight Brigades)."""

        sections: list[dict[str, str]] = []
        for idx, line in enumerate(lines):
            if not cls._is_extra_heading(line):
                continue
            end = len(lines)
            for cursor in range(idx + 1, len(lines)):
                if cls._is_section_boundary(lines[cursor]) or cls._is_table_heading_at(
                    lines, cursor
                ):
                    end = cursor
                    break
            body = join_lines(lines[idx + 1 : end])
            if body:
                sections.append(
                    {
                        "title": line.replace("’", "'"),
                        "content": body,
                    }
                )
        return sections

    def _parse_chunk(self, name: str, lines: list[str]) -> dict[str, Any]:
        record = self._new_advanced_class(name)
        record["description"] = self._parse_description(lines, name)
        record["requirements"] = self._parse_requirements(lines)
        record["progression"] = self._parse_progression(lines)
        record["hit_points"] = self._parse_text_section(lines, "Hit Points")
        record["mana_points"] = self._parse_text_section(lines, "Mana Points")
        record["defence_bonuses"] = self._parse_text_section(
            lines, "Defence Bonuses", "Defences Bonuses"
        )
        record["class_features"] = self._parse_class_features(
            lines, record["progression"]
        )
        available_trees, trees = self._parse_talents_section(lines)
        record["available_talent_trees"] = available_trees
        record["talent_trees"] = trees
        record["extra_sections"] = self._parse_extra_sections(lines)
        return record

    def parse(self) -> list[dict[str, Any]]:
        """Return all advanced classes found in this parser's source text."""

        if "\f" in self.text:
            raw_chunks = self._split_raw_pages_into_chunks(self.text)
            return [
                self._parse_chunk(name, self._clean_page_lines(raw_text))
                for name, raw_text in raw_chunks
            ]

        chunks = self._split_into_class_chunks(self.text)
        return [self._parse_chunk(name, lines) for name, lines in chunks]
