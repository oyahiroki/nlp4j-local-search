"""FileMetadata — file-level metadata (MD5, timestamps, size, type)."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path


# Mapping from normalised suffix → file_type label
_SUFFIX_TO_TYPE: dict[str, str] = {
    ".pdf":   "pdf",
    ".docx":  "docx",
    ".pptx":  "pptx",
    ".csv":   "csv",
    ".json":  "json",
    ".jsonl": "jsonl",
}


def _md5(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _iso(ts: float) -> str:
    """Convert a POSIX timestamp to an ISO-8601 string without timezone offset."""
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")


@dataclass(frozen=True)
class FileMetadata:
    """Immutable metadata extracted from a file path.

    All datetime fields are ISO-8601 strings in UTC so they are compatible
    with the SearchEngine DATE field type (``_dt`` suffix convention).

    Example::

        meta = FileMetadata.from_path(Path("report.pdf"))
        print(meta.file_name)        # "report.pdf"
        print(meta.file_md5)         # "d41d8cd9..."
        print(meta.to_fields())      # {"file_name_s": ..., ...}
    """

    file_name: str
    """Filename without directory (e.g. ``"report.pdf"``)."""

    file_path: str
    """Absolute path as a string."""

    file_md5: str
    """MD5 hex digest of the file content."""

    file_created_dt: str
    """File creation time in ISO-8601 UTC (``"YYYY-MM-DDTHH:MM:SS"``)."""

    file_modified_dt: str
    """File last-modification time in ISO-8601 UTC."""

    file_size: int
    """File size in bytes."""

    file_type: str
    """Normalised file type label (``"pdf"``, ``"docx"``, ``"csv"``, etc.)."""

    # ------------------------------------------------------------------

    @classmethod
    def from_path(cls, path: Path) -> "FileMetadata":
        """Build a :class:`FileMetadata` from *path*.

        Raises:
            FileNotFoundError: if *path* does not exist.
        """
        path = path.resolve()
        stat = path.stat()
        suffix = path.suffix.lower()
        file_type = _SUFFIX_TO_TYPE.get(suffix, suffix.lstrip(".") or "unknown")

        return cls(
            file_name=path.name,
            file_path=str(path),
            file_md5=_md5(path),
            file_created_dt=_iso(stat.st_ctime),
            file_modified_dt=_iso(stat.st_mtime),
            file_size=stat.st_size,
            file_type=file_type,
        )

    def to_fields(self) -> dict[str, str]:
        """Return a dict of index fields (all values as *str*).

        The keys follow the nlp4j field-naming convention so that the
        SearchEngine automatically assigns the correct field type:

        * ``_s``  → KEYWORD
        * ``_dt`` → DATE
        * ``_i``  → INTEGER (passed as str; the Java layer parses it)
        """
        return {
            "file_name_s":      self.file_name,
            "file_path_s":      self.file_path,
            "file_md5_s":       self.file_md5,
            "file_created_dt":  self.file_created_dt,
            "file_modified_dt": self.file_modified_dt,
            "file_size_i":      str(self.file_size),
            "file_type_s":      self.file_type,
        }
