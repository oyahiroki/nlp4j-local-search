from __future__ import annotations

from nlp4j_local_search import SearchEngine
from nlp4j_local_search.runtime import EngineConfig, create_engine

_engine: SearchEngine | None = None


def initialize_engine(
    lang: str = "ja",
    *,
    data_path: str | None = None,
    index_dir: str | None = None,
    auto_analyze: bool = False,
    jvm_args: list[str] | None = None,
    embedding: bool = False,
) -> None:
    global _engine

    # Preserve legacy priority: an existing index takes precedence over data.
    _engine = create_engine(EngineConfig(lang=lang, auto_analyze=auto_analyze,
                                         data_path=None if index_dir else data_path,
                                         index_dir=index_dir, jvm_args=jvm_args,
                                         embedding=embedding), factory=SearchEngine)


def get_engine() -> SearchEngine:
    if _engine is None:
        raise RuntimeError(
            "SearchEngine is not initialized. Call initialize_engine() first."
        )
    return _engine
