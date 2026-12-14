"""Base types shared by all file parsers."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterator, Protocol, runtime_checkable


@dataclass(frozen=True)
class ParsedPage:
    """One page (or one record) produced by a :class:`FileParser`.

    For document files (PDF, Word, PowerPoint) *page_number* is the physical
    page number starting at 1.  For data files (CSV, JSON, JSONL) it is the
    row / record index starting at 1.

    Attributes:
        page_number: 1-based page / record index.
        page_total:  Total number of pages / records in the file.
        text:        Textual representation of this page (Markdown for
                     document files, JSON string for data files).
        record:      Original JSON object for structured JSONL indexing, or None.
    """

    page_number: int
    page_total: int
    text: str
    record: dict[str, Any] | None = None


@runtime_checkable
class FileParser(Protocol):
    """Protocol that every file-type parser must implement.

    Parsers are stateless — the same instance may be reused across multiple
    :meth:`parse` calls.
    """

    def can_parse(self, path: Path) -> bool:
        """Return ``True`` if this parser handles *path*'s file type."""
        ...

    def parse(self, path: Path) -> Iterator[ParsedPage]:
        """Yield :class:`ParsedPage` objects for every page / record in *path*.

        Implementations must be generators (use ``yield``) so that large
        files are processed in constant memory.
        """
        ...
