"""Tests for SearchCli.info() command.

Covers (kaiwa20261001-2243.md 対応):
  - info / info() コマンドが SearchCli.info() を呼び出す
  - Documents / Language / Auto Analyze / JVM セクションが出力される
  - load 前に info を実行するとエラーになる
  - HELP_TEXT に info が含まれる

All tests use a stub engine — no JVM required.
"""
from __future__ import annotations

import pytest

from nlp4j_local_search.cli.search.main import (
    HELP_TEXT,
    SearchCli,
)


# ---------------------------------------------------------------------------
# Stub engine — no JVM needed
# ---------------------------------------------------------------------------

class _StubEngine:
    """Minimal engine stub for info() tests."""

    lang = "ja"
    auto_analyze = False
    embedding = None

    def count(self) -> int:
        return 42

    def jvm_memory(self) -> dict:
        return {
            "max_heap_mb": 7962,
            "total_heap_mb": 512,
            "used_heap_mb": 124,
            "free_heap_mb": 388,
        }

    def close(self) -> None:
        pass


def _make_cli() -> SearchCli:
    cli = SearchCli(lang="ja")
    cli.engine = _StubEngine()
    return cli


# ---------------------------------------------------------------------------
# Tests: output content
# ---------------------------------------------------------------------------

class TestInfoOutput:
    def test_info_prints_document_count(self, capsys):
        cli = _make_cli()
        cli.info()
        out = capsys.readouterr().out
        assert "42" in out

    def test_info_prints_language(self, capsys):
        cli = _make_cli()
        cli.info()
        out = capsys.readouterr().out
        assert "Language:" in out
        assert "ja" in out

    def test_info_prints_auto_analyze(self, capsys):
        cli = _make_cli()
        cli.info()
        out = capsys.readouterr().out
        assert "Auto Analyze:" in out

    def test_info_prints_jvm_section(self, capsys):
        cli = _make_cli()
        cli.info()
        out = capsys.readouterr().out
        assert "JVM" in out

    def test_info_prints_max_heap(self, capsys):
        cli = _make_cli()
        cli.info()
        out = capsys.readouterr().out
        assert "Max Heap:" in out
        assert "7,962" in out

    def test_info_prints_allocated_heap(self, capsys):
        cli = _make_cli()
        cli.info()
        out = capsys.readouterr().out
        assert "Allocated Heap:" in out
        assert "512" in out

    def test_info_prints_used_heap(self, capsys):
        cli = _make_cli()
        cli.info()
        out = capsys.readouterr().out
        assert "Used Heap:" in out
        assert "124" in out

    def test_info_prints_free_heap(self, capsys):
        cli = _make_cli()
        cli.info()
        out = capsys.readouterr().out
        assert "Free Heap:" in out
        assert "388" in out


# ---------------------------------------------------------------------------
# Tests: execute() dispatch
# ---------------------------------------------------------------------------

class TestInfoExecute:
    def test_execute_info_bare(self, capsys):
        """'info' が SearchCli.info() を呼び出す。"""
        cli = _make_cli()
        result = cli.execute("info")
        assert result is True
        out = capsys.readouterr().out
        assert "Documents:" in out

    def test_execute_info_with_parens(self, capsys):
        """'info()' も受け付ける。"""
        cli = _make_cli()
        result = cli.execute("info()")
        assert result is True
        out = capsys.readouterr().out
        assert "Documents:" in out

    def test_execute_info_case_insensitive(self, capsys):
        """'INFO' / 'Info' でも動作する。"""
        cli = _make_cli()
        result = cli.execute("INFO")
        assert result is True
        out = capsys.readouterr().out
        assert "Documents:" in out

    def test_execute_info_returns_true(self):
        """execute('info') は True (=継続) を返す。"""
        cli = _make_cli()
        assert cli.execute("info") is True


# ---------------------------------------------------------------------------
# Tests: error before load
# ---------------------------------------------------------------------------

class TestInfoRequiresEngine:
    def test_info_before_load_raises(self):
        """データをロードする前に info を呼ぶと RuntimeError が送出される。"""
        cli = SearchCli(lang="ja")  # engine=None
        with pytest.raises(RuntimeError, match="No data loaded"):
            cli.info()

    def test_execute_info_before_load_raises(self):
        """execute() 経由でも RuntimeError が伝播する（repl() がキャッチして表示する）。"""
        cli = SearchCli(lang="ja")
        with pytest.raises(RuntimeError, match="No data loaded"):
            cli.execute("info")


# ---------------------------------------------------------------------------
# Tests: HELP_TEXT contains info
# ---------------------------------------------------------------------------

class TestHelpText:
    def test_help_text_contains_info(self):
        """HELP_TEXT に 'info' コマンドの説明が含まれる。"""
        assert "info" in HELP_TEXT
