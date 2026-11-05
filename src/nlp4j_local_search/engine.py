# SearchEngine クラス
import json
from collections.abc import Mapping, Sequence
from os import PathLike
from typing import TYPE_CHECKING, Any, Iterable, Optional, Union

from jpype import JArray, JFloat

from .analytics import AnalyticsQuery, AnalyticsResult
from .date_histogram import DateHistogramBucket
from .errors import InvalidDocumentError, JavaSearchError
from .field_info import FieldInfo, VectorFieldConfig, _normalize_field_type
from .field_summary import FieldsSummary
from .jvm import ensure_jvm
from .result import QueryValidationResult, SearchResult
from .view import ViewBucket, ViewField, ViewResult

if TYPE_CHECKING:
    from .embedding import EmbeddingProvider
    from .data import DataPipeline
    from .file_indexer import IndexFileResult, IndexDirectoryResult

# フィールド絞り込み用の型エイリアス
# 登録フィールド値: str または list[str]
KeywordValue = Union[str, "list[str]"]
DocumentFields = Mapping[str, KeywordValue]

# 検索時フィルター値は単一値のみ
FilterMap = Mapping[str, str]

# aggregate_json / search_json / search_response_json の引数型
JsonRequest = Union[str, Mapping[str, Any]]

# add() の fields に使用できない予約済みフィールド名
_RESERVED_FIELDS = frozenset({
    "id",
    "body",
    "text",
    "text_ja",
    "text_en",
    "vector",
    "data",
})


# ---------------------------------------------------------------------------
# JSON 変換ヘルパー
# ---------------------------------------------------------------------------

def _to_json_text(value: JsonRequest, *, argument_name: str) -> str:
    """Mapping または JSON 文字列を JSON 文字列へ変換する。"""
    if isinstance(value, str):
        return value

    if isinstance(value, Mapping):
        try:
            return json.dumps(dict(value), ensure_ascii=False)
        except (TypeError, ValueError) as e:
            raise InvalidDocumentError(
                f"{argument_name} is not JSON serializable"
            ) from e

    raise InvalidDocumentError(
        f"{argument_name} must be a mapping or JSON string"
    )


def _parse_json_response(value: Any, *, operation_name: str) -> "dict[str, Any]":
    """Java から返された文字列を dict へパースする。"""
    try:
        parsed = json.loads(str(value))
    except (TypeError, ValueError) as e:
        raise JavaSearchError(
            f"{operation_name} returned invalid JSON"
        ) from e

    if not isinstance(parsed, dict):
        raise JavaSearchError(
            f"{operation_name} response must be a JSON object"
        )

    return parsed


def _to_java_string_map(values: Optional[FilterMap], *, argument_name: str):
    """Python の dict を Java の HashMap<String, String> へ変換する。

    None または空の場合は None を返す。
    """
    if not values:
        return None

    from java.util import HashMap  # noqa: PLC0415 (遅延インポート: JVM 起動後に呼ばれる)

    java_map = HashMap()
    for field_name, field_value in values.items():
        if not isinstance(field_name, str) or not field_name:
            raise InvalidDocumentError(
                f"{argument_name} field names must be non-empty strings"
            )
        if not isinstance(field_value, str):
            raise InvalidDocumentError(
                f"{argument_name}[{field_name!r}] must be a string"
            )
        java_map.put(field_name, field_value)

    return java_map


class SearchEngine:
    def __init__(
        self,
        lang: str = "ja",
        *,
        auto_analyze: bool = False,
        vector_dimension: Optional[int] = None,
        vector_fields: "Optional[dict[str, Union[VectorFieldConfig, dict]]]" = None,
        embedding: "Union[bool, EmbeddingProvider, None]" = False,
        time_zone: Optional[str] = None,
        index_dir: Optional[Union[str, PathLike[str]]] = None,
        classpath: Optional[Sequence[str]] = None,
        jvm_args: Optional[Sequence[str]] = None,
    ) -> None:
        """Create a local Lucene search engine.

        Args:
            lang:
                Language used for text indexing and search.

            auto_analyze:
                Enable NLP4J automatic text analysis when documents are added.
                When False (default), documents are indexed for search only
                and analysis fields such as ``word.noun`` and ``word.verb``
                are not generated.

                This option does not disable the Lucene Analyzer used for
                normal full-text indexing and search.

            vector_dimension:
                Legacy/default ``"vector"`` field dimension.
                Use *vector_fields* for named vector fields.

            vector_fields:
                Named vector field definitions.  Each key is the field name;
                the value is a :class:`~nlp4j_local_search.field_info.VectorFieldConfig`
                or a plain ``dict`` with ``dimension``, ``similarity`` (optional),
                and ``model`` (optional).

                Example::

                    SearchEngine(
                        lang="en",
                        vector_fields={
                            "vector3": VectorFieldConfig(dimension=3, similarity="cosine", model="demo-3d"),
                        },
                    )

            embedding:
                Embedding provider used to generate vectors for queries and documents.

                Accepted values:

                ``True``
                    Use the default provider (Multilingual-E5-large via
                    ``nlp4j-local-search-embedding``).  Requires the package to
                    be installed.

                ``False`` / ``None`` (default)
                    Embedding disabled.

                ``EmbeddingProvider`` instance
                    Use the supplied custom provider.

                When *embedding* is set, :meth:`add` automatically generates a
                vector for every text document and :meth:`search_semantic` becomes
                available.

            time_zone:
                Time zone string (e.g. ``"Asia/Tokyo"``) for date indexing and enrichment.

            index_dir:
                Directory path to load / store a persistent disk index.
                If specified, opens or creates an index at this path via ``loadIndexFrom()``.

            classpath:
                Custom classpath for JVM initialization.

            jvm_args:
                Additional JVM arguments passed to ``jpype.startJVM()``.

                .. warning::

                    JVM はプロセス中で **最初の1回しか起動できません**。
                    JVM が既に起動済みの場合、この引数は無視されます。
                    ヒープサイズ変更 (``"-Xmx8g"`` など) はプロセス内で
                    **最初** の ``SearchEngine()`` / ``SearchEngine.open()``
                    呼び出し時にのみ有効です。
        """
        # --- Resolve embedding provider ------------------------------------------
        if embedding is True:
            from .embedding import create_default_embedding  # noqa: PLC0415
            resolved_embedding = create_default_embedding()
        elif embedding is False or embedding is None:
            resolved_embedding = None
        else:
            resolved_embedding = embedding  # EmbeddingProvider instance

        # Resolve vector_dimension from embedding if provided
        if resolved_embedding is not None:
            if vector_dimension is None and not vector_fields:
                # 後方互換: embedding のみ指定した場合はデフォルト "vector" フィールドへ反映
                vector_dimension = resolved_embedding.dimension
            elif vector_dimension is not None and vector_dimension != resolved_embedding.dimension:
                raise ValueError(
                    "vector_dimension does not match embedding.dimension"
                )
            # vector_fields が指定されている場合は vector_dimension を触らない

        # vector_dimension と vector_fields["vector"] の競合チェック（Java処理前に実施）
        if (
            vector_dimension is not None
            and vector_fields
            and "vector" in vector_fields
        ):
            cfg_v = vector_fields["vector"]
            dim_v = cfg_v.dimension if isinstance(cfg_v, VectorFieldConfig) else cfg_v["dimension"]
            if dim_v != vector_dimension:
                raise ValueError(
                    "vector_dimension conflicts with vector_fields['vector'].dimension"
                )

        ensure_jvm(classpath=classpath, jvm_args=jvm_args)

        try:
            from nlp4j.lucene import LocalSearch
            from java.nio.file import Paths  # noqa: PLC0415

            builder = LocalSearch.builder(lang)
            builder = builder.autoAnalyze(bool(auto_analyze))

            if time_zone is not None:
                builder = builder.timeZone(str(time_zone))

            if index_dir is not None:
                builder = builder.loadIndexFrom(Paths.get(str(index_dir)))

            if vector_dimension is not None:
                builder = builder.vectorDimension(int(vector_dimension))

            # Named vector fields
            if vector_fields:
                # nlp4j 1.8+ は nlp4j.lucene.VectorSimilarity を提供する。
                # 旧 JAR との後方互換のため org.apache.lucene.index.VectorSimilarityFunction も試みる。
                try:
                    from nlp4j.lucene import VectorSimilarity as _VS  # noqa: PLC0415
                    _similarity_map = {
                        "cosine": _VS.COSINE,
                        "dot_product": _VS.DOT_PRODUCT,
                        "euclidean": _VS.EUCLIDEAN,
                        "maximum_inner_product": _VS.MAXIMUM_INNER_PRODUCT,
                    }
                except ImportError:
                    from org.apache.lucene.index import VectorSimilarityFunction as _VS  # noqa: PLC0415
                    _similarity_map = {
                        "cosine": _VS.COSINE,
                        "dot_product": _VS.DOT_PRODUCT,
                        "euclidean": _VS.EUCLIDEAN,
                        "maximum_inner_product": _VS.MAXIMUM_INNER_PRODUCT,
                    }

                for field_name, cfg in vector_fields.items():
                    if isinstance(cfg, dict):
                        # VectorFieldConfig.__post_init__ で dimension/similarity を検証
                        cfg = VectorFieldConfig(
                            dimension=cfg["dimension"],
                            similarity=cfg.get("similarity", "cosine"),
                            model=cfg.get("model"),
                        )
                    # similarity は VectorFieldConfig.__post_init__ で検証済み
                    java_sim = _similarity_map[cfg.similarity.lower()]
                    builder = builder.vectorField(
                        field_name,
                        int(cfg.dimension),
                        java_sim,
                        str(cfg.model) if cfg.model is not None else None,
                    )

            self._initialize_from_java(builder.build(), embedding=resolved_embedding)

        except ValueError:
            raise
        except Exception as e:
            raise JavaSearchError(f"Failed to create LocalSearch(lang={lang})") from e

    @classmethod
    def open(
        cls,
        path: Union[str, PathLike[str]],
        *,
        embedding: "Union[bool, EmbeddingProvider, None]" = False,
        classpath: Optional[Sequence[str]] = None,
        jvm_args: Optional[Sequence[str]] = None,
    ) -> "SearchEngine":
        """保存済みの LocalSearch インデックスを開く。

        :meth:`save_index_to` で保存されたディレクトリから ``local-search.json`` を読み込み、
        ``language`` / ``autoAnalyze`` / ``timeZone`` などの設定を自動的に復元する。
        ``lang`` の指定は不要。

        例::

            # 保存
            engine = SearchEngine(lang="ja", auto_analyze=False, time_zone="Asia/Tokyo")
            engine.add("1", "東京の観光スポット")
            engine.commit()
            engine.save_index_to("./my-index")

            # 別プロセスで復元（lang 不要）
            engine = SearchEngine.open("./my-index")
            print(engine.lang)        # "ja"
            print(engine.time_zone)   # "Asia/Tokyo"
            results = engine.search("東京")

            # Embedding を指定して復元
            engine = SearchEngine.open("./my-index", embedding=True)
            engine.search_semantic("東京の古い街")

        Args:
            path:      :meth:`save_index_to` で保存したディレクトリのパス。
            embedding: Embedding プロバイダー（:class:`__init__` の *embedding* と同じ）。
            classpath: カスタム JVM クラスパス。
            jvm_args:  追加 JVM 引数。

        Returns:
            復元された :class:`SearchEngine` インスタンス。

        Raises:
            :class:`~nlp4j_local_search.errors.JavaSearchError`:
                インデックスのオープンに失敗したとき。
        """
        # --- Resolve embedding provider ------------------------------------------
        if embedding is True:
            from .embedding import create_default_embedding  # noqa: PLC0415
            resolved_embedding = create_default_embedding()
        elif embedding is False or embedding is None:
            resolved_embedding = None
        else:
            resolved_embedding = embedding  # EmbeddingProvider instance

        ensure_jvm(classpath=classpath, jvm_args=jvm_args)

        try:
            from java.nio.file import Paths  # noqa: PLC0415
            from nlp4j.lucene import LocalSearch  # noqa: PLC0415

            java_search = LocalSearch.open(Paths.get(str(path)))

            engine = cls.__new__(cls)
            engine._initialize_from_java(java_search, embedding=resolved_embedding)
            return engine

        except Exception as e:
            raise JavaSearchError(
                f"Failed to open LocalSearch index: {path}"
            ) from e

    def _initialize_from_java(
        self,
        java_search,
        *,
        embedding: "Optional[EmbeddingProvider]" = None,
    ) -> None:
        """Java LocalSearch インスタンスから Python オブジェクトの状態を初期化する。

        ``__init__()`` と :meth:`open` の両方から呼ばれる共通初期化処理。
        """
        self._java = java_search

        config = java_search.getConfig()

        self.lang = str(config.getLanguage())
        self.auto_analyze = bool(config.isAutoAnalyze())

        zone_id = config.getZoneId()
        self.time_zone: Optional[str] = str(zone_id.getId()) if zone_id is not None else None

        if self.lang == "ja":
            self._default_text_field = "text_ja"
        elif self.lang == "en":
            self._default_text_field = "text_en"
        else:
            self._default_text_field = "text"

        self.vector_dimension = int(java_search.getVectorDimension())
        self.embedding: "Optional[EmbeddingProvider]" = embedding
        self._analytics = None
        self._closed = False

    def add(
        self,
        id_or_doc: Union[str, "dict[str, Any]"],
        body: Optional[Union[str, Sequence[float]]] = None,
        *,
        fields: Optional[FilterMap] = None,
    ) -> None:
        """ドキュメントをインデックスへ追加する。

        テキスト検索:
            add("1", "本文テキスト")
            add("1", "本文テキスト", fields={"category": "city"})

        ベクトル検索:
            add("1", [1.0, 0.0])
            add("1", [1.0, 0.0], fields={"category": "tech"})

        dict 登録 (add_json へ委譲):
            add({"id": "1", "body": "...", "category": "city"})
        """
        self._ensure_open()

        try:
            if isinstance(id_or_doc, dict):
                if fields:
                    raise InvalidDocumentError(
                        "fields cannot be used when id_or_doc is already a dict"
                    )
                self.add_json(id_or_doc)
                return

            if body is None:
                raise InvalidDocumentError("body is required when id is specified")

            # fields の予約語チェック
            if fields:
                conflicts = _RESERVED_FIELDS.intersection(fields.keys())
                if conflicts:
                    raise InvalidDocumentError(
                        f"reserved field names cannot be used: {sorted(conflicts)}"
                    )
                # VECTOR フィールドを fields= で渡してはいけない
                for name in fields:
                    if self.field_kind(name) == "VECTOR":
                        raise InvalidDocumentError(
                            f"{name!r} is a vector field and cannot be passed via fields="
                        )

            # ベクトル文書
            if isinstance(body, Sequence) and not isinstance(body, (str, bytes)):
                if self.vector_dimension <= 0:
                    raise InvalidDocumentError(
                        "vector_dimension must be specified in __init__ to add vectors"
                    )
                vector_values = [float(v) for v in body]
                if len(vector_values) != self.vector_dimension:
                    raise InvalidDocumentError(
                        f"Vector dimension mismatch: expected {self.vector_dimension}, "
                        f"got {len(vector_values)}"
                    )
                # JPype のオーバーロード解決を安定させるため float[] を明示生成
                vector_array = JArray(JFloat)(vector_values)
                java_fields = _to_java_string_map(fields, argument_name="fields")

                if java_fields is None:
                    self._java.add(str(id_or_doc), vector_array)
                else:
                    self._java.add(str(id_or_doc), vector_array, java_fields)

            # テキスト文書
            else:
                text = str(body)

                if self.embedding is not None:
                    # 自動 Embedding: text → vector を生成して text と一緒に登録
                    vectors = self.embedding.embed_documents([text])
                    if len(vectors) != 1:
                        raise InvalidDocumentError(
                            "embedding provider must return exactly one vector"
                        )
                    vector = vectors[0]
                    if len(vector) != self.embedding.dimension:
                        raise InvalidDocumentError(
                            "embedding provider returned an invalid vector dimension"
                        )
                    # add_json 経由で text + vector + 任意フィールドをひとつの文書として登録
                    document: "dict[str, Any]" = {
                        "id": str(id_or_doc),
                        self._default_text_field: text,
                        "vector": list(vector),
                    }
                    if fields:
                        document.update(dict(fields))
                    self.add_json(document)

                elif fields:
                    # add_json 経由で追加フィールドをまとめて登録する
                    document = {
                        "id": str(id_or_doc),
                        self._default_text_field: text,
                        **dict(fields),
                    }
                    self.add_json(document)
                else:
                    self._java.add(str(id_or_doc), text)

        except InvalidDocumentError:
            raise
        except Exception as e:
            raise JavaSearchError("Failed to add document") from e

    def add_json(self, doc: Union[str, "dict[str, Any]"]) -> None:
        """JSON ドキュメントをインデックスへ追加する。

        タグなど複数値（JSON配列）を持つ MultiValued フィールドも使用できる。

        例:
            add_json({"id": "1", "body": "...", "tags": ["city", "Japan"]})
        """
        self._ensure_open()

        if isinstance(doc, dict):
            json_text = json.dumps(doc, ensure_ascii=False)
        elif isinstance(doc, str):
            json_text = doc
        else:
            raise InvalidDocumentError("doc must be dict or JSON string")

        try:
            self._java.addJson(json_text)
        except Exception as e:
            raise JavaSearchError(f"Failed to add JSON document: {e}") from e

    def add_all(self, docs: Iterable["dict[str, Any]"]) -> None:
        for doc in docs:
            self.add_json(doc)

    def delete(self, id: str) -> None:
        """ドキュメントを ID で削除する。

        削除はインデックスに即座に反映されますが、 :meth:`commit` を呼び出すまで
        検索結果には反映されません。

        例::

            engine.delete("1")
            engine.commit()

        Args:
            id: 削除するドキュメントの ID。

        Raises:
            :class:`~nlp4j_local_search.errors.InvalidDocumentError`:
                *id* が空文字列のとき。
            :class:`~nlp4j_local_search.errors.JavaSearchError`:
                Java 層でエラーが発生したとき。
        """
        self._ensure_open()

        if not isinstance(id, str) or not id:
            raise InvalidDocumentError("id must be a non-empty string")

        try:
            self._java.delete(str(id))
        except Exception as e:
            raise JavaSearchError(f"Failed to delete document: {id!r}") from e

    def commit(self) -> None:
        self._ensure_open()

        try:
            self._java.commit()
        except Exception as e:
            raise JavaSearchError("Failed to commit index") from e

    def search(
        self,
        query: str,
        limit: int = 10,
        *,
        filters: Optional[FilterMap] = None,
    ) -> "list[SearchResult]":
        """Lucene Query Syntax でインデックスを検索する。

        Java の ``search(query, limit)`` を呼び出す。
        Lucene のクエリ構文をそのまま使用できる正式 API。

        デフォルト検索対象::

            "ja" エンジン → text_ja, text, body
            "en" エンジン → text_en, text, body
            その他          → text, body

        クエリ例::

            # bare term（デフォルトフィールドで検索）
            engine.search("京都")
            engine.search("Kyoto")

            # フィールド指定
            engine.search("text_en:Kyoto")
            engine.search("text_ja:京都")

            # AND / OR / NOT
            engine.search("text_en:Kyoto AND text_en:historic")
            engine.search("text_en:Kyoto OR text_en:Tokyo")
            engine.search("category:city AND NOT country:Japan")

            # keyword フィールド完全一致
            engine.search("category:city")
            engine.search("category:city AND country:Japan")

            # ワイルドカード
            engine.search("text_en:Kyo*")

            # フレーズ検索
            engine.search('text_en:"historic city"')

            # 数値レンジ (スキーマに integer/double フィールドが必要)
            engine.search("year_i:[2025 TO 2026]")

            # 構造化フィルターで非スコアリング絞り込み
            engine.search("Kyoto", filters={"category": "company"})

        ベクトル検索は :meth:`search_vector` を使用してください。

        Args:
            query:    Lucene クエリ文字列。
            limit:    返す件数の上限（1 以上）。
            filters:  keyword フィールドの非スコアリング絞り込み条件（省略可）。

        Returns:
            :class:`~nlp4j_local_search.result.SearchResult` のリスト。

        Raises:
            :class:`~nlp4j_local_search.errors.InvalidDocumentError`:
                *limit* が 1 未満のとき。
            :class:`~nlp4j_local_search.errors.JavaSearchError`:
                Java 層でエラーが発生したとき。
        """
        self._ensure_open()

        if not isinstance(query, str):
            raise InvalidDocumentError("query must be a string")

        if limit < 1:
            raise InvalidDocumentError("limit must be greater than 0")

        if not query.strip():
            raise InvalidDocumentError(
                "query must be a non-empty Lucene query string"
            )

        try:
            java_filters = _to_java_string_map(filters, argument_name="filters")

            if java_filters is None:
                java_results = self._java.search(query, int(limit))
            else:
                java_results = self._java.search(query, int(limit), java_filters)

            return [SearchResult.from_java(r) for r in java_results]

        except InvalidDocumentError:
            raise
        except Exception as e:
            raise JavaSearchError("Failed to search") from e

    def field_info(self, field: str) -> "Optional[FieldInfo]":
        """フィールドのスキーマ情報を返す。存在しないフィールドでは None。

        例::

            info = engine.field_info("vector3")
            print(info.type)       # VECTOR
            print(info.dimension)  # 3
            print(info.model)      # demo-3d

            info = engine.field_info("category_s")
            print(info.type)       # KEYWORD

            engine.field_info("unknown")  # None

        Args:
            field: フィールド名。

        Returns:
            :class:`~nlp4j_local_search.field_info.FieldInfo`、または ``None``。

        Raises:
            :class:`~nlp4j_local_search.errors.InvalidDocumentError`:
                *field* が空文字列のとき。
            :class:`~nlp4j_local_search.errors.JavaSearchError`:
                Java 層でエラーが発生したとき。
        """
        self._ensure_open()

        if not isinstance(field, str) or not field.strip():
            raise InvalidDocumentError("field must be a non-empty string")

        try:
            java_info = self._java.getFieldInfo(field)

            if java_info is None:
                return None

            # FieldTypeDef から直接取得（Java API: kind(), is_stored(), get_dimension() 等）
            raw_kind = str(java_info.kind().name())
            normalized_type = _normalize_field_type(raw_kind)

            dimension: Optional[int] = None
            similarity: Optional[str] = None
            model: Optional[str] = None

            if normalized_type == "VECTOR":
                dimension = int(java_info.get_dimension())

                # JAR 1.8+: vectorSimilarity() / 旧 JAR: vectorSimilarityFunction()
                _vsf = getattr(java_info, "vectorSimilarity", None) \
                    or getattr(java_info, "vectorSimilarityFunction", None)
                if _vsf is not None:
                    java_similarity = _vsf()
                    if java_similarity is not None:
                        similarity = str(java_similarity.name()).lower()

                java_model = java_info.get_model()
                if java_model is not None:
                    model = str(java_model)

            return FieldInfo(
                name=field,
                type=normalized_type,
                stored=bool(java_info.is_stored()),
                aggregatable=bool(java_info.is_aggregatable()),
                sortable=bool(java_info.is_sortable()),
                range=bool(java_info.is_range()),
                multi_valued=bool(java_info.is_multiValued()),
                dimension=dimension,
                similarity=similarity,
                model=model,
            )

        except InvalidDocumentError:
            raise
        except Exception as e:
            raise JavaSearchError(f"Failed to get field info: {field}") from e

    def search_vector(
        self,
        vector: Sequence[float],
        limit: int = 10,
        *,
        field: str = "vector",
        filter_query: Optional[str] = None,
        filters: Optional[FilterMap] = None,
    ) -> "list[SearchResult]":
        """ベクトル検索を実行する。

        クエリベクトルとのベクトル類似度が高い順に結果を返す。

        例::

            # デフォルト "vector" フィールド（後方互換）
            engine.search_vector([0.9, 0.1], limit=10)

            # 任意名フィールドを指定
            engine.search_vector([1.0, 0.0, 0.0], field="vector3", limit=10)

            # Lucene クエリフィルターで絞り込み
            engine.search_vector(
                [1.0, 0.0, 0.0],
                field="vector3",
                limit=10,
                filter_query='category_s:"vehicle"',
            )

            # keyword フィールドで絞り込み（後方互換）
            engine.search_vector([0.9, 0.1], limit=10, filters={"category": "tech"})

        Args:
            vector:       クエリベクトル（float のシーケンス）。
            limit:        返す件数の上限（1 以上）。
            field:        検索対象ベクトルフィールド名（デフォルト: ``"vector"``）。
            filter_query: Lucene クエリによる絞り込み（省略可）。
            filters:      keyword フィールドの絞り込み条件（後方互換、省略可）。

        Returns:
            :class:`~nlp4j_local_search.result.SearchResult` のリスト。

        Raises:
            :class:`~nlp4j_local_search.errors.InvalidDocumentError`:
                フィールド未定義・次元数不一致・*limit* < 1 のとき。
            :class:`~nlp4j_local_search.errors.JavaSearchError`:
                Java 層でエラーが発生したとき。
        """
        self._ensure_open()

        if isinstance(vector, (str, bytes)):
            raise InvalidDocumentError(
                "vector must be a sequence of numbers, not str or bytes"
            )

        if limit < 1:
            raise InvalidDocumentError("limit must be greater than 0")

        if filter_query is not None and filters:
            raise InvalidDocumentError(
                "filter_query and filters cannot be used together"
            )

        # フィールド単位の dimension validation
        info = self.field_info(field)
        if info is None:
            # 後方互換: vectorDimension= で定義したデフォルト "vector" フィールドは
            # getFieldInfo() が None を返す場合がある。self.vector_dimension でフォールバック。
            if field == "vector" and self.vector_dimension > 0:
                expected_dim: Optional[int] = self.vector_dimension
            else:
                raise InvalidDocumentError(
                    f"Vector field {field!r} is not defined in the schema"
                )
        else:
            if info.type != "VECTOR":
                raise InvalidDocumentError(
                    f"Field {field!r} is not a VECTOR field (type={info.type!r})"
                )
            expected_dim = info.dimension

        try:
            try:
                vector_values = [float(v) for v in vector]
            except (TypeError, ValueError) as e:
                raise InvalidDocumentError(
                    "vector must contain only numeric values"
                ) from e
            if expected_dim is not None and len(vector_values) != expected_dim:
                raise InvalidDocumentError(
                    f"Vector dimension mismatch for field {field!r}: "
                    f"expected {expected_dim}, got {len(vector_values)}"
                )
            vector_array = JArray(JFloat)(vector_values)

            # filter_query (Lucene文字列) を優先
            if filter_query is not None:
                java_results = self._java.searchVector(
                    field,
                    vector_array,
                    int(limit),
                    str(filter_query),
                )
            elif filters:
                # filters (dict) は Java の searchVector(float[], int, Map) overload を使う。
                # このoverloadは legacy "vector" フィールド向けのみ存在する。
                if field != "vector":
                    raise InvalidDocumentError(
                        "filters= is supported only for the legacy 'vector' field; "
                        "use filter_query= for named vector fields"
                    )
                java_filters = _to_java_string_map(filters, argument_name="filters")
                java_results = self._java.searchVector(
                    vector_array,
                    int(limit),
                    java_filters,
                )
            else:
                java_results = self._java.searchVector(
                    field,
                    vector_array,
                    int(limit),
                )

            return [SearchResult.from_java(r) for r in java_results]

        except InvalidDocumentError:
            raise
        except Exception as e:
            raise JavaSearchError("Failed to search vectors") from e

    def search_vector_by_text(
        self,
        text: str,
        limit: int = 10,
        *,
        field: str = "vector",
        filter_query: Optional[str] = None,
    ) -> "list[SearchResult]":
        """テキストをEmbeddingでベクトル化し、ベクトル検索を実行する。

        :attr:`embedding` が設定されている必要があります。

        例::

            results = engine.search_vector_by_text(
                "ヒューズの交換",
                field="vector1024",
                limit=10,
                filter_query='maker_s:"ニッサン"',
            )

        Args:
            text:         クエリテキスト。
            limit:        返す件数の上限（1 以上）。
            field:        検索対象ベクトルフィールド名（デフォルト: ``"vector"``）。
            filter_query: Lucene クエリによる絞り込み（省略可）。

        Returns:
            :class:`~nlp4j_local_search.result.SearchResult` のリスト。

        Raises:
            :class:`~nlp4j_local_search.errors.InvalidDocumentError`:
                *embedding* 未設定・*text* が空のとき。
            :class:`~nlp4j_local_search.errors.JavaSearchError`:
                Java 層でエラーが発生したとき。
        """
        self._ensure_open()

        if self.embedding is None:
            raise InvalidDocumentError(
                "embedding must be configured to use search_vector_by_text()"
            )

        if not isinstance(text, str) or not text.strip():
            raise InvalidDocumentError("text must be a non-empty string")

        # Embedding前にフィールド・次元の事前検査（高コストな埋め込み前に失敗させる）
        info = self.field_info(field)
        if info is None:
            if not (field == "vector" and self.vector_dimension > 0):
                raise InvalidDocumentError(
                    f"Vector field {field!r} is not defined in the schema"
                )
        else:
            if info.type != "VECTOR":
                raise InvalidDocumentError(
                    f"Field {field!r} is not a VECTOR field (type={info.type!r})"
                )
            if info.dimension is not None and info.dimension != self.embedding.dimension:
                raise InvalidDocumentError(
                    f"Embedding dimension ({self.embedding.dimension}) does not match "
                    f"VECTOR field {field!r} dimension ({info.dimension})"
                )

        vector = self.embedding.embed_query(text)

        return self.search_vector(
            vector,
            limit,
            field=field,
            filter_query=filter_query,
        )

    def search_semantic(
        self,
        query: str,
        limit: int = 10,
        *,
        filter_query: Optional[str] = None,
    ) -> "list[SearchResult]":
        """セマンティック（ベクトル）検索を実行する。

        クエリテキストを Embedding でベクトル化し、デフォルト ``"vector"`` フィールドを検索する。

        :meth:`add` で登録したテキストが自動的にベクトル化されるため、
        ``SearchEngine(embedding=True)`` または ``SearchEngine(embedding=provider)``
        を使用している場合にのみ利用できます。

        例::

            engine = SearchEngine(lang="ja", embedding=True)

            engine.add("1", "京都は日本の古都です")
            engine.add("2", "東京は日本最大の都市です")
            engine.commit()

            results = engine.search_semantic("日本の古い都")

            # Lucene フィルターと組み合わせ
            results = engine.search_semantic(
                "日本の古い都",
                filter_query='category_s:"city"',
            )

        Args:
            query:        自然言語クエリテキスト。
            limit:        返す件数の上限（1 以上）。
            filter_query: Lucene クエリによる絞り込み（省略可）。

        Returns:
            :class:`~nlp4j_local_search.result.SearchResult` のリスト。

        Raises:
            :class:`~nlp4j_local_search.errors.InvalidDocumentError`:
                *embedding* が未設定のとき、または *query* が空のとき。
            :class:`~nlp4j_local_search.errors.JavaSearchError`:
                Java 層でエラーが発生したとき。
        """
        self._ensure_open()

        if self.embedding is None:
            raise InvalidDocumentError(
                "Semantic search is not enabled. "
                "Create SearchEngine with embedding=True "
                "or provide an EmbeddingProvider."
            )

        return self.search_vector_by_text(
            query,
            limit,
            field="vector",
            filter_query=filter_query,
        )

    def search_json(
        self,
        request: JsonRequest,
    ) -> "list[SearchResult]":
        """OpenSearch Query DSL を直接指定して検索し、SearchResult のリストを返す。

        例:
            results = engine.search_json({
                "size": 10,
                "query": {
                    "bool": {
                        "filter": [
                            {"term": {"tags": "Japan"}},
                            {"term": {"tags": "city"}},
                        ]
                    }
                },
            })
        """
        self._ensure_open()

        request_text = _to_json_text(request, argument_name="request")

        try:
            java_results = self._java.searchJson(request_text)
            return [SearchResult.from_java(r) for r in java_results]
        except Exception as e:
            raise JavaSearchError("Failed to execute JSON search") from e

    def search_response_json(
        self,
        request: JsonRequest,
    ) -> "dict[str, Any]":
        """OpenSearch Query DSL を直接指定して検索し、OpenSearch 形式の dict を返す。

        hits / aggregations / total など完全なレスポンスが得られます。
        同一フィールドへの複数値 AND 条件にも使用できます。

        例:
            response = engine.search_response_json({
                "size": 10,
                "query": {
                    "bool": {
                        "filter": [
                            {"term": {"tags": "Japan"}},
                            {"term": {"tags": "city"}},
                        ]
                    }
                },
            })
            total = response["hits"]["total"]["value"]
            for hit in response["hits"]["hits"]:
                print(hit["_source"]["id"])
        """
        self._ensure_open()

        request_text = _to_json_text(request, argument_name="request")

        try:
            response_text = self._java.searchResponseJson(request_text)
            return _parse_json_response(response_text, operation_name="searchResponseJson")
        except JavaSearchError:
            raise
        except Exception as e:
            raise JavaSearchError("Failed to execute JSON search response") from e

    def aggregate_json(
        self,
        request: JsonRequest,
    ) -> "dict[str, Any]":
        """Java の aggregateJson() を直接呼び出す低レベル API。

        レスポンスは OpenSearch aggregation 形式の dict です。

        例:
            response = engine.aggregate_json({
                "name": "tags",
                "field": "tags",
                "size": 10,
                "query": "Kyoto",
            })
            for bucket in response["aggregations"]["tags"]["buckets"]:
                print(bucket["key"], bucket["doc_count"])
        """
        self._ensure_open()

        request_text = _to_json_text(request, argument_name="request")

        try:
            response_text = self._java.aggregateJson(request_text)
            return _parse_json_response(response_text, operation_name="aggregateJson")
        except JavaSearchError:
            raise
        except Exception as e:
            raise JavaSearchError("Failed to aggregate") from e

    def aggregate(
        self,
        field: str,
        *,
        name: Optional[str] = None,
        size: int = 10,
        query: Optional[str] = None,
        filters: Optional[FilterMap] = None,
    ) -> "dict[str, Any]":
        """terms aggregation を実行する Python 向け高レベル API。

        戻り値は OpenSearch aggregation 形式の dict です。

        例:
            response = engine.aggregate("tags", size=10, query="Kyoto")
            for bucket in response["aggregations"]["tags"]["buckets"]:
                print(bucket["key"], bucket["doc_count"])

            # Lucene Query による絞り込み
            response = engine.aggregate(
                "category",
                query="text_en:Kyoto AND country:Japan",
            )

        Args:
            field:    集計対象のフィールド名。
            name:     集計名（省略時は field と同じ）。
            size:     返すバケット数の上限。
            query:    Lucene Query Syntax による事前絞り込みクエリ（省略可）。
                      keyword フィールドも含む任意の Lucene 式を指定できる。
                      例: "text_en:Kyoto AND country:Japan"
            filters:  フィールド絞り込み条件（省略可）。
        """
        if not isinstance(field, str) or not field:
            raise InvalidDocumentError("field must be a non-empty string")

        if size < 1:
            raise InvalidDocumentError("size must be greater than 0")

        request: "dict[str, Any]" = {
            "name": name or field,
            "field": field,
            "size": size,
        }

        if query is not None:
            request["query"] = query

        if filters:
            request["filters"] = dict(filters)

        return self.aggregate_json(request)

    def count(
        self,
        query: Optional[str] = None,
        *,
        filters: Optional[FilterMap] = None,
    ) -> int:
        """インデックス内の文書数を返す。

        引数なしで全件数を返す。クエリ指定で絞り込んだ件数を返す。

        例::

            engine.count()
            engine.count("category:company")
            engine.count("text_en:Kyoto", filters={"category": "company"})

        Args:
            query:    Lucene クエリ文字列（省略可）。
            filters:  keyword フィールドの非スコアリング絞り込み条件（省略可）。

        Returns:
            マッチした文書数（int）。

        Raises:
            :class:`~nlp4j_local_search.errors.JavaSearchError`:
                Java 層でエラーが発生したとき。
        """
        self._ensure_open()

        try:
            if query is None and not filters:
                return int(self._java.count())

            java_filters = _to_java_string_map(filters, argument_name="filters")

            if java_filters is None:
                return int(self._java.count(query))

            return int(self._java.count(query, java_filters))

        except InvalidDocumentError:
            raise
        except Exception as e:
            raise JavaSearchError("Failed to count") from e

    def validate_query(self, query: str) -> "QueryValidationResult":
        """Lucene クエリ文字列の構文を検証する。

        例::

            result = engine.validate_query("category:company AND text_en:Kyoto")
            if not result.valid:
                print(result.message)

        Args:
            query: 検証する Lucene クエリ文字列。

        Returns:
            :class:`QueryValidationResult` — valid=True なら構文 OK。

        Raises:
            :class:`~nlp4j_local_search.errors.JavaSearchError`:
                Java 層でエラーが発生したとき。
        """
        self._ensure_open()

        if not isinstance(query, str):
            raise InvalidDocumentError("query must be a string")

        try:
            java_result = self._java.validateQuery(query)
            valid = bool(java_result.isValid())
            msg = java_result.getMessage()
            return QueryValidationResult(
                valid=valid,
                message=None if valid else (str(msg) if msg is not None else None),
            )
        except InvalidDocumentError:
            raise
        except Exception as e:
            raise JavaSearchError("Failed to validate query") from e

    def default_search_fields(self) -> "list[str]":
        """bare query のデフォルト検索対象フィールド名一覧を返す。

        例:
            print(engine.default_search_fields())
            # ['text_ja', 'text', 'body']
        """
        self._ensure_open()

        try:
            return [str(f) for f in self._java.getDefaultSearchFields()]
        except Exception as e:
            raise JavaSearchError("Failed to get default search fields") from e

    def fields(self) -> "list[str]":
        """インデックスに登録されているすべてのフィールド名を返す。

        例:
            print(engine.fields())
            # ['id', 'body', 'word.noun', 'word.verb', 'category', ...]
        """
        self._ensure_open()

        try:
            java_fields = self._java.getFields()
            return [str(f) for f in java_fields]
        except Exception as e:
            raise JavaSearchError("Failed to get fields") from e

    def fields_with_values(self) -> "list[str]":
        """実際に値を持つフィールド名の一覧を返す。

        空のフィールドや、schema にのみ存在していて
        文書に値が登録されていないフィールドは含まれない。

        例:
            print(engine.fields_with_values())
            # ['id', 'body', 'data', 'category_s']
        """
        self._ensure_open()

        try:
            java_fields = self._java.getFieldsWithValues()
            return [str(f) for f in java_fields]
        except Exception as e:
            raise JavaSearchError(
                "Failed to get fields with values"
            ) from e

    def aggregatable_fields(self) -> "list[str]":
        """terms aggregation が可能なフィールド名の一覧を返す。

        例:
            print(engine.aggregatable_fields())
            # ['word.noun', 'word.verb', 'category', ...]
        """
        self._ensure_open()

        try:
            java_fields = self._java.getAggregatableFields()
            return [str(f) for f in java_fields]
        except Exception as e:
            raise JavaSearchError("Failed to get aggregatable fields") from e

    def vector_fields(self) -> "list[str]":
        """VECTORフィールド名の一覧を返す。

        例::

            print(engine.vector_fields())
            # ['vector384', 'vector1024']

        Returns:
            VECTOR フィールド名のリスト。

        Raises:
            :class:`~nlp4j_local_search.errors.JavaSearchError`:
                Java 層でエラーが発生したとき。
        """
        self._ensure_open()

        try:
            return [
                f for f in self.fields()
                if self.field_kind(f) == "VECTOR"
            ]
        except InvalidDocumentError:
            raise
        except Exception as e:
            raise JavaSearchError("Failed to get vector fields") from e

    def fields_summary(self) -> FieldsSummary:
        """実際に値を持つフィールドの概要情報を返す。

        Java ``LocalSearch.getFieldsSummary()`` のPythonラッパー。

        Coverage:
            aggregatable fieldについて、値を持つ文書の割合。

        Unique / Diversity:
            aggregatable KEYWORD fieldについてのみ取得する。

        Example:
            stored valueが利用可能な場合に取得する。

        Returns:
            FieldsSummary:
                全live documents数とフィールドごとの概要情報。

        Raises:
            JavaSearchError:
                Java側でフィールド情報の取得に失敗した場合。
        """
        self._ensure_open()

        try:
            java_summary = self._java.getFieldsSummary()
            return FieldsSummary.from_java(java_summary)

        except Exception as e:
            raise JavaSearchError(
                "Failed to get fields summary"
            ) from e

    def relative_rate_lucene(
        self,
        lucene_query: str,
        field: str,
        *,
        candidate_size: int = 1000,
    ) -> AnalyticsResult:
        """Lucene クエリで絞り込んだ文書集合について relativeRate を返す。

        keyword フィールド（maker, category など）も対象にできる。

        例:
            result = engine.relative_rate_lucene(
                "maker:Nissan",
                "part",
                candidate_size=1000,
            )
            for bucket in result.buckets:
                print(bucket.key, bucket.relative_rate)

        Args:
            lucene_query:   Lucene 構文クエリ（keyword フィールドも指定可）。
            field:          集計対象フィールド名。
            candidate_size: relativeRate 計算の候補数上限（表示件数ではなく計算対象の候補数）。
        """
        self._ensure_open()

        if not isinstance(lucene_query, str) or not lucene_query.strip():
            raise InvalidDocumentError("lucene_query must be a non-empty string")

        if not isinstance(field, str) or not field.strip():
            raise InvalidDocumentError("field must be a non-empty string")

        if candidate_size < 1:
            raise InvalidDocumentError("candidate_size must be greater than 0")

        try:
            analytics = self._get_analytics()
            java_result = analytics.relativeRateLucene(
                lucene_query,
                field,
                int(candidate_size),
            )
            return AnalyticsResult.from_java(java_result)

        except InvalidDocumentError:
            raise
        except Exception as e:
            raise JavaSearchError("Failed to execute relativeRateLucene") from e

    def field_kind(self, field: str) -> Optional[str]:
        """フィールド型を返す。存在しないフィールドでは None。

        例::

            engine.field_kind("date")
            # "DATE"

            engine.field_kind("category_s")
            # "KEYWORD"

            engine.field_kind("unknown")
            # None

        Args:
            field: フィールド名。

        Returns:
            フィールドの型名文字列（例: ``"DATE"``, ``"KEYWORD"``）、
            または存在しないフィールドの場合は ``None``。

        Raises:
            :class:`~nlp4j_local_search.errors.InvalidDocumentError`:
                *field* が空文字列のとき。
            :class:`~nlp4j_local_search.errors.JavaSearchError`:
                Java 層でエラーが発生したとき。
        """
        self._ensure_open()

        if not isinstance(field, str) or not field.strip():
            raise InvalidDocumentError(
                "field must be a non-empty string"
            )

        try:
            kind = self._java.getFieldKind(field)

            if kind is None:
                return None

            return _normalize_field_type(str(kind.name()))

        except Exception as e:
            raise JavaSearchError(
                f"Failed to get field kind: {field}"
            ) from e

    def _is_date_field(self, field: str) -> bool:
        """指定フィールドが DATE 型かどうかを返す。"""
        return self.field_kind(field) == "DATE"

    def _view_field(
        self,
        field: str,
        *,
        size: int,
        lucene_query: Optional[str],
        candidate_size: int,
    ) -> ViewField:
        """単一フィールドの集計を実行して ViewField を返す内部ヘルパー。

        lucene_query なし → aggregate() → count のみ
        lucene_query あり → relative_rate_lucene() → count / all_count / relative_rate
        """
        if lucene_query is None:
            response = self.aggregate(field, size=size)
            agg_name = field
            buckets_raw = (
                response
                .get("aggregations", {})
                .get(agg_name, {})
                .get("buckets", [])
            )
            return ViewField(
                field=field,
                buckets=[
                    ViewBucket(
                        key=b["key"],
                        count=int(b["doc_count"]),
                    )
                    for b in buckets_raw
                ],
            )
        else:
            analytics_result = self.relative_rate_lucene(
                lucene_query,
                field,
                candidate_size=candidate_size,
            )
            buckets = [
                ViewBucket(
                    key=b.key,
                    count=b.count,
                    all_count=b.all_count,
                    relative_rate=b.relative_rate,
                )
                for b in analytics_result.buckets[:size]
            ]
            return ViewField(
                field=field,
                buckets=buckets,
                count=analytics_result.count,
                total_count=analytics_result.total_count,
            )

    def date_histogram(
        self,
        field: str,
        interval: str,
        *,
        query: Optional[str] = None,
        filters: Optional[FilterMap] = None,
    ) -> "list[DateHistogramBucket]":
        """DATE フィールドのヒストグラム集計を実行する。

        min ～ max の連続した時間軸を 0件を含めて返す。

        例::

            buckets = engine.date_histogram("created_dt", "year")
            buckets = engine.date_histogram("created_dt", "year", query="Nissan")
            buckets = engine.date_histogram("created_dt", "year", filters={"brand_s": "Nissan"})
            buckets = engine.date_histogram("date", "year")

        Args:
            field:
                DATE フィールド名。
                ``*_dt`` フィールド、ISO8601 値により DATE と判定された
                ``date`` フィールド、または明示的に DATE と定義された
                フィールドを指定できる。
            interval: 集計間隔。``\"year\"`` / ``\"month\"`` / ``\"hour\"`` を指定。
            query:    Lucene クエリ文字列（省略可）。
            filters:  keyword フィールドの絞り込み条件（省略可）。

        Returns:
            :class:`~nlp4j_local_search.date_histogram.DateHistogramBucket` のリスト。

        Raises:
            :class:`~nlp4j_local_search.errors.InvalidDocumentError`:
                *field* / *interval* / *query* が不正なとき。
            :class:`~nlp4j_local_search.errors.JavaSearchError`:
                Java 層でエラーが発生したとき。
        """
        self._ensure_open()

        if not isinstance(field, str) or not field.strip():
            raise InvalidDocumentError("field must be a non-empty string")

        if not isinstance(interval, str) or not interval.strip():
            raise InvalidDocumentError("interval must be a non-empty string")

        if query is not None:
            if not isinstance(query, str) or not query.strip():
                raise InvalidDocumentError(
                    "query must be a non-empty string or None"
                )

        try:
            from nlp4j.lucene10 import DateHistogramInterval  # noqa: PLC0415

            normalized_interval = interval.strip().lower()
            if normalized_interval not in {"year", "month", "hour"}:
                raise InvalidDocumentError(
                    "interval must be one of: year, month, hour"
                )

            try:
                java_interval = DateHistogramInterval.valueOf(
                    normalized_interval.upper()
                )
            except Exception as e:
                raise InvalidDocumentError(
                    f"Unsupported date histogram interval: {interval!r}"
                ) from e

            java_filters = _to_java_string_map(filters, argument_name="filters")

            if java_filters is not None:
                java_buckets = self._java.dateHistogram(
                    field,
                    java_interval,
                    query,
                    java_filters,
                )
            elif query is not None:
                java_buckets = self._java.dateHistogram(
                    field,
                    java_interval,
                    query,
                )
            else:
                java_buckets = self._java.dateHistogram(
                    field,
                    java_interval,
                )

            return [
                DateHistogramBucket.from_java(bucket)
                for bucket in java_buckets
            ]

        except InvalidDocumentError:
            raise

        except Exception as e:
            raise JavaSearchError(
                f"Failed to execute date histogram: {e}"
            ) from e

    def view(
        self,
        field: Optional[str] = None,
        lucene_query: Optional[str] = None,
        *,
        size: Optional[int] = None,
        candidate_size: int = 1000,
        interval: Optional[str] = None,
    ) -> ViewResult:
        """インデックスのデータをひと目で概観するための inspection API。

        引数なし:
            engine.view()
            → aggregatable な全フィールドの count 上位3件。

        フィールド指定:
            engine.view("category")
            → category フィールドの count 上位10件（縦型テーブル）。

            engine.view("date")
            → DATE フィールドの場合は year をデフォルトとしてヒストグラム表示。

        Lucene クエリで絞り込み:
            engine.view("part", "maker:Nissan")
            → maker:Nissan 対象の part について relativeRate 上位10件。
            engine.view(lucene_query="maker:Nissan")
            → 全 aggregatable フィールドについて relativeRate 上位3件。

        size / candidate_size 指定:
            engine.view("part", "maker:Nissan", size=20, candidate_size=1000)
            → 最大1000候補で統計計算し、上位20件を表示。

        チェーン操作:
            engine.view("part", "maker:Nissan") \\
                .filter(min_relative_rate=1.5) \\
                .sort_by("relative_rate")

        戻り値は ViewResult。print() または repr() で整形表示される。
        Jupyter / Colab では式として評価するだけでも表示される。
        """
        self._ensure_open()

        # DATE field は interval 未指定なら year をデフォルトにする
        if (
            field is not None
            and interval is None
            and self._is_date_field(field)
        ):
            interval = "year"

        # DATE histogram モード
        if interval is not None:
            if field is None:
                raise InvalidDocumentError(
                    "field is required when interval is specified"
                )
            if size is not None:
                raise InvalidDocumentError(
                    "size is not supported for date histogram view"
                )

            date_buckets = self.date_histogram(
                field,
                interval,
                query=lucene_query,
            )

            item = ViewField(
                field=field,
                interval=interval,
                buckets=[
                    ViewBucket(
                        key=b.key,
                        count=b.doc_count,
                    )
                    for b in date_buckets
                ],
            )

            return ViewResult(
                fields=[item],
                lucene_query=lucene_query,
                single_field=True,
                sort_key="key",
            )

        if size is None:
            size = 3 if field is None else 10

        if size < 1:
            raise InvalidDocumentError("size must be greater than 0")

        if candidate_size < 1:
            raise InvalidDocumentError("candidate_size must be greater than 0")

        sort_key: str = "relative_rate" if lucene_query else "count"

        if field is not None:
            item = self._view_field(
                field,
                size=size,
                lucene_query=lucene_query,
                candidate_size=candidate_size,
            )
            return ViewResult(
                fields=[item],
                lucene_query=lucene_query,
                single_field=True,
                sort_key=sort_key,
            )

        # 全 aggregatable field を取得
        items: "list[ViewField]" = []
        for field_name in self.aggregatable_fields():
            item = self._view_field(
                field_name,
                size=size,
                lucene_query=lucene_query,
                candidate_size=candidate_size,
            )
            if item.buckets:
                items.append(item)

        return ViewResult(
            fields=items,
            lucene_query=lucene_query,
            sort_key=sort_key,
        )

    def relative_rate(
        self,
        query_field: str,
        query_value: str,
        field: str,
        *,
        candidate_size: int = 100,
        size: Optional[int] = None,
    ) -> AnalyticsResult:
        """フィールド値で絞り込んだ文書集合について、特徴的な語のrelativeRateを返す。

        例:
            result = engine.relative_rate(
                query_field="word.noun",
                query_value="ニッサン",
                field="word.noun",
                candidate_size=100,
            )
            for bucket in result.buckets:
                print(bucket.key, bucket.relative_rate)

        Args:
            query_field:    絞り込みに使うフィールド名（例: "maker"）。
            query_value:    絞り込み値（スペースや ":" などの特殊文字も安全に扱える）。
            field:          集計対象フィールド名。
            candidate_size: relativeRate 計算対象となる aggregation 候補数。
                            表示件数ではなく、計算対象の母集団サイズを指定する。
            size:           後方互換用。指定時は candidate_size より優先される（非推奨）。
        """
        self._ensure_open()

        # backward compat: size= was the old name for candidate_size=
        if size is not None:
            candidate_size = size

        if not isinstance(query_field, str) or not query_field.strip():
            raise InvalidDocumentError("query_field must be a non-empty string")

        if not isinstance(query_value, str):
            raise InvalidDocumentError("query_value must be a string")

        if not isinstance(field, str) or not field.strip():
            raise InvalidDocumentError("field must be a non-empty string")

        if candidate_size < 1:
            raise InvalidDocumentError("candidate_size must be greater than 0")

        try:
            analytics = self._get_analytics()

            java_result = analytics.relativeRate(
                query_field,
                query_value,
                field,
                int(candidate_size),
            )

            return AnalyticsResult.from_java(java_result)

        except InvalidDocumentError:
            raise

        except Exception as e:
            raise JavaSearchError("Failed to execute text analytics") from e

    def relative_rates(
        self,
        query_field: str,
        field: str,
        *,
        query_value_size: int = 100,
        candidate_size: Optional[int] = None,
    ) -> "dict[str, AnalyticsResult]":
        """query_field の上位値それぞれについて relativeRate を一括取得する。

        Java の ``LocalAnalytics.relativeRates()`` をラップする。

        例:
            results = engine.relative_rates(
                "maker",
                "word.noun",
                query_value_size=100,
                candidate_size=1000,
            )
            for maker, result in results.items():
                print(maker)
                for bucket in result.buckets[:10]:
                    print(bucket.key, bucket.count, bucket.relative_rate)

        Args:
            query_field:      絞り込みフィールド名（例: "maker"）。
            field:            集計対象フィールド名（例: "word.noun"）。
            query_value_size: query_field の上位何件の値を対象にするか（候補数）。
            candidate_size:   各値ごとの relativeRate 計算候補数。
                              None のとき query_value_size と同じ値が使われる
                              （Java の3引数版 ``relativeRates(queryField, field, size)`` と等価）。

        Returns:
            ``{query_value: AnalyticsResult}`` の順序付き dict（Java の LinkedHashMap 順を保持）。
        """
        self._ensure_open()

        if not isinstance(query_field, str) or not query_field.strip():
            raise InvalidDocumentError("query_field must be a non-empty string")

        if not isinstance(field, str) or not field.strip():
            raise InvalidDocumentError("field must be a non-empty string")

        if query_value_size < 1:
            raise InvalidDocumentError("query_value_size must be greater than 0")

        _candidate_size = candidate_size if candidate_size is not None else query_value_size

        if _candidate_size < 1:
            raise InvalidDocumentError("candidate_size must be greater than 0")

        try:
            analytics = self._get_analytics()

            java_results = analytics.relativeRates(
                query_field,
                field,
                int(query_value_size),
                int(_candidate_size),
            )

            return {
                str(entry.getKey()): AnalyticsResult.from_java(entry.getValue())
                for entry in java_results.entrySet()
            }

        except InvalidDocumentError:
            raise

        except Exception as e:
            raise JavaSearchError("Failed to execute relativeRates") from e

    def _get_analytics(self):
        """LocalAnalytics を遅延生成して返す。"""
        if self._analytics is not None:
            return self._analytics

        try:
            from nlp4j.analytics import LocalAnalytics

            self._analytics = LocalAnalytics(self._java)
            return self._analytics

        except Exception as e:
            raise JavaSearchError("Failed to create LocalAnalytics") from e

    def save_index_to(self, path: Union[str, PathLike[str]]) -> None:
        """インデックスおよびスキーマを指定したディレクトリへ保存する。

        Java の ``saveIndexTo(Path)`` を呼び出す。
        保存完了後、インデックスは自動的にクローズされます。

        例:
            engine.save_index_to("./saved_index")

        Args:
            path: 保存先ディレクトリのパス。
        """
        self._ensure_open()

        if not path:
            raise InvalidDocumentError("path must be a non-empty string or path")

        try:
            from java.nio.file import Paths  # noqa: PLC0415

            self._java.saveIndexTo(Paths.get(str(path)))
        except Exception as e:
            raise JavaSearchError("Failed to save index") from e
        finally:
            self._closed = True

    def jvm_memory(self) -> "dict[str, int]":
        """現在の JVM ヒープメモリ使用状況を返す。

        ``java.lang.Runtime.getRuntime()`` から取得したヒープ情報を MB 単位で返す。
        大規模データを扱う際の診断や、``jvm_args=["-Xmx16g"]`` の設定確認に使用できる。

        .. note::

            JVM はプロセス中で **最初の1回しか起動できません**。
            ``SearchEngine`` を複数インスタンス化しても、2個目以降の ``jvm_args`` は
            無視されます（:func:`~nlp4j_local_search.jvm.ensure_jvm` が即 return するため）。
            ヒープサイズを変更する場合は、**最初の** ``SearchEngine()`` / ``SearchEngine.open()``
            呼び出し時に ``jvm_args=["-Xmx8g"]`` などを指定してください。

        例::

            engine = SearchEngine("ja")
            mem = engine.jvm_memory()
            print(mem)
            # {'max_heap_mb': 7962, 'total_heap_mb': 512, 'free_heap_mb': 388, 'used_heap_mb': 124}

            # ヒープが小さい場合は再起動して jvm_args を指定
            engine = SearchEngine("ja", jvm_args=["-Xmx8g"])

        Returns:
            以下のキーを持つ dict:

            ``max_heap_mb``
                JVM が使用できる最大ヒープサイズ (MB)。
                ``-Xmx`` 指定がなければ JVM ergonomics が決定した値。
            ``total_heap_mb``
                現在 JVM に確保されているヒープサイズ (MB)。
            ``free_heap_mb``
                現在の確保済みヒープのうち未使用分 (MB)。
            ``used_heap_mb``
                現在の使用中ヒープサイズ (MB) = ``total_heap_mb - free_heap_mb``。

        Raises:
            :class:`~nlp4j_local_search.errors.JavaSearchError`:
                Java 層でエラーが発生したとき。
        """
        try:
            from java.lang import Runtime  # noqa: PLC0415

            runtime = Runtime.getRuntime()
            max_heap = int(runtime.maxMemory())
            total_heap = int(runtime.totalMemory())
            free_heap = int(runtime.freeMemory())
            used_heap = total_heap - free_heap

            _MB = 1024 * 1024
            return {
                "max_heap_mb": max_heap // _MB,
                "total_heap_mb": total_heap // _MB,
                "free_heap_mb": free_heap // _MB,
                "used_heap_mb": used_heap // _MB,
            }
        except Exception as e:
            raise JavaSearchError("Failed to get JVM memory info") from e

    def close(self) -> None:
        if self._closed:
            return

        try:
            self._java.close()
        finally:
            self._closed = True

    def _ensure_open(self) -> None:
        if self._closed:
            raise JavaSearchError("SearchEngine is already closed")

    def data(self, path: str) -> "DataPipeline":
        """Create a :class:`~nlp4j_local_search.data.DataPipeline` for *path*.

        Supports JSONL files.  Fluent transforms can be chained before
        calling :meth:`~nlp4j_local_search.data.DataPipeline.load`::

            result = (
                engine.data("test.jsonl")
                      .remove("xxx")
                      .rename("category", "category_s")
                      .embedding("text_en")
                      .save_as("out.jsonl")
                      .load()
            )
        """
        from .data import DataPipeline
        return DataPipeline.from_jsonl(path, engine=self)

    def index_file(
        self,
        path: "Union[str, PathLike[str]]",
        *,
        commit: bool = True,
        embedding_max_chars: int = 500,
    ) -> "IndexFileResult":
        """Index a single file into this engine.

        Supported formats:

        * ``.csv``, ``.json``, ``.jsonl`` — parsed with the Python standard
          library (no extra dependencies required).
        * ``.pdf``, ``.docx``, ``.pptx`` — converted to Markdown page-by-page
          via `docling <https://github.com/DS4SD/docling>`_ (requires
          ``pip install "nlp4j-local-search[file-indexer]"``).

        Each page / record is stored as a separate document with file-level
        metadata fields (``file_name_s``, ``file_md5_s``, ``file_created_dt``,
        ``file_modified_dt``, ``file_size_i``, ``file_type_s``) and page-level
        metadata fields (``page_number_i``, ``page_total_i``).

        When this engine has an :attr:`embedding` provider, each page is also
        split into paragraphs of up to *embedding_max_chars* characters and
        stored as chunk documents with vector embeddings.  Chunk documents
        carry a ``page_text_s`` field containing the full page text so that
        the originating page can be retrieved from a chunk search hit.

        Args:
            path:               Path to the file to index.
            commit:             Call :meth:`commit` after indexing.  Pass
                                ``False`` when batching multiple calls and
                                committing once at the end.
            embedding_max_chars: Maximum characters per embedding chunk
                                (default: 500).  Ignored when :attr:`embedding`
                                is not set.

        Returns:
            :class:`~nlp4j_local_search.file_indexer.IndexFileResult`

        Example::

            result = engine.index_file("report.pdf")
            print(result.pages_indexed)   # e.g. 12
        """
        from pathlib import Path as _Path
        from .file_indexer import FileIndexer, IndexFileResult
        return FileIndexer(embedding_max_chars=embedding_max_chars).index_file(
            _Path(path), self, commit=commit
        )

    def index_directory(
        self,
        directory: "Union[str, PathLike[str]]",
        *,
        pattern: str = "*",
        recursive: bool = False,
        commit: bool = True,
        embedding_max_chars: int = 500,
    ) -> "IndexDirectoryResult":
        """Index all matching files in *directory*.

        Args:
            directory:           Directory to scan.
            pattern:             Glob pattern for filenames (e.g. ``"*.pdf"``).
                                 Defaults to ``"*"`` (all files).
            recursive:           Scan subdirectories recursively when ``True``.
            commit:              Call :meth:`commit` once after all files are
                                 indexed.
            embedding_max_chars: Maximum characters per embedding chunk
                                 (default: 500).  Ignored when :attr:`embedding`
                                 is not set.

        Returns:
            :class:`~nlp4j_local_search.file_indexer.IndexDirectoryResult`

        Example::

            result = engine.index_directory("./docs", pattern="*.pdf")
            print(result)
        """
        from pathlib import Path as _Path
        from .file_indexer import FileIndexer, IndexDirectoryResult
        return FileIndexer(embedding_max_chars=embedding_max_chars).index_directory(
            _Path(directory), self, pattern=pattern, recursive=recursive, commit=commit
        )

    def __enter__(self) -> "SearchEngine":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()
