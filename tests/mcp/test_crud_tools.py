"""tests/mcp/test_crud_tools.py

add_document / add_documents / delete_document / commit /
load_data / index_file / index_directory ツールのユニットテスト。
SearchEngine をモックして JVM 不要。
"""
from __future__ import annotations

import json
import sys
import os
import pytest
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "src"))

from nlp4j_local_search.mcp.tools.crud import register_crud_tools

_PATCH_TARGET = "nlp4j_local_search.mcp.tools.crud.get_engine"


# ---------------------------------------------------------------------------
# ヘルパー
# ---------------------------------------------------------------------------

class CaptureMCP:
    def __init__(self):
        self._tools: dict[str, callable] = {}

    def tool(self):
        def decorator(fn):
            self._tools[fn.__name__] = fn
            return fn
        return decorator

    def __getitem__(self, name: str):
        return self._tools[name]


def make_engine():
    engine = MagicMock()
    load_result = MagicMock()
    load_result.read_count = 10
    load_result.loaded_count = 10
    load_result.elapsed_seconds = 0.5
    engine.data.return_value.load.return_value = load_result
    return engine


class _ToolTestBase:
    """setup/teardown でパッチを管理する基底クラス。"""

    def setup_method(self):
        self.engine = make_engine()
        mcp = CaptureMCP()
        register_crud_tools(mcp)
        self.mcp = mcp
        self._patcher = patch(_PATCH_TARGET, return_value=self.engine)
        self._patcher.start()

    def teardown_method(self):
        self._patcher.stop()


# ---------------------------------------------------------------------------
# add_document
# ---------------------------------------------------------------------------

class TestAddDocument(_ToolTestBase):

    def test_returns_status_added(self):
        result = json.loads(self.mcp["add_document"]("doc1", "本文テキスト"))
        assert result["status"] == "added"
        assert result["id"] == "doc1"

    def test_calls_engine_add(self):
        self.mcp["add_document"]("doc1", "本文", fields='{"category": "news"}')
        self.engine.add.assert_called_once_with(
            "doc1", "本文", fields={"category": "news"}
        )

    def test_empty_fields_defaults_to_empty_dict(self):
        self.mcp["add_document"]("doc2", "本文")
        self.engine.add.assert_called_once_with("doc2", "本文", fields={})

    def test_engine_error_returns_error_json(self):
        self.engine.add.side_effect = RuntimeError("index error")
        result = json.loads(self.mcp["add_document"]("doc3", "本文"))
        assert "error" in result


# ---------------------------------------------------------------------------
# add_documents
# ---------------------------------------------------------------------------

class TestAddDocuments(_ToolTestBase):

    def test_returns_count(self):
        docs = json.dumps([
            {"id": "1", "body": "テキスト1"},
            {"id": "2", "body": "テキスト2", "fields": {"cat": "a"}},
        ])
        result = json.loads(self.mcp["add_documents"](docs))
        assert result["status"] == "added"
        assert result["count"] == 2

    def test_calls_engine_add_for_each(self):
        docs = json.dumps([
            {"id": "1", "body": "A"},
            {"id": "2", "body": "B"},
        ])
        self.mcp["add_documents"](docs)
        assert self.engine.add.call_count == 2

    def test_fields_default_to_empty(self):
        docs = json.dumps([{"id": "1", "body": "A"}])
        self.mcp["add_documents"](docs)
        self.engine.add.assert_called_once_with("1", "A", fields={})

    def test_invalid_json_returns_error(self):
        result = json.loads(self.mcp["add_documents"]("not json"))
        assert "error" in result


# ---------------------------------------------------------------------------
# delete_document
# ---------------------------------------------------------------------------

class TestDeleteDocument(_ToolTestBase):

    def test_returns_status_deleted(self):
        result = json.loads(self.mcp["delete_document"]("doc1"))
        assert result["status"] == "deleted"
        assert result["id"] == "doc1"

    def test_calls_engine_delete(self):
        self.mcp["delete_document"]("doc1")
        self.engine.delete.assert_called_once_with("doc1")

    def test_engine_error_returns_error_json(self):
        self.engine.delete.side_effect = RuntimeError("not found")
        result = json.loads(self.mcp["delete_document"]("missing"))
        assert "error" in result


# ---------------------------------------------------------------------------
# commit
# ---------------------------------------------------------------------------

class TestCommit(_ToolTestBase):

    def test_returns_status_committed(self):
        result = json.loads(self.mcp["commit"]())
        assert result["status"] == "committed"

    def test_calls_engine_commit(self):
        self.mcp["commit"]()
        self.engine.commit.assert_called_once()

    def test_engine_error_returns_error_json(self):
        self.engine.commit.side_effect = RuntimeError("commit failed")
        result = json.loads(self.mcp["commit"]())
        assert "error" in result


# ---------------------------------------------------------------------------
# load_data
# ---------------------------------------------------------------------------

class TestLoadData(_ToolTestBase):

    def test_returns_loaded_status(self):
        result = json.loads(self.mcp["load_data"]("data.jsonl"))
        assert result["status"] == "loaded"
        assert result["read_count"] == 10
        assert result["loaded_count"] == 10
        assert "elapsed_seconds" in result

    def test_engine_error_returns_error_json(self):
        self.engine.data.side_effect = RuntimeError("file not found")
        result = json.loads(self.mcp["load_data"]("missing.jsonl"))
        assert "error" in result


# ---------------------------------------------------------------------------
# index_file
# ---------------------------------------------------------------------------

class TestIndexFile(_ToolTestBase):

    def _make_index_result(self, *, skipped=False, error=None, pages=5, file_type="pdf"):
        r = MagicMock()
        r.skipped = skipped
        r.error = error
        r.path = "/path/to/file.pdf"
        r.file_type = file_type
        r.pages_indexed = pages
        r.elapsed_seconds = 1.2
        return r

    def test_indexed_successfully(self):
        self.engine.index_file.return_value = self._make_index_result()
        result = json.loads(self.mcp["index_file"]("/path/to/file.pdf"))
        assert result["status"] == "indexed"
        assert result["pages_indexed"] == 5
        assert result["file_type"] == "pdf"

    def test_skipped_file(self):
        self.engine.index_file.return_value = self._make_index_result(
            skipped=True, error="unsupported format"
        )
        result = json.loads(self.mcp["index_file"]("/path/to/file.xyz"))
        assert result["status"] == "skipped"
        assert result["reason"] == "unsupported format"

    def test_error_file(self):
        self.engine.index_file.return_value = self._make_index_result(
            skipped=False, error="parse error"
        )
        result = json.loads(self.mcp["index_file"]("/path/to/bad.pdf"))
        assert result["status"] == "error"
        assert result["error"] == "parse error"

    def test_engine_exception_returns_error_json(self):
        self.engine.index_file.side_effect = RuntimeError("crash")
        result = json.loads(self.mcp["index_file"]("/path/to/file.pdf"))
        assert "error" in result


# ---------------------------------------------------------------------------
# index_directory
# ---------------------------------------------------------------------------

class TestIndexDirectory(_ToolTestBase):

    def _make_dir_result(self):
        r = MagicMock()
        r.directory = "/path/to/docs"
        r.total_files = 10
        r.indexed_files = 9
        r.skipped_files = 1
        r.failed_files = 0
        r.total_pages = 45
        return r

    def test_returns_indexed_status(self):
        self.engine.index_directory.return_value = self._make_dir_result()
        result = json.loads(
            self.mcp["index_directory"]("/path/to/docs", pattern="*.pdf", recursive=True)
        )
        assert result["status"] == "indexed"
        assert result["total_files"] == 10
        assert result["indexed_files"] == 9
        assert result["total_pages"] == 45

    def test_passes_pattern_and_recursive(self):
        self.engine.index_directory.return_value = self._make_dir_result()
        self.mcp["index_directory"]("/docs", pattern="*.csv", recursive=False)
        self.engine.index_directory.assert_called_once_with(
            "/docs", pattern="*.csv", recursive=False
        )

    def test_engine_error_returns_error_json(self):
        self.engine.index_directory.side_effect = RuntimeError("dir not found")
        result = json.loads(self.mcp["index_directory"]("/missing"))
        assert "error" in result
