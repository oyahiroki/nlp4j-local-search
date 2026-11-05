"""nlp4j_local_search.file_indexer — file-to-index pipeline.

Index files of various formats directly into a SearchEngine::

    from nlp4j_local_search import SearchEngine
    from nlp4j_local_search.file_indexer import FileIndexer

    with SearchEngine("ja") as engine:
        result = FileIndexer().index_file("report.pdf", engine)
        print(result)

Or use the convenience methods on :class:`~nlp4j_local_search.SearchEngine`::

    with SearchEngine("ja") as engine:
        engine.index_file("report.pdf")
        engine.index_directory("./docs", pattern="*.pdf")
"""
from .indexer import FileIndexer
from .result import IndexDirectoryResult, IndexFileResult

__all__ = [
    "FileIndexer",
    "IndexFileResult",
    "IndexDirectoryResult",
]
