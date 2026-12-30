"""Shared text-normalisation and splitting helpers for PDF parsers."""

from __future__ import annotations

import re

__all__ = [
    "clean_lines",
    "join_lines",
    "parse_crafting_recipe",
    "split_comma_values",
]


_CRAFTING_RECIPE_PATTERN = re.compile(
    r"^(?P<skill>[A-Za-z][A-Za-z ]+?)\s*:\s*"
    r"(?:DC\s*)?(?P<dc>\d+|N/?A)"
    r"(?:\s*\((?P<materials>[^)]+)\))?\.?$",
    re.IGNORECASE,
)
_LEADING_MAT_QTY = re.compile(r"^(?P<qty>\d+)\s+(?P<name>[A-Za-z].+)$")
_TRAILING_MAT_QTY = re.compile(r"^(?P<name>[A-Za-z].+?)\s+(?P<qty>\d+)$")


def parse_crafting_recipe(crafting_text: str | None) -> dict[str, object] | None:
    """Parse an Equipage crafting string into ``{skill, dc, materials}``.

    Handles formats such as ``"Smithing: DC 15"``,
    ``"Alchemy: DC 25 (2 Poison Bulb)"``,
    ``"Smithing: DC 40 (Daemon Heart, Orichalcum 2)"``, and ``"Alchemy: N/A"``.
    Returns ``None`` when *crafting_text* is empty or does not match a recipe.
    """

    if not crafting_text or not isinstance(crafting_text, str):
        return None
    cleaned = re.sub(
        r"\s+", " ", crafting_text.replace("\xa0", " ").replace("\u2002", " ")
    ).strip()
    if not cleaned:
        return None

    match = _CRAFTING_RECIPE_PATTERN.fullmatch(cleaned)
    if match is None:
        return None

    skill = match.group("skill").strip()
    raw_dc = match.group("dc").strip()
    dc = int(raw_dc) if raw_dc.isdigit() else None

    materials: list[dict[str, object]] = []
    raw_materials = match.group("materials")
    if raw_materials:
        for token in split_comma_values(raw_materials):
            entry = token.strip().rstrip(".")
            if not entry:
                continue
            qty = 1
            name = entry
            lead = _LEADING_MAT_QTY.fullmatch(entry)
            trail = _TRAILING_MAT_QTY.fullmatch(entry)
            if lead:
                qty = int(lead.group("qty"))
                name = lead.group("name").strip()
            elif trail:
                qty = int(trail.group("qty"))
                name = trail.group("name").strip()
            if name:
                materials.append({"name": name, "quantity": qty})

    return {"skill": skill, "dc": dc, "materials": materials}


def join_lines(lines: list[str]) -> str:
    """Normalise non-breaking spaces and whitespace runs, joining non-empty lines."""

    return " ".join(
        re.sub(r"\s+", " ", line.replace("\xa0", " ")).strip()
        for line in lines
        if line.strip()
    )


def clean_lines(
    text: str,
    furniture: tuple[re.Pattern[str], ...] = (),
    *,
    strip_digits: bool = True,
) -> list[str]:
    """Split *text* into normalised lines, skipping blanks, furniture, and optional page digits."""

    lines: list[str] = []
    for raw_line in text.splitlines():
        line = re.sub(r"\s+", " ", raw_line.replace("\xa0", " ")).strip()
        if (
            not line
            or (strip_digits and line.isdigit())
            or any(pattern.fullmatch(line) for pattern in furniture)
        ):
            continue
        lines.append(line)
    return lines


def split_comma_values(
    value: str, *, strip_trailing_period: bool = False
) -> list[str]:
    """Split comma-separated values while keeping parenthesised/bracketed groups intact."""

    normalised = re.sub(
        r"\s+", " ", value.replace("\xa0", " ").replace("\u2002", " ")
    ).strip()
    values: list[str] = []
    item: list[str] = []
    paren_depth = 0
    bracket_depth = 0
    for character in normalised:
        if character == "(":
            paren_depth += 1
        elif character == ")" and paren_depth:
            paren_depth -= 1
        elif character == "[":
            bracket_depth += 1
        elif character == "]" and bracket_depth:
            bracket_depth -= 1

        if character == "," and paren_depth == 0 and bracket_depth == 0:
            cleaned = "".join(item).strip()
            if strip_trailing_period:
                cleaned = cleaned.rstrip(".")
            if cleaned:
                values.append(cleaned)
            item = []
        else:
            item.append(character)

    cleaned = "".join(item).strip()
    if strip_trailing_period:
        cleaned = cleaned.rstrip(".")
    if cleaned:
        values.append(cleaned)
    return values
