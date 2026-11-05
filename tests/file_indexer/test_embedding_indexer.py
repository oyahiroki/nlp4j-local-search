"""tests/file_indexer/test_embedding_indexer.py

FileIndexer の Embedding 対応（パラグラフ分割・チャンク登録）のユニットテスト。
JVM 不要。
"""
from __future__ import annotations

import sys
import os
import pytest
from unittest.mock import MagicMock, call, patch
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "src"))

from nlp4j_local_search.file_indexer.indexer import (
    FileIndexer,
    _split_paragraphs,
)


# ---------------------------------------------------------------------------
# _split_paragraphs
# ---------------------------------------------------------------------------

class TestSplitParagraphs:

    def test_single_paragraph_short(self):
        text = "Hello world."
        result = _split_paragraphs(text, max_chars=500)
        assert result == ["Hello world."]

    def test_empty_string(self):
        assert _split_paragraphs("", 500) == []

    def test_only_whitespace(self):
        assert _split_paragraphs("   \n\n   ", 500) == []

    def test_two_paragraphs(self):
        text = "First paragraph.\n\nSecond paragraph."
        result = _split_paragraphs(text, max_chars=500)
        assert result == ["First paragraph.", "Second paragraph."]

    def test_multiple_blank_lines(self):
        text = "A\n\n\n\nB"
        result = _split_paragraphs(text, max_chars=500)
        assert result == ["A", "B"]

    def test_paragraph_exceeds_max_chars_is_split(self):
        long_text = "x" * 1200
        result = _split_paragraphs(long_text, max_chars=500)
        assert len(result) == 3  # 500 + 500 + 200
        assert result[0] == "x" * 500
        assert result[1] == "x" * 500
        assert result[2] == "x" * 200

    def test_exactly_max_chars(self):
        text = "x" * 500
        result = _split_paragraphs(text, max_chars=500)
        assert result == ["x" * 500]

    def test_trims_whitespace_in_paragraphs(self):
        text = "  Hello  \n\n  World  "
        result = _split_paragraphs(text, max_chars=500)
        assert result == ["Hello", "World"]

    def test_mixed_lengths(self):
        short = "short"
        long_para = "y" * 600
        text = f"{short}\n\n{long_para}"
        result = _split_paragraphs(text, max_chars=500)
        assert result[0] == "short"
        assert result[1] == "y" * 500
        assert result[2] == "y" * 100


# ---------------------------------------------------------------------------
# FileIndexer._add_embedding_chunks ヘルパー
# ---------------------------------------------------------------------------

def make_engine(*, embedding=None):
    engine = MagicMock()
    engine.embedding = embedding
    return engine


def make_embedding(dimension=3):
    emb = MagicMock()
    emb.dimension = dimension
    # embed_documents: テキストごとに [0.1, 0.2, 0.3] を返す
    emb.embed_documents.side_effect = lambda texts: [[0.1, 0.2, 0.3]] * len(texts)
    return emb


class TestAddEmbeddingChunks:
    """FileIndexer._add_embedding_chunks の直接テスト。"""

    def _call(self, page_text, embedding, max_chars=500):
        engine = make_engine(embedding=embedding)
        indexer = FileIndexer(embedding_max_chars=max_chars)
        indexer._add_embedding_chunks(
            page_text=page_text,
            page_number=2,
            page_total=5,
            file_md5="abcd1234",
            file_fields={"file_name_s": "test.pdf", "file_type_s": "pdf"},
            engine=engine,
        )
        return engine

    def test_single_chunk_registers_one_doc(self):
        engine = self._call("Hello world.", make_embedding())
        engine.add_json.assert_called_once()
        doc = engine.add_json.call_args[0][0]
        assert doc["id"] == "abcd1234_0002_p0001"
        assert doc["body"] == "Hello world."
        assert doc["chunk_index_i"] == 1
        assert doc["chunk_total_i"] == 1
        assert doc["page_number_i"] == 2
        assert doc["page_total_i"] == 5
        assert "vector" in doc
        assert len(doc["vector"]) == 3

    def test_two_paragraphs_registers_two_docs(self):
        engine = self._call("Para one.\n\nPara two.", make_embedding())
        assert engine.add_json.call_count == 2
        first = engine.add_json.call_args_list[0][0][0]
        second = engine.add_json.call_args_list[1][0][0]
        assert first["id"] == "abcd1234_0002_p0001"
        assert second["id"] == "abcd1234_0002_p0002"
        assert first["chunk_total_i"] == 2
        assert second["chunk_total_i"] == 2

    def test_page_text_s_contains_page_text(self):
        engine = self._call("Short page.", make_embedding())
        doc = engine.add_json.call_args[0][0]
        assert doc["page_text_s"] == "Short page."

    def test_page_text_s_truncated_at_500_chars(self):
        long_text = "a" * 600
        engine = self._call(long_text, make_embedding(), max_chars=200)
        doc = engine.add_json.call_args_list[0][0][0]
        assert len(doc["page_text_s"]) == 500

    def test_file_fields_propagated(self):
        engine = self._call("Text.", make_embedding())
        doc = engine.add_json.call_args[0][0]
        assert doc["file_name_s"] == "test.pdf"
        assert doc["file_type_s"] == "pdf"

    def test_empty_page_text_registers_nothing(self):
        engine = self._call("", make_embedding())
        engine.add_json.assert_not_called()

    def test_embedding_mismatch_raises(self):
        emb = MagicMock()
        emb.dimension = 3
        emb.embed_documents.return_value = []  # 0件（不一致）
        engine = make_engine(embedding=emb)
        indexer = FileIndexer()
        with pytest.raises(ValueError, match="Embedding count mismatch"):
            indexer._add_embedding_chunks(
                page_text="Hello world.",
                page_number=1,
                page_total=1,
                file_md5="md5",
                file_fields={},
                engine=engine,
            )


# ---------------------------------------------------------------------------
# FileIndexer._add_pages — Embedding あり/なしの切り替え
# ---------------------------------------------------------------------------

class TestAddPagesEmbedding:

    def _make_parser(self, pages):
        """ParsedPage のリストを返す偽パーサー。"""
        from nlp4j_local_search.file_indexer.parsers.base import ParsedPage
        parser = MagicMock()
        parser.parse.return_value = iter(pages)
        return parser

    def _make_meta(self, file_md5="deadbeef"):
        meta = MagicMock()
        meta.file_md5 = file_md5
        meta.file_type = "pdf"
        meta.to_fields.return_value = {"file_name_s": "test.pdf"}
        return meta

    def test_no_embedding_only_page_docs(self):
        from nlp4j_local_search.file_indexer.parsers.base import ParsedPage
        engine = make_engine(embedding=None)
        parser = self._make_parser([
            ParsedPage(page_number=1, page_total=2, text="Page 1 text."),
            ParsedPage(page_number=2, page_total=2, text="Page 2 text."),
        ])
        indexer = FileIndexer()
        count = indexer._add_pages(Path("test.pdf"), self._make_meta(), parser, engine)
        assert count == 2
        # add_json が2回呼ばれ、chunk ドキュメントなし
        assert engine.add_json.call_count == 2
        ids = [engine.add_json.call_args_list[i][0][0]["id"] for i in range(2)]
        assert ids == ["deadbeef_0001", "deadbeef_0002"]

    def test_with_embedding_adds_page_and_chunk_docs(self):
        from nlp4j_local_search.file_indexer.parsers.base import ParsedPage
        embedding = make_embedding()
        engine = make_engine(embedding=embedding)
        # 1ページ、1パラグラフ → ページドキュメント1 + チャンクドキュメント1 = 2
        parser = self._make_parser([
            ParsedPage(page_number=1, page_total=1, text="Hello world."),
        ])
        indexer = FileIndexer()
        count = indexer._add_pages(Path("test.pdf"), self._make_meta(), parser, engine)
        assert count == 1
        # 2回 add_json が呼ばれる（ページ1回 + チャンク1回）
        assert engine.add_json.call_count == 2
        page_doc = engine.add_json.call_args_list[0][0][0]
        chunk_doc = engine.add_json.call_args_list[1][0][0]
        assert page_doc["id"] == "deadbeef_0001"
        assert chunk_doc["id"] == "deadbeef_0001_p0001"
        assert "vector" in chunk_doc
        assert "vector" not in page_doc

    def test_with_embedding_two_paragraphs_two_chunks(self):
        from nlp4j_local_search.file_indexer.parsers.base import ParsedPage
        embedding = make_embedding()
        engine = make_engine(embedding=embedding)
        parser = self._make_parser([
            ParsedPage(page_number=1, page_total=1, text="Para A.\n\nPara B."),
        ])
        indexer = FileIndexer()
        indexer._add_pages(Path("test.pdf"), self._make_meta(), parser, engine)
        # ページ1 + チャンク2 = 3回
        assert engine.add_json.call_count == 3
        chunk1 = engine.add_json.call_args_list[1][0][0]
        chunk2 = engine.add_json.call_args_list[2][0][0]
        assert chunk1["id"].endswith("_p0001")
        assert chunk2["id"].endswith("_p0002")
        assert chunk1["chunk_total_i"] == 2
        assert chunk2["chunk_total_i"] == 2
