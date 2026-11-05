"""FileTypeRouter — dispatch files to the appropriate parser."""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from .parsers.base import FileParser
from .parsers.data_parser import DataFileParser
from .parsers.docling_parser import DoclingParser


class FileTypeRouter:
    """Route a file path to the :class:`~parsers.base.FileParser` that handles it.

    Parsers are checked in priority order:

    1. :class:`~parsers.data_parser.DataFileParser`  (.csv, .json, .jsonl)
    2. :class:`~parsers.docling_parser.DoclingParser` (.pdf, .docx, .pptx)

    Both parsers are instantiated once and reused across calls, keeping the
    router stateless from the caller's perspective.

    Example::

        router = FileTypeRouter()
        parser = router.get_parser(Path("report.pdf"))
        if parser is not None:
            for page in parser.parse(Path("report.pdf")):
                print(page.page_number, page.text[:80])
    """

    def __init__(self) -> None:
        self._parsers: list[FileParser] = [
            DataFileParser(),
            DoclingParser(),
        ]

    def get_parser(self, path: Path) -> Optional[FileParser]:
        """Return the first parser that can handle *path*, or ``None``.

        ``None`` means the file format is unsupported — callers should skip
        or log the file rather than raising an exception.
        """
        for parser in self._parsers:
            if parser.can_parse(path):
                return parser
        return None

    @property
    def supported_extensions(self) -> frozenset[str]:
        """All file extensions handled by the registered parsers."""
        from .parsers.data_parser import SUPPORTED_EXTENSIONS as DATA_EXT
        from .parsers.docling_parser import SUPPORTED_EXTENSIONS as DOC_EXT
        return DATA_EXT | DOC_EXT
