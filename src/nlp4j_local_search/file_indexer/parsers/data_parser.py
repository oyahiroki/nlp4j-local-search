"""DataFileParser — CSV, JSON, and JSONL parser (no third-party dependencies)."""
from __future__ import annotations

import csv
import gzip
import json
from pathlib import Path
from typing import Iterator

from .base import ParsedPage

SUPPORTED_EXTENSIONS: frozenset[str] = frozenset({".csv", ".json", ".jsonl", ".gz"})


def _open_text(path: Path):
    """Open *path* for text reading, transparently handling .gz compression."""
    if path.suffix.lower() == ".gz":
        return gzip.open(path, mode="rt", encoding="utf-8")
    return path.open(mode="r", encoding="utf-8")


class DataFileParser:
    """Parse data files (CSV / JSON / JSONL) into :class:`ParsedPage` objects.

    Each row / record becomes one :class:`ParsedPage` whose ``text`` field
    is the JSON-serialised representation of that record.  This keeps the
    text human-readable while also being machine-parseable. JSONL pages also
    carry the original object in ``record`` for field-based indexing.

    Supported extensions: ``.csv``, ``.json``, ``.jsonl`` (and ``.jsonl.gz``).

    Example::

        parser = DataFileParser()
        for page in parser.parse(Path("data.csv")):
            print(page.page_number, page.text)
    """

    def can_parse(self, path: Path) -> bool:
        """Return ``True`` for ``.csv``, ``.json``, ``.jsonl``, and ``.jsonl.gz`` files."""
        suffixes = [s.lower() for s in path.suffixes]
        # .jsonl.gz → suffixes = [".jsonl", ".gz"]
        if suffixes[-1:] == [".gz"]:
            return suffixes[-2:-1] in ([".jsonl"], [".json"], [".csv"])
        return path.suffix.lower() in SUPPORTED_EXTENSIONS

    def parse(self, path: Path) -> Iterator[ParsedPage]:
        """Yield one :class:`ParsedPage` per record."""
        suffixes = [s.lower() for s in path.suffixes]
        # .gz の場合は内側の拡張子で判定
        if suffixes[-1:] == [".gz"]:
            inner = suffixes[-2] if len(suffixes) >= 2 else ""
        else:
            inner = suffixes[-1] if suffixes else ""

        if inner == ".csv":
            yield from self._parse_csv(path)
        elif inner == ".json":
            yield from self._parse_json(path)
        else:  # .jsonl / .jsonl.gz
            yield from self._parse_jsonl(path)

    # ------------------------------------------------------------------
    # CSV
    # ------------------------------------------------------------------

    @staticmethod
    def _parse_csv(path: Path) -> Iterator[ParsedPage]:
        # First pass: count rows for page_total
        with _open_text(path) as f:
            total = sum(1 for row in csv.DictReader(f))

        with _open_text(path) as f:
            reader = csv.DictReader(f)
            for i, row in enumerate(reader, start=1):
                yield ParsedPage(
                    page_number=i,
                    page_total=total,
                    text=json.dumps(dict(row), ensure_ascii=False),
                )

    # ------------------------------------------------------------------
    # JSON
    # ------------------------------------------------------------------

    @staticmethod
    def _parse_json(path: Path) -> Iterator[ParsedPage]:
        with _open_text(path) as f:
            data = json.load(f)

        if isinstance(data, list):
            total = len(data)
            for i, record in enumerate(data, start=1):
                yield ParsedPage(
                    page_number=i,
                    page_total=total,
                    text=json.dumps(record, ensure_ascii=False),
                )
        else:
            # Single JSON object → one record
            yield ParsedPage(
                page_number=1,
                page_total=1,
                text=json.dumps(data, ensure_ascii=False),
            )

    # ------------------------------------------------------------------
    # JSONL
    # ------------------------------------------------------------------

    @staticmethod
    def _parse_jsonl(path: Path) -> Iterator[ParsedPage]:
        # First pass: count lines for page_total
        with _open_text(path) as f:
            total = sum(1 for line in f if line.strip())

        with _open_text(path) as f:
            i = 0
            for line_number, line in enumerate(f, start=1):
                line = line.strip()
                if not line:
                    continue
                try:
                    record = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise ValueError(f"Invalid JSONL at line {line_number}: {exc.msg}") from exc
                if not isinstance(record, dict):
                    raise ValueError(f"JSONL line {line_number} must be a JSON object")
                i += 1
                yield ParsedPage(
                    page_number=i,
                    page_total=total,
                    text=json.dumps(record, ensure_ascii=False),
                    record=record,
                )
