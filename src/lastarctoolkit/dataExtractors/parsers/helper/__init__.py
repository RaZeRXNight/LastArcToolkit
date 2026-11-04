"""Shared text-normalisation and splitting helpers for PDF parsers."""

from __future__ import annotations

import re

__all__ = ["clean_lines", "join_lines", "split_comma_values"]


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
