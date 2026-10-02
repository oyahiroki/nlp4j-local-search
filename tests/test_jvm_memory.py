"""Tests for SearchEngine.jvm_memory().

Covers (kaiwa20261001-2223.md 対応):
  - jvm_memory() が max/total/free/used_heap_mb キーを持つ dict を返す
  - 各値が非負の int である
  - max_heap_mb >= used_heap_mb (論理的整合性)
  - total_heap_mb <= max_heap_mb
  - used_heap_mb == total_heap_mb - free_heap_mb
  - クローズ済みエンジンでも呼び出せる (JVM は生きているため)
"""

import pytest

from nlp4j_local_search import SearchEngine
from nlp4j_local_search.errors import JavaSearchError


class TestJvmMemory:
    def test_returns_dict_with_expected_keys(self):
        """jvm_memory() が 4 つの必須キーを持つ dict を返す。"""
        with SearchEngine("ja") as engine:
            mem = engine.jvm_memory()

        assert isinstance(mem, dict)
        assert set(mem.keys()) == {"max_heap_mb", "total_heap_mb", "free_heap_mb", "used_heap_mb"}

    def test_all_values_are_non_negative_int(self):
        """各値が非負の整数である。"""
        with SearchEngine("ja") as engine:
            mem = engine.jvm_memory()

        for key, value in mem.items():
            assert isinstance(value, int), f"{key} should be int, got {type(value)}"
            assert value >= 0, f"{key} should be >= 0, got {value}"

    def test_max_heap_is_positive(self):
        """max_heap_mb は 0 より大きい（JVM が起動している限り必ず正の値）。"""
        with SearchEngine("ja") as engine:
            mem = engine.jvm_memory()

        assert mem["max_heap_mb"] > 0

    def test_used_heap_equals_total_minus_free(self):
        """used_heap_mb ≈ total_heap_mb - free_heap_mb の関係が成立する。

        MB 単位への切り捨て（// 1024*1024）により最大 1 MB の誤差が生じる場合がある。
        """
        with SearchEngine("ja") as engine:
            mem = engine.jvm_memory()

        diff = abs(mem["used_heap_mb"] - (mem["total_heap_mb"] - mem["free_heap_mb"]))
        assert diff <= 1, (
            f"used_heap_mb={mem['used_heap_mb']} should be within 1 MB of "
            f"total({mem['total_heap_mb']}) - free({mem['free_heap_mb']})"
        )

    def test_total_heap_does_not_exceed_max(self):
        """total_heap_mb <= max_heap_mb （確保済みは最大を超えない）。"""
        with SearchEngine("ja") as engine:
            mem = engine.jvm_memory()

        assert mem["total_heap_mb"] <= mem["max_heap_mb"]

    def test_used_heap_does_not_exceed_max(self):
        """used_heap_mb <= max_heap_mb。"""
        with SearchEngine("ja") as engine:
            mem = engine.jvm_memory()

        assert mem["used_heap_mb"] <= mem["max_heap_mb"]

    def test_callable_after_close(self):
        """クローズ済みエンジンからも jvm_memory() を呼び出せる（JVM は生きているため）。"""
        engine = SearchEngine("ja")
        engine.close()

        # close 後でも JVM は起動したままなので呼び出し可能
        mem = engine.jvm_memory()
        assert mem["max_heap_mb"] > 0
