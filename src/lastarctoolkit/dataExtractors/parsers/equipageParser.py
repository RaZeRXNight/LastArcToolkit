"""Extract equipage records from PDF-extracted Last Arc source text."""

from __future__ import annotations

import re
from typing import Any, ClassVar

from lastarctoolkit.dataExtractors.labels.equipage import (
    EquipageAvailabilities,
    EquipageCraftingSkills,
    EquipagePoisonTypes,
    EquipageProseAliases,
    EquipageSizes,
    EquipageTables,
    EquipageTraitBullets,
)
from lastarctoolkit.shared.parser import clean_lines, join_lines


class equipageParser:
    """Parse the equipment tables and item descriptions in ``Chapter 7: Equipage``.

    The source PDF places item tables alongside two-column item descriptions,
    so prose descriptions can appear before, after, or split across a table.
    Tables are parsed first to establish the canonical item list and statistics,
    and the remaining prose blocks are then matched back to their items.
    """

    _table_heading = re.compile(
        rf"^(?P<table_key>{'|'.join(map(re.escape, EquipageTables))})"
        r"(?:\s*\((?:Continued|(?P<penalty>-\d+)(?:-\d+)?)\))?$",
        re.IGNORECASE,
    )
    _cost_value = re.compile(r"^\d[\d,]*$")
    _bonus_value = re.compile(r"^(?:-|\+\d+)$")
    _damage_value = re.compile(r"^\d+d\d+(?:[+-]\d+)?$")
    _attack_roll = re.compile(r"^d20\+\d+$", re.IGNORECASE)
    _gather_value = re.compile(r"^(?:-|(?:DC\s*)?\d+)$", re.IGNORECASE)
    _crafting_line = re.compile(
        rf"^(?P<skill>{'|'.join(map(re.escape, EquipageCraftingSkills))})\s*:\s*(?P<value>.*)$",
        re.IGNORECASE,
    )
    _cursed_line = re.compile(r"^Cursed Item\s*:\s*(?P<value>.*)$", re.IGNORECASE)
    _furniture: ClassVar[tuple[re.Pattern[str], ...]] = (
        re.compile(r"^Chapter \d+:?$", re.IGNORECASE),
        re.compile(r"^Equipage$", re.IGNORECASE),
        re.compile(r"^Continued\)$", re.IGNORECASE),
    )
    _availabilities: ClassVar[dict[str, str]] = {
        value.casefold(): value for value in EquipageAvailabilities
    }
    _sizes: ClassVar[dict[str, str]] = {
        value.casefold(): value for value in EquipageSizes
    }
    _poison_types: ClassVar[dict[str, str]] = {
        value.casefold(): value for value in EquipagePoisonTypes
    }

    def __init__(self, text: str):
        if not isinstance(text, str):
            raise TypeError("text must be a string")
        self.text = text

    @classmethod
    def _is_availability(cls, line: str) -> bool:
        return line.rstrip("*").casefold() in cls._availabilities

    @classmethod
    def _normalise_availability(cls, line: str) -> tuple[str, bool]:
        starred = line.endswith("*")
        canonical = cls._availabilities[line.rstrip("*").casefold()]
        return canonical, starred

    @classmethod
    def _is_size(cls, line: str) -> bool:
        return line.casefold() in cls._sizes

    @classmethod
    def _match_table_start(
        cls, lines: list[str], index: int
    ) -> tuple[str, str, str | None, int] | None:
        """Return ``(category, schema, penalty, row_start_index)`` if *index* starts a table."""

        match = cls._table_heading.fullmatch(lines[index])
        if match is None:
            return None

        table_key = match.group("table_key").upper()
        category, schema = EquipageTables[table_key]
        penalty = match.group("penalty")

        cursor = index + 1
        while cursor < len(lines):
            repeat = cls._table_heading.fullmatch(lines[cursor])
            if repeat is not None and repeat.group("table_key").upper() == table_key:
                if repeat.group("penalty"):
                    penalty = repeat.group("penalty")
                cursor += 1
                continue
            if lines[cursor].upper().startswith(f"{table_key} (CONTINUED"):
                cursor += 1
                continue
            break

        if cursor >= len(lines) or lines[cursor].casefold() != "name":
            return None

        end_header = "craft" if schema == "resource" else "availability"
        for header_end in range(cursor + 1, min(cursor + 12, len(lines))):
            if lines[header_end].casefold() == end_header:
                return category, schema, penalty, header_end + 1
        return None

    @classmethod
    def _read_name_before_cost(
        cls, lines: list[str], index: int
    ) -> tuple[str, str, int] | None:
        """Read a 1- or 2-line item name followed by a cost cell."""

        if index + 1 < len(lines) and not cls._cost_value.fullmatch(lines[index]):
            if cls._cost_value.fullmatch(lines[index + 1]):
                return lines[index], lines[index + 1], index + 2
            if (
                index + 2 < len(lines)
                and not cls._cost_value.fullmatch(lines[index + 1])
                and cls._cost_value.fullmatch(lines[index + 2])
                and cls._table_heading.fullmatch(lines[index]) is None
                and cls._table_heading.fullmatch(lines[index + 1]) is None
                and not lines[index].startswith("*")
            ):
                name = join_lines([lines[index], lines[index + 1]])
                return name, lines[index + 2], index + 3
        return None

    @classmethod
    def _split_effect_and_crafting(
        cls, effect_lines: list[str]
    ) -> tuple[str, str | None]:
        """Separate inline ``Smithing:``/``Alchemy:`` lines from effect prose."""

        description_lines: list[str] = []
        crafting_lines: list[str] = []
        in_crafting = False
        for line in effect_lines:
            if not in_crafting and cls._crafting_line.match(line):
                in_crafting = True
            if in_crafting:
                crafting_lines.append(line)
            else:
                description_lines.append(line)
        crafting = join_lines(crafting_lines) if crafting_lines else None
        return join_lines(description_lines), crafting

    @classmethod
    def _parse_table_rows(
        cls,
        lines: list[str],
        start: int,
        category: str,
        schema: str,
        penalty: str | None,
    ) -> tuple[list[dict[str, Any]], int]:
        items: list[dict[str, Any]] = []
        starred_items: list[dict[str, Any]] = []
        index = start

        while index < len(lines):
            if lines[index].startswith("*"):
                note_lines = [lines[index].lstrip("*").strip()]
                index += 1
                while (
                    index < len(lines)
                    and not note_lines[-1].endswith(".")
                    and cls._match_table_start(lines, index) is None
                    and cls._read_name_before_cost(lines, index) is None
                ):
                    note_lines.append(lines[index])
                    index += 1
                note = join_lines(note_lines)
                for item in starred_items:
                    item["note"] = note
                starred_items.clear()
                continue

            if cls._match_table_start(lines, index) is not None:
                break

            if schema == "weapon":
                parsed = cls._read_name_before_cost(lines, index)
                if parsed is None:
                    break
                name, cost, cursor = parsed
                if (
                    cursor + 1 >= len(lines)
                    or not cls._bonus_value.fullmatch(lines[cursor])
                ):
                    break
                atk_bonus = lines[cursor]
                cursor += 1
                if cursor < len(lines) and cls._damage_value.fullmatch(lines[cursor]):
                    damage = lines[cursor]
                    cursor += 1
                else:
                    damage = "-"
                type_lines: list[str] = []
                while cursor < len(lines) and not cls._is_size(lines[cursor]):
                    if len(type_lines) >= 2:
                        break
                    type_lines.append(lines[cursor])
                    cursor += 1
                if (
                    not type_lines
                    or cursor + 1 >= len(lines)
                    or not cls._is_size(lines[cursor])
                    or not cls._is_availability(lines[cursor + 1])
                ):
                    break
                size = cls._sizes[lines[cursor].casefold()]
                availability, _ = cls._normalise_availability(lines[cursor + 1])
                items.append(
                    {
                        "name": name,
                        "category": category,
                        "cost": cost,
                        "attack_bonus": atk_bonus,
                        "damage": damage,
                        "damage_type": join_lines(type_lines),
                        "size": size,
                        "availability": availability,
                        "description": "",
                        "crafting": None,
                    }
                )
                index = cursor + 2

            elif schema == "tome":
                parsed = cls._read_name_before_cost(lines, index)
                if parsed is None:
                    break
                name, cost, cursor = parsed
                field_lines: list[str] = []
                while cursor < len(lines) and not cls._is_size(lines[cursor]):
                    if len(field_lines) >= 2:
                        break
                    field_lines.append(lines[cursor])
                    cursor += 1
                if (
                    not field_lines
                    or cursor + 1 >= len(lines)
                    or not cls._is_size(lines[cursor])
                    or not cls._is_availability(lines[cursor + 1])
                ):
                    break
                size = cls._sizes[lines[cursor].casefold()]
                availability, _ = cls._normalise_availability(lines[cursor + 1])
                items.append(
                    {
                        "name": name,
                        "category": category,
                        "cost": cost,
                        "fields_of_study": join_lines(field_lines),
                        "size": size,
                        "availability": availability,
                        "description": "",
                        "crafting": None,
                    }
                )
                index = cursor + 2

            elif schema == "crossbow":
                parsed = cls._read_name_before_cost(lines, index)
                if parsed is None:
                    break
                name, cost, cursor = parsed
                if (
                    cursor + 5 >= len(lines)
                    or not cls._bonus_value.fullmatch(lines[cursor])
                    or not cls._damage_value.fullmatch(lines[cursor + 1])
                    or not lines[cursor + 3].isdigit()
                    or not cls._is_size(lines[cursor + 4])
                    or not cls._is_availability(lines[cursor + 5])
                ):
                    break
                availability, _ = cls._normalise_availability(lines[cursor + 5])
                items.append(
                    {
                        "name": name,
                        "category": category,
                        "cost": cost,
                        "attack_bonus": lines[cursor],
                        "damage": lines[cursor + 1],
                        "damage_type": lines[cursor + 2],
                        "capacity": lines[cursor + 3],
                        "size": cls._sizes[lines[cursor + 4].casefold()],
                        "availability": availability,
                        "description": "",
                        "crafting": None,
                    }
                )
                index = cursor + 6

            elif schema == "shield":
                parsed = cls._read_name_before_cost(lines, index)
                if parsed is None:
                    break
                name, cost, cursor = parsed
                if (
                    cursor + 2 >= len(lines)
                    or not cls._bonus_value.fullmatch(lines[cursor])
                    or not cls._is_size(lines[cursor + 1])
                    or not cls._is_availability(lines[cursor + 2])
                ):
                    break
                availability, _ = cls._normalise_availability(lines[cursor + 2])
                items.append(
                    {
                        "name": name,
                        "category": category,
                        "cost": cost,
                        "attack_bonus": lines[cursor],
                        "size": cls._sizes[lines[cursor + 1].casefold()],
                        "availability": availability,
                        "description": "",
                        "crafting": None,
                    }
                )
                index = cursor + 3

            elif schema == "armour":
                parsed = cls._read_name_before_cost(lines, index)
                if parsed is None:
                    break
                name, cost, cursor = parsed
                if (
                    cursor + 3 >= len(lines)
                    or not lines[cursor].isdigit()
                    or not lines[cursor + 1].isdigit()
                    or not cls._bonus_value.fullmatch(lines[cursor + 2])
                    or not cls._is_availability(lines[cursor + 3])
                ):
                    break
                availability, _ = cls._normalise_availability(lines[cursor + 3])
                record: dict[str, Any] = {
                    "name": name,
                    "category": category,
                    "cost": cost,
                    "reflex_bonus": lines[cursor],
                    "damage_reduction": lines[cursor + 1],
                    "max_agility_bonus": lines[cursor + 2],
                    "availability": availability,
                    "description": "",
                    "crafting": None,
                }
                if penalty is not None:
                    record["armour_check_penalty"] = penalty
                items.append(record)
                index = cursor + 4

            elif schema == "mystic_armour":
                parsed = cls._read_name_before_cost(lines, index)
                if parsed is None:
                    break
                name, cost, cursor = parsed
                if (
                    cursor + 1 >= len(lines)
                    or not lines[cursor].isdigit()
                    or not cls._is_availability(lines[cursor + 1])
                ):
                    break
                availability, _ = cls._normalise_availability(lines[cursor + 1])
                record = {
                    "name": name,
                    "category": category,
                    "cost": cost,
                    "damage_reduction": lines[cursor],
                    "availability": availability,
                    "description": "",
                    "crafting": None,
                }
                if penalty is not None:
                    record["armour_check_penalty"] = penalty
                items.append(record)
                index = cursor + 2

            elif schema == "instrument":
                parsed = cls._read_name_before_cost(lines, index)
                if parsed is None:
                    break
                name, cost, cursor = parsed
                if (
                    cursor + 1 >= len(lines)
                    or not cls._bonus_value.fullmatch(lines[cursor])
                    or not cls._is_availability(lines[cursor + 1])
                ):
                    break
                availability, _ = cls._normalise_availability(lines[cursor + 1])
                items.append(
                    {
                        "name": name,
                        "category": category,
                        "cost": cost,
                        "performance_bonus": lines[cursor],
                        "availability": availability,
                        "description": "",
                        "crafting": None,
                    }
                )
                index = cursor + 2

            elif schema == "accessory":
                parsed = cls._read_name_before_cost(lines, index)
                if parsed is None:
                    break
                name, cost, cursor = parsed
                if cursor + 1 >= len(lines) or not cls._is_availability(
                    lines[cursor + 1]
                ):
                    break
                slot = lines[cursor]
                slot_starred = slot.endswith("*")
                availability, avail_starred = cls._normalise_availability(
                    lines[cursor + 1]
                )
                record = {
                    "name": name.rstrip("*").strip(),
                    "category": category,
                    "cost": cost,
                    "slot": slot.rstrip("*").strip(),
                    "availability": availability,
                    "description": "",
                    "crafting": None,
                }
                if slot_starred or avail_starred or name.endswith("*"):
                    starred_items.append(record)
                items.append(record)
                index = cursor + 2

            elif schema == "effect":
                parsed = cls._read_name_before_cost(lines, index)
                if parsed is None:
                    break
                name, cost, cursor = parsed
                effect_lines: list[str] = []
                while cursor < len(lines) and not cls._is_availability(lines[cursor]):
                    if len(effect_lines) > 8:
                        break
                    effect_lines.append(lines[cursor])
                    cursor += 1
                if not effect_lines or cursor >= len(lines) or not cls._is_availability(
                    lines[cursor]
                ):
                    break
                effect, crafting = cls._split_effect_and_crafting(effect_lines)
                availability, avail_starred = cls._normalise_availability(lines[cursor])
                name_starred = name.endswith("*")
                record = {
                    "name": name.rstrip("*").strip(),
                    "category": category,
                    "cost": cost,
                    "effect": effect,
                    "description": effect,
                    "availability": availability,
                    "crafting": crafting,
                }
                if name_starred or avail_starred:
                    starred_items.append(record)
                items.append(record)
                index = cursor + 1

            elif schema == "poison":
                # Name (1-2 lines), Type (1-2 lines), Cost, Attack, Effect (1+ lines), Availability
                cursor = index
                name_lines: list[str] = []
                poison_type: str | None = None
                while cursor < len(lines) and len(name_lines) < 2:
                    candidate = lines[cursor]
                    if candidate.casefold() in cls._poison_types:
                        poison_type = cls._poison_types[candidate.casefold()]
                        cursor += 1
                        break
                    if (
                         candidate.endswith("/")
                        and cursor + 1 < len(lines)
                        and f"{candidate}{lines[cursor + 1]}".casefold()
                        in cls._poison_types
                    ):
                        combined = f"{candidate}{lines[cursor + 1]}"
                        poison_type = cls._poison_types[combined.casefold()]
                        cursor += 2
                        break
                    name_lines.append(candidate)
                    cursor += 1
                else:
                    if cursor < len(lines):
                        candidate = lines[cursor]
                        if candidate.casefold() in cls._poison_types:
                            poison_type = cls._poison_types[candidate.casefold()]
                            cursor += 1
                        elif (
                            candidate.endswith("/")
                            and cursor + 1 < len(lines)
                            and f"{candidate}{lines[cursor + 1]}".casefold()
                            in cls._poison_types
                        ):
                            combined = f"{candidate}{lines[cursor + 1]}"
                            poison_type = cls._poison_types[combined.casefold()]
                            cursor += 2

                if (
                    not name_lines
                    or poison_type is None
                    or cursor + 2 >= len(lines)
                    or not cls._cost_value.fullmatch(lines[cursor])
                    or not cls._attack_roll.fullmatch(lines[cursor + 1])
                ):
                    break
                cost = lines[cursor]
                attack = lines[cursor + 1]
                cursor += 2
                effect_lines = []
                while cursor < len(lines) and not cls._is_availability(lines[cursor]):
                    if len(effect_lines) > 6:
                        break
                    effect_lines.append(lines[cursor])
                    cursor += 1
                if not effect_lines or cursor >= len(lines) or not cls._is_availability(
                    lines[cursor]
                ):
                    break
                availability, _ = cls._normalise_availability(lines[cursor])
                items.append(
                    {
                        "name": join_lines(name_lines),
                        "category": category,
                        "type": poison_type,
                        "cost": cost,
                        "attack": attack,
                        "effect": join_lines(effect_lines),
                        "availability": availability,
                        "description": "",
                        "crafting": None,
                    }
                )
                index = cursor + 1

            elif schema == "simple":
                parsed = cls._read_name_before_cost(lines, index)
                if parsed is None:
                    break
                name, cost, cursor = parsed
                if cursor >= len(lines) or not cls._is_availability(lines[cursor]):
                    break
                availability, avail_starred = cls._normalise_availability(lines[cursor])
                name_starred = name.endswith("*")
                record = {
                    "name": name.rstrip("*").strip(),
                    "category": category,
                    "cost": cost,
                    "availability": availability,
                    "description": "",
                    "crafting": None,
                }
                if name_starred or avail_starred:
                    starred_items.append(record)
                items.append(record)
                index = cursor + 1

            elif schema == "mount":
                parsed = cls._read_name_before_cost(lines, index)
                if parsed is None:
                    break
                name, cost, cursor = parsed
                if (
                    cursor + 1 >= len(lines)
                    or not cls._is_size(lines[cursor])
                    or not cls._is_availability(lines[cursor + 1])
                ):
                    break
                availability, _ = cls._normalise_availability(lines[cursor + 1])
                items.append(
                    {
                        "name": name,
                        "category": category,
                        "cost": cost,
                        "size": cls._sizes[lines[cursor].casefold()],
                        "availability": availability,
                    }
                )
                index = cursor + 2

            elif schema == "resource":
                parsed = cls._read_name_before_cost(lines, index)
                if parsed is None:
                    break
                name, cost, cursor = parsed
                if cursor + 1 >= len(lines) or not cls._gather_value.fullmatch(
                    lines[cursor]
                ):
                    break
                gather = lines[cursor]
                cursor += 1
                if lines[cursor] == "-":
                    craft: str | None = "-"
                    cursor += 1
                elif cls._crafting_line.match(lines[cursor]):
                    craft, cursor = cls._consume_crafting_line(lines, cursor)
                else:
                    break
                items.append(
                    {
                        "name": name,
                        "category": category,
                        "cost": cost,
                        "gather": gather,
                        "craft": craft,
                    }
                )
                index = cursor

            else:
                break

        return items, index

    @classmethod
    def _consume_crafting_line(
        cls, lines: list[str], index: int
    ) -> tuple[str, int]:
        """Read a ``Smithing:``/``Alchemy:`` line and any wrapped material list."""

        craft_lines = [lines[index]]
        cursor = index + 1
        while cursor < len(lines):
            joined = join_lines(craft_lines)
            if "(" in joined and ")" not in joined:
                craft_lines.append(lines[cursor])
                cursor += 1
                continue
            if joined.upper().endswith("DC"):
                craft_lines.append(lines[cursor])
                cursor += 1
                continue
            if re.search(r"\bDC\s*\d+\s*$", joined) and lines[cursor].startswith("("):
                craft_lines.append(lines[cursor])
                cursor += 1
                continue
            break
        return join_lines(craft_lines), cursor

    @classmethod
    def _apply_prose_to_item(
        cls,
        item: dict[str, Any],
        body_lines: list[str],
        crafting: str | None = None,
        bulk: str | None = None,
    ) -> None:
        description_lines: list[str] = []
        cursed_lines: list[str] = []
        in_cursed = False
        for line in body_lines:
            cursed_match = cls._cursed_line.match(line)
            if cursed_match:
                in_cursed = True
                cursed_lines.append(cursed_match.group("value").strip())
            elif in_cursed:
                cursed_lines.append(line)
            else:
                description_lines.append(line)

        description = join_lines(description_lines)
        if item.get("description"):
            item["description"] = join_lines([item["description"], description])
        else:
            item["description"] = description

        if cursed_lines:
            cursed_text = join_lines(cursed_lines)
            if item.get("cursed_item"):
                item["cursed_item"] = join_lines([item["cursed_item"], cursed_text])
            else:
                item["cursed_item"] = cursed_text

        if crafting is not None:
            item["crafting"] = crafting
        if bulk is not None:
            item["bulk"] = bulk

    @staticmethod
    def _normalise_item_key(value: str) -> str:
        return value.replace("’", "'").rstrip("*").strip().casefold()

    def _attach_prose(
        self, lines: list[str], table_spans: list[tuple[int, int]], items: list[dict[str, Any]]
    ) -> None:
        by_name: dict[str, dict[str, Any]] = {}
        for item in items:
            by_name[self._normalise_item_key(item["name"])] = item
        for alias, target in EquipageProseAliases.items():
            target_key = self._normalise_item_key(target)
            if target_key in by_name:
                by_name[self._normalise_item_key(alias)] = by_name[target_key]

        in_table = [False] * len(lines)
        for start, end in table_spans:
            for idx in range(start, min(end, len(lines))):
                in_table[idx] = True

        current_item: dict[str, Any] | None = None
        body_lines: list[str] = []
        incomplete_items: list[tuple[dict[str, Any], list[str]]] = []
        orphan_continuations: list[tuple[list[str], str]] = []
        potential_orphan: list[str] = []

        index = 0
        while index < len(lines):
            if in_table[index]:
                if current_item is not None and body_lines:
                    incomplete_items.append((current_item, body_lines))
                    current_item = None
                    body_lines = []
                potential_orphan = []
                index += 1
                continue

            line = lines[index]
            if line.isdigit():
                index += 1
                continue

            matched_item = by_name.get(self._normalise_item_key(line))
            if matched_item is not None:
                if current_item is not None and body_lines:
                    incomplete_items.append((current_item, body_lines))
                current_item = matched_item
                body_lines = []
                potential_orphan = []
                index += 1
                continue

            if self._crafting_line.match(line):
                crafting, next_index = self._consume_crafting_line(lines, index)
                if current_item is not None:
                    self._apply_prose_to_item(
                        current_item, body_lines, crafting=crafting
                    )
                    current_item = None
                    body_lines = []
                elif potential_orphan:
                    orphan_continuations.append((potential_orphan, crafting))
                    potential_orphan = []
                index = next_index
                continue

            stripped = line.lstrip()
            is_bullet_bulk = (
                bool(stripped)
                and stripped[0] in EquipageTraitBullets
                and "bulk" in stripped.casefold()
            )
            is_plain_bulk = bool(
                re.match(r"^(?:Light|Medium|Heavy)?\s*Bulk\b", stripped, re.IGNORECASE)
            )
            if current_item is not None and (is_bullet_bulk or is_plain_bulk):
                bulk = stripped.lstrip(EquipageTraitBullets).strip().rstrip(".")
                self._apply_prose_to_item(current_item, body_lines, bulk=bulk)
                current_item = None
                body_lines = []
                index += 1
                continue

            if current_item is not None:
                body_lines.append(line)
            else:
                if stripped and stripped[0] in EquipageTraitBullets:
                    potential_orphan = []
                elif line[0].islower():
                    if not potential_orphan or potential_orphan[-1].endswith("."):
                        potential_orphan = [line]
                    else:
                        potential_orphan.append(line)
                elif potential_orphan and not potential_orphan[-1].endswith("."):
                    potential_orphan.append(line)
                else:
                    potential_orphan = []
            index += 1

        if current_item is not None and body_lines:
            incomplete_items.append((current_item, body_lines))

        paired_count = min(len(incomplete_items), len(orphan_continuations))
        for (item, start_lines), (continuation_lines, crafting) in zip(
            incomplete_items[:paired_count], orphan_continuations[:paired_count]
        ):
            self._apply_prose_to_item(
                item, [*start_lines, *continuation_lines], crafting=crafting
            )
        for item, start_lines in incomplete_items[paired_count:]:
            self._apply_prose_to_item(item, start_lines)

    def parse(self) -> list[dict[str, Any]]:
        """Return all equipage entries found in this parser's source text."""

        lines = clean_lines(self.text, self._furniture, strip_digits=False)
        items: list[dict[str, Any]] = []
        table_spans: list[tuple[int, int]] = []

        index = 0
        while index < len(lines):
            table_start = self._match_table_start(lines, index)
            if table_start is None:
                index += 1
                continue
            category, schema, penalty, row_start = table_start
            table_items, row_end = self._parse_table_rows(
                lines, row_start, category, schema, penalty
            )
            items.extend(table_items)
            table_spans.append((index, row_end))
            index = row_end

        self._attach_prose(lines, table_spans, items)
        return items
