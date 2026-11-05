from __future__ import annotations

from nlp4j_local_search import SearchEngine
from nlp4j_local_search.data.pipeline import DataPipeline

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

    if index_dir is not None:
        _engine = SearchEngine.open(
            index_dir,
            embedding=embedding,
            jvm_args=jvm_args,
        )
    elif data_path is not None:
        engine = SearchEngine(
            lang,
            auto_analyze=auto_analyze,
            embedding=embedding,
            jvm_args=jvm_args,
        )
        DataPipeline.from_jsonl(data_path, engine=engine).load()
        _engine = engine
    else:
        _engine = SearchEngine(
            lang,
            auto_analyze=auto_analyze,
            embedding=embedding,
            jvm_args=jvm_args,
        )


def get_engine() -> SearchEngine:
    if _engine is None:
        raise RuntimeError(
            "SearchEngine is not initialized. Call initialize_engine() first."
        )
    return _engine
