from copy import Error

import pymupdf
from lastarctoolkit.dataExtrators import monsterParser
from lastarctoolkit.labelCatalogue import MonsterDefenseData, monsterLeader
import lastarctoolkit.dataExtrators.monsterParser


class pdfparser:
    pdfPath = ""

    def __new__(cls, path=""):
        cls.pdfPath = path
        return super().__new__(cls)

    def parsePDF(self):
        doc = pymupdf.open(self.pdfPath)
        sectionHashMap = self.createSectionHashMap(doc)

        pages = sectionHashMap["undead"]

        for page in doc.pages(pages[0], pages[1]):
            text = page.get_text()
            print(monsterParser.MonsterParser(text))

        doc.close()

    def createSectionHashMap(self, doc: pymupdf.Document) -> dict[str, tuple[int, int]]:
        sections = self._getSections(doc)
        sectionHashMap = {}

        print(f"Loading ${doc.name}...")
        for section in sections:
            if not section:
                continue
            sectionHashMap[section.lower()] = self._getSection(doc, section)

        return sectionHashMap

    def _getSections(self, doc: pymupdf.Document) -> list[str]:
        sections = [x[1] for x in doc.get_toc()]
        return sections

    def _getSection(self, doc: pymupdf.Document, section="") -> tuple[int, int]:
        """
        Extracts the Section specified by the section argument
        """

        if not section:
            raise ValueError("Value most not be empty")

        contents = doc.get_toc()
        contentLength = len(contents)

        # Start
        index, startLevel, startPage = 0, 0, 0
        endPage = 0

        # Iterates through the Table of Contents,
        # First grabs the starting Page if it can find the requested section
        # Then searches for the ending page if the next page is higher or same
        # level.
        while index < contentLength:
            if endPage:
                break

            entity = contents[index]
            currentLevel, currentTitle, currentPage = entity

            if currentTitle == section:
                startLevel = currentLevel
                startPage = currentPage - 1
                index += 1
                continue

            if startLevel and (currentLevel > startLevel):
                index += 1
                continue

            if startLevel and currentLevel <= startLevel and currentPage > startPage:
                endPage = currentPage - 1
                break

            index += 1

        if startPage == 0 and endPage == 0:
            raise Error("ERROR: Unable to Find Section")

        if startPage and not endPage:
            return (startPage, startPage)

        return (startPage, endPage)
