"""Labels used while extracting skill entries from source text."""

SkillNames = (
    "Acrobatics",
    "Alchemy",
    "Athletics",
    "Deception",
    "Disable",
    "Lore",
    "Medicine",
    "Perception",
    "Perform",
    "Persuasion",
    "Pilot",
    "Ride",
    "Smithing",
    "Spellcraft",
    "Stealth",
    "Survival",
    "1-Handed",
    "2-Handed",
    "Light Weapon",
    "Ranged",
    "Unarmed",
)

WeaponSkillNames = (
    "1-Handed",
    "2-Handed",
    "Light Weapon",
    "Ranged",
    "Unarmed",
)

SkillTableAliases: dict[str, str] = {
    "1-handed": "1-Handed",
    "2-handed": "2-Handed",
    "light wpn": "Light Weapon",
}

SkillAttributes = ("Str", "Agi", "Vit", "Int", "Mnd", "Chr")

SkillClasses = ("Bard", "Initiate", "Mage", "Ranger", "Rogue", "Warrior")

SkillHeaderFlags = (
    "Armour Check Penalty",
    "Armor Check Penalty",
    "Trained Only",
    "You must be trained in this skill to use it.",
    "This must be a class skill to use untrained.",
    "Trained Only; Armour Check Penalty",
    "Trained Only; Armor Check Penalty",
)

SkillFooterLabels = (
    "Additional",
    "Special",
    "Time",
    "Retry",
)

SkillInlineLabels = (
    "Example",
    "Deep Tracks",
    "Shallow Tracks",
    "Contextual Tracks",
)

SkillEmbeddedTableHeadings = (
    "Device DC Examples",
)
