"""Commands for retrieving monster sections from the source PDF."""

from lastarctoolkit.dataExtractors import pdfParserV1


def list_monsters(parser: pdfParserV1, section: str):
    """Retrieve the monsters in *section* from ``parser``'s PDF."""

    return parser.retrieveSection(section)
