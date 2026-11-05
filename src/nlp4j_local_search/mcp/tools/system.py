from __future__ import annotations

import json

from mcp.server.mcpserver import MCPServer as FastMCP

from nlp4j_local_search.mcp.engine_holder import get_engine


def register_system_tools(mcp: FastMCP) -> None:
    @mcp.tool()
    def engine_info() -> str:
        """エンジンのドキュメント数・Embedding有無・JVMメモリ情報を返す"""
        try:
            engine = get_engine()
            mem = engine.jvm_memory()
            return json.dumps(
                {
                    "document_count": int(engine.count()),
                    "embedding_enabled": engine.embedding is not None,
                    "jvm_memory": {
                        "max_heap_mb": int(mem["max_heap_mb"]),
                        "total_heap_mb": int(mem["total_heap_mb"]),
                        "used_heap_mb": int(mem["used_heap_mb"]),
                        "free_heap_mb": int(mem["free_heap_mb"]),
                    },
                },
                ensure_ascii=False,
            )
        except Exception as e:
            return json.dumps({"error": str(e)}, ensure_ascii=False)

    @mcp.tool()
    def jvm_memory() -> str:
        """JVM ヒープメモリの詳細情報を返す"""
        try:
            engine = get_engine()
            mem = engine.jvm_memory()
            return json.dumps(
                {
                    "max_heap_mb": int(mem["max_heap_mb"]),
                    "total_heap_mb": int(mem["total_heap_mb"]),
                    "used_heap_mb": int(mem["used_heap_mb"]),
                    "free_heap_mb": int(mem["free_heap_mb"]),
                },
                ensure_ascii=False,
            )
        except Exception as e:
            return json.dumps({"error": str(e)}, ensure_ascii=False)

    @mcp.tool()
    def save_index(path: str) -> str:
        """現在のインデックスを指定パスにディスク保存する"""
        try:
            engine = get_engine()
            engine.save_index_to(path)
            return json.dumps({"status": "saved", "path": path}, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)}, ensure_ascii=False)
