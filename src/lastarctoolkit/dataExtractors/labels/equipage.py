"""Labels used while extracting equipage entries from source text."""

EquipageTables: dict[str, tuple[str, str]] = {
    "AXES": ("Axes", "weapon"),
    "BLUDGEONS": ("Bludgeons", "weapon"),
    "KNIVES": ("Knives", "weapon"),
    "POLEARMS": ("Polearms", "weapon"),
    "SWORDS": ("Swords", "weapon"),
    "BOWS": ("Bows", "weapon"),
    "CROSSBOWS": ("Crossbows", "crossbow"),
    "ARROWS": ("Arrows", "effect"),
    "BOLTS": ("Bolts", "effect"),
    "STAVES": ("Staves", "weapon"),
    "SHIELDS": ("Shields", "shield"),
    "LIGHT ARMOUR": ("Light Armour", "armour"),
    "HEAVY ARMOUR": ("Heavy Armour", "armour"),
    "MYSTIC ARMOUR": ("Mystic Armour", "mystic_armour"),
    "INSTRUMENTS": ("Instruments", "instrument"),
    "MASKS": ("Masks", "simple"),
    "TOMES": ("Tomes", "tome"),
    "WHIPS": ("Whips", "weapon"),
    "ACCESSORIES": ("Accessories", "accessory"),
    "POTIONS": ("Potions", "effect"),
    "POISONS": ("Poisons", "poison"),
    "BLACK MAGICK SCROLLS": ("Black Magick Scrolls", "effect"),
    "BLUE MAGICK SCROLLS": ("Blue Magick Scrolls", "effect"),
    "GREEN MAGICK SCROLLS": ("Green Magick Scrolls", "effect"),
    "RED MAGICK SCROLLS": ("Red Magick Scrolls", "effect"),
    "WHITE MAGICK SCROLLS": ("White Magick Scrolls", "effect"),
    "ORCHESTRAL SCORES": ("Orchestral Scores", "effect"),
    "PROSTHETICS": ("Prosthetics", "simple"),
    "ITEMS": ("General Equipment", "simple"),
    "MOUNTS": ("Mounts", "mount"),
    "RESOURCES": ("Resources", "resource"),
}

EquipageAvailabilities = (
    "Common",
    "Uncommon",
    "Rare",
    "Exotic",
    "Epic",
    "Legendary",
    "Mythic",
)

EquipageSizes = (
    "Fine",
    "Diminutive",
    "Tiny",
    "Small",
    "Medium",
    "Large",
    "Huge",
    "Gargantuan",
    "Colossal",
)

EquipagePoisonTypes = (
    "Contact",
    "Ingested",
    "Ingested/Injury",
    "Inhaled",
    "Injury",
)

EquipageCraftingSkills = ("Alchemy", "Smithing")

EquipageProseAliases: dict[str, str] = {
    "carnwhenhan": "Carnwenhan",
    "hand, hook": "Hand, Hook",
    "hook hand": "Hand, Hook",
    "hand, iron": "Hand, Iron",
    "iron hand": "Hand, Iron",
    "icebrand": "Ice Brand",
    "leg, iron": "Leg, Iron",
    "iron leg": "Leg, Iron",
    "leg, peg": "Leg, Peg",
    "peg leg": "Leg, Peg",
    "silver specs": "Silver Spectacles",
}

EquipageTraitBullets = "•◆◇▪‣*"
