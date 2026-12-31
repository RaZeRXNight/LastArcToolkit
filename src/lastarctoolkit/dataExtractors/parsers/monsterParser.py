"""Extract monster stat blocks from text extracted from a PDF."""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from collections.abc import Collection
from typing import Any

from lastarctoolkit.dataExtractors.labels.monster import (
    ItemSubsections,
    MonsterDefenseData,
    MonsterMetaData,
    MonsterSizes,
    SectionNames,
    monsterLeader,
)
from lastarctoolkit.shared.parser import split_comma_values

# These fields appear in the header alongside the catalogue metadata.  Keep
# them here because the catalogue currently only records the fields shared by
# every extraction layout.
_HEADER_METADATA = (
    *MonsterMetaData,
    "Initiative",
    "Special Senses",
    "Sense",
    "Languages",
    "Language",
)

_ZODIAC_SIGNS = frozenset(
    {
        "aries",
        "taurus",
        "gemini",
        "cancer",
        "leo",
        "virgo",
        "libra",
        "scorpio",
        "sagittarius",
        "capricorn",
        "aquarius",
        "pisces",
        "ophiuchus",
    }
)

_BEHAVIOR_WORDS = frozenset(
    {
        "aggressive",
        "defensive",
        "territorial",
        "helpful",
        "hostile",
        "timid",
        "passive",
        "docile",
        "skittish",
        "friendly",
        "predatory",
        "cautious",
        "cowardly",
        "berserk",
    }
)

_ALIGNMENT_WORDS = {
    "pure",
    "corrupt",
    "neutral",
    "good",
    "evil",
    "lawful",
    "chaotic",
}

_ATTACK_START = re.compile(
    r"^(Melee|Ranged|Shield\s+Bash)\b", re.IGNORECASE
)
_ATTACK_LINE = re.compile(
    r"^(?P<type>Melee|Ranged|Shield\s+Bash)\s+"
    r"(?P<name>.+?)\s*"
    r"(?P<bonus>[+-]\s*\d+(?:/[+-]?\s*\d+)*[†*]{0,2})\s+"
    r"\((?P<damage>[^)]+)\)[†*]{0,2}"
    r"(?:\s+(?P<notes>(?:with|while)\s+.+?))?"
    r"(?:,?\s+or,?)?$",
    re.IGNORECASE,
)
_CONTINUED_SUFFIX = re.compile(r"\s*\(continued\)\s*$", re.IGNORECASE)
_SPELLS_START = re.compile(r"^Spells\b", re.IGNORECASE)
_HIGH_ARCANA_START = re.compile(r"^High\s+Arcana\b", re.IGNORECASE)
_PERFORMANCES_START = re.compile(r"^Performances\b", re.IGNORECASE)
_SPACE_REACH_START = re.compile(r"^(?:Space|Reach)\b", re.IGNORECASE)
_STATISTICS_LABEL = re.compile(
    r"^(Attributes|Class\s+Features|Talents|Technicks|Skills)(?:\s*:\s*|\s+)(.*)$",
    re.IGNORECASE,
)
_STATISTICS_BARE_LABEL = re.compile(
    r"^(?:Attributes|Class\s+Features|Talents|Technicks|Skills)$",
    re.IGNORECASE,
)
_ITEM_SUBSECTION_START = re.compile(
    r"^(?P<label>Equipped|Equipment|Equip|Loot|Steal)(?:\s*:\s*|\s+|$)(?P<rest>.*)$",
    re.IGNORECASE,
)
_ITEMS_STOP_HEADINGS = frozenset(
    {
        "bestiary",
        "notable characters",
        "controlling companions",
        "legendary creatures",
        "allies and adversaries",
        "allies & adversaries",
        "npc codex",
    }
)
_DROP_RATE_SUFFIX = re.compile(
    r"^(?P<item>.+?)\s*(?:\(\s*(?P<rate>\d{1,3})\s*(?:%|[*†]|\)\s*%)\s*\)|(?P<bare_rate>\d{1,3})%)\s*$"
)
_CURRENCY_VALUE = re.compile(
    r"^(?P<amount>\d{1,3}(?:[,.]\d{3})*|\d+)\s*(?P<unit>gp|gil)?$",
    re.IGNORECASE,
)
_LEADING_QUANTITY = re.compile(
    r"^(?P<qty>\d+d\d+(?:\s*[+-]\s*\d+)?|\d+)\s+(?P<name>[A-Za-z].+)$"
)
_TRAILING_FOOTNOTE_MARKERS = re.compile(r"([*†]+)\s*$")


class BaseMonsterParser(ABC):
    """Shared parsing helpers for text-based monster stat-block parsers."""

    def __init__(self, text: str):
        if not isinstance(text, str):
            raise TypeError("text must be a string")
        self.text = text

    @abstractmethod
    def parse(self) -> list[dict[str, Any]]:
        """Parse this parser's source text into monster records."""

    @staticmethod
    def _clean_text(value: str) -> str:
        """Normalise non-breaking/en spaces and collapse runs of whitespace."""

        return re.sub(r"\s+", " ", value.replace("\xa0", " ").replace("\u2002", " ")).strip()

    def _starts_with_label(self, line: str, label: str) -> bool:
        """Return whether *line* starts with a complete matching label."""

        return (
            re.match(
                rf"^{re.escape(label)}(?:\s|:|;|$)", line, re.IGNORECASE
            )
            is not None
        )

    def _label_value(
        self, line: str, labels: Collection[str]
    ) -> tuple[str, str] | None:
        """Split a labelled line into its canonical label and value."""

        for label in labels:
            match = re.match(
                rf"^{re.escape(label)}(?:\s*[:;]\s*|,?\s+)(.*)$",
                line,
                re.IGNORECASE,
            )
            if match:
                canonical = label.lower()
                if canonical == "initiative":
                    canonical = "init"
                elif canonical == "language":
                    canonical = "languages"
                elif canonical in {"sense", "special senses"}:
                    canonical = "senses"
                elif canonical == "resistant":
                    canonical = "resistance"
                elif canonical == "weak":
                    canonical = "weakness"
                return canonical, self._clean_text(match.group(1))

        return None

    @staticmethod
    def _format_behavior_text(raw: str) -> str:
        """Normalise spacing around slashes and title-case behavior labels."""

        normalised = re.sub(r"\s*/\s*", "/", raw.strip())
        return re.sub(
            r"[A-Za-z]+",
            lambda match: match.group(0).capitalize(),
            normalised,
        )

    @staticmethod
    def _is_behavior_expression(value: str) -> bool:
        """Return whether *value* consists exclusively of monster behavior keywords."""

        parts = [
            part.strip("*†, ")
            for part in re.split(r"[/,\s]+", value.strip())
            if part.strip("*†, ")
        ]
        return bool(parts) and all(
            part.casefold() in _BEHAVIOR_WORDS for part in parts
        )

    @staticmethod
    def _is_zodiac_expression(value: str) -> bool:
        """Return whether *value* consists exclusively of zodiac sign names."""

        parts = [
            part.strip("*†, ")
            for part in re.split(r"[/,\s]+", value.strip())
            if part.strip("*†, ")
        ]
        return bool(parts) and all(
            part.casefold() in _ZODIAC_SIGNS for part in parts
        )

    def _split_type_and_level(
        self, type_and_level_tokens: list[str]
    ) -> tuple[str, str]:
        """Separate creature type/class breakdown from total level."""

        if not type_and_level_tokens:
            return "", ""

        raw_rest = re.sub(r"\s*/\s*", "/", " ".join(type_and_level_tokens)).strip()
        # Multiclass NPCs list ``Class N/Class M`` (e.g. ``Human Warrior 5/Initiate 2/Paladin 3``).
        # Preserve the full class breakdown in ``type`` and store total character level in ``level``.
        if re.search(r"\d+/", raw_rest):
            levels = [
                int(match.group(1))
                for match in re.finditer(r"(?<=\s)(\d+)(?=/|$)", raw_rest)
            ]
            if levels:
                return raw_rest, str(sum(levels))

        tokens = raw_rest.split()
        if len(tokens) < 2:
            return raw_rest, ""
        level = tokens[-1].rstrip(",")
        type_tokens = list(tokens[:-1])
        if type_tokens and type_tokens[-1].casefold() == "cr":
            type_tokens.pop()
        return " ".join(type_tokens), level

    def _parse_header_traits(
        self, lines: list[str], header: dict[str, Any]
    ) -> None:
        """Parse the classification and behavior line before XP."""

        trait_text = self._clean_text(" ".join(lines))
        if not trait_text:
            return

        parts = re.split(r"\s*;\s*", trait_text, maxsplit=1)
        classification = parts[0].strip()
        if len(parts) == 2 and parts[1].strip():
            header["behavior"] = parts[1].strip()

        # Strip trailing parentheticals such as ``(aggressive)``,
        # ``(territorial/ aggressive*)``, or NPC zodiac signs like ``(Cancer)``.
        paren_match = re.search(r"\s*\(([^()]+)\)\s*$", classification)
        if paren_match:
            paren_text = self._clean_text(paren_match.group(1))
            classification = classification[: paren_match.start()].strip()
            if (
                paren_text
                and not self._is_zodiac_expression(paren_text)
                and self._is_behavior_expression(paren_text)
                and "behavior" not in header
            ):
                header["behavior"] = self._format_behavior_text(paren_text)

        tokens = classification.split()
        if len(tokens) < 2:
            return

        # Handle trailing bare behavior word without semicolon or parentheses
        # (for example, ``Pure Good Legendary Small Dragon 12 Defensive``).
        if (
            len(tokens) >= 3
            and self._is_behavior_expression(tokens[-1].rstrip(","))
            and re.search(r"\d+$", tokens[-2].rstrip(","))
        ):
            bare_behavior = tokens.pop().rstrip(",")
            if "behavior" not in header:
                header["behavior"] = self._format_behavior_text(bare_behavior)

        size_index = next(
            (
                index
                for index, token in enumerate(tokens)
                if token.rstrip(",") in MonsterSizes
            ),
            None,
        )
        if size_index is not None:
            if size_index + 2 > len(tokens):
                return
            align_tokens = list(tokens[:size_index])
            legendary_tokens = [
                tok for tok in align_tokens if tok.casefold() == "legendary"
            ]
            if legendary_tokens:
                align_tokens = [
                    tok for tok in align_tokens if tok.casefold() != "legendary"
                ]
            type_and_level = list(tokens[size_index + 1 :])
            if legendary_tokens:
                type_and_level.insert(0, legendary_tokens[0])

            monster_type, level = self._split_type_and_level(type_and_level)
            if not monster_type:
                return
            alignment = " ".join(align_tokens).strip()
            if alignment:
                header["alignment"] = alignment
            header["size"] = tokens[size_index].rstrip(",")
            header["type"] = monster_type
            if level:
                header["level"] = level
            return

        # Fallback for stat blocks that omit the size token (for example,
        # ``Neutral Good Human Mage 4``).
        align_end = 0
        while (
            align_end < len(tokens) - 2
            and tokens[align_end].rstrip(",").casefold() in _ALIGNMENT_WORDS
        ):
            align_end += 1
        type_and_level = list(tokens[align_end:])
        monster_type, level = self._split_type_and_level(type_and_level)
        if not monster_type:
            return
        alignment = " ".join(tokens[:align_end]).strip()
        if alignment:
            header["alignment"] = alignment
        header["type"] = monster_type
        if level:
            header["level"] = level

    def _parse_defence_segment(
        self, segment: str, defence: dict[str, Any]
    ) -> tuple[bool, str | None]:
        """Parse one semicolon-delimited segment from the Defence section."""

        segment = self._clean_text(segment)
        if not segment:
            return False, None

        parsed = self._label_value(segment, set(MonsterDefenseData))
        if parsed is not None:
            key, value = parsed
            if key in {"immunity", "resistance", "weakness"}:
                defence.setdefault(key, []).extend(
                    split_comma_values(value)
                )
                return True, key
            defence[key] = value
            return True, key

        fast_healing = re.match(
            r"^Fast\s+Healing(?:\s*:\s*|\s+)(.+)$", segment, re.IGNORECASE
        )
        if fast_healing:
            defence["fast_healing"] = fast_healing.group(1).strip()
            return True, "fast_healing"

        if re.match(r"^(?:Ref|Fort|Will)\s+", segment, re.IGNORECASE):
            for part in segment.split(","):
                name, separator, value = part.strip().partition(" ")
                if separator and value.strip():
                    defence[name.lower()] = value.strip()
            return True, None

        return False, None

    def _parse_defence_line(self, line: str, defence: dict[str, Any]) -> bool:
        """Parse one line from the Defence section."""

        matched = False
        last_list_key: str | None = None
        segments = re.split(
            r";|,\s*(?=(?:DR|Threshold|Block|Parry|Dodge|Fast\s+Healing)\b)",
            line,
            flags=re.IGNORECASE,
        )
        for segment in segments:
            ok, key = self._parse_defence_segment(segment, defence)
            if ok:
                matched = True
                if key in {"immunity", "resistance", "weakness"}:
                    last_list_key = key
            elif last_list_key is not None and segment.strip():
                defence.setdefault(last_list_key, []).extend(
                    split_comma_values(segment)
                )
                matched = True
        return matched

    def _parse_semicolon_pairs(
        self, value: str, target: dict[str, Any]
    ) -> None:
        """Parse ``Key value; Key value`` pairs into *target*."""

        for part in value.split(";"):
            key, separator, item = self._clean_text(part).partition(" ")
            if separator and item.strip():
                target[key.lower()] = item.strip()

    def _parse_offence_line(self, line: str, offence: dict[str, Any]) -> bool:
        """Parse one logical line from the Offence section."""

        cleaned = self._clean_text(line)
        attack_match = _ATTACK_LINE.match(cleaned)
        if attack_match:
            attack_type = self._clean_text(attack_match.group("type"))
            name = self._clean_text(attack_match.group("name"))
            bonus = re.sub(r"\s+", "", attack_match.group("bonus"))
            damage = self._clean_text(attack_match.group("damage"))
            notes = attack_match.group("notes")
            entry: dict[str, str] = {
                "type": attack_type,
                "name": name,
                "bonus": bonus,
                "damage": damage,
            }
            if notes:
                entry["notes"] = self._clean_text(notes)
            offence.setdefault("attacks", []).append(entry)
            return True

        if _SPACE_REACH_START.match(cleaned):
            self._parse_semicolon_pairs(cleaned, offence)
            if ";" not in cleaned:
                key, _, item = cleaned.partition(" ")
                offence[key.lower()] = item.strip()
            return True

        spells_match = re.match(
            r"^Spells(?:\s*\((?P<check>[^)]+)\))?(?:\s*:\s*|\s+)(?P<list>.+)$",
            cleaned,
            re.IGNORECASE,
        )
        if spells_match:
            offence["spells"] = split_comma_values(
                spells_match.group("list")
            )
            if spells_match.group("check"):
                offence["spell_check"] = self._clean_text(
                    spells_match.group("check")
                )
            return True

        high_arcana_match = re.match(
            r"^High\s+Arcana(?:\s*:\s*|\s+)(?P<list>.+)$",
            cleaned,
            re.IGNORECASE,
        )
        if high_arcana_match:
            offence["high_arcana"] = split_comma_values(
                high_arcana_match.group("list")
            )
            return True

        perf_match = re.match(
            r"^Performances(?:\s*\((?P<check>[^)]+)\))?(?:\s*:\s*|\s+)(?P<list>.+)$",
            cleaned,
            re.IGNORECASE,
        )
        if perf_match:
            offence["performances"] = split_comma_values(
                perf_match.group("list")
            )
            if perf_match.group("check"):
                offence["performance_check"] = self._clean_text(
                    perf_match.group("check")
                )
            return True

        return False

    def _parse_stat_pairs(self, value: str) -> dict[str, str]:
        """Parse comma-separated ``Name value`` entries."""

        result: dict[str, str] = {}
        for item in split_comma_values(value):
            for match in re.finditer(
                r"(?P<name>[A-Za-z0-9'’-]+?[A-Za-z'’]"
                r"(?:\s+[A-Za-z'’-]*[A-Za-z'’])*"
                r"(?:\s*\([^)]+\))?[†*]*)"
                r"\s*(?P<mod>(?:[+-]\s*\d+|\b\d+)"
                r"(?:\s*/\s*[+-]?\s*\d+)*[†*]*)",
                item,
            ):
                name = match.group("name").strip().lower()
                modifier = re.sub(r"\s+", "", match.group("mod"))
                result[name] = modifier
        return result

    def _parse_ability_line(
        self, line: str, abilities: list[dict[str, str]]
    ) -> None:
        """Add an ability definition or its wrapped prose to *abilities*."""

        match = re.match(r"^([^:]+):\s*(.*)$", line)
        if match:
            name, description = match.groups()
            abilities.append(
                {"name": name.strip(), "description": description.strip()}
            )
        elif abilities:
            description = abilities[-1]["description"]
            abilities[-1]["description"] = " ".join(
                part for part in (description, line) if part
            )

    @staticmethod
    def _is_items_continuation_line(
        bucket: str, accumulated: str, candidate: str
    ) -> bool:
        """Decide whether *candidate* continues the active Items sub-line or begins footer prose."""

        stripped = candidate.strip()
        if not stripped:
            return False
        if stripped.startswith(("*", "†")) or re.match(
            r"^\(Note\s*:", stripped, re.IGNORECASE
        ):
            return False
        if stripped.casefold() in _ITEMS_STOP_HEADINGS:
            return False

        acc = accumulated.strip()
        if acc.casefold() in {"none", "none."}:
            return False

        # Trailing comma / conjunction always expects a continuation unless it is
        # clearly a full sentence of lore prose.
        ends_open = bool(
            re.search(r"(?:,|\band|\&)\s*$", acc, re.IGNORECASE)
        )
        # Missing closing paren or percentage right after a wrapped item name.
        candidate_starts_rate = bool(re.match(r"^\(\d{1,3}", stripped))
        candidate_has_rate_or_gp = bool(
            re.search(r"\(\d{1,3}\s*(?:%|[*†]|\)%)|\b\d[\d,.]*\s*gp\b", stripped, re.IGNORECASE)
        )

        if bucket == "steal":
            if ends_open or candidate_starts_rate or candidate_has_rate_or_gp:
                return True
            # If the accumulated Steal text already ends cleanly with a rate
            # (e.g. ``(95%)``) and the next line has no rate/gp, it is trailing
            # lore/category header (e.g. ``Undead``, ``Celestials``).
            if re.search(r"\)\s*$", acc):
                return False
            # Otherwise allow short wrapped item names (no sentence periods).
            return "." not in stripped and len(stripped.split()) <= 5

        if bucket == "loot":
            if ends_open or candidate_starts_rate or candidate_has_rate_or_gp:
                return True
            # Completed currency terminator (e.g. ``and 500gp``) ends the Loot line.
            if re.search(r"(?:\b\d[\d,.]*\s*gp|\)\s*)$", acc, re.IGNORECASE):
                return False
            return "." not in stripped and len(stripped.split()) <= 6

        # Equipped / Equipment / Equip
        if ends_open:
            return "." not in stripped and len(stripped.split()) <= 8
        if "." in stripped and not re.search(r"\b\d+\.\d{3}\s*gp\b", stripped, re.IGNORECASE):
            return False
        return len(stripped.split()) <= 6

    @classmethod
    def _normalize_drop_rate(cls, raw_digits: str) -> str:
        """Normalize known PDF drop-rate typos (e.g. ``505`` -> ``50%``)."""

        digits = raw_digits.strip()
        if digits == "505":
            digits = "50"
        return f"{digits}%"

    @classmethod
    def _parse_item_token(cls, token: str, bucket: str) -> dict[str, Any] | None:
        """Parse a single item entry from an Equipped, Loot, or Steal list."""

        cleaned = cls._clean_text(token).strip(" ,;")
        cleaned = re.sub(r"^(?:and|&)\s+", "", cleaned, flags=re.IGNORECASE).strip()
        if not cleaned or cleaned.casefold() in {"none", "none."}:
            return None

        drop_rate: str | None = None
        rate_match = _DROP_RATE_SUFFIX.match(cleaned)
        if rate_match:
            cleaned = rate_match.group("item").strip(" ,")
            rate_digits = rate_match.group("rate") or rate_match.group("bare_rate")
            drop_rate = cls._normalize_drop_rate(rate_digits)

        notes: str | None = None
        fn_match = _TRAILING_FOOTNOTE_MARKERS.search(cleaned)
        if fn_match:
            notes = fn_match.group(1)
            cleaned = cleaned[: fn_match.start()].strip(" ,")

        if not cleaned or cleaned.casefold() in {"none", "none."}:
            return None

        # Detect gold / gil amounts (including bare numbers in Loot/Steal such as
        # ``and 6,700`` or ``2,000 (50%)``, and PDF typo ``4.700gp``).
        currency_match = _CURRENCY_VALUE.fullmatch(cleaned)
        if currency_match and (
            currency_match.group("unit") is not None or bucket in {"loot", "steal"}
        ):
            raw_amount = currency_match.group("amount")
            # Normalize European-dot thousands typo ``4.700gp`` -> ``4,700gp``.
            normalized_amount = re.sub(r"^(\d{1,3})\.(\d{3})$", r"\1,\2", raw_amount)
            unit = (currency_match.group("unit") or "gp").lower()
            label = f"{normalized_amount}{unit}"
            entry: dict[str, Any] = {
                "name": label,
                "quantity": label,
            }
            if drop_rate is not None:
                entry["drop_rate"] = drop_rate
            if notes is not None:
                entry["notes"] = notes
            return entry

        quantity: str | None = None
        qty_match = _LEADING_QUANTITY.match(cleaned)
        if qty_match:
            quantity = re.sub(r"\s+", "", qty_match.group("qty"))
            cleaned = qty_match.group("name").strip()

        entry = {"name": cleaned}
        if quantity is not None:
            entry["quantity"] = quantity
        if drop_rate is not None:
            entry["drop_rate"] = drop_rate
        if notes is not None:
            entry["notes"] = notes
        return entry

    @classmethod
    def _parse_items_bucket(cls, raw_text: str, bucket: str) -> list[dict[str, Any]]:
        """Split a joined Equipped/Loot/Steal value into structured item dicts."""

        text = cls._clean_text(raw_text)
        if not text or text.casefold() in {"none", "none."}:
            return []

        # Fix missing closing paren on drop rate: ``Beast Horn (50%, Beast Mane``
        text = re.sub(
            r"\(\s*(\d{1,3})\s*%\s*(?=,)",
            r"(\1%)",
            text,
        )
        # Fix stray comma right before drop-rate parens: ``Alchemy Kit, (20%)``.
        text = re.sub(
            r",\s*(\(\s*\d{1,3}\s*(?:%|[*†]|\)\s*%)\s*\))",
            r" \1",
            text,
        )
        # Insert missing comma after a drop-rate paren when followed directly by
        # another item (e.g. ``Remedy (50%) 2d4 Sapping Bolts (95%)``).
        text = re.sub(
            r"(\(\s*\d{1,3}\s*(?:%|[*†]|\)\s*%)\s*\))\s+(?!(?:and|&)\b)(?=[A-Za-z0-9])",
            r"\1, ",
            text,
            flags=re.IGNORECASE,
        )
        # Protect thousands commas in currency amounts (e.g. ``4,700gp``, ``10,900gp``, ``2,000``).
        protected = re.sub(r"(\d),(\d{3})(?!\d)", r"\1__COMMA__\2", text)

        raw_parts = [
            part.replace("__COMMA__", ",").strip()
            for part in split_comma_values(protected)
            if part.strip()
        ]

        # Expand trailing ``A and B`` (without a comma) in Loot lists, such as
        # ``Tyrfing and Cursed Soulstone``.
        expanded_parts: list[str] = []
        for part in raw_parts:
            stripped = re.sub(r"^(?:and|&)\s+", "", part, flags=re.IGNORECASE).strip()
            if (
                bucket == "loot"
                and "(" not in stripped
                and re.search(r"\s+and\s+", stripped)
            ):
                left, _, right = re.split(r"\s+(and)\s+", stripped, maxsplit=1)
                if left.strip() and right.strip() and right.strip()[:1].isupper():
                    expanded_parts.append(left.strip())
                    expanded_parts.append(right.strip())
                    continue
            expanded_parts.append(part)

        parsed: list[dict[str, Any]] = []
        for part in expanded_parts:
            item = cls._parse_item_token(part, bucket)
            if item is not None:
                parsed.append(item)
        return parsed

    def _new_monster(self, name: str) -> dict[str, Any]:
        """Create the stable output shape used by :class:`monsterParser`."""

        return {
            "name": name,
            "header": {},
            "defence": {},
            "offence": {"attacks": []},
            "statistics": {},
            "abilities": [],
        }


class monsterParser(BaseMonsterParser):
    """Parse monster stat blocks from PDF-extracted text."""

    def parse(self) -> list[dict[str, Any]]:
        """Parse monster stat blocks from PDF-extracted *text*.

        The returned schema keeps the name at the top level and groups the rest
        of the stat block by section::

            {
                "name": str,
                "header": dict,
                "defence": dict,
                "offence": {"attacks": list, ...},
                "statistics": dict,
                "abilities": [{"name": str, "description": str}, ...],
            }

        A new monster is detected on the name line by looking ahead for the
        next ``CR`` line. This is important: waiting until the CR line means
        the name has already been processed as part of the previous section.
        """

        lines = [
            self._clean_text(line)
            for line in self.text.splitlines()
            if line.strip()
        ]
        monsters: list[dict[str, Any]] = []
        monster: dict[str, Any] | None = None
        current_section = ""
        header_traits: list[str] = []
        header_description: list[str] = []
        after_xp = False
        last_header_key: str | None = None
        last_defence_list_key: str | None = None
        offence_entries: list[str] = []
        last_statistics_key: str | None = None
        statistics_values: list[str] = []
        items_buckets: dict[str, list[str]] = {}
        current_item_bucket: str | None = None
        saw_items_section = False

        def finish_offence() -> None:
            nonlocal offence_entries
            if monster is None or not offence_entries:
                return
            for entry in offence_entries:
                self._parse_offence_line(entry, monster["offence"])
            offence_entries = []

        def finish_statistics_value() -> None:
            """Parse an accumulated, possibly PDF-wrapped statistics value."""

            nonlocal last_statistics_key, statistics_values
            if monster is None or last_statistics_key is None:
                return

            value = " ".join(statistics_values)
            if last_statistics_key in {
                "technicks",
                "talents",
                "class_features",
            }:
                monster["statistics"].setdefault(
                    last_statistics_key, []
                ).extend(split_comma_values(value))
            else:
                monster["statistics"].setdefault(
                    last_statistics_key, {}
                ).update(self._parse_stat_pairs(value))
            last_statistics_key = None
            statistics_values = []

        def finish_items() -> None:
            nonlocal items_buckets, current_item_bucket, saw_items_section
            if monster is None or not saw_items_section:
                items_buckets = {}
                current_item_bucket = None
                saw_items_section = False
                return

            parsed_items: dict[str, list[dict[str, Any]]] = {}
            for bucket_name in ("equipped", "loot", "steal"):
                lines_for_bucket = items_buckets.get(bucket_name)
                if not lines_for_bucket:
                    continue
                entries = self._parse_items_bucket(
                    " ".join(lines_for_bucket), bucket_name
                )
                if entries:
                    parsed_items[bucket_name] = entries

            if parsed_items:
                monster["items"] = parsed_items

            items_buckets = {}
            current_item_bucket = None
            saw_items_section = False

        def finish_monster() -> None:
            if monster is None:
                return
            finish_offence()
            finish_statistics_value()
            finish_items()
            header = monster["header"]
            if header_description:
                header["description"] = " ".join(header_description)
            monsters.append(monster)

        index = 0
        while index < len(lines):
            line = lines[index]

            if line.casefold() == "continued":
                index += 1
                continue

            # Catch the boundary on the name line, not on the CR line.
            # Otherwise the name can be appended to the previous monster's last section.
            if (
                index + 1 < len(lines)
                and self._starts_with_label(lines[index + 1], monsterLeader)
                and re.match(
                    rf"^{re.escape(monsterLeader)}\s*:?\s*(?:\d|[-—–])",
                    lines[index + 1],
                    re.IGNORECASE,
                )
            ):
                base_name = _CONTINUED_SUFFIX.sub("", line).strip()
                if (
                    monster is not None
                    and base_name.casefold() == monster["name"].casefold()
                ):
                    # Multi-page legendary stat blocks repeat the ``Name`` + ``CR``
                    # header at the top of the continuation page.
                    index += 2
                    continue
                finish_monster()
                monster = self._new_monster(base_name or line)
                current_section = "Header"
                header_traits = []
                header_description = []
                after_xp = False
                last_header_key = None
                last_defence_list_key = None
                offence_entries = []
                last_statistics_key = None
                statistics_values = []
                items_buckets = {}
                current_item_bucket = None
                saw_items_section = False
                index += 1
                continue

            if monster is None:
                index += 1
                continue

            header = monster["header"]

            if current_section == "Header":
                if self._starts_with_label(line, monsterLeader):
                    cr_value = line[len(monsterLeader) :].strip(" :")
                    if cr_value:
                        header["cr"] = cr_value
                elif self._starts_with_label(line, "XP"):
                    # Handle bare ``XP`` lines where the number is on the next line.
                    parsed = self._label_value(line, _HEADER_METADATA)
                    if parsed and parsed[1]:
                        header[parsed[0]] = parsed[1]
                        last_header_key = parsed[0]
                    elif index + 1 < len(lines) and re.fullmatch(
                        r"[\d,]+", lines[index + 1]
                    ):
                        header["xp"] = lines[index + 1]
                        last_header_key = "xp"
                        index += 1
                    self._parse_header_traits(header_traits, header)
                    header_traits = []
                    after_xp = True
                elif line.casefold() in SectionNames:
                    current_section = SectionNames[line.casefold()]
                    last_header_key = None
                elif after_xp:
                    if re.fullmatch(r"Senses?", line, re.IGNORECASE):
                        last_header_key = "senses"
                        index += 1
                        continue

                    parsed = self._label_value(line, _HEADER_METADATA)
                    if parsed:
                        header[parsed[0]] = parsed[1]
                        last_header_key = parsed[0]
                    elif (
                        last_header_key in {"languages", "senses"}
                        and header.get(last_header_key, "").endswith((",", ";"))
                    ):
                        header[last_header_key] = (
                            f"{header[last_header_key]} {line}".strip()
                        )
                    elif (
                        last_header_key == "senses"
                        and re.match(r"^Perception\b", line, re.IGNORECASE)
                    ) or re.match(
                        r"^Passive\s+Perception\b", line, re.IGNORECASE
                    ):
                        existing = header.get("senses", "")
                        header["senses"] = (
                            f"{existing} {line}".strip() if existing else line
                        )
                        last_header_key = "senses"
                    else:
                        header_description.append(line)
                        last_header_key = None
                else:
                    header_traits.append(line)

            elif line.casefold() in SectionNames:
                finish_offence()
                finish_statistics_value()
                last_defence_list_key = None
                current_section = SectionNames[line.casefold()]
                if current_section == "Items":
                    saw_items_section = True
                    current_item_bucket = None

            elif current_section == "Defence":
                while (
                    index + 1 < len(lines)
                    and re.match(
                        r"^(?:Ref|Fort|Will)\b", line, re.IGNORECASE
                    )
                    and re.search(
                        r"(?:,|(?:\b(?:Ref|Fort|Will)))\s*$",
                        line,
                        re.IGNORECASE,
                    )
                ):
                    line = f"{line} {lines[index + 1]}"
                    index += 1

                if re.fullmatch(
                    r"(?:Immunity|Resistance|Resistant|Weakness|Weak)",
                    line,
                    re.IGNORECASE,
                ):
                    canonical_key = line.lower()
                    if canonical_key == "resistant":
                        canonical_key = "resistance"
                    elif canonical_key == "weak":
                        canonical_key = "weakness"
                    last_defence_list_key = canonical_key
                    index += 1
                    continue

                if re.match(r"^&\s*Adversaries\b", line, re.IGNORECASE):
                    index += 1
                    continue

                if self._parse_defence_line(line, monster["defence"]):
                    # Track whether this line started a multi-line immunity /
                    # resistance / weakness list.
                    parsed_def = self._label_value(
                        line,
                        {"Immunity", "Resistance", "Resistant", "Weakness", "Weak"},
                    )
                    last_defence_list_key = (
                        parsed_def[0] if parsed_def is not None else None
                    )
                else:
                    parsed = self._label_value(line, _HEADER_METADATA)
                    if parsed:
                        header[parsed[0]] = parsed[1]
                        last_defence_list_key = None
                    elif last_defence_list_key is not None:
                        target_list = monster["defence"].setdefault(
                            last_defence_list_key, []
                        )
                        continued_values = split_comma_values(line)
                        if (
                            target_list
                            and continued_values
                            and (
                                (
                                    continued_values[0].casefold() == "effects"
                                    and target_list[-1].casefold()
                                    in {"death", "fear", "mind"}
                                )
                                or continued_values[0].casefold().startswith("of ")
                            )
                        ):
                            target_list[-1] = (
                                f"{target_list[-1]} {continued_values[0]}"
                            )
                            continued_values = continued_values[1:]
                        target_list.extend(continued_values)

            elif current_section == "Offence":
                if (
                    _ATTACK_START.match(line)
                    or _SPACE_REACH_START.match(line)
                    or _SPELLS_START.match(line)
                    or _HIGH_ARCANA_START.match(line)
                    or _PERFORMANCES_START.match(line)
                ):
                    offence_entries.append(line)
                elif offence_entries:
                    offence_entries[-1] = f"{offence_entries[-1]} {line}"

            elif current_section == "Statistics":
                # Some PDF text extraction splits ``Attributes`` as ``Attri`` /
                # ``butes``.  Other extraction layouts put the label and values
                # on separate lines.  Join both forms before parsing.
                if line.casefold() == "attri" and index + 1 < len(lines):
                    next_line = lines[index + 1]
                    if next_line.casefold().startswith("butes"):
                        line = "Attributes" + next_line[5:]
                        index += 1

                if _STATISTICS_BARE_LABEL.fullmatch(line) and index + 1 < len(
                    lines
                ):
                    line = f"{line} {lines[index + 1]}"
                    index += 1

                parsed = _STATISTICS_LABEL.match(line)
                if parsed:
                    finish_statistics_value()
                    last_statistics_key = re.sub(
                        r"\s+", "_", parsed.group(1).strip().lower()
                    )
                    statistics_values = [parsed.group(2).strip()]
                elif last_statistics_key:
                    statistics_values.append(line)

            elif current_section == "Abilities":
                if line.startswith("*") or line.casefold() == "bestiary":
                    current_section = "Footer"
                else:
                    self._parse_ability_line(line, monster["abilities"])

            elif current_section == "Items":
                sub_match = _ITEM_SUBSECTION_START.match(line)
                if sub_match:
                    bucket_key = ItemSubsections[
                        sub_match.group("label").casefold()
                    ]
                    current_item_bucket = bucket_key
                    rest = sub_match.group("rest").strip()
                    bucket_lines = items_buckets.setdefault(bucket_key, [])
                    if rest:
                        bucket_lines.append(rest)
                elif current_item_bucket is not None:
                    accumulated = " ".join(
                        items_buckets.get(current_item_bucket, [])
                    )
                    if self._is_items_continuation_line(
                        current_item_bucket, accumulated, line
                    ):
                        items_buckets[current_item_bucket].append(line)
                    else:
                        current_section = "Footer"
                        current_item_bucket = None
                else:
                    current_section = "Footer"

            index += 1

        finish_monster()
        return monsters
