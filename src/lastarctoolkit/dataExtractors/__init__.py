import re
from abc import ABC
from copy import Error

import pymupdf

from lastarctoolkit.dataExtractors.parsers.classParser import classParser
from lastarctoolkit.dataExtractors.parsers.equipageParser import equipageParser
from lastarctoolkit.dataExtractors.parsers.magickParser import magickParser
from lastarctoolkit.dataExtractors.parsers.monsterParser import monsterParser
from lastarctoolkit.dataExtractors.parsers.performanceParser import performanceParser
from lastarctoolkit.dataExtractors.parsers.raceParser import raceParser
from lastarctoolkit.dataExtractors.parsers.skillParser import skillParser
from lastarctoolkit.dataExtractors.parsers.technickParser import technickParser


class pdfparser(ABC):
    """Base interface for PDF parser implementations."""

    doc: pymupdf.Document
    _pii_lines = (
        re.compile(
            r"^\s*(?:demo\s+)?v(?:ersion)?\.?\d+(?:\.\d+)*\s+"
            r"\d{1,2}/\d{1,2}/\d{2,4}\s*$",
            re.IGNORECASE,
        ),
        re.compile(r"^\s*demo\s+version\s*$", re.IGNORECASE),
        re.compile(r"^.*\(\s*order\s*#\s*[\w-]+\s*\)\s*$", re.IGNORECASE),
    )
    _page_furniture_lines = (
        re.compile(r"^\s*\d{1,3}\s*$"),
        re.compile(r"^\s*chapter\s+\d+\s*:?\s*$", re.IGNORECASE),
        re.compile(r"^\s*ch\.?\s*\d+\s*:?\s+allies\s*$", re.IGNORECASE),
        re.compile(r"^\s*&\s*adversaries\s*$", re.IGNORECASE),
        re.compile(r"^\s*races(?:\s+\d{1,3})?\s*$", re.IGNORECASE),
        re.compile(
            r"^\s*chapter\s+\d+\s*:?\s+races(?:\s+\d{1,3})?\s*$",
            re.IGNORECASE,
        ),
    )
    _chapter_key_pattern = re.compile(r"^chapter\s+\d+\s*:", re.IGNORECASE)
    _chapter_opener_pattern = re.compile(
        r"^CHAPTER\s+(?P<number>\d+)\s*:(?:\s*(?P<title>.+))?$"
    )

    def __init__(self, path: str = ""):
        self.pdfPath = path
        self.doc = pymupdf.open(path)
        self._sectionHashMap: dict[str, tuple[int, int]] | None = None

    def createSectionHashMap(self) -> dict[str, tuple[int, int]]:
        cached = getattr(self, "_sectionHashMap", None)
        if cached is not None:
            return cached

        sections = self.getSections()
        sectionHashMap: dict[str, tuple[int, int]] = {}

        doc_name = getattr(self.doc, "name", getattr(self, "pdfPath", ""))
        print(f"Loading ${doc_name}...")
        for section in sections:
            if not section:
                continue
            sectionHashMap[section.lower()] = self._getSection(section)

        if not any(
            self._chapter_key_pattern.match(key) for key in sectionHashMap
        ):
            sectionHashMap.update(self._scan_chapter_headings())

        self._sectionHashMap = sectionHashMap
        return sectionHashMap

    def _scan_chapter_headings(self) -> dict[str, tuple[int, int]]:
        """Derive chapter page ranges by scanning uppercase chapter opener pages.

        Used as a fallback when the PDF table of contents does not include
        chapter-level bookmarks (e.g. Rules Cyclopedia v.03+).
        """

        chapters: list[tuple[int, str]] = []
        total_pages = 0

        for page_index, page in enumerate(self.doc):
            total_pages = page_index + 1
            lines = [
                re.sub(r"\s+", " ", raw.replace("\xa0", " ")).strip()
                for raw in page.get_text().splitlines()
                if raw.strip()
            ]
            for line_index, line in enumerate(lines):
                match = self._chapter_opener_pattern.fullmatch(line)
                if match is None:
                    continue
                chapter_number = match.group("number")
                title = (match.group("title") or "").strip()
                if not title:
                    cursor = line_index + 1
                    while (
                        cursor < len(lines)
                        and self._chapter_opener_pattern.fullmatch(lines[cursor])
                        is not None
                    ):
                        cursor += 1
                    if cursor < len(lines):
                        title = lines[cursor].strip()
                if title:
                    key = f"chapter {chapter_number}: {title}".lower()
                    chapters.append((page_index, key))
                break

        ranges: dict[str, tuple[int, int]] = {}
        for pos, (start_page, key) in enumerate(chapters):
            end_page = (
                chapters[pos + 1][0]
                if pos + 1 < len(chapters)
                else total_pages
            )
            ranges[key] = (start_page, end_page)
        return ranges

    def getSections(self, minimumLevel=1) -> list[str]:
        sections = []
        for x in self.doc.get_toc():
            if x and x[0] <= minimumLevel:
                sections.append(x[1])
        return sections

    def sanitize(
        self, startPage: int, endPage: int, *, preserve_numbers: bool = False
    ) -> str:
        """Extract a page range without purchaser data or page furniture."""

        text = "\n".join(page.get_text()
                         for page in self.doc.pages(startPage, endPage))
        furniture = (
            self._page_furniture_lines[1:]
            if preserve_numbers
            else self._page_furniture_lines
        )
        return "\n".join(
            line
            for line in text.splitlines()
            if not any(
                pattern.fullmatch(line) for pattern in (*self._pii_lines, *furniture)
            )
        )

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


class pdfParserV1(pdfparser):
    """First-edition parser for Last Arc source PDFs."""

    def __init__(self, path: str = ""):
        super().__init__(path)

    def parseMonsters(self):
        bookHash = self.createSectionHashMap()
        npcs = bookHash["chapter 15: allies and adversaries"]
        bestiary = bookHash["chapter 16: bestiary"]

        startPage = min(npcs[0], bestiary[0])
        endPage = max(npcs[1], bestiary[1])
        text = self.sanitize(startPage, endPage)

        return monsterParser(text).parse()

    def parseRaces(self):
        """Extract the Chapter 2 race entries from this source book."""

        bookHash = self.createSectionHashMap()
        races = bookHash["chapter 2: races"]
        text = self.sanitize(races[0], races[1])

        return raceParser(text).parse()

    def parseClasses(self):
        """Extract the Chapter 3 base-class entries from this source book."""

        bookHash = self.createSectionHashMap()
        classes = bookHash["chapter 3: base classes"]
        # Unlike ordinary page furniture, the progression table's levels are
        # meaningful lines containing only numbers.
        text = self.sanitize(classes[0], classes[1], preserve_numbers=True)
        return classParser(text).parse()

    def parseSkills(self):
        """Extract the Chapter 5 skill entries from this source book."""

        bookHash = self.createSectionHashMap()
        skills = bookHash["chapter 5: skills"]
        text = self.sanitize(skills[0], skills[1], preserve_numbers=True)
        return skillParser(text).parse()

    def parseTechnicks(self):
        """Extract the Chapter 6 technick entries from this source book."""

        bookHash = self.createSectionHashMap()
        technicks = bookHash["chapter 6: technicks"]
        text = self.sanitize(technicks[0], technicks[1])
        return technickParser(text).parse()

    def parseEquipage(self):
        """Extract the Chapter 7 equipage entries from this source book."""

        bookHash = self.createSectionHashMap()
        equipage = bookHash["chapter 7: equipage"]
        text = self.sanitize(equipage[0], equipage[1], preserve_numbers=True)
        return equipageParser(text).parse()

    def parseMagick(self):
        """Extract the Chapter 8 magick entries from this source book."""

        bookHash = self.createSectionHashMap()
        magick = bookHash["chapter 8: magick"]
        text = self.sanitize(magick[0], magick[1])
        return magickParser(text).parse()

    def parsePerformances(self):
        """Extract the Chapter 9 performance entries from this source book."""

        bookHash = self.createSectionHashMap()
        performances = bookHash["chapter 9: performances"]
        text = self.sanitize(performances[0], performances[1])
        return performanceParser(text).parse()
