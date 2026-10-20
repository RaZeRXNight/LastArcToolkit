"""Known PDF monster-extraction edge cases to cover with tests later."""

import pytest
from lastarctoolkit.dataExtractors import pdfparser

PARSER_EDGE_CASES = [
    "Header senses are sometimes extracted into header.description instead of header.senses.",
    "Header language declarations are sometimes extracted into header.description.",
    "Wrapped technick names can be split into multiple list entries, such as "
    "'Skill' and 'Focus (unarmed)'.",
    "Wrapped technick names can split compound names, such as 'Weapon Proficiency', "
    "'Rapid Counter', and 'Shake it Off'.",
    "Wrapped skills can become malformed key/value pairs, such as 'light': 'Weapon'.",
    "Wrapped skill names can be split from their specialisation, such as "
    "'lore': '(terrestrial)' or '(oratory)': '+18'.",
    "A skill value can contain its skill name and bonus together, such as "
    "'lore': '(occult) +8'.",
    "Some valid stat blocks omit Fort and Will defences, as with Owlbear.",
    "Displayed parser output is Python-repr style rather than valid JSON.",
    "Rendered or copied output may appear to omit delimiters, such as the comma "
    "between Djinn, Thunder MP and Init.",
]


def test_largeSection():
    parser = pdfparser(
        "/home/ricardom/Downloads/Last_Arc_Tactics_Analogue_(Demo_Version).pdf"
    )
