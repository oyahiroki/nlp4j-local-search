"""tests/mcp/test_system_tools.py

engine_info / jvm_memory / save_index ツールのユニットテスト。
SearchEngine をモックして JVM 不要。
"""
from __future__ import annotations

import json
import sys
import os
import pytest
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "src"))

from nlp4j_local_search.mcp.tools.system import register_system_tools

_PATCH_TARGET = "nlp4j_local_search.mcp.tools.system.get_engine"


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


def make_engine(doc_count=5, embedding=None):
    engine = MagicMock()
    engine.count.return_value = doc_count
    engine.embedding = embedding
    engine.jvm_memory.return_value = {
        "max_heap_mb": 512,
        "total_heap_mb": 256,
        "used_heap_mb": 128,
        "free_heap_mb": 128,
    }
    return engine


class _ToolTestBase:
    def setup_method(self):
        self.engine = make_engine(doc_count=10)
        mcp = CaptureMCP()
        register_system_tools(mcp)
        self.mcp = mcp
        self._patcher = patch(_PATCH_TARGET, return_value=self.engine)
        self._patcher.start()

    def teardown_method(self):
        self._patcher.stop()


# ---------------------------------------------------------------------------
# engine_info
# ---------------------------------------------------------------------------

class TestEngineInfo(_ToolTestBase):

    def test_returns_document_count(self):
        result = json.loads(self.mcp["engine_info"]())
        assert result["document_count"] == 10

    def test_embedding_disabled(self):
        result = json.loads(self.mcp["engine_info"]())
        assert result["embedding_enabled"] is False

    def test_embedding_enabled(self):
        engine = make_engine(embedding=MagicMock())
        with patch(_PATCH_TARGET, return_value=engine):
            result = json.loads(self.mcp["engine_info"]())
        assert result["embedding_enabled"] is True

    def test_jvm_memory_fields(self):
        result = json.loads(self.mcp["engine_info"]())
        mem = result["jvm_memory"]
        assert "max_heap_mb" in mem
        assert "total_heap_mb" in mem
        assert "used_heap_mb" in mem
        assert "free_heap_mb" in mem

    def test_jvm_memory_values(self):
        result = json.loads(self.mcp["engine_info"]())
        mem = result["jvm_memory"]
        assert mem["max_heap_mb"] == 512
        assert mem["used_heap_mb"] == 128

    def test_engine_error_returns_error_json(self):
        self.engine.count.side_effect = RuntimeError("engine down")
        result = json.loads(self.mcp["engine_info"]())
        assert "error" in result


# ---------------------------------------------------------------------------
# jvm_memory
# ---------------------------------------------------------------------------

class TestJvmMemory(_ToolTestBase):

    def test_returns_memory_fields(self):
        result = json.loads(self.mcp["jvm_memory"]())
        assert "max_heap_mb" in result
        assert "total_heap_mb" in result
        assert "used_heap_mb" in result
        assert "free_heap_mb" in result

    def test_values_are_ints(self):
        result = json.loads(self.mcp["jvm_memory"]())
        assert isinstance(result["max_heap_mb"], int)
        assert isinstance(result["used_heap_mb"], int)

    def test_correct_values(self):
        result = json.loads(self.mcp["jvm_memory"]())
        assert result["max_heap_mb"] == 512
        assert result["total_heap_mb"] == 256
        assert result["used_heap_mb"] == 128
        assert result["free_heap_mb"] == 128

    def test_engine_error_returns_error_json(self):
        self.engine.jvm_memory.side_effect = RuntimeError("jvm down")
        result = json.loads(self.mcp["jvm_memory"]())
        assert "error" in result


# ---------------------------------------------------------------------------
# save_index
# ---------------------------------------------------------------------------

class TestSaveIndex(_ToolTestBase):

    def test_returns_status_saved(self):
        result = json.loads(self.mcp["save_index"]("/tmp/index"))
        assert result["status"] == "saved"
        assert result["path"] == "/tmp/index"

    def test_calls_engine_save_index_to(self):
        self.mcp["save_index"]("/tmp/index")
        self.engine.save_index_to.assert_called_once_with("/tmp/index")

    def test_engine_error_returns_error_json(self):
        self.engine.save_index_to.side_effect = RuntimeError("disk full")
        result = json.loads(self.mcp["save_index"]("/tmp/index"))
        assert "error" in result
