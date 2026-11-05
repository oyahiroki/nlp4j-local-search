"""tests/mcp/test_schema_tools.py

fields / field_info / aggregatable_fields / fields_summary ツールのユニットテスト。
SearchEngine をモックして JVM 不要。
"""
from __future__ import annotations

import json
import sys
import os
import pytest
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "src"))

from nlp4j_local_search.mcp.tools.schema import register_schema_tools

_PATCH_TARGET = "nlp4j_local_search.mcp.tools.schema.get_engine"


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
        register_schema_tools(mcp)
        self.mcp = mcp
        self._patcher = patch(_PATCH_TARGET, return_value=self.engine)
        self._patcher.start()

    def teardown_method(self):
        self._patcher.stop()


def make_field_info(
    name="maker_s",
    type_="KEYWORD",
    stored=True,
    aggregatable=True,
    sortable=True,
    range_=False,
    multi_valued=False,
    dimension=None,
    similarity=None,
    model=None,
):
    info = MagicMock()
    info.name = name
    info.type = type_
    info.stored = stored
    info.aggregatable = aggregatable
    info.sortable = sortable
    info.range = range_
    info.multi_valued = multi_valued
    info.dimension = dimension
    info.similarity = similarity
    info.model = model
    return info


# ---------------------------------------------------------------------------
# fields
# ---------------------------------------------------------------------------

class TestFields(_ToolTestBase):

    def setup_method(self):
        super().setup_method()
        self.engine.fields.return_value = ["body", "maker_s", "category_s"]

    def test_returns_field_list(self):
        result = json.loads(self.mcp["fields"]())
        assert "fields" in result
        assert result["fields"] == ["body", "maker_s", "category_s"]

    def test_empty_fields(self):
        self.engine.fields.return_value = []
        result = json.loads(self.mcp["fields"]())
        assert result["fields"] == []

    def test_engine_error_returns_error_json(self):
        self.engine.fields.side_effect = RuntimeError("fields error")
        result = json.loads(self.mcp["fields"]())
        assert "error" in result


# ---------------------------------------------------------------------------
# field_info
# ---------------------------------------------------------------------------

class TestFieldInfo(_ToolTestBase):

    def setup_method(self):
        super().setup_method()
        self.engine.field_info.return_value = make_field_info()

    def test_returns_field_info_dict(self):
        result = json.loads(self.mcp["field_info"]("maker_s"))
        assert result["name"] == "maker_s"
        assert result["type"] == "KEYWORD"
        assert result["stored"] is True
        assert result["aggregatable"] is True
        assert result["sortable"] is True
        assert result["range"] is False
        assert result["multi_valued"] is False
        assert result["dimension"] is None
        assert result["similarity"] is None
        assert result["model"] is None

    def test_vector_field_info(self):
        self.engine.field_info.return_value = make_field_info(
            name="vector",
            type_="VECTOR",
            aggregatable=False,
            dimension=768,
            similarity="cosine",
            model="e5-large",
        )
        result = json.loads(self.mcp["field_info"]("vector"))
        assert result["type"] == "VECTOR"
        assert result["dimension"] == 768
        assert result["similarity"] == "cosine"
        assert result["model"] == "e5-large"

    def test_calls_engine_with_field_name(self):
        self.mcp["field_info"]("category_s")
        self.engine.field_info.assert_called_once_with("category_s")

    def test_engine_error_returns_error_json(self):
        self.engine.field_info.side_effect = RuntimeError("no such field")
        result = json.loads(self.mcp["field_info"]("nonexistent"))
        assert "error" in result


# ---------------------------------------------------------------------------
# aggregatable_fields
# ---------------------------------------------------------------------------

class TestAggregatableFields(_ToolTestBase):

    def setup_method(self):
        super().setup_method()
        self.engine.aggregatable_fields.return_value = ["maker_s", "category_s"]

    def test_returns_field_list(self):
        result = json.loads(self.mcp["aggregatable_fields"]())
        assert "fields" in result
        assert result["fields"] == ["maker_s", "category_s"]

    def test_empty_result(self):
        self.engine.aggregatable_fields.return_value = []
        result = json.loads(self.mcp["aggregatable_fields"]())
        assert result["fields"] == []

    def test_engine_error_returns_error_json(self):
        self.engine.aggregatable_fields.side_effect = RuntimeError("error")
        result = json.loads(self.mcp["aggregatable_fields"]())
        assert "error" in result


# ---------------------------------------------------------------------------
# fields_summary
# ---------------------------------------------------------------------------

class TestFieldsSummary(_ToolTestBase):

    def setup_method(self):
        super().setup_method()
        self.engine.fields_summary.return_value = (
            "Fields Summary\n  maker_s  KEYWORD  100%  3 unique"
        )

    def test_returns_string(self):
        result = self.mcp["fields_summary"]()
        assert "maker_s" in result

    def test_engine_error_returns_error_json(self):
        self.engine.fields_summary.side_effect = RuntimeError("summary error")
        result = json.loads(self.mcp["fields_summary"]())
        assert "error" in result
