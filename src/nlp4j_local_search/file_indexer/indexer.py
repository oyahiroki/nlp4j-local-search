"""FileIndexer — index arbitrary files into a SearchEngine."""
from __future__ import annotations

import re
import time
import warnings
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING, List, Optional, Union

from .metadata import FileMetadata
from .result import IndexDirectoryResult, IndexFileResult
from .router import FileTypeRouter

if TYPE_CHECKING:
    from ..engine import SearchEngine

# Embedding 用のデフォルト最大文字数
_DEFAULT_EMBEDDING_MAX_CHARS: int = 500


def _split_paragraphs(text: str, max_chars: int) -> List[str]:
    """テキストをパラグラフ単位で分割し、max_chars 以内のチャンクリストを返す。

    空行（``\\n\\n`` 以上）でパラグラフを区切る。1パラグラフが max_chars を超える
    場合はさらに max_chars 単位で強制分割する。空のチャンクは除外する。

    Args:
        text:      分割するテキスト。
        max_chars: 1チャンクの最大文字数。

    Returns:
        文字列のリスト（各要素が1チャンク）。
    """
    # 2個以上の改行でパラグラフ区切り
    raw_paragraphs = re.split(r"\n{2,}", text)
    chunks: List[str] = []
    for para in raw_paragraphs:
        para = para.strip()
        if not para:
            continue
        # max_chars を超えるパラグラフは強制分割
        while len(para) > max_chars:
            chunks.append(para[:max_chars])
            para = para[max_chars:]
        if para:
            chunks.append(para)
    return chunks


class FileIndexer:
    """Index files of various formats into a :class:`~nlp4j_local_search.SearchEngine`.

    Supported formats out of the box:

    * **Data files** (no extra deps): ``.csv``, ``.json``, ``.jsonl``
    * **Document files** (requires docling): ``.pdf``, ``.docx``, ``.pptx``

    Each file is split into *pages* (physical pages for documents, rows for
    data files).  Every page is stored as an individual document in the index
    with the following fields:

    +-----------------------+----------+-----------------------------------+
    | Field                 | Type     | Description                       |
    +=======================+==========+===================================+
    | ``id``                | reserved | ``{md5}_{page_number:04d}``       |
    +-----------------------+----------+-----------------------------------+
    | ``body``              | reserved | Page text (Markdown or JSON)      |
    +-----------------------+----------+-----------------------------------+
    | ``file_name_s``       | KEYWORD  | Filename (e.g. ``report.pdf``)    |
    +-----------------------+----------+-----------------------------------+
    | ``file_path_s``       | KEYWORD  | Absolute file path                |
    +-----------------------+----------+-----------------------------------+
    | ``file_md5_s``        | KEYWORD  | MD5 hex digest                    |
    +-----------------------+----------+-----------------------------------+
    | ``file_created_dt``   | DATE     | File creation time (UTC)          |
    +-----------------------+----------+-----------------------------------+
    | ``file_modified_dt``  | DATE     | File modification time (UTC)      |
    +-----------------------+----------+-----------------------------------+
    | ``file_size_i``       | INTEGER  | File size in bytes                |
    +-----------------------+----------+-----------------------------------+
    | ``file_type_s``       | KEYWORD  | ``"pdf"``, ``"csv"``, …           |
    +-----------------------+----------+-----------------------------------+
    | ``page_number_i``     | INTEGER  | 1-based page / record index       |
    +-----------------------+----------+-----------------------------------+
    | ``page_total_i``      | INTEGER  | Total pages / records in the file |
    +-----------------------+----------+-----------------------------------+

    JSONL (including JSONL.GZ) is indexed as structured records: original
    field names and values are passed to ``add_json``. An existing nonempty
    ``id`` is retained; otherwise a file-based ID is generated. Original
    fields take precedence over generated file metadata. No synthetic body
    is created. With embedding enabled, a missing vector is generated from
    the first nonempty body/text/text_ja/text_en string, if present. JSONL
    records are not split into additional chunk documents.

    **Embedding モード** (non-JSONL files, ``engine.embedding`` が設定されている場合):

    ページ全体のドキュメントに加え、パラグラフ単位のチャンクドキュメントも登録される。
    チャンクドキュメントには Embedding ベクトルが付与される。

    +-----------------------+----------+---------------------------------------------+
    | Field                 | Type     | Description (チャンクドキュメントのみ)           |
    +=======================+==========+=============================================+
    | ``id``                | reserved | ``{md5}_{page_number:04d}_p{para:04d}``    |
    +-----------------------+----------+---------------------------------------------+
    | ``body``              | reserved | チャンクテキスト (≤ embedding_max_chars 文字)   |
    +-----------------------+----------+---------------------------------------------+
    | ``page_text_s``       | KEYWORD  | ページ全体テキスト（チャンクが属するページ）         |
    +-----------------------+----------+---------------------------------------------+
    | ``chunk_index_i``     | INTEGER  | ページ内チャンク番号 (1-based)                  |
    +-----------------------+----------+---------------------------------------------+
    | ``chunk_total_i``     | INTEGER  | ページ内チャンク総数                            |
    +-----------------------+----------+---------------------------------------------+
    | ``vector``            | VECTOR   | Embedding ベクトル                            |
    +-----------------------+----------+---------------------------------------------+

    Example::

        from nlp4j_local_search import SearchEngine
        from nlp4j_local_search.file_indexer import FileIndexer

        # Embedding あり
        with SearchEngine("ja", embedding=True) as engine:
            indexer = FileIndexer()
            result = indexer.index_file(Path("report.pdf"), engine)
            print(result)

        # Embedding なし（従来通り）
        with SearchEngine("ja") as engine:
            indexer = FileIndexer()
            result = indexer.index_file(Path("report.pdf"), engine)
            print(result)
    """

    def __init__(self, *, embedding_max_chars: int = _DEFAULT_EMBEDDING_MAX_CHARS) -> None:
        self._router = FileTypeRouter()
        self._embedding_max_chars = embedding_max_chars

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def index_file(
        self,
        path: Union[str, Path],
        engine: "SearchEngine",
        *,
        commit: bool = True,
        source_name: Optional[str] = None,
    ) -> IndexFileResult:
        """Index a single file into *engine*.

        Args:
            path:   Path to the file to index.
            engine: Target :class:`~nlp4j_local_search.SearchEngine`.
            source_name: Optional logical filename for a browser upload; its path
                         is recorded as upload://<name>, not a temporary path.
            commit: If ``True`` (default) call ``engine.commit()`` after
                    indexing.  Pass ``False`` when batching multiple files
                    and committing once at the end.

        Returns:
            :class:`IndexFileResult` describing what happened.
        """
        path = Path(path).resolve()
        started = time.perf_counter()

        if not path.exists():
            return IndexFileResult(
                path=str(path),
                file_type="unknown",
                pages_indexed=0,
                elapsed_seconds=0.0,
                skipped=True,
                error=f"File not found: {path}",
            )

        if path.stat().st_size == 0:
            return IndexFileResult(
                path=str(path),
                file_type=path.suffix.lstrip(".") or "unknown",
                pages_indexed=0,
                elapsed_seconds=0.0,
                skipped=True,
                error="File is empty",
            )

        parser = self._router.get_parser(path)
        if parser is None:
            return IndexFileResult(
                path=str(path),
                file_type=path.suffix.lstrip(".") or "unknown",
                pages_indexed=0,
                elapsed_seconds=time.perf_counter() - started,
                skipped=True,
                error=f"Unsupported file type: {path.suffix!r}",
            )

        try:
            meta = FileMetadata.from_path(path)
            if source_name is not None:
                # Browser uploads have no persistent server-side source path.
                meta = replace(meta, file_name=source_name, file_path="upload://" + source_name)
            pages_indexed = self._add_pages(path, meta, parser, engine)
            if commit:
                engine.commit()
        except Exception as exc:
            return IndexFileResult(
                path=str(path),
                file_type=path.suffix.lstrip(".") or "unknown",
                pages_indexed=0,
                elapsed_seconds=time.perf_counter() - started,
                error=str(exc),
            )

        return IndexFileResult(
            path=str(path),
            file_type=meta.file_type,
            pages_indexed=pages_indexed,
            elapsed_seconds=time.perf_counter() - started,
        )

    def index_directory(
        self,
        directory: Union[str, Path],
        engine: "SearchEngine",
        *,
        pattern: str = "*",
        recursive: bool = False,
        commit: bool = True,
    ) -> IndexDirectoryResult:
        """Index all matching files in *directory*.

        Args:
            directory: Directory to scan.
            engine:    Target :class:`~nlp4j_local_search.SearchEngine`.
            pattern:   Glob pattern applied to filenames
                       (e.g. ``"*.pdf"``).  Defaults to ``"*"`` (all files).
            recursive: If ``True``, scan subdirectories recursively.
            commit:    If ``True`` (default) call ``engine.commit()`` once
                       after all files are processed.

        Returns:
            :class:`IndexDirectoryResult` with per-file results.
        """
        directory = Path(directory).resolve()
        glob_fn = directory.rglob if recursive else directory.glob
        file_paths = sorted(
            p for p in glob_fn(pattern) if p.is_file()
        )

        results: list[IndexFileResult] = []
        for fp in file_paths:
            result = self.index_file(fp, engine, commit=False)
            results.append(result)

        if commit:
            engine.commit()

        return IndexDirectoryResult(
            directory=str(directory),
            results=results,
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _add_pages(
        self,
        path: Path,
        meta: FileMetadata,
        parser,
        engine: "SearchEngine",
    ) -> int:
        """Parse *path* and add every page to *engine*.  Returns page count.

        JSONL records are added as structured documents without chunking.

        その他のファイルで Embedding モード（``engine.embedding is not None``）の場合:
        - ページドキュメント（full-text 検索用）を通常通り登録する。
        - さらにページテキストをパラグラフ単位で分割し、各チャンクに
          Embedding ベクトルを付与したチャンクドキュメントを追加登録する。
          チャンクドキュメントの ``page_text_s`` フィールドにページ全体テキストを
          保持するため、ヒット後にそのチャンクが属するページの内容を取得できる。
        """
        file_fields = meta.to_fields()
        pages_indexed = 0
        use_embedding = engine.embedding is not None

        for page in parser.parse(path):
            doc_id = f"{meta.file_md5}_{page.page_number:04d}"
            if page.record is not None:
                doc = dict(page.record)
                if doc.get("id") is None or doc.get("id") == "":
                    doc["id"] = doc_id
                for key, value in {
                    **file_fields,
                    "page_number_i": page.page_number,
                    "page_total_i": page.page_total,
                }.items():
                    doc.setdefault(key, value)
                if use_embedding and "vector" not in doc:
                    text = next((doc[key] for key in ("body", "text", "text_ja", "text_en")
                                 if isinstance(doc.get(key), str) and doc[key].strip()), None)
                    if text is not None:
                        vectors = engine.embedding.embed_documents([text])
                        if len(vectors) != 1 or len(vectors[0]) != engine.embedding.dimension:
                            raise ValueError("Invalid embedding for JSONL record")
                        doc["vector"] = list(vectors[0])
                engine.add_json(doc)
                pages_indexed += 1
                continue

            doc = {
                "id": doc_id,
                "body": page.text,
                **file_fields,
                "page_number_i": page.page_number,
                "page_total_i": page.page_total,
            }
            engine.add_json(doc)
            pages_indexed += 1

            if use_embedding:
                self._add_embedding_chunks(
                    page_text=page.text,
                    page_number=page.page_number,
                    page_total=page.page_total,
                    file_md5=meta.file_md5,
                    file_fields=file_fields,
                    engine=engine,
                )

        return pages_indexed

    def _add_embedding_chunks(
        self,
        *,
        page_text: str,
        page_number: int,
        page_total: int,
        file_md5: str,
        file_fields: dict,
        engine: "SearchEngine",
    ) -> None:
        """ページテキストをパラグラフ分割し、各チャンクに Embedding ベクトルを付与して登録する。

        チャンクドキュメントの ``page_text_s`` フィールドにページ全体テキストを保持する。
        これにより、Embedding 検索でチャンクがヒットした際に、
        そのチャンクが属するページの全文を参照できる。

        チャンクが生成されない（空ページなど）場合は何もしない。
        """
        chunks = _split_paragraphs(page_text, self._embedding_max_chars)
        if not chunks:
            return

        chunk_total = len(chunks)
        # バッチで Embedding を生成（1ページ分をまとめて処理）
        vectors = engine.embedding.embed_documents(chunks)
        if len(vectors) != chunk_total:
            raise ValueError(
                f"Embedding count mismatch: expected {chunk_total}, got {len(vectors)}"
            )

        # page_text_s はページ全体テキスト（KEYWORD フィールドとして保存）
        # 長すぎる場合は先頭 500 文字に切り詰めて保存する
        page_text_s = page_text[:500] if len(page_text) > 500 else page_text

        for chunk_index, (chunk_text, vector) in enumerate(zip(chunks, vectors), start=1):
            chunk_id = f"{file_md5}_{page_number:04d}_p{chunk_index:04d}"
            doc = {
                "id": chunk_id,
                "body": chunk_text,
                **file_fields,
                "page_number_i": page_number,
                "page_total_i": page_total,
                "page_text_s": page_text_s,
                "chunk_index_i": chunk_index,
                "chunk_total_i": chunk_total,
                "vector": list(vector),
            }
            engine.add_json(doc)
