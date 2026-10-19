"""Commands for retrieving monster sections from the source PDF."""

from lastarctoolkit.dataExtractors.pdfparser import pdfparser


def list_monsters(parser: pdfparser, section: str):
    """Retrieve the monsters in *section* from ``parser``'s PDF."""

    return parser.retrieveSection(section)
