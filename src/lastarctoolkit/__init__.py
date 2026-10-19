from lastarctoolkit.pdfparser import pdfparser


def main() -> None:
    parser = pdfparser(
        "/home/ricardom/Downloads/Last_Arc_Tactics_Analogue_(Demo_Version).pdf"
    )
    parser.parsePDF()
    print("Hello from lastarctoolkit!")
