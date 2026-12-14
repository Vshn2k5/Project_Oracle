from collections import Counter
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from src.ingestion.pdf_reader import ExtractedDocument, ExtractedPage


@dataclass(frozen=True, slots=True)
class CleanedPage:
    """
    Represents cleaned text for one PDF page.
    """

    page_number: int
    text: str


@dataclass(frozen=True, slots=True)
class CleanedDocument:
    """
    Represents a complete document after text normalization.
    """

    source_path: Path
    pages: tuple[CleanedPage, ...]

    @property
    def page_count(self) -> int:
        """Return the number of pages in the cleaned document."""
        return len(self.pages)

    @property
    def text(self) -> str:
        """Return the complete cleaned document text."""
        return "\n\n".join(
            page.text
            for page in self.pages
            if page.text
        )


class TextCleaner:
    """
    Cleans PDF-extracted text while preserving meaningful content and
    page boundaries.
    """

    _HYPHENATED_LINE_BREAK = re.compile(r"(?<=\w)-[ \t]*\n[ \t]*(?=\w)")
    _TRAILING_WHITESPACE = re.compile(r"[ \t]+$", re.MULTILINE)
    _EXCESSIVE_BLANK_LINES = re.compile(r"\n{3,}")
    _PAGE_MARKER_ONLY = re.compile(r"^\s*(?:page\s+\d+(?:\s+of\s+\d+)?|[-–—]?\s*\d{1,4}\s*[-–—]?)\s*$", re.IGNORECASE)
    _OCR_DOT_LEADER = re.compile(r"\.{5,}")

    def clean_text(self, text: str, *, normalize_ocr_artifacts: bool = False) -> str:
        """
        Normalize extracted PDF text.

        The cleaning process:
        1. Normalizes line endings.
        2. Repairs words split across line boundaries.
        3. Optionally cleans soft hyphens and excessive OCR dot-leaders.
        4. Removes trailing whitespace.
        5. Normalizes excessive blank lines.
        6. Removes surrounding whitespace.
        """
        if not isinstance(text, str):
            raise TypeError("Text to clean must be a string.")

        if not text:
            return ""

        cleaned = text.replace("\r\n", "\n").replace("\r", "\n")

        if normalize_ocr_artifacts:
            cleaned = cleaned.replace("\u00ad", "")
            cleaned = self._OCR_DOT_LEADER.sub("...", cleaned)

        cleaned = self._HYPHENATED_LINE_BREAK.sub("", cleaned)

        cleaned = self._TRAILING_WHITESPACE.sub("", cleaned)

        cleaned = self._EXCESSIVE_BLANK_LINES.sub("\n\n", cleaned)

        return cleaned.strip()

    @staticmethod
    def detect_repeated_margin_lines(
        pages: Sequence[ExtractedPage],
        *,
        min_pages: int = 3,
    ) -> tuple[set[str], set[str]]:
        """Identify running top/bottom header or footer templates repeating across pages."""
        if len(pages) < min_pages:
            return set(), set()
        top_counts: Counter[str] = Counter()
        bottom_counts: Counter[str] = Counter()
        for page in pages:
            lines = [ln.strip() for ln in page.text.splitlines() if ln.strip()]
            if not lines:
                continue
            top_norm = re.sub(r"\b\d+\b", "<NUM>", lines[0])
            bot_norm = re.sub(r"\b\d+\b", "<NUM>", lines[-1])
            if 3 <= len(top_norm) <= 120:
                top_counts[top_norm] += 1
            if 3 <= len(bot_norm) <= 120:
                bottom_counts[bot_norm] += 1
        threshold = max(min_pages, int(len(pages) * 0.45))
        return (
            {k for k, v in top_counts.items() if v >= threshold},
            {k for k, v in bottom_counts.items() if v >= threshold},
        )

    def _strip_page_margins(
        self,
        text: str,
        repeated_headers: set[str],
        repeated_footers: set[str],
    ) -> str:
        lines = text.splitlines()
        while lines and not lines[0].strip():
            lines.pop(0)
        while lines and not lines[-1].strip():
            lines.pop()
        if not lines:
            return ""

        first_norm = re.sub(r"\b\d+\b", "<NUM>", lines[0].strip())
        if first_norm in repeated_headers or self._PAGE_MARKER_ONLY.match(lines[0].strip()):
            lines.pop(0)

        if lines:
            last_norm = re.sub(r"\b\d+\b", "<NUM>", lines[-1].strip())
            if last_norm in repeated_footers or self._PAGE_MARKER_ONLY.match(lines[-1].strip()):
                lines.pop()

        return "\n".join(lines).strip()

    def clean_page(
        self,
        page: ExtractedPage,
        *,
        normalize_ocr_artifacts: bool = False,
    ) -> CleanedPage:
        """Clean the text belonging to one extracted page."""
        return CleanedPage(
            page_number=page.page_number,
            text=self.clean_text(page.text, normalize_ocr_artifacts=normalize_ocr_artifacts),
        )

    def clean_document(
        self,
        document: ExtractedDocument,
        *,
        remove_repeated_margins: bool = False,
        normalize_ocr_artifacts: bool = False,
    ) -> CleanedDocument:
        """Clean every page in an extracted document."""
        repeated_headers: set[str] = set()
        repeated_footers: set[str] = set()
        if remove_repeated_margins:
            repeated_headers, repeated_footers = self.detect_repeated_margin_lines(document.pages)

        cleaned_pages: list[CleanedPage] = []
        for page in document.pages:
            raw_text = page.text
            if remove_repeated_margins and raw_text:
                raw_text = self._strip_page_margins(raw_text, repeated_headers, repeated_footers)
            cleaned_pages.append(
                CleanedPage(
                    page_number=page.page_number,
                    text=self.clean_text(raw_text, normalize_ocr_artifacts=normalize_ocr_artifacts),
                )
            )

        return CleanedDocument(
            source_path=document.source_path,
            pages=tuple(cleaned_pages),
        )


def create_text_cleaner() -> TextCleaner:
    """Create a text cleaner for Project Oracle."""
    return TextCleaner()