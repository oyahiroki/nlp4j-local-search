"""IndexFileResult and IndexDirectoryResult — immutable result objects."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass(frozen=True)
class IndexFileResult:
    """Result of indexing a single file.

    Attributes:
        path:            Absolute path to the file that was processed.
        file_type:       Normalised file type label (``"pdf"``, ``"csv"``, …).
        pages_indexed:   Number of pages / records added to the index.
        elapsed_seconds: Wall-clock time taken to process the file.
        skipped:         ``True`` when the file was skipped (unsupported format,
                         zero-size, etc.).
        error:           Error message if processing failed; ``None`` on success.
    """

    path: str
    file_type: str
    pages_indexed: int
    elapsed_seconds: float
    skipped: bool = False
    error: Optional[str] = None

    @property
    def success(self) -> bool:
        """``True`` when the file was indexed without errors."""
        return not self.skipped and self.error is None

    def __str__(self) -> str:
        if self.skipped:
            return f"Skipped  {self.path} ({self.file_type})"
        if self.error:
            return f"Failed   {self.path}: {self.error}"
        return (
            f"Indexed  {self.path}  "
            f"[{self.file_type}]  "
            f"{self.pages_indexed} pages  "
            f"{self.elapsed_seconds:.2f}s"
        )


@dataclass(frozen=True)
class IndexDirectoryResult:
    """Aggregate result of indexing all files in a directory.

    Attributes:
        directory: Path to the directory that was scanned.
        results:   Per-file :class:`IndexFileResult` objects.
    """

    directory: str
    results: list = field(default_factory=list)  # list[IndexFileResult]

    @property
    def total_files(self) -> int:
        """Total number of files encountered."""
        return len(self.results)

    @property
    def indexed_files(self) -> int:
        """Number of files successfully indexed."""
        return sum(1 for r in self.results if r.success)

    @property
    def skipped_files(self) -> int:
        """Number of files that were skipped."""
        return sum(1 for r in self.results if r.skipped)

    @property
    def failed_files(self) -> int:
        """Number of files that failed with an error (excludes skipped files)."""
        return sum(1 for r in self.results if not r.skipped and r.error is not None)

    @property
    def total_pages(self) -> int:
        """Total pages / records indexed across all files."""
        return sum(r.pages_indexed for r in self.results)

    def __str__(self) -> str:
        lines = [
            f"Directory : {self.directory}",
            f"Total     : {self.total_files} files",
            f"Indexed   : {self.indexed_files} files  ({self.total_pages} pages)",
            f"Skipped   : {self.skipped_files} files",
            f"Failed    : {self.failed_files} files",
        ]
        return "\n".join(lines)
