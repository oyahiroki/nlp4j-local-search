"""tests/mcp/test_aggregate_tools.py

count / aggregate / view_field / date_histogram / relative_rate ツールのユニットテスト。
SearchEngine をモックして JVM 不要。
"""
from __future__ import annotations

import json
import sys
import os
import pytest
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "src"))

from nlp4j_local_search.mcp.tools.aggregate import register_aggregate_tools

_PATCH_TARGET = "nlp4j_local_search.mcp.tools.aggregate.get_engine"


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


class _ToolTestBase:
    def setup_method(self):
        self.engine = MagicMock()
        mcp = CaptureMCP()
        register_aggregate_tools(mcp)
        self.mcp = mcp
        self._patcher = patch(_PATCH_TARGET, return_value=self.engine)
        self._patcher.start()

    def teardown_method(self):
        self._patcher.stop()


# ---------------------------------------------------------------------------
# count
# ---------------------------------------------------------------------------

class TestCount(_ToolTestBase):

    def setup_method(self):
        super().setup_method()
        self.engine.count.return_value = 42

    def test_returns_count(self):
        result = json.loads(self.mcp["count"]())
        assert result == {"count": 42}

    def test_no_query_passes_none(self):
        self.mcp["count"]()
        self.engine.count.assert_called_once_with(None)

    def test_with_query(self):
        self.mcp["count"]("maker_s:NISSAN")
        self.engine.count.assert_called_once_with("maker_s:NISSAN")

    def test_empty_query_passes_none(self):
        self.mcp["count"]("")
        self.engine.count.assert_called_once_with(None)

    def test_engine_error_returns_error_json(self):
        self.engine.count.side_effect = RuntimeError("error")
        result = json.loads(self.mcp["count"]())
        assert "error" in result


# ---------------------------------------------------------------------------
# aggregate
# ---------------------------------------------------------------------------

class TestAggregate(_ToolTestBase):

    def setup_method(self):
        super().setup_method()
        self.engine.aggregate.return_value = {
            "aggregations": {
                "maker_s": {
                    "buckets": [
                        {"key": "NISSAN", "doc_count": 10},
                        {"key": "TOYOTA", "doc_count": 8},
                    ]
                }
            }
        }

    def test_returns_buckets(self):
        result = json.loads(self.mcp["aggregate"]("maker_s"))
        assert "buckets" in result
        assert len(result["buckets"]) == 2

    def test_bucket_keys(self):
        result = json.loads(self.mcp["aggregate"]("maker_s"))
        keys = [b["key"] for b in result["buckets"]]
        assert "NISSAN" in keys
        assert "TOYOTA" in keys

    def test_passes_size_and_query(self):
        self.mcp["aggregate"]("maker_s", size=5, query="year_i:2020")
        self.engine.aggregate.assert_called_once_with(
            "maker_s", size=5, query="year_i:2020"
        )

    def test_empty_query_passes_none(self):
        self.mcp["aggregate"]("maker_s", query="")
        self.engine.aggregate.assert_called_once_with(
            "maker_s", size=10, query=None
        )

    def test_engine_error_returns_error_json(self):
        self.engine.aggregate.side_effect = RuntimeError("agg error")
        result = json.loads(self.mcp["aggregate"]("maker_s"))
        assert "error" in result


# ---------------------------------------------------------------------------
# view_field
# ---------------------------------------------------------------------------

class TestViewField(_ToolTestBase):

    def setup_method(self):
        super().setup_method()
        self.engine.view.return_value = "View: maker_s\n  NISSAN (10)\n  TOYOTA (8)"

    def test_returns_string(self):
        result = self.mcp["view_field"]("maker_s")
        assert "NISSAN" in result

    def test_empty_query_passes_none(self):
        self.mcp["view_field"]("maker_s", query="")
        self.engine.view.assert_called_once_with(
            "maker_s", None, size=10, interval=None
        )

    def test_with_query(self):
        self.mcp["view_field"]("maker_s", query="country:Japan")
        self.engine.view.assert_called_once_with(
            "maker_s", "country:Japan", size=10, interval=None
        )

    def test_empty_interval_passes_none(self):
        self.mcp["view_field"]("date_field", interval="")
        self.engine.view.assert_called_once_with(
            "date_field", None, size=10, interval=None
        )

    def test_engine_error_returns_error_json(self):
        self.engine.view.side_effect = RuntimeError("view error")
        result = json.loads(self.mcp["view_field"]("maker_s"))
        assert "error" in result


# ---------------------------------------------------------------------------
# date_histogram
# ---------------------------------------------------------------------------

class TestDateHistogram(_ToolTestBase):

    def setup_method(self):
        super().setup_method()
        bucket1 = MagicMock()
        bucket1.key = "2024-01"
        bucket1.doc_count = 5
        bucket2 = MagicMock()
        bucket2.key = "2024-02"
        bucket2.doc_count = 3
        self.engine.date_histogram.return_value = [bucket1, bucket2]

    def test_returns_buckets(self):
        result = json.loads(self.mcp["date_histogram"]("date_field", "month"))
        assert "buckets" in result
        assert len(result["buckets"]) == 2

    def test_bucket_structure(self):
        result = json.loads(self.mcp["date_histogram"]("date_field", "month"))
        assert result["buckets"][0]["key"] == "2024-01"
        assert result["buckets"][0]["doc_count"] == 5

    def test_passes_interval_and_query(self):
        self.mcp["date_histogram"]("date_field", "year", query="maker_s:NISSAN")
        self.engine.date_histogram.assert_called_once_with(
            "date_field", "year", query="maker_s:NISSAN"
        )

    def test_empty_query_passes_none(self):
        self.mcp["date_histogram"]("date_field", "month", query="")
        self.engine.date_histogram.assert_called_once_with(
            "date_field", "month", query=None
        )

    def test_engine_error_returns_error_json(self):
        self.engine.date_histogram.side_effect = RuntimeError("histogram error")
        result = json.loads(self.mcp["date_histogram"]("date_field", "month"))
        assert "error" in result


# ---------------------------------------------------------------------------
# relative_rate
# ---------------------------------------------------------------------------

class TestRelativeRate(_ToolTestBase):

    def setup_method(self):
        super().setup_method()
        b1 = MagicMock()
        b1.key = "door mirror"
        b1.count = 2
        b1.all_count = 3
        b1.relative_rate = 2.0
        b2 = MagicMock()
        b2.key = "battery"
        b2.count = 1
        b2.all_count = 2
        b2.relative_rate = 1.5
        rr_result = MagicMock()
        rr_result.buckets = [b1, b2]
        self.engine.relative_rate_lucene.return_value = rr_result

    def test_returns_buckets(self):
        result = json.loads(self.mcp["relative_rate"]("maker_s:NISSAN", "part"))
        assert "buckets" in result
        assert len(result["buckets"]) == 2

    def test_bucket_structure(self):
        result = json.loads(self.mcp["relative_rate"]("maker_s:NISSAN", "part"))
        b = result["buckets"][0]
        assert b["key"] == "door mirror"
        assert b["count"] == 2
        assert b["all_count"] == 3
        assert b["relative_rate"] == pytest.approx(2.0)

    def test_passes_candidate_size(self):
        self.mcp["relative_rate"]("maker_s:NISSAN", "part", candidate_size=500)
        self.engine.relative_rate_lucene.assert_called_once_with(
            "maker_s:NISSAN", "part", candidate_size=500
        )

    def test_engine_error_returns_error_json(self):
        self.engine.relative_rate_lucene.side_effect = RuntimeError("rr error")
        result = json.loads(self.mcp["relative_rate"]("q", "field"))
        assert "error" in result
