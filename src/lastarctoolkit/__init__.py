import sys

from lastarctoolkit.cli import lastArcCLI
from lastarctoolkit.dataExtractors.pdfparser import pdfparser


def main() -> None:
    parser = pdfparser(
        "/home/ricardom/Downloads/Last_Arc_Tactics_Analogue_(Demo_Version).pdf"
    )
    parser.retrieveSection("constructs")
    parser.retrieveSection("celestials")
    parser.retrieveSection("beastkin")
    parser.retrieveSection("dragons")
    parser.retrieveSection("fae")
    parser.retrieveSection("elementals")
