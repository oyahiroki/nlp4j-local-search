"""tests/mcp/test_search_tools.py

search / search_semantic / validate_query ツールのユニットテスト。
SearchEngine をモックして JVM 不要。
"""
from __future__ import annotations

import json
import sys
import os
import pytest
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "src"))

from nlp4j_local_search.mcp.tools.search import register_search_tools


# ---------------------------------------------------------------------------
# ヘルパー
# ---------------------------------------------------------------------------

class FakeResult:
    def __init__(self, id_, body, score=1.0, data=None):
        self.id = id_
        self.body = body
        self.score = score
        self.data = data or {}


class FakeValidateResult:
    def __init__(self, valid: bool, message: str = ""):
        self.valid = valid
        self.message = message


class CaptureMCP:
    """register_*_tools が登録するツール関数を収集するスタブ。"""
    def __init__(self):
        self._tools: dict[str, callable] = {}

    def tool(self):
        def decorator(fn):
            self._tools[fn.__name__] = fn
            return fn
        return decorator

    def __getitem__(self, name: str):
        return self._tools[name]


# ---------------------------------------------------------------------------
# search
# ---------------------------------------------------------------------------

class TestSearch:

    def setup_method(self):
        self.engine = MagicMock()
        self.engine.search.return_value = [
            FakeResult("1", "東京都は日本の都道府県です", score=1.5),
            FakeResult("2", "京都市には任天堂があります", score=1.0),
        ]
        mcp = CaptureMCP()
        register_search_tools(mcp)
        self.mcp = mcp
        self._patcher = patch(
            "nlp4j_local_search.mcp.tools.search.get_engine",
            return_value=self.engine,
        )
        self._patcher.start()

    def teardown_method(self):
        self._patcher.stop()

    def test_returns_list(self):
        result = json.loads(self.mcp["search"]("東京", limit=10))
        assert isinstance(result, list)
        assert len(result) == 2

    def test_result_fields(self):
        result = json.loads(self.mcp["search"]("東京"))
        assert result[0]["id"] == "1"
        assert result[0]["body"] == "東京都は日本の都道府県です"
        assert result[0]["score"] == pytest.approx(1.5)
        assert "data" in result[0]

    def test_passes_query_and_limit(self):
        self.mcp["search"]("京都", limit=5)
        self.engine.search.assert_called_once_with("京都", limit=5)

    def test_engine_error_returns_error_json(self):
        self.engine.search.side_effect = RuntimeError("engine down")
        result = json.loads(self.mcp["search"]("x"))
        assert "error" in result


# ---------------------------------------------------------------------------
# search_semantic
# ---------------------------------------------------------------------------

class TestSearchSemantic:

    def setup_method(self):
        self.engine = MagicMock()
        self.engine.search_semantic.return_value = [
            FakeResult("1", "意味検索の結果", score=0.95),
        ]
        mcp = CaptureMCP()
        register_search_tools(mcp)
        self.mcp = mcp
        self._patcher = patch(
            "nlp4j_local_search.mcp.tools.search.get_engine",
            return_value=self.engine,
        )
        self._patcher.start()

    def teardown_method(self):
        self._patcher.stop()

    def test_returns_list(self):
        result = json.loads(self.mcp["search_semantic"]("クエリ"))
        assert isinstance(result, list)
        assert len(result) == 1

    def test_result_fields(self):
        result = json.loads(self.mcp["search_semantic"]("クエリ"))
        assert result[0]["id"] == "1"
        assert result[0]["score"] == pytest.approx(0.95)

    def test_engine_error_returns_error_json(self):
        self.engine.search_semantic.side_effect = RuntimeError("no embedding")
        result = json.loads(self.mcp["search_semantic"]("q"))
        assert "error" in result


# ---------------------------------------------------------------------------
# validate_query
# ---------------------------------------------------------------------------

class TestValidateQuery:

    def setup_method(self):
        self.engine = MagicMock()
        mcp = CaptureMCP()
        register_search_tools(mcp)
        self.mcp = mcp
        self._patcher = patch(
            "nlp4j_local_search.mcp.tools.search.get_engine",
            return_value=self.engine,
        )
        self._patcher.start()

    def teardown_method(self):
        self._patcher.stop()

    def test_valid_query(self):
        self.engine.validate_query.return_value = FakeValidateResult(True)
        result = json.loads(self.mcp["validate_query"]("title:hello"))
        assert result == {"valid": True}

    def test_invalid_query_returns_message(self):
        self.engine.validate_query.return_value = FakeValidateResult(
            False, "cannot parse"
        )
        result = json.loads(self.mcp["validate_query"]("title:[bad"))
        assert result["valid"] is False
        assert "message" in result
        assert result["message"] == "cannot parse"

    def test_engine_error_returns_error_json(self):
        self.engine.validate_query.side_effect = RuntimeError("engine down")
        result = json.loads(self.mcp["validate_query"]("q"))
        assert "error" in result
