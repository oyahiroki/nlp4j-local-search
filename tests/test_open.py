"""Tests for SearchEngine.open() and _initialize_from_java().

Covers (kaiwa20261001-2202.md 対応):
  1. SearchEngine.open(path) — lang を指定せずに保存済みインデックスを復元
  2. open() 後に lang / auto_analyze / time_zone がインスタンス属性として取得できる
  3. _initialize_from_java() により __init__() と open() で同じ属性が設定される
  4. open(path, embedding=...) — Embedding Provider を指定して復元
  5. open() で復元したエンジンでテキスト検索・ベクトル検索が動作する
  6. open() に存在しないパスを渡すと JavaSearchError が送出される
  7. time_zone を指定しない場合 self.time_zone は None または空でない文字列になる
  8. __init__() でも time_zone がインスタンス属性として保持される
  9. open(path, embedding=provider) — Fake Provider でセマンティック検索まで動作する (kaiwa20261001-2217.md)
"""

import shutil
import tempfile

import pytest

from nlp4j_local_search import SearchEngine
from nlp4j_local_search.errors import JavaSearchError


# ---------------------------------------------------------------------------
# Fake Embedding Provider (3次元・MLモデル不要)
# ---------------------------------------------------------------------------

class _FakeEmbeddingProvider3D:
    """テスト専用の3次元 Embedding Provider。

    embed_query は「東京」を含むクエリに [1.0, 0.0, 0.0] を返す。
    embed_documents は常に [1.0, 0.0, 0.0] を返す。
    """

    @property
    def dimension(self) -> int:
        return 3

    def embed_query(self, text: str) -> list:
        if "東京" in text:
            return [1.0, 0.0, 0.0]
        return [0.0, 1.0, 0.0]

    def embed_documents(self, texts) -> list:
        return [[1.0, 0.0, 0.0] for _ in texts]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_saved_index(
    tmpdir: str,
    *,
    lang: str = "ja",
    auto_analyze: bool = False,
    time_zone: str | None = None,
    vector_dimension: int | None = None,
    docs: list[dict] | None = None,
) -> str:
    """指定の設定でインデックスを作成・保存し、保存先ディレクトリを返す。"""
    kwargs: dict = {"auto_analyze": auto_analyze}
    if time_zone is not None:
        kwargs["time_zone"] = time_zone
    if vector_dimension is not None:
        kwargs["vector_dimension"] = vector_dimension

    with SearchEngine(lang, **kwargs) as engine:
        if docs:
            for doc in docs:
                engine.add_json(doc)
        else:
            engine.add("1", "東京の観光スポット" if lang == "ja" else "Tokyo sightseeing spot")
        engine.commit()
        engine.save_index_to(tmpdir)

    return tmpdir


# ---------------------------------------------------------------------------
# 1. SearchEngine.open() — 基本的な復元
# ---------------------------------------------------------------------------

class TestOpen:
    def test_open_restores_lang_ja(self, tmp_path):
        """open() で lang="ja" が正しく復元される。"""
        saved = _make_saved_index(str(tmp_path), lang="ja")

        with SearchEngine.open(saved) as engine:
            assert engine.lang == "ja"

    def test_open_restores_lang_en(self, tmp_path):
        """open() で lang="en" が正しく復元される。"""
        saved = _make_saved_index(str(tmp_path), lang="en")

        with SearchEngine.open(saved) as engine:
            assert engine.lang == "en"

    def test_open_restores_auto_analyze_false(self, tmp_path):
        """open() で auto_analyze=False が復元される。"""
        saved = _make_saved_index(str(tmp_path), lang="ja", auto_analyze=False)

        with SearchEngine.open(saved) as engine:
            assert engine.auto_analyze is False

    def test_open_restores_auto_analyze_true(self, tmp_path):
        """open() で auto_analyze=True が復元される。"""
        saved = _make_saved_index(str(tmp_path), lang="ja", auto_analyze=True)

        with SearchEngine.open(saved) as engine:
            assert engine.auto_analyze is True

    def test_open_restores_time_zone(self, tmp_path):
        """open() で time_zone が復元される。"""
        saved = _make_saved_index(str(tmp_path), lang="ja", time_zone="Asia/Tokyo")

        with SearchEngine.open(saved) as engine:
            assert engine.time_zone == "Asia/Tokyo"

    def test_open_restores_vector_dimension(self, tmp_path):
        """open() で vector_dimension が復元される。"""
        saved = _make_saved_index(str(tmp_path), lang="en", vector_dimension=3)

        with SearchEngine.open(saved) as engine:
            assert engine.vector_dimension == 3

    def test_open_no_lang_required(self, tmp_path):
        """open() は lang= を要求しない（lang は自動復元）。"""
        saved = _make_saved_index(str(tmp_path), lang="ja")

        # lang を指定しなくても構築できる
        engine = SearchEngine.open(saved)
        engine.close()


# ---------------------------------------------------------------------------
# 2. open() 後の検索動作
# ---------------------------------------------------------------------------

class TestOpenSearch:
    def test_text_search_after_open(self, tmp_path):
        """open() で復元したエンジンでテキスト検索が動作する。"""
        docs = [
            {"id": "1", "text_ja": "東京の観光スポット"},
            {"id": "2", "text_ja": "京都の古い街並み"},
        ]
        saved = _make_saved_index(str(tmp_path), lang="ja", docs=docs)

        with SearchEngine.open(saved) as engine:
            results = engine.search("東京", 10)
            assert len(results) >= 1
            assert results[0].id == "1"

    def test_vector_search_after_open(self, tmp_path):
        """open() で復元したエンジンでベクトル検索が動作する。"""
        docs = [
            {"id": "1", "vector": [1.0, 0.0, 0.0]},
            {"id": "2", "vector": [0.0, 1.0, 0.0]},
        ]
        saved = _make_saved_index(str(tmp_path), lang="en", vector_dimension=3, docs=docs)

        with SearchEngine.open(saved) as engine:
            results = engine.search_vector([1.0, 0.0, 0.0], 10)
            assert len(results) >= 1
            assert results[0].id == "1"

    def test_default_text_field_after_open_ja(self, tmp_path):
        """open() 後に _default_text_field が lang に基づいて設定される。"""
        saved = _make_saved_index(str(tmp_path), lang="ja")

        with SearchEngine.open(saved) as engine:
            assert engine._default_text_field == "text_ja"

    def test_default_text_field_after_open_en(self, tmp_path):
        """open() 後に _default_text_field が lang に基づいて設定される。"""
        saved = _make_saved_index(str(tmp_path), lang="en")

        with SearchEngine.open(saved) as engine:
            assert engine._default_text_field == "text_en"


# ---------------------------------------------------------------------------
# 3. open(path, embedding=...) — Embedding 指定
# ---------------------------------------------------------------------------

class TestOpenWithEmbedding:
    def test_open_with_embedding_false_sets_none(self, tmp_path):
        """open(embedding=False) では embedding=None になる。"""
        saved = _make_saved_index(str(tmp_path), lang="ja")

        with SearchEngine.open(saved, embedding=False) as engine:
            assert engine.embedding is None

    def test_open_with_embedding_none_sets_none(self, tmp_path):
        """open(embedding=None) では embedding=None になる。"""
        saved = _make_saved_index(str(tmp_path), lang="ja")

        with SearchEngine.open(saved, embedding=None) as engine:
            assert engine.embedding is None

    def test_open_without_embedding_disables_semantic_search(self, tmp_path):
        """open() で embedding を指定しない場合 search_semantic は使えない。"""
        from nlp4j_local_search.errors import InvalidDocumentError

        saved = _make_saved_index(str(tmp_path), lang="ja")

        with SearchEngine.open(saved) as engine:
            with pytest.raises(InvalidDocumentError):
                engine.search_semantic("東京")

    def test_open_with_embedding_provider(self, tmp_path):
        """open(embedding=provider) で EmbeddingProvider を渡すと、
        engine.embedding がそのインスタンスに設定され、
        search_semantic() が正しく動作する。(kaiwa20261001-2217.md)
        """
        from nlp4j_local_search.errors import InvalidDocumentError

        provider = _FakeEmbeddingProvider3D()

        saved = _make_saved_index(
            str(tmp_path),
            lang="ja",
            vector_dimension=3,
            docs=[
                {
                    "id": "1",
                    "text_ja": "東京の観光スポット",
                    "vector": [1.0, 0.0, 0.0],
                },
                {
                    "id": "2",
                    "text_ja": "京都の古い街並み",
                    "vector": [0.0, 1.0, 0.0],
                },
            ],
        )

        with SearchEngine.open(saved, embedding=provider) as engine:
            # embedding インスタンスがそのまま保持されている
            assert engine.embedding is provider

            # search_semantic が動作する（クエリ「東京」→ [1.0,0.0,0.0] に近い doc "1" が返る）
            results = engine.search_semantic("東京")

            assert len(results) >= 1
            assert results[0].id == "1"


# ---------------------------------------------------------------------------
# 4. __init__() でも time_zone が保持される
# ---------------------------------------------------------------------------

class TestInitTimeZone:
    def test_init_with_time_zone_stores_attribute(self):
        """__init__ で time_zone を指定するとインスタンス属性に保持される。"""
        with SearchEngine("ja", time_zone="Asia/Tokyo") as engine:
            assert engine.time_zone == "Asia/Tokyo"

    def test_init_without_time_zone_attribute_exists(self):
        """time_zone 未指定でも time_zone 属性が存在する（None または文字列）。"""
        with SearchEngine("ja") as engine:
            assert hasattr(engine, "time_zone")
            # None または JVM デフォルトのゾーン文字列が入る
            assert engine.time_zone is None or isinstance(engine.time_zone, str)

    def test_init_sets_lang_from_config(self):
        """__init__ 後に lang が getConfig() 経由で正しく設定される。"""
        with SearchEngine("en") as engine:
            assert engine.lang == "en"

    def test_init_sets_auto_analyze_from_config(self):
        """__init__ 後に auto_analyze が getConfig() 経由で正しく設定される。"""
        with SearchEngine("ja", auto_analyze=True) as engine:
            assert engine.auto_analyze is True


# ---------------------------------------------------------------------------
# 5. エラーケース
# ---------------------------------------------------------------------------

class TestOpenErrors:
    def test_open_nonexistent_path_raises(self, tmp_path):
        """存在しないパスを渡すと JavaSearchError が送出される。"""
        bad_path = str(tmp_path / "does_not_exist")

        with pytest.raises(JavaSearchError):
            SearchEngine.open(bad_path)

    def test_open_context_manager(self, tmp_path):
        """open() は with ステートメントで使用できる。"""
        saved = _make_saved_index(str(tmp_path), lang="ja")

        with SearchEngine.open(saved) as engine:
            assert not engine._closed

        assert engine._closed
