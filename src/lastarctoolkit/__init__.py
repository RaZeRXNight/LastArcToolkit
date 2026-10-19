import sys

from lastarctoolkit.cli.cli_tool import lastArcCLI
from lastarctoolkit.dataExtrators.pdfparser import pdfparser


def main() -> None:
    parser = pdfparser(
        "/home/ricardom/Downloads/Last_Arc_Tactics_Analogue_(Demo_Version).pdf"
    )
    cli = lastArcCLI(parser)
    cli.run(sys.argv[1:])
