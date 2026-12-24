"""High Arcana <-> Magick spell compatibility rules for Last Arc."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

_RANGE_PATTERN = re.compile(
    r"\bwith(?:in)?\s+(?P<squares>\d+)\s+squares?\b",
    re.IGNORECASE,
)
_CONE_AREA_PATTERN = re.compile(
    r"\b(?P<squares>\d+)\s*-?\s*square\s+cone\b",
    re.IGNORECASE,
)
_SELF_CENTERED_TARGET_PATTERN = re.compile(
    r"^\s*all\s+(?:enemies|allies|creatures)\s+(?:in|within)\s+"
    r"(?:a\s+)?(?P<squares>\d+)\s*-?\s*squares?(?:\s+cone)?\b",
    re.IGNORECASE,
)
_SELF_ONLY_TARGET_PATTERN = re.compile(r"^\s*you\.?\s*$", re.IGNORECASE)
_SINGLE_CREATURE_TARGET_PATTERN = re.compile(
    r"\b(?:one|a\s+single)\s+"
    r"(?:(?:living|unconscious|summoned|willing|allied|enemy|hostile|friendly|object\s+or)[,\s]+)*"
    r"creature\b",
    re.IGNORECASE,
)
_DAMAGE_DICE_PATTERN = re.compile(
    r"(?<!\w)(?P<count>\d+)d(?P<sides>\d+)\s+(?:[a-z]+\s+)?damage\b",
    re.IGNORECASE,
)
_SCALING_DURATION_PATTERN = re.compile(
    r"(?:\b(?:for|to|lasts\s+for)\s+)(?P<amount>\d+)\s+(?P<unit>turns?|rounds?|minutes?|hours?)\b",
    re.IGNORECASE,
)
_ZONE_AREA_PATTERN = re.compile(
    r"(?:all\s+squares\s+within\s+(?P<zone>\d+)\s+squares?"
    r"|area\s+increases\s+to\s+(?P<area>\d+)\s+squares?"
    r"|within\s+(?P<around>\d+)\s+squares?\s+of\s+you)",
    re.IGNORECASE,
)
_ADJACENT_AURA_PATTERN = re.compile(
    r"\badjacent\s+creatures\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class HighArcanaCompatibility:
    """Result of checking whether a High Arcana can modify a Magick spell."""

    arcana_name: str
    compatible: bool
    reason: str
    effect_summary: str | None = None
    note: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize into a JSON-friendly dictionary."""

        payload: dict[str, Any] = {
            "name": self.arcana_name,
            "compatible": self.compatible,
            "reason": self.reason,
        }
        if self.effect_summary:
            payload["effect_summary"] = self.effect_summary
        if self.note:
            payload["note"] = self.note
        return payload


def _extract_spell_fields(spell: Mapping[str, Any] | Any) -> dict[str, Any]:
    """Normalize a serialized spell dict or ORM :class:`Magick` into a plain dict."""

    if isinstance(spell, Mapping):
        dc_effects = list(spell.get("dc_effects") or [])
        return {
            "id": spell.get("id"),
            "name": str(spell.get("name") or "").strip(),
            "school": str(spell.get("school") or "").strip(),
            "mp_cost": int(spell.get("mp_cost") or 0),
            "description": str(spell.get("description") or "").strip(),
            "time": str(spell.get("time") or "").strip(),
            "target": str(spell.get("target") or "").strip(),
            "check": str(spell.get("check") or "").strip(),
            "special": str(spell.get("special") or "").strip(),
            "dc_effects": [
                {
                    "dc": int(e.get("dc", 0)),
                    "description": str(e.get("description") or "").strip(),
                }
                for e in dc_effects
                if isinstance(e, Mapping)
            ],
        }

    school_obj = getattr(spell, "school", None)
    school_name = (
        school_obj.name
        if school_obj is not None and hasattr(school_obj, "name")
        else (str(school_obj) if isinstance(school_obj, str) else "")
    )
    raw_dcs = getattr(spell, "dc_effects", None) or []
    return {
        "id": getattr(spell, "id", None),
        "name": str(getattr(spell, "name", "") or "").strip(),
        "school": school_name.strip(),
        "mp_cost": int(getattr(spell, "mp_cost", 0) or 0),
        "description": str(getattr(spell, "description", "") or "").strip(),
        "time": str(getattr(spell, "time", "") or "").strip(),
        "target": str(getattr(spell, "target", "") or "").strip(),
        "check": str(getattr(spell, "check", "") or "").strip(),
        "special": str(getattr(spell, "special", "") or "").strip(),
        "dc_effects": [
            {
                "dc": int(getattr(e, "dc", 0) or 0),
                "description": str(getattr(e, "description", "") or "").strip(),
            }
            for e in raw_dcs
        ],
    }


def _extract_arcana_fields(arcana: Mapping[str, Any] | Any) -> dict[str, Any]:
    """Normalize a High Arcana dict, ORM model, or bare name into a plain dict."""

    if isinstance(arcana, str):
        return {"id": None, "name": arcana.strip(), "description": ""}
    if isinstance(arcana, Mapping):
        return {
            "id": arcana.get("id"),
            "name": str(arcana.get("name") or "").strip(),
            "description": str(arcana.get("description") or "").strip(),
        }
    return {
        "id": getattr(arcana, "id", None),
        "name": str(getattr(arcana, "name", "") or "").strip(),
        "description": str(getattr(arcana, "description", "") or "").strip(),
    }


def _spell_rules_text(spell_data: Mapping[str, Any]) -> str:
    dc_text = " ".join(
        effect.get("description", "")
        for effect in spell_data.get("dc_effects", ())
    )
    return " ".join(
        part
        for part in (
            spell_data.get("check", ""),
            dc_text,
            spell_data.get("special", ""),
        )
        if part
    )


def _detect_spell_range(target: str) -> int | None:
    """Return casting range in squares if *target* specifies a ranged target (not self/area)."""

    if not target or _SELF_ONLY_TARGET_PATTERN.match(target):
        return None
    if _SELF_CENTERED_TARGET_PATTERN.match(target) or _CONE_AREA_PATTERN.search(target):
        return None
    match = _RANGE_PATTERN.search(target)
    if not match:
        return None
    squares = int(match.group("squares"))
    return squares if squares > 0 else None


def _detect_targeted_area(spell_data: Mapping[str, Any]) -> tuple[bool, str | None]:
    """Return ``(has_area, detail_label)`` for primary targeted area spells."""

    target = spell_data.get("target", "")
    rules_text = _spell_rules_text(spell_data)

    cone_match = _CONE_AREA_PATTERN.search(target)
    if cone_match:
        squares = int(cone_match.group("squares"))
        return True, f"{squares}-square cone → {squares * 2}-square cone"

    radius_match = _SELF_CENTERED_TARGET_PATTERN.match(target)
    if radius_match:
        squares = int(radius_match.group("squares"))
        return True, f"{squares}-square radius → {squares * 2}-square radius"

    if "this is an area effect" in rules_text.lower():
        return True, "Doubles the spell's targeted area (excluding secondary effects)"

    if _SELF_ONLY_TARGET_PATTERN.match(target):
        zone_match = _ZONE_AREA_PATTERN.search(rules_text)
        if zone_match:
            raw_val = (
                zone_match.group("zone")
                or zone_match.group("area")
                or zone_match.group("around")
            )
            if raw_val:
                squares = int(raw_val)
                return True, f"{squares}-square area → {squares * 2}-square area"
        if _ADJACENT_AURA_PATTERN.search(rules_text):
            return True, "Doubles the spell's targeted area around the caster"

    return False, None


def _detect_damage_dice(spell_data: Mapping[str, Any]) -> list[tuple[int, int]]:
    """Return distinct ``(count, sides)`` damage dice rolled by the spell."""

    dc_text = " ".join(
        effect.get("description", "")
        for effect in spell_data.get("dc_effects", ())
    )
    source = f"{spell_data.get('check', '')} {dc_text}"
    matches = [
        (int(m.group("count")), int(m.group("sides")))
        for m in _DAMAGE_DICE_PATTERN.finditer(source)
        if int(m.group("count")) > 0 and int(m.group("sides")) > 0
    ]
    # Preserve order while deduplicating
    return list(dict.fromkeys(matches))


def _detect_scaling_duration(
    spell_data: Mapping[str, Any],
) -> tuple[int, int, str] | None:
    """Return ``(min_val, max_val, unit)`` when DC tiers scale a numeric duration."""

    dc_effects = spell_data.get("dc_effects") or []
    if len(dc_effects) < 2:
        return None

    found: list[tuple[int, str]] = []
    for effect in dc_effects:
        desc = effect.get("description", "")
        for match in _SCALING_DURATION_PATTERN.finditer(desc):
            amount = int(match.group("amount"))
            raw_unit = match.group("unit").lower()
            unit = raw_unit if raw_unit.endswith("s") else f"{raw_unit}s"
            if amount > 0:
                found.append((amount, unit))

    if len(found) < 2:
        return None

    distinct_amounts = sorted({amount for amount, _ in found})
    if len(distinct_amounts) < 2:
        return None

    primary_unit = found[0][1]
    return distinct_amounts[0], distinct_amounts[-1], primary_unit


def _targets_single_creature(target: str) -> bool:
    """Return ``True`` if *target* selects a single creature."""

    if not target or _SELF_ONLY_TARGET_PATTERN.match(target):
        return False
    if target.lstrip().lower().startswith("all "):
        return False
    return _SINGLE_CREATURE_TARGET_PATTERN.search(target) is not None


def _resolve_arcana_rule_key(name: str, description: str) -> str:
    """Resolve canonical High Arcana rule key by name or description keywords."""

    folded_name = name.casefold().strip()
    if folded_name == "adamant spell":
        return "adamant"
    if folded_name == "distant spell":
        return "distant"
    if folded_name == "enlarged spell":
        return "enlarged"
    if folded_name == "intensified spell":
        return "intensified"
    if folded_name == "lingering spell":
        return "lingering"
    if folded_name in {"multi-spell", "multi spell", "multispell"}:
        return "multi"

    # Fallback heuristic for homebrew/supplement High Arcana
    folded_desc = description.casefold()
    if "break gauge" in folded_desc and "spellcraft" in folded_desc:
        return "adamant"
    if "double" in folded_desc and "range" in folded_desc:
        return "distant"
    if "double" in folded_desc and "area" in folded_desc:
        return "enlarged"
    if "damage dice" in folded_desc:
        return "intensified"
    if "duration" in folded_desc and ("scaling" in folded_desc or "double" in folded_desc):
        return "lingering"
    if "additional creatures" in folded_desc and "single creature" in folded_desc:
        return "multi"

    return "unknown"


def evaluate_high_arcana_compatibility(
    spell: Mapping[str, Any] | Any,
    arcana: Mapping[str, Any] | Any,
) -> HighArcanaCompatibility:
    """Evaluate whether *arcana* is compatible with *spell* under Last Arc rules."""

    spell_data = _extract_spell_fields(spell)
    arcana_data = _extract_arcana_fields(arcana)
    arcana_name = arcana_data["name"]
    rule_key = _resolve_arcana_rule_key(arcana_name, arcana_data["description"])

    has_spellcraft_check = bool(
        "spellcraft" in spell_data["check"].lower()
        or "spellcraft" in spell_data["description"].lower()
        or spell_data["dc_effects"]
    )
    range_squares = _detect_spell_range(spell_data["target"])
    has_area, area_detail = _detect_targeted_area(spell_data)
    damage_dice = _detect_damage_dice(spell_data)
    scaling_duration = _detect_scaling_duration(spell_data)
    single_creature = _targets_single_creature(spell_data["target"])

    if rule_key == "adamant":
        if has_spellcraft_check:
            return HighArcanaCompatibility(
                arcana_name=arcana_name,
                compatible=True,
                reason="Spell requires a Spellcraft check.",
                effect_summary="Ignore Break Gauge penalties to the Spellcraft check.",
            )
        return HighArcanaCompatibility(
            arcana_name=arcana_name,
            compatible=False,
            reason="Spell does not require a Spellcraft check.",
        )

    if rule_key == "distant":
        if range_squares is not None:
            return HighArcanaCompatibility(
                arcana_name=arcana_name,
                compatible=True,
                reason=f"Spell has a {range_squares}-square targeting range.",
                effect_summary=(
                    f"Doubles casting range ({range_squares} sq → {range_squares * 2} sq)."
                ),
            )
        return HighArcanaCompatibility(
            arcana_name=arcana_name,
            compatible=False,
            reason="Only applies to spells with a numeric targeting range (not self-only or caster-centered areas).",
        )

    if rule_key == "enlarged":
        if has_area:
            return HighArcanaCompatibility(
                arcana_name=arcana_name,
                compatible=True,
                reason="Spell has a primary targeted area of effect.",
                effect_summary=area_detail
                or "Doubles the spell's targeted area.",
                note="Does not expand secondary splash effects.",
            )
        return HighArcanaCompatibility(
            arcana_name=arcana_name,
            compatible=False,
            reason="Spell does not have a primary targeted area (secondary effects are excluded).",
        )

    if rule_key == "intensified":
        if damage_dice:
            sides_set = {sides for _, sides in damage_dice}
            if len(sides_set) == 1:
                sides = next(iter(sides_set))
                counts = sorted({count for count, _ in damage_dice})
                if len(counts) == 1:
                    c = counts[0]
                    summary = f"Doubles damage dice ({c}d{sides} → {c * 2}d{sides})."
                else:
                    summary = (
                        f"Doubles damage dice ({counts[0]}d{sides}–{counts[-1]}d{sides}"
                        f" → {counts[0] * 2}d{sides}–{counts[-1] * 2}d{sides})."
                    )
            else:
                summary = "Doubles the number of damage dice rolled."
            return HighArcanaCompatibility(
                arcana_name=arcana_name,
                compatible=True,
                reason="Spell rolls damage dice.",
                effect_summary=summary,
            )
        return HighArcanaCompatibility(
            arcana_name=arcana_name,
            compatible=False,
            reason="Spell does not roll damage dice.",
        )

    if rule_key == "lingering":
        if scaling_duration is not None:
            min_d, max_d, unit = scaling_duration
            return HighArcanaCompatibility(
                arcana_name=arcana_name,
                compatible=True,
                reason=f"Spell has a scaling duration ({min_d}–{max_d} {unit}).",
                effect_summary=(
                    f"Doubles scaling duration ({min_d}–{max_d} {unit}"
                    f" → {min_d * 2}–{max_d * 2} {unit})."
                ),
            )
        return HighArcanaCompatibility(
            arcana_name=arcana_name,
            compatible=False,
            reason="Only affects spells with a scaling duration across DC tiers.",
        )

    if rule_key == "multi":
        if single_creature:
            note = (
                "Areas of effect may not overlap when using Multi-Spell."
                if has_area
                else None
            )
            return HighArcanaCompatibility(
                arcana_name=arcana_name,
                compatible=True,
                reason="Spell targets a single creature.",
                effect_summary="Target additional creatures equal to your Mnd modifier (min 1).",
                note=note,
            )
        return HighArcanaCompatibility(
            arcana_name=arcana_name,
            compatible=False,
            reason="Only works with spells that target a single creature.",
        )

    # Unknown / custom High Arcana: cannot deterministically disqualify
    return HighArcanaCompatibility(
        arcana_name=arcana_name,
        compatible=False,
        reason="Custom High Arcana compatibility must be verified with the GM.",
    )


def evaluate_spell_high_arcana(
    spell: Mapping[str, Any] | Any,
    high_arcana_entries: Iterable[Mapping[str, Any] | Any],
    *,
    only_compatible: bool = False,
) -> list[dict[str, Any]]:
    """Evaluate all *high_arcana_entries* against *spell*."""

    results: list[dict[str, Any]] = []
    for entry in high_arcana_entries:
        arcana_data = _extract_arcana_fields(entry)
        verdict = evaluate_high_arcana_compatibility(spell, arcana_data)
        if only_compatible and not verdict.compatible:
            continue
        item = verdict.to_dict()
        if arcana_data["id"] is not None:
            item["id"] = arcana_data["id"]
        if arcana_data["description"]:
            item["description"] = arcana_data["description"]
        results.append(item)
    return results


def evaluate_high_arcana_spells(
    arcana: Mapping[str, Any] | Any,
    spells: Iterable[Mapping[str, Any] | Any],
    *,
    only_compatible: bool = True,
) -> list[dict[str, Any]]:
    """Evaluate all *spells* against a single *arcana*."""

    arcana_data = _extract_arcana_fields(arcana)
    results: list[dict[str, Any]] = []
    for spell in spells:
        spell_data = _extract_spell_fields(spell)
        if not spell_data["name"]:
            continue
        # Skip empty stub spells
        if not (
            spell_data["description"]
            or spell_data["time"]
            or spell_data["target"]
            or spell_data["check"]
            or spell_data["dc_effects"]
            or spell_data["special"]
        ):
            continue
        verdict = evaluate_high_arcana_compatibility(spell_data, arcana_data)
        if only_compatible and not verdict.compatible:
            continue
        item: dict[str, Any] = {
            "id": spell_data["id"],
            "name": spell_data["name"],
            "school": spell_data["school"],
            "mp_cost": spell_data["mp_cost"],
            "time": spell_data["time"],
            "target": spell_data["target"],
            "compatible": verdict.compatible,
            "reason": verdict.reason,
        }
        if verdict.effect_summary:
            item["effect_summary"] = verdict.effect_summary
        if verdict.note:
            item["note"] = verdict.note
        results.append(item)
    return results


__all__ = [
    "HighArcanaCompatibility",
    "evaluate_high_arcana_compatibility",
    "evaluate_high_arcana_spells",
    "evaluate_spell_high_arcana",
]
