"""DoclingParser — PDF, Word (.docx), and PowerPoint (.pptx) parser via docling.

docling is an optional dependency.  Import errors are raised with a helpful
message pointing users to the ``file-indexer`` extra::

    pip install "nlp4j-local-search[file-indexer]"
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Iterator

from .base import ParsedPage

SUPPORTED_EXTENSIONS: frozenset[str] = frozenset({".pdf", ".docx", ".pptx"})

# Marker injected between pages when exporting full-document Markdown.
# Used as a fallback when per-page export is not available.
_PAGE_MARKER_RE = re.compile(
    r"<!--\s*[Pp]age\s+(\d+)\s*-->|"          # <!-- Page N --> (docling default)
    r"^---\s*$",                                # horizontal rule (fallback)
    re.MULTILINE,
)


def _require_docling():
    """Import and return the DocumentConverter, raising a friendly error if missing."""
    try:
        from docling.document_converter import DocumentConverter  # type: ignore[import]
        return DocumentConverter
    except ImportError as exc:
        raise ImportError(
            "docling is required to index PDF, Word, and PowerPoint files.\n"
            "Install it with:\n\n"
            "    pip install \"nlp4j-local-search[file-indexer]\"\n"
        ) from exc


def _split_markdown_by_page(md: str) -> list[str]:
    """Split a full-document Markdown string into per-page sections.

    docling inserts ``<!-- Page N -->`` markers between pages.  If no such
    markers are found the whole document is returned as a single section.
    """
    # Split on <!-- Page N --> markers (keep the text, drop the marker)
    parts = re.split(r"<!--\s*[Pp]age\s+\d+\s*-->", md)
    # Remove empty strings and strip whitespace
    return [p.strip() for p in parts if p.strip()]


class DoclingParser:
    """Parse document files (PDF / .docx / .pptx) page-by-page via docling.

    Each physical page becomes one :class:`ParsedPage` whose ``text`` is the
    Markdown-rendered content of that page.

    docling must be installed separately::

        pip install "nlp4j-local-search[file-indexer]"

    Example::

        parser = DoclingParser()
        for page in parser.parse(Path("report.pdf")):
            print(f"Page {page.page_number}/{page.page_total}")
            print(page.text[:200])
    """

    def can_parse(self, path: Path) -> bool:
        """Return ``True`` for ``.pdf``, ``.docx``, and ``.pptx`` files."""
        return path.suffix.lower() in SUPPORTED_EXTENSIONS

    def parse(self, path: Path) -> Iterator[ParsedPage]:
        """Convert *path* with docling and yield one :class:`ParsedPage` per page.

        Raises:
            ImportError: if docling is not installed.
            RuntimeError: if docling conversion fails.
        """
        DocumentConverter = _require_docling()

        converter = DocumentConverter()
        result = converter.convert(path)

        # Check conversion status
        from docling.datamodel.base_models import ConversionStatus  # type: ignore[import]
        if result.status not in (
            ConversionStatus.SUCCESS,
            ConversionStatus.PARTIAL_SUCCESS,
        ):
            raise RuntimeError(
                f"docling failed to convert {path.name}: status={result.status}"
            )

        doc = result.document
        yield from self._pages_from_document(doc)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _pages_from_document(doc) -> Iterator[ParsedPage]:
        """Extract per-page content from a DoclingDocument.

        Strategy:
        1. Try ``doc.export_to_markdown(page_no=n)`` if the API supports it
           (future docling versions may add this).
        2. Fall back to exporting the full document and splitting on
           ``<!-- Page N -->`` markers that docling inserts automatically.
        3. If no page markers are found, yield the whole document as page 1.
        """
        # Determine total page count from doc.pages (dict {page_no: PageItem})
        pages_dict = getattr(doc, "pages", {}) or {}
        total_pages = len(pages_dict) if pages_dict else None

        # ---- Strategy 1: per-page export (preferred) ----
        if total_pages and _supports_per_page_export(doc):
            for page_no in sorted(pages_dict.keys()):
                try:
                    md = doc.export_to_markdown(page_no=page_no)
                except TypeError:
                    break  # API doesn't accept page_no → fall through
                yield ParsedPage(
                    page_number=int(page_no),
                    page_total=total_pages,
                    text=md.strip(),
                )
            return

        # ---- Strategy 2: split full-document Markdown on page markers ----
        full_md: str = doc.export_to_markdown()
        sections = _split_markdown_by_page(full_md)

        if len(sections) > 1:
            total = total_pages if total_pages else len(sections)
            for i, section in enumerate(sections, start=1):
                yield ParsedPage(
                    page_number=i,
                    page_total=total,
                    text=section,
                )
            return

        # ---- Strategy 3: whole document as single page ----
        yield ParsedPage(
            page_number=1,
            page_total=total_pages or 1,
            text=full_md.strip(),
        )


def _supports_per_page_export(doc) -> bool:
    """Check whether doc.export_to_markdown accepts a ``page_no`` keyword."""
    import inspect
    try:
        sig = inspect.signature(doc.export_to_markdown)
        return "page_no" in sig.parameters
    except (TypeError, ValueError):
        return False
