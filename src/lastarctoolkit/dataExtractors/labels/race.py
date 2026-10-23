"""Labels used while extracting racial-trait entries from source text."""

# These describe a race as a whole instead of an individual racial trait.
# Keep the source-facing spelling here; the parser converts it to a stable
# snake_case key in its output.
RaceMetadata = (
    "Attribute Adjustments",
    "Attribute Caps",
    "Size",
    "Speed",
    "Movement",
    "Languages",
    "Vision",
)

# A race entry is introduced by a heading such as ``Dwarven Racial Traits``.
raceLeader = "Racial Traits"

# PDF extraction may retain any of these glyphs before a named trait.
RaceTraitBullets = "•◆◇▪‣*"
