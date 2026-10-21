# from lastarctoolkit.cli import lastArcCLI
from lastarctoolkit.dataExtractors import pdfParserV1


def main() -> None:
    parser = pdfParserV1(
        "/home/ricardom/Downloads/Last_Arc_Tactics_Analogue_(Demo_Version).pdf"
    )
    print(parser.parseMonsters())
    print(parser.parseRaces())
    print(parser.parseClasses())
    print(parser.parseEquipage())
    print(parser.parseTechnicks())
    print(parser.parseSkills())
    print(parser.parseMagick())
    print(parser.parsePerformances())
