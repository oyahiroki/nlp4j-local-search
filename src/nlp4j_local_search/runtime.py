"""Shared engine initialization for HTTP and MCP transports."""
from __future__ import annotations

from dataclasses import dataclass
from nlp4j_local_search import SearchEngine


@dataclass
class EngineConfig:
    lang: str = 'ja'
    auto_analyze: bool = False
    data_path: str | None = None
    index_dir: str | None = None
    jvm_args: list[str] | None = None
    embedding: bool = False


def create_engine(config: EngineConfig, *, factory=SearchEngine) -> SearchEngine:
    if config.data_path and config.index_dir:
        raise ValueError('--data and --index-dir are mutually exclusive')
    options = {'embedding': config.embedding, 'jvm_args': config.jvm_args}
    if config.index_dir:
        return factory.open(config.index_dir, **options)
    engine = factory(config.lang, auto_analyze=config.auto_analyze, **options)
    try:
        if config.data_path:
            engine.data(config.data_path).load()
        return engine
    except BaseException:
        engine.close()
        raise
