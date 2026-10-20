import sys

from lastarctoolkit.cli import lastArcCLI
from lastarctoolkit.dataExtractors import pdfparser


def main() -> None:
    parser = pdfparser(
        "/home/ricardom/Downloads/Last_Arc_Tactics_Analogue_(Demo_Version).pdf"
    )
    print(parser.retrieveSection("Chapter 16: Bestiary"))
