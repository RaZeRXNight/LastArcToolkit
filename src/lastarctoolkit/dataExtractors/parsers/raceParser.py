"""Extract racial-trait entries from PDF-extracted Last Arc source text."""

from __future__ import annotations

import re
from typing import Any, ClassVar

from lastarctoolkit.dataExtractors.labels.race import (
    RaceMetadata,
    RaceTraitBullets,
    raceLeader,
)


class raceParser:
    """Parse sections headed ``<race> Racial Traits``.

    ``parse`` returns records with a stable, JSON-serialisable shape::

        {
            "name": "Dwarven",
            "metadata": {"attribute_adjustments": "+2 Vit, -2 Agi"},
            "traits": [
                {"name": "Hardy", "description": "..."},
            ],
        }

    Unrecognised labelled entries are retained as traits. This deliberately
    avoids losing newly introduced racial features when source-book layouts
    change; only the labels in :data:`RaceMetadata` are treated as metadata.
    """

    _heading = re.compile(
        rf"^(?P<name>.+?)\s+{re.escape(raceLeader)}\s*$", re.IGNORECASE
    )
    _labelled_value = re.compile(r"^(?P<label>[^:]+):\s*(?P<value>.*)$")
    _trait_label = re.compile(
        r"^[A-Z][A-Za-z-]*(?:\s+(?:[A-Z][A-Za-z-]*|and|of|the|in|to|for|on|at|by|with)){0,3}$"
    )
    _incomplete_clause = re.compile(
        r"(?:,|;|\b(?:and|or|to|of|in|for|with|the|a|an|as|following))\s*$",
        re.IGNORECASE,
    )
    _incomplete_languages = re.compile(r"(?:^$|,\s*$|\b(?:and|or)\s*$)", re.IGNORECASE)
    _known_languages = re.compile(r"^known\s+languages?$", re.IGNORECASE)
    _trailing_page_footer = re.compile(
        r"\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\s+\d{1,3}"
        r"(?:\s+\d{1,3})?(?:\s+.*)?$"
    )
    _trailing_page_number = re.compile(r"\s+\d{1,3}\s*$")
    _metadata_by_casefold: ClassVar[dict[str, str]] = {
        label.casefold(): label for label in RaceMetadata
    }

    def __init__(self, text: str):
        if not isinstance(text, str):
            raise TypeError("text must be a string")
        self.text = text

    @staticmethod
    def _normalise_line(line: str) -> str:
        """Trim PDF whitespace and optional list glyphs from *line*."""

        line = line.strip()
        return line.lstrip(f"{RaceTraitBullets} \t").strip()

    @staticmethod
    def _key(label: str) -> str:
        """Convert a source label into the output's snake_case key."""

        return re.sub(r"\W+", "_", label.casefold()).strip("_")

    def _new_race(self, name: str) -> dict[str, Any]:
        return {"name": name.strip(), "metadata": {}, "traits": []}

    @staticmethod
    def _append_continuation(
        field: tuple[dict[str, Any], str] | None, line: str
    ) -> None:
        """Append a wrapped line to its metadata or trait field."""

        if field is None or not line:
            return
        container, key = field
        container[key] = " ".join(
            value for value in (container.get(key, ""), line) if value
        )

    def _clean_final_trait_value(self, value: str) -> str:
        """Strip trailing PDF page footers and page numbers from *value*."""

        value = self._trailing_page_footer.sub("", value)
        return self._trailing_page_number.sub("", value).strip()

    def _is_labelled_entry(
        self,
        label: str,
        has_bullet: bool,
        last_field: tuple[dict[str, Any], str] | None,
    ) -> bool:
        """Return whether *label* introduces a metadata or trait entry."""

        if (
            has_bullet
            or label.casefold() in self._metadata_by_casefold
            or self._known_languages.fullmatch(label) is not None
        ):
            return True
        if self._trait_label.fullmatch(label) is None:
            return False
        if last_field is not None:
            container, key = last_field
            previous = container.get(key, "")
            if self._incomplete_clause.search(previous):
                return False
        return True

    def parse(self) -> list[dict[str, Any]]:
        """Return every race entry found in this parser's source text."""

        races: list[dict[str, Any]] = []
        race: dict[str, Any] | None = None
        last_field: tuple[dict[str, Any], str] | None = None
        in_final_trait = False

        for raw_line in self.text.splitlines():
            stripped_raw = raw_line.strip()
            has_bullet = bool(stripped_raw and stripped_raw[0] in RaceTraitBullets)
            line = self._normalise_line(raw_line)
            if not line:
                continue

            heading = self._heading.fullmatch(line)
            # The chapter title is simply ``Racial Traits`` and is not a race.
            if heading and heading.group("name").strip().casefold() != "racial":
                race = self._new_race(heading.group("name"))
                races.append(race)
                last_field = None
                in_final_trait = False
                continue

            if race is None:
                continue

            labelled = self._labelled_value.fullmatch(line)
            if labelled and self._is_labelled_entry(
                labelled.group("label").strip(), has_bullet, last_field
            ):
                label = labelled.group("label").strip()
                value = labelled.group("value").strip()
                is_final_trait = self._known_languages.fullmatch(label) is not None
                if is_final_trait:
                    # PDFs append the next page's race name and number to this
                    # final trait (for example, ``Common. Dwarf 19``).
                    value = self._clean_final_trait_value(value)
                metadata_label = self._metadata_by_casefold.get(label.casefold())
                if metadata_label is not None:
                    metadata_key = self._key(metadata_label)
                    race["metadata"][metadata_key] = value
                    last_field = (race["metadata"], metadata_key)
                    in_final_trait = False
                else:
                    if is_final_trait:
                        label = "Known Languages"
                    trait = {"name": label, "description": value}
                    race["traits"].append(trait)
                    last_field = (trait, "description")
                if is_final_trait:
                    if self._incomplete_languages.search(value):
                        in_final_trait = True
                    else:
                        # Descriptive two-column prose follows this final trait,
                        # before the next ``<race> Racial Traits`` heading.
                        race = None
                        last_field = None
                        in_final_trait = False
            elif in_final_trait:
                cleaned = self._clean_final_trait_value(line)
                self._append_continuation(last_field, cleaned)
                if not self._incomplete_languages.search(cleaned):
                    race = None
                    last_field = None
                    in_final_trait = False
            else:
                self._append_continuation(last_field, line)

        return races
