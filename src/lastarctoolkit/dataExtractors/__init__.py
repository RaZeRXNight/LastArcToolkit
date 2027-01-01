import re
from abc import ABC
from copy import Error

import pymupdf

from lastarctoolkit.dataExtractors.parsers.advancedClassParser import (
    advancedClassParser,
)
from lastarctoolkit.dataExtractors.parsers.aeonParser import aeonParser
from lastarctoolkit.dataExtractors.parsers.classParser import classParser
from lastarctoolkit.dataExtractors.parsers.equipageParser import equipageParser
from lastarctoolkit.dataExtractors.parsers.magickParser import magickParser
from lastarctoolkit.dataExtractors.parsers.monsterParser import monsterParser
from lastarctoolkit.dataExtractors.parsers.performanceParser import performanceParser
from lastarctoolkit.dataExtractors.parsers.raceParser import raceParser
from lastarctoolkit.dataExtractors.parsers.skillParser import skillParser
from lastarctoolkit.dataExtractors.parsers.talentParser import talentParser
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
        re.compile(r"^\s*npc\s+codex\s*$", re.IGNORECASE),
        re.compile(r"^\s*races(?:\s+\d{1,3})?\s*$", re.IGNORECASE),
        re.compile(
            r"^\s*chapter\s+\d+\s*:?\s+races(?:\s+\d{1,3})?\s*$",
            re.IGNORECASE,
        ),
    )
    _chapter_key_pattern = re.compile(
        r"^(?:chapter|ch\.?)\s+\d+\s*:", re.IGNORECASE
    )
    _chapter_prefix_pattern = re.compile(
        r"^(?:chapter|ch\.?)\s+\d+\s*:\s*", re.IGNORECASE
    )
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

    @staticmethod
    def _extract_two_column_page_text(page: pymupdf.Page) -> str:
        """Extract text blocks in natural top-to-bottom, left-to-right 2-column order."""

        blocks = [
            b
            for b in page.get_text("blocks")
            if b[6] == 0 and b[4].strip()
        ]
        if not blocks:
            return ""
        mid_x = page.rect.width / 2.0
        full_width = sorted(
            (b for b in blocks if b[0] < mid_x - 25 and b[2] > mid_x + 25),
            key=lambda b: (b[1], b[0]),
        )
        column_blocks = [
            b for b in blocks if not (b[0] < mid_x - 25 and b[2] > mid_x + 25)
        ]

        ordered: list[tuple] = []
        used_ids: set[int] = set()
        cursor_y = float("-inf")
        for fw in full_width:
            band_y = fw[1]
            band_cols = [
                b
                for idx, b in enumerate(column_blocks)
                if idx not in used_ids and cursor_y <= b[1] < band_y
            ]
            # Mark used indices for band blocks before emitting
            for idx, b in enumerate(column_blocks):
                if idx not in used_ids and cursor_y <= b[1] < band_y:
                    used_ids.add(idx)
            left = sorted(
                (b for b in band_cols if (b[0] + b[2]) / 2.0 < mid_x),
                key=lambda b: (b[1], b[0]),
            )
            right = sorted(
                (b for b in band_cols if (b[0] + b[2]) / 2.0 >= mid_x),
                key=lambda b: (b[1], b[0]),
            )
            ordered.extend(left)
            ordered.extend(right)

            # Emit any left-hand table cells vertically aligned with this full-width row
            row_left: list[tuple] = []
            for idx, b in enumerate(column_blocks):
                if idx in used_ids:
                    continue
                b_mid_y = (b[1] + b[3]) / 2.0
                if fw[1] - 4 <= b_mid_y <= fw[3] + 4 and b[2] <= fw[0] + 20:
                    used_ids.add(idx)
                    row_left.append(b)
            row_left.sort(key=lambda b: (b[0], b[1]))
            ordered.extend(row_left)

            ordered.append(fw)
            cursor_y = band_y

        tail_cols = [
            b for idx, b in enumerate(column_blocks) if idx not in used_ids
        ]
        left_tail = sorted(
            (b for b in tail_cols if (b[0] + b[2]) / 2.0 < mid_x),
            key=lambda b: (b[1], b[0]),
        )
        right_tail = sorted(
            (b for b in tail_cols if (b[0] + b[2]) / 2.0 >= mid_x),
            key=lambda b: (b[1], b[0]),
        )
        ordered.extend(left_tail)
        ordered.extend(right_tail)
        return "\n".join(b[4].rstrip() for b in ordered)

    def sanitize(
        self,
        startPage: int,
        endPage: int,
        *,
        preserve_numbers: bool = False,
        column_order: bool = False,
        page_separator: str = "\n",
    ) -> str:
        """Extract a page range without purchaser data or page furniture."""

        furniture = (
            self._page_furniture_lines[1:]
            if preserve_numbers
            else self._page_furniture_lines
        )
        filtered_pages: list[str] = []
        for page in self.doc.pages(startPage, endPage):
            raw_text = (
                self._extract_two_column_page_text(page)
                if column_order
                else page.get_text()
            )
            filtered_pages.append(
                "\n".join(
                    line
                    for line in raw_text.splitlines()
                    if not any(
                        pattern.fullmatch(line)
                        for pattern in (*self._pii_lines, *furniture)
                    )
                )
            )
        return page_separator.join(filtered_pages)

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


    def _find_sections(
        self, book_hash: dict[str, tuple[int, int]], *titles: str
    ) -> list[tuple[int, int]]:
        """Return deduplicated page ranges whose chapter title matches any of *titles*."""

        wanted = {title.casefold() for title in titles}
        matches: list[tuple[int, int]] = []
        seen_ranges: set[tuple[int, int]] = set()
        covered_pages: set[int] = set()
        for key, page_range in book_hash.items():
            normalized = self._chapter_prefix_pattern.sub("", key).strip().casefold()
            if normalized not in wanted or page_range in seen_ranges:
                continue
            start, end = page_range
            page_span = range(start, end)
            if page_span and any(page in covered_pages for page in page_span):
                continue
            seen_ranges.add(page_range)
            covered_pages.update(page_span)
            matches.append(page_range)
        non_empty = [r for r in matches if r[0] < r[1]]
        return non_empty or matches

    def _sanitize_sections(
        self,
        ranges: list[tuple[int, int]],
        *,
        preserve_numbers: bool = False,
        column_order: bool = False,
        page_separator: str = "\n",
    ) -> str:
        """Sanitize and concatenate one or more ``(start, end)`` page ranges."""

        return page_separator.join(
            self.sanitize(
                start,
                end,
                preserve_numbers=preserve_numbers,
                column_order=column_order,
                page_separator=page_separator,
            )
            for start, end in ranges
        )


class pdfParserV1(pdfparser):
    """Parser for Last Arc corebook, Rules Cyclopedia, and supplement PDFs."""

    def __init__(self, path: str = ""):
        super().__init__(path)

    def parseMonsters(self):
        bookHash = self.createSectionHashMap()
        ranges = self._find_sections(
            bookHash,
            "allies and adversaries",
            "npc codex",
            "bestiary",
        )
        if not ranges:
            return []
        text = self._sanitize_sections(ranges)
        return monsterParser(text).parse()

    def parseRaces(self):
        """Extract race entries from this source book."""

        bookHash = self.createSectionHashMap()
        ranges = self._find_sections(bookHash, "races")
        if not ranges:
            return []
        text = self._sanitize_sections(ranges)
        return raceParser(text).parse()

    def parseClasses(self):
        """Extract base-class entries from this source book."""

        bookHash = self.createSectionHashMap()
        ranges = self._find_sections(bookHash, "base classes")
        if not ranges:
            return []
        # Unlike ordinary page furniture, the progression table's levels are
        # meaningful lines containing only numbers.
        text = self._sanitize_sections(ranges, preserve_numbers=True)
        return classParser(text).parse()

    def parseAdvancedClasses(self):
        """Extract advanced-class entries from this source book."""

        bookHash = self.createSectionHashMap()
        ranges = self._find_sections(bookHash, "advanced classes")
        if not ranges:
            return []
        text = self._sanitize_sections(
            ranges,
            preserve_numbers=True,
            column_order=True,
            page_separator="\f",
        )
        return advancedClassParser(text).parse()

    def parseSupplementalTalents(self):
        """Extract standalone supplemental talent trees (e.g. Atlas & Gazetteer)."""

        bookHash = self.createSectionHashMap()
        results: list[dict] = []
        for section_title, default_tier in (
            ("base classes", "base"),
            ("advanced classes", "advanced"),
        ):
            ranges = self._find_sections(bookHash, section_title)
            if not ranges:
                continue
            text = self._sanitize_sections(
                ranges,
                preserve_numbers=True,
                column_order=True,
                page_separator="\f",
            )
            results.extend(
                talentParser(text, default_class_tier=default_tier).parse()
            )
        return results

    def parseSkills(self):
        """Extract skill entries from this source book."""

        bookHash = self.createSectionHashMap()
        ranges = self._find_sections(bookHash, "skills")
        if not ranges:
            return []
        text = self._sanitize_sections(ranges, preserve_numbers=True)
        return skillParser(text).parse()

    def parseTechnicks(self):
        """Extract technick entries from this source book."""

        bookHash = self.createSectionHashMap()
        ranges = self._find_sections(bookHash, "technicks")
        if not ranges:
            return []
        text = self._sanitize_sections(ranges)
        return technickParser(text).parse()

    def parseEquipage(self):
        """Extract equipage entries from this source book."""

        bookHash = self.createSectionHashMap()
        ranges = self._find_sections(bookHash, "equipage")
        if not ranges:
            return []
        text = self._sanitize_sections(ranges, preserve_numbers=True)
        return equipageParser(text).parse()

    def parseMagick(self):
        """Extract magick entries from this source book."""

        bookHash = self.createSectionHashMap()
        ranges = self._find_sections(bookHash, "magick")
        if not ranges:
            return {"schools": [], "spells": [], "high_arcana": []}
        text = self._sanitize_sections(ranges)
        return magickParser(text).parse()

    def parsePerformances(self):
        """Extract performance entries from this source book."""

        bookHash = self.createSectionHashMap()
        ranges = self._find_sections(bookHash, "performances")
        if not ranges:
            return []
        text = self._sanitize_sections(ranges)
        return performanceParser(text).parse()

    def parseAeons(self):
        """Extract Aeon (Primal) and Special Summon entries from this source book."""

        bookHash = self.createSectionHashMap()
        ranges = self._find_sections(bookHash, "aeons")
        if not ranges:
            return []
        text = self._sanitize_sections(
            ranges,
            preserve_numbers=True,
            column_order=True,
            page_separator="\f",
        )
        return aeonParser(text).parse()
