"""tests/mcp/test_engine_holder.py

initialize_engine / get_engine のユニットテスト。
SearchEngine をモックして JVM 不要。
"""
from __future__ import annotations

import sys
import os
import pytest
from unittest.mock import MagicMock, patch, call

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "src"))

import nlp4j_local_search.mcp.engine_holder as holder


# ---------------------------------------------------------------------------
# ヘルパー: 各テスト後にモジュールのグローバル状態をリセット
# ---------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def reset_engine():
    """各テスト前後に _engine をリセットする。"""
    holder._engine = None
    yield
    holder._engine = None


# ---------------------------------------------------------------------------
# get_engine — 未初期化
# ---------------------------------------------------------------------------

class TestGetEngineNotInitialized:

    def test_raises_runtime_error(self):
        with pytest.raises(RuntimeError, match="initialize_engine"):
            holder.get_engine()


# ---------------------------------------------------------------------------
# initialize_engine — 空エンジン
# ---------------------------------------------------------------------------

class TestInitializeEngineEmpty:

    def test_empty_engine(self):
        mock_engine = MagicMock()
        with patch(
            "nlp4j_local_search.mcp.engine_holder.SearchEngine",
            return_value=mock_engine,
        ) as MockSearchEngine:
            holder.initialize_engine(lang="ja")
            MockSearchEngine.assert_called_once()
            assert holder.get_engine() is mock_engine

    def test_passes_lang(self):
        mock_engine = MagicMock()
        with patch(
            "nlp4j_local_search.mcp.engine_holder.SearchEngine",
            return_value=mock_engine,
        ) as MockSearchEngine:
            holder.initialize_engine(lang="en")
            args, kwargs = MockSearchEngine.call_args
            assert args[0] == "en"

    def test_passes_auto_analyze(self):
        mock_engine = MagicMock()
        with patch(
            "nlp4j_local_search.mcp.engine_holder.SearchEngine",
            return_value=mock_engine,
        ) as MockSearchEngine:
            holder.initialize_engine(lang="ja", auto_analyze=True)
            _, kwargs = MockSearchEngine.call_args
            assert kwargs.get("auto_analyze") is True

    def test_passes_jvm_args(self):
        mock_engine = MagicMock()
        with patch(
            "nlp4j_local_search.mcp.engine_holder.SearchEngine",
            return_value=mock_engine,
        ) as MockSearchEngine:
            holder.initialize_engine(lang="ja", jvm_args=["-Xmx512m"])
            _, kwargs = MockSearchEngine.call_args
            assert kwargs.get("jvm_args") == ["-Xmx512m"]


# ---------------------------------------------------------------------------
# initialize_engine — data_path 指定
# ---------------------------------------------------------------------------

class TestInitializeEngineWithDataPath:

    def test_loads_data(self):
        mock_engine = MagicMock()
        mock_pipeline = MagicMock()
        with patch(
            "nlp4j_local_search.mcp.engine_holder.SearchEngine",
            return_value=mock_engine,
        ), patch(
            "nlp4j_local_search.mcp.engine_holder.DataPipeline"
        ) as MockPipeline:
            MockPipeline.from_jsonl.return_value = mock_pipeline
            holder.initialize_engine(lang="ja", data_path="data.jsonl")
            MockPipeline.from_jsonl.assert_called_once_with(
                "data.jsonl", engine=mock_engine
            )
            mock_pipeline.load.assert_called_once()
            assert holder.get_engine() is mock_engine


# ---------------------------------------------------------------------------
# initialize_engine — index_dir 指定
# ---------------------------------------------------------------------------

class TestInitializeEngineWithIndexDir:

    def test_opens_existing_index(self):
        mock_engine = MagicMock()
        with patch(
            "nlp4j_local_search.mcp.engine_holder.SearchEngine"
        ) as MockSearchEngine:
            MockSearchEngine.open.return_value = mock_engine
            holder.initialize_engine(index_dir="/tmp/index")
            MockSearchEngine.open.assert_called_once_with(
                "/tmp/index",
                embedding=False,
                jvm_args=None,
            )
            assert holder.get_engine() is mock_engine

    def test_passes_embedding_flag(self):
        mock_engine = MagicMock()
        with patch(
            "nlp4j_local_search.mcp.engine_holder.SearchEngine"
        ) as MockSearchEngine:
            MockSearchEngine.open.return_value = mock_engine
            holder.initialize_engine(index_dir="/tmp/index", embedding=True)
            _, kwargs = MockSearchEngine.open.call_args
            assert kwargs.get("embedding") is True


# ---------------------------------------------------------------------------
# get_engine — 初期化後
# ---------------------------------------------------------------------------

class TestGetEngineAfterInit:

    def test_returns_engine(self):
        mock_engine = MagicMock()
        with patch(
            "nlp4j_local_search.mcp.engine_holder.SearchEngine",
            return_value=mock_engine,
        ):
            holder.initialize_engine()
            assert holder.get_engine() is mock_engine

    def test_same_instance_on_repeated_calls(self):
        mock_engine = MagicMock()
        with patch(
            "nlp4j_local_search.mcp.engine_holder.SearchEngine",
            return_value=mock_engine,
        ):
            holder.initialize_engine()
            e1 = holder.get_engine()
            e2 = holder.get_engine()
            assert e1 is e2
