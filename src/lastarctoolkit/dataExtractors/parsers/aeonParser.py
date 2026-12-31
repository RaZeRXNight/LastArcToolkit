"""Extract Aeon / Primal and Special Summon entries from Last Arc source text."""

from __future__ import annotations

import re
from typing import Any, ClassVar

from lastarctoolkit.dataExtractors.labels.aeon import (
    AeonAffinities,
    AeonFurniture,
    AeonIdolAvailabilities,
)
from lastarctoolkit.dataExtractors.labels.class_ import ClassTraitBullets
from lastarctoolkit.shared.parser import join_lines, split_comma_values


class aeonParser:
    """Parse Aeons (Primals) and Special Summons from Rules Cyclopedia / Atlas & Gazetteer."""

    _entry_heading = re.compile(
        r"^(?P<name>[A-Z][A-Za-z'’ -]{1,30}?)\s*\((?P<title>[^()]{3,50})\)\s*$"
    )
    _art_placeholder = re.compile(
        r"^(?:\([A-Za-z0-9\s'’-]+\s+Art\)|[A-Z][A-Za-z'’ -]+\s+Art)$",
        re.IGNORECASE,
    )
    _chapter_heading = re.compile(r"^Chapter\s+\d+:?$", re.IGNORECASE)
    _furniture: ClassVar[frozenset[str]] = frozenset(
        h.casefold() for h in AeonFurniture
    )
    _affinities: ClassVar[dict[str, str]] = {
        a.casefold(): a for a in AeonAffinities
    }
    _availabilities: ClassVar[dict[str, str]] = {
        a.casefold(): a for a in AeonIdolAvailabilities
    }
    _level_bullet = re.compile(
        r"^At\s+(?P<level>\d+)(?:st|nd|rd|th)\s+level,?\s+(?P<rest>.+)$",
        re.IGNORECASE,
    )
    _damage_token = re.compile(
        r"^\d+d\d+(?:[+-]\d+)?(?:\s*(?:\([A-Za-z]+\)|\(see\s+text\)))?$",
        re.IGNORECASE,
    )
    _ref_defence_token = re.compile(r"^\d+/\d+[*†]{0,2}$")
    _attack_token = re.compile(
        r"^(?:[A-Za-z]+\s+)?[+-]\d+(?:/[+-]?\d+)?[*†]{0,2}(?:\s*\(x\d+\))?$",
        re.IGNORECASE,
    )
    _dr_token = re.compile(r"^(?:-|\d+(?:/[A-Za-z]+)?)$")
    _relic_availability = re.compile(
        r"^Availability:\s*(?P<avail>[A-Za-z]+)\b", re.IGNORECASE
    )

    def __init__(self, text: str) -> None:
        if not isinstance(text, str):
            raise TypeError("text must be a string")
        self.text = text

    @classmethod
    def _clean_line(cls, raw_line: str) -> str:
        return re.sub(
            r"[ \t]+",
            " ",
            raw_line.replace("\xa0", " ").replace("\u2002", " ").replace("\u2003", " "),
        ).strip()

    @classmethod
    def _is_entry_heading(cls, line: str) -> re.Match[str] | None:
        match = cls._entry_heading.fullmatch(line)
        if match is None:
            return None
        title = match.group("title").strip()
        if title.casefold() in {"ultimate", "continued"}:
            return None
        return match

    @classmethod
    def _parse_primals_and_idols_tables(
        cls, pages: list[list[str]]
    ) -> tuple[dict[str, str], dict[str, tuple[str, str]]]:
        """Extract ``affinity`` and ``(idol_name, availability)`` maps from intro tables."""

        affinities: dict[str, str] = {}
        idols: dict[str, tuple[str, str]] = {}

        all_lines = [line for page in pages for line in page]

        # 1. Primals table: Primal | Description | Affinity
        for idx in range(len(all_lines) - 2):
            if (
                all_lines[idx].casefold() == "primal"
                and all_lines[idx + 1].casefold() == "description"
                and all_lines[idx + 2].casefold() == "affinity"
            ):
                cursor = idx + 3
                current_name: str | None = None
                while cursor < len(all_lines):
                    line = all_lines[cursor]
                    low = line.casefold()
                    if low in {"idols", "new idols", "finding idols", "summoning aeons"} or cls._is_entry_heading(line):
                        break
                    if line.startswith("*"):
                        cursor += 1
                        continue
                    if low in cls._affinities:
                        if current_name:
                            affinities[current_name.casefold()] = cls._affinities[low]
                        current_name = None
                    elif current_name is None:
                        cleaned_name = line.rstrip("*†").strip()
                        if cleaned_name and not cleaned_name.isdigit():
                            current_name = cleaned_name
                    cursor += 1

        # 2. Idols table: Idol | Aeon | Availability
        for idx in range(len(all_lines) - 2):
            if (
                all_lines[idx].casefold() == "idol"
                and all_lines[idx + 1].casefold() == "aeon"
                and all_lines[idx + 2].casefold() == "availability"
            ):
                cursor = idx + 3
                while cursor + 2 < len(all_lines):
                    idol_name = all_lines[cursor]
                    aeon_name = all_lines[cursor + 1].rstrip("*†").strip()
                    avail = all_lines[cursor + 2]
                    if avail.casefold() in cls._availabilities:
                        idols[aeon_name.casefold()] = (
                            idol_name,
                            cls._availabilities[avail.casefold()],
                        )
                        cursor += 3
                    else:
                        break

        return affinities, idols

    @classmethod
    def _clean_page(cls, page_text: str) -> list[str]:
        cleaned: list[str] = []
        for raw_line in page_text.splitlines():
            line = cls._clean_line(raw_line)
            if not line:
                continue
            if cls._art_placeholder.fullmatch(line):
                continue
            if cls._chapter_heading.fullmatch(line):
                continue
            if line.casefold() in cls._furniture:
                continue
            cleaned.append(line)
        # Drop trailing standalone page number (e.g. 217..235, 62..78) when it is
        # at the very end of the page and >= 20 (never a stat table level 1..16).
        while cleaned and cleaned[-1].isdigit() and int(cleaned[-1]) >= 20:
            cleaned.pop()
        return cleaned

    @classmethod
    def _stitch_drop_cap(cls, lines: list[str], name: str = "") -> list[str]:
        """Rejoin single uppercase drop-cap letter split onto its own line (e.g. 'S' + 'irius')."""

        if (
            len(lines) >= 2
            and len(lines[0]) == 1
            and lines[0].isupper()
            and lines[1]
            and lines[1][0].islower()
        ):
            # Keep standalone article "A" separated (e.g. "A squelch...") unless
            # it forms the Aeon's own name (e.g. "Altair", "Arcturus", "Alioth").
            if lines[0] == "A" and (
                not name
                or not (lines[0] + lines[1]).casefold().startswith(name.casefold())
            ):
                return [f"{lines[0]} {lines[1]}", *lines[2:]]
            return [lines[0] + lines[1], *lines[2:]]
        return lines

    @classmethod
    def _extract_stat_table(
        cls, lines: list[str], aeon_name: str
    ) -> tuple[list[str], list[dict[str, Any]], list[str]]:
        """Remove stat-table header/body from *lines*, returning ``(prose_lines, rows, table_notes)``."""

        # First strip the left-half table header block if it appears detached from
        # the right-half header (common in 2-column Aeon layouts):
        # ``<Name> / (Summoner|Companion) / Level / HP / MP / Attack / Damage / Ref / Defence``
        cleaned_lines: list[str] = []
        idx = 0
        short_name = re.sub(r"^The\s+", "", aeon_name, flags=re.IGNORECASE).casefold()
        while idx < len(lines):
            low = lines[idx].casefold()
            # Detect detached table header start
            if (
                low in {aeon_name.casefold(), short_name}
                and idx + 4 < len(lines)
                and any(
                    lines[j].casefold() == "hp"
                    for j in range(idx + 1, min(idx + 6, len(lines)))
                )
                and any(
                    lines[j].casefold() == "mp"
                    for j in range(idx + 1, min(idx + 7, len(lines)))
                )
            ):
                # Advance past left-half header tokens up through Ref + Defence / Skills
                cursor = idx + 1
                header_tokens = {
                    "summoner",
                    "companion",
                    "level",
                    "hp",
                    "mp",
                    "attack",
                    "damage",
                    "ref",
                    "defence",
                    "def.",
                }
                while cursor < len(lines) and lines[cursor].casefold() in header_tokens:
                    cursor += 1
                idx = cursor
                continue
            cleaned_lines.append(lines[idx])
            idx += 1

        # Now find the right-half / full table anchor: ``Fort`` + ``Defence/Def.`` + ``Will`` + ``Defence/Def.`` + ``DR`` + ``Skills``
        table_start: int | None = None
        rows_start: int | None = None
        for i in range(len(cleaned_lines) - 3):
            if cleaned_lines[i].casefold() == "fort":
                window = [w.casefold() for w in cleaned_lines[i : i + 9]]
                if "will" in window and "dr" in window and "skills" in window:
                    table_start = i
                    rows_start = i + window.index("skills") + 1
                    break

        if table_start is None or rows_start is None:
            return cleaned_lines, [], []

        prose_before = cleaned_lines[:table_start]
        tail = cleaned_lines[rows_start:]

        # Parse consecutive level rows starting at 1 (Primal) or 2 (Special Summon)
        rows: list[dict[str, Any]] = []
        table_notes: list[str] = []
        prose_after: list[str] = []

        cursor = 0
        expected_level: int | None = None
        if tail and tail[0].isdigit() and int(tail[0]) in (1, 2):
            expected_level = int(tail[0])

        while cursor < len(tail) and expected_level is not None:
            # Skip stray footnote or page number inside the tail before checking next row
            if tail[cursor].startswith("*"):
                table_notes.append(tail[cursor])
                cursor += 1
                continue
            if tail[cursor].isdigit() and int(tail[cursor]) >= 20:
                cursor += 1
                continue
            if tail[cursor] != str(expected_level):
                break

            level_val = expected_level
            cursor += 1
            if cursor + 1 >= len(tail):
                break
            hp = tail[cursor]
            mp = tail[cursor + 1]
            cursor += 2

            # Attack (may wrap `(x2)` onto next line)
            attack = tail[cursor] if cursor < len(tail) else ""
            cursor += 1
            if cursor < len(tail) and re.fullmatch(r"\(x\d+\)", tail[cursor], re.IGNORECASE):
                attack = f"{attack} {tail[cursor]}"
                cursor += 1

            # Damage (may wrap `(S)`, `(B)`, `(P)`, or `(see text)` onto next line)
            damage = tail[cursor] if cursor < len(tail) else ""
            cursor += 1
            if cursor < len(tail) and re.fullmatch(
                r"\((?:[A-Za-z]+|see\s+text)\)", tail[cursor], re.IGNORECASE
            ):
                damage = f"{damage} {tail[cursor]}"
                cursor += 1

            if cursor + 3 >= len(tail):
                break
            ref_def = tail[cursor]
            fort_def = tail[cursor + 1]
            will_def = tail[cursor + 2]
            dr = tail[cursor + 3]
            cursor += 4

            # Skills may span 1..3 lines until the next expected_level, footnote, or prose heading
            skill_parts: list[str] = []
            next_lvl_str = str(level_val + 1)
            while cursor < len(tail):
                cur_line = tail[cursor]
                if cur_line == next_lvl_str:
                    break
                if cur_line.startswith("*"):
                    table_notes.append(cur_line)
                    cursor += 1
                    # Check if a wrapped skill fragment (e.g. ``+24, Unarmed +17``) follows footnote!
                    if cursor < len(tail) and re.match(
                        r"^(?:[+-]\d+|Unarmed\s+[+-]\d+|Spellcraft\s*[+-]\d+)",
                        tail[cursor],
                        re.IGNORECASE,
                    ):
                        skill_parts.append(tail[cursor])
                        cursor += 1
                    continue
                if cur_line.isdigit() and int(cur_line) >= 20:
                    cursor += 1
                    continue
                # Stop collecting skills on the final row if an ability heading starts
                if (
                    skill_parts
                    and not re.search(r"[+-]\d+", cur_line)
                    and not cur_line.startswith("(")
                    and not cur_line.casefold().startswith("perform")
                ):
                    break
                skill_parts.append(cur_line)
                cursor += 1
                # If the last skill token ends with `Unarmed +N`, row is usually complete
                if re.search(r"\bUnarmed\s+[+-]\d+\s*$", cur_line, re.IGNORECASE):
                    break

            skills_text = re.sub(
                r"\s+",
                " ",
                " ".join(skill_parts),
            ).strip()
            # Fix missing space in PDF like ``Spellcraft+17`` -> ``Spellcraft +17``
            skills_text = re.sub(r"([A-Za-z])([+-]\d+)", r"\1 \2", skills_text)

            rows.append(
                {
                    "level": level_val,
                    "hp": hp,
                    "mp": mp,
                    "attack": attack,
                    "damage": damage,
                    "ref": ref_def,
                    "fort": fort_def,
                    "will": will_def,
                    "dr": dr,
                    "skills": skills_text,
                }
            )
            expected_level = level_val + 1

        # Handle Crab King quirk where `Unarmed +24` wrapped after `Shell Shock` prose
        while cursor < len(tail):
            line = tail[cursor]
            if line.startswith("*"):
                table_notes.append(line)
            elif (
                rows
                and re.fullmatch(r"Unarmed\s+[+-]\d+", line, re.IGNORECASE)
                and "unarmed" not in rows[-1]["skills"].casefold()
            ):
                rows[-1]["skills"] = f"{rows[-1]['skills']} {line}".strip()
            elif not (line.isdigit() and int(line) >= 20):
                prose_after.append(line)
            cursor += 1

        # Deduplicate table notes preserving order
        dedup_notes = list(dict.fromkeys(table_notes))
        return [*prose_before, *prose_after], rows, dedup_notes

    @classmethod
    def _parse_spell_bullets(cls, lines: list[str]) -> list[dict[str, Any]]:
        """Parse bulleted ``At Nth level, <Aeon> knows/learns ...`` spell entries."""

        raw_bullets: list[str] = []
        for line in lines:
            stripped = line.lstrip()
            if stripped and stripped[0] in ClassTraitBullets:
                raw_bullets.append(stripped.lstrip(ClassTraitBullets).strip())
            elif raw_bullets:
                raw_bullets[-1] = join_lines([raw_bullets[-1], line])
            else:
                raw_bullets.append(line)

        entries: list[dict[str, Any]] = []
        for text in raw_bullets:
            level = 1
            match = cls._level_bullet.match(text)
            body = text
            if match:
                level = int(match.group("level"))
                body = match.group("rest")
            # Extract spell names following "knows" / "learns"
            spell_names: list[str] = []
            for verb_match in re.finditer(
                r"\b(?:knows|learns)\s+([^.;]+)", body, re.IGNORECASE
            ):
                chunk = verb_match.group(1).strip()
                # Strip trailing clause like ", while the Pythoness knows..."
                chunk = re.split(r",?\s+while\s+", chunk, maxsplit=1, flags=re.IGNORECASE)[0]
                for part in split_comma_values(chunk):
                    for sub in re.split(r"\s+and\s+", part):
                        cleaned = sub.strip(" ,.")
                        if cleaned:
                            spell_names.append(cleaned)
            entries.append(
                {
                    "level": level,
                    "spells": spell_names,
                    "text": text,
                }
            )
        return entries

    @classmethod
    def _parse_technick_bullets(cls, lines: list[str]) -> list[dict[str, Any]]:
        """Parse level-based Technicks lines/bullets for an Aeon."""

        raw_entries: list[str] = []
        for line in lines:
            stripped = line.lstrip()
            if stripped and stripped[0] in ClassTraitBullets:
                raw_entries.append(stripped.lstrip(ClassTraitBullets).strip())
            elif re.match(r"^At\s+\d+(?:st|nd|rd|th)\s+level\b", stripped, re.IGNORECASE):
                raw_entries.append(stripped)
            elif raw_entries:
                raw_entries[-1] = join_lines([raw_entries[-1], line])
            else:
                raw_entries.append(line)

        entries: list[dict[str, Any]] = []
        for text in raw_entries:
            level = 1
            match = cls._level_bullet.match(text)
            body = text
            if match:
                level = int(match.group("level"))
                body = match.group("rest")
            tech_names: list[str] = []
            t_match = re.search(
                r"\b(?:has|gains?)\s+(?:the\s+)?(?P<list>.+?)\s+technicks?\b",
                body,
                re.IGNORECASE,
            )
            if t_match:
                chunk = t_match.group("list").strip()
                for part in split_comma_values(chunk):
                    cleaned_part = re.sub(
                        r"^and\s+", "", part.strip(), flags=re.IGNORECASE
                    ).strip()
                    for sub in re.split(r"\s+and\s+", cleaned_part):
                        sub = sub.strip(" ,.")
                        if sub:
                            tech_names.append(sub)
            entries.append(
                {
                    "level": level,
                    "technicks": tech_names,
                    "text": text,
                }
            )
        return entries

    @classmethod
    def _is_ability_heading(cls, line: str, next_line: str | None) -> bool:
        """Heuristic for standalone ability/section titles inside an Aeon spread."""

        if not line or line.lstrip()[:1] in ClassTraitBullets:
            return False
        if len(line) > 48 or len(line.split()) > 5:
            return False
        if line.endswith((".", ",", ";", ":")) and not line.endswith("!"):
            return False
        if re.match(r"^(?:Note|Availability)\s*:", line, re.IGNORECASE):
            return False
        if line.startswith(("*", "†", "(")):
            return False
        if not line[0].isupper():
            return False
        # Must not be a drop-cap single letter
        if len(line) == 1:
            return False
        # Exclude wrapped sentence fragments that contain lowercase-starting filler
        words = line.split()
        minor_words = {"of", "the", "and", "in", "to", "a", "an", "for", "on", "at"}
        cap_words = sum(
            1
            for idx, w in enumerate(words)
            if w[0].isupper() or w[0] == "(" or (idx > 0 and w.lower() in minor_words)
        )
        if cap_words < len(words):
            return False
        # Next line should look like prose or bulleted content (not another heading)
        if next_line is not None and len(next_line) > 1:
            return True
        return False

    def _parse_entry(
        self,
        name: str,
        title: str,
        category: str,
        raw_lines: list[str],
        affinities: dict[str, str],
        idols: dict[str, tuple[str, str]],
    ) -> dict[str, Any]:
        prose_lines, stat_rows, table_notes = self._extract_stat_table(
            raw_lines, name
        )

        # Strip leading heading line if still present
        if prose_lines and self._is_entry_heading(prose_lines[0]):
            prose_lines = prose_lines[1:]
        prose_lines = self._stitch_drop_cap(prose_lines, name)

        description_lines: list[str] = []
        speed_lines: list[str] = []
        size_lines: list[str] = []
        spell_lines: list[str] = []
        technick_lines: list[str] = []
        abilities: list[dict[str, Any]] = []
        idol_name: str | None = None
        idol_availability: str | None = None
        idol_description_lines: list[str] = []

        # Seed affinity & idol from intro tables for Primals
        name_key = name.casefold()
        affinity = affinities.get(name_key)
        if name_key in idols:
            idol_name, idol_availability = idols[name_key]

        current_section = "description"
        current_ability: dict[str, Any] | None = None

        def finish_ability() -> None:
            nonlocal current_ability
            if current_ability is not None:
                desc = join_lines(current_ability["body"])
                is_ult = bool(current_ability["is_ultimate"]) or (
                    "immediately unsummoned" in desc.casefold()
                )
                abilities.append(
                    {
                        "name": current_ability["name"],
                        "description": desc,
                        "is_ultimate": is_ult,
                    }
                )
            current_ability = None

        for idx, line in enumerate(prose_lines):
            low = line.casefold()
            next_line = prose_lines[idx + 1] if idx + 1 < len(prose_lines) else None

            if low == "speed":
                finish_ability()
                current_section = "speed"
                continue
            if low in {"size", "size and type"}:
                finish_ability()
                current_section = "size"
                continue
            if low in {"spells", "spells known"}:
                finish_ability()
                current_section = "spells"
                continue
            if low == "technicks":
                finish_ability()
                current_section = "technicks"
                continue

            # Detect Special Summon relic sidebar (e.g., ``The Crystal Conch``, ``The Oracle Chain``)
            if (
                category == "special_summon"
                and self._is_ability_heading(line, next_line)
                and any(
                    self._relic_availability.match(prose_lines[j])
                    for j in range(idx + 1, min(idx + 45, len(prose_lines)))
                )
                and not any(
                    self._is_ability_heading(
                        prose_lines[j],
                        prose_lines[j + 1] if j + 1 < len(prose_lines) else None,
                    )
                    for j in range(idx + 1, min(idx + 45, len(prose_lines)))
                    if not self._relic_availability.match(prose_lines[j])
                    and not any(
                        self._relic_availability.match(prose_lines[k])
                        for k in range(idx + 1, j)
                    )
                )
            ):
                finish_ability()
                idol_name = line.strip()
                current_section = "relic"
                continue

            if current_section == "relic":
                avail_match = self._relic_availability.match(line)
                if avail_match:
                    raw_avail = avail_match.group("avail").strip()
                    idol_availability = self._availabilities.get(
                        raw_avail.casefold(), raw_avail
                    )
                    idol_description_lines.append(line)
                    current_section = "post_relic"
                    continue
                idol_description_lines.append(line)
                continue

            if self._is_ability_heading(line, next_line):
                finish_ability()
                is_ult = "(ultimate)" in low
                clean_ab_name = re.sub(
                    r"\s*\(Ultimate\)\s*$", "", line, flags=re.IGNORECASE
                ).strip()
                current_section = "ability"
                current_ability = {
                    "name": clean_ab_name,
                    "body": [],
                    "is_ultimate": is_ult,
                }
                continue

            if current_section == "description":
                description_lines.append(line)
            elif current_section == "speed":
                speed_lines.append(line)
            elif current_section == "size":
                size_lines.append(line)
            elif current_section == "spells":
                spell_lines.append(line)
            elif current_section == "technicks":
                technick_lines.append(line)
            elif current_section == "ability" and current_ability is not None:
                current_ability["body"].append(line)

        finish_ability()

        summon_cost = "5x Summoner Class Level MP"
        if category == "special_summon":
            summon_cost = "Once per day (All-out Action)"
        elif any(
            ab["name"].casefold() == "grand summon" for ab in abilities
        ):
            summon_cost = "5x Summoner Class Level MP + 1 Hero Point"

        return {
            "name": name,
            "title": title,
            "category": category,
            "affinity": affinity,
            "idol_name": idol_name,
            "idol_availability": idol_availability,
            "idol_description": join_lines(idol_description_lines) or None,
            "summon_cost": summon_cost,
            "description": join_lines(description_lines),
            "speed": join_lines(speed_lines),
            "size": join_lines(size_lines),
            "spells": self._parse_spell_bullets(spell_lines),
            "technicks": self._parse_technick_bullets(technick_lines),
            "abilities": abilities,
            "stat_progression": stat_rows,
            "table_notes": table_notes,
        }

    def parse(self) -> list[dict[str, Any]]:
        """Extract all Aeon (Primal) and Special Summon entries from *self.text*."""

        raw_pages = self.text.split("\f") if "\f" in self.text else [self.text]
        cleaned_pages = [self._clean_page(p) for p in raw_pages]
        cleaned_pages = [p for p in cleaned_pages if p]
        if not cleaned_pages:
            return []

        affinities, idols = self._parse_primals_and_idols_tables(cleaned_pages)

        # Group lines into entries anchored at ``Name (Title)`` headings.
        chunks: list[tuple[str, str, str, list[str]]] = []
        current_category = "primal"
        active: tuple[str, str, str] | None = None
        active_lines: list[str] = []

        for page in cleaned_pages:
            for line in page:
                if line.casefold() == "special summons":
                    if active is not None:
                        chunks.append((*active, active_lines))
                        active = None
                        active_lines = []
                    current_category = "special_summon"
                    continue

                heading_match = self._is_entry_heading(line)
                if heading_match is not None:
                    if active is not None:
                        chunks.append((*active, active_lines))
                    active = (
                        re.sub(r"\s+", " ", heading_match.group("name")).strip(),
                        re.sub(r"\s+", " ", heading_match.group("title")).strip(),
                        current_category,
                    )
                    active_lines = [line]
                    continue

                if active is not None:
                    active_lines.append(line)

        if active is not None:
            chunks.append((*active, active_lines))

        results = [
            self._parse_entry(name, title, cat, lines, affinities, idols)
            for name, title, cat, lines in chunks
        ]

        # Propagate shared Special Summon relic (e.g. ``The Oracle Chain`` in Toast's
        # section explicitly summons both Toast and Nyx).
        for entry in results:
            if entry["category"] == "special_summon" and entry["idol_name"] and entry["idol_description"]:
                desc_low = entry["idol_description"].casefold()
                for peer in results:
                    if (
                        peer is not entry
                        and peer["category"] == "special_summon"
                        and not peer["idol_name"]
                        and peer["name"].casefold() in desc_low
                    ):
                        peer["idol_name"] = entry["idol_name"]
                        peer["idol_availability"] = entry["idol_availability"]
                        peer["idol_description"] = entry["idol_description"]

        return results


__all__ = ["aeonParser"]
