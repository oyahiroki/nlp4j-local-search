from __future__ import annotations

from nlp4j_local_search import SearchEngine

_engine: SearchEngine | None = None


def set_engine(engine: SearchEngine) -> None:
    global _engine
    _engine = engine


def get_engine() -> SearchEngine:
    if _engine is None:
        raise RuntimeError(
            "SearchEngine is not initialized. Call set_engine() first."
        )
    return _engine
