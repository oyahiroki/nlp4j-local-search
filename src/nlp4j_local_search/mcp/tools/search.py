from __future__ import annotations

import json

from mcp.server.mcpserver import MCPServer as FastMCP

from nlp4j_local_search.mcp.engine_holder import get_engine


def register_search_tools(mcp: FastMCP) -> None:
    @mcp.tool()
    def search(query: str, limit: int = 10) -> str:
        """Lucene クエリ構文で全文検索する"""
        try:
            engine = get_engine()
            results = engine.search(query, limit=limit)
            return json.dumps(
                [
                    {
                        "id": r.id,
                        "body": r.body,
                        "score": r.score,
                        "data": r.data,
                    }
                    for r in results
                ],
                ensure_ascii=False,
            )
        except Exception as e:
            return json.dumps({"error": str(e)}, ensure_ascii=False)

    @mcp.tool()
    def search_semantic(query: str, limit: int = 10) -> str:
        """テキストをEmbeddingに変換して意味的に近いドキュメントを検索する（Embedding設定が必要）"""
        try:
            engine = get_engine()
            results = engine.search_semantic(query, limit=limit)
            return json.dumps(
                [
                    {
                        "id": r.id,
                        "body": r.body,
                        "score": r.score,
                        "data": r.data,
                    }
                    for r in results
                ],
                ensure_ascii=False,
            )
        except Exception as e:
            return json.dumps({"error": str(e)}, ensure_ascii=False)

    @mcp.tool()
    def validate_query(query: str) -> str:
        """Lucene クエリ構文が正しいか検証する"""
        try:
            engine = get_engine()
            result = engine.validate_query(query)
            if result.valid:
                return json.dumps({"valid": True}, ensure_ascii=False)
            return json.dumps(
                {"valid": False, "message": result.message}, ensure_ascii=False
            )
        except Exception as e:
            return json.dumps({"error": str(e)}, ensure_ascii=False)
