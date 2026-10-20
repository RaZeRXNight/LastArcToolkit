from copy import Error

import pymupdf

from lastarctoolkit.dataExtractors.parsers import monsterParser


class pdfparser:
    doc: pymupdf.Document

    def __new__(cls, path=""):
        cls.pdfPath = path
        cls.doc = pymupdf.open(path)
        return super().__new__(cls)

    def parseMonsters(self):
        bookHash = self.createSectionHashMap()
        npcs = self.retrieveSection("Chapter 15: Allies and Adversaries")
        bestiary = self.retrieveSection("Chapter 16: Bestiary")

    def retrieveSection(self, section: str) -> tuple[str, tuple[int, int]]:

        sectionHashMap = self.createSectionHashMap()
        pages = sectionHashMap[section.lower()]

        for page in self.doc.pages(pages[0], pages[1]):
            text = page.get_text()

        return (section, pages)

    def createSectionHashMap(self) -> dict[str, tuple[int, int]]:
        sections = self.getSections()
        sectionHashMap = {}

        print(f"Loading ${self.doc.name}...")
        for section in sections:
            if not section:
                continue
            sectionHashMap[section.lower()] = self._getSection(section)

        return sectionHashMap

    def getSections(self) -> list[str]:
        sections = [x[1] for x in self.doc.get_toc()]
        return sections

    def _getSection(self, section="") -> tuple[int, int]:
        """
        Extracts the Section specified by the section argument
        """

        if not section:
            raise ValueError("Value most not be empty")

        contents = self.doc.get_toc()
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
