from __future__ import annotations

import json

from mcp.server.mcpserver import MCPServer as FastMCP

from nlp4j_local_search.mcp.engine_holder import get_engine


def register_schema_tools(mcp: FastMCP) -> None:
    @mcp.tool()
    def fields() -> str:
        """インデックス内のすべてのフィールド名の一覧を返す"""
        try:
            engine = get_engine()
            result = engine.fields()
            return json.dumps({"fields": result}, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)}, ensure_ascii=False)

    @mcp.tool()
    def field_info(field: str) -> str:
        """指定したフィールドの詳細情報（型・次元・集計可否など）を返す"""
        try:
            engine = get_engine()
            info = engine.field_info(field)
            return json.dumps(
                {
                    "name": info.name,
                    "type": info.type,
                    "stored": info.stored,
                    "aggregatable": info.aggregatable,
                    "sortable": info.sortable,
                    "range": info.range,
                    "multi_valued": info.multi_valued,
                    "dimension": info.dimension,
                    "similarity": info.similarity,
                    "model": info.model,
                },
                ensure_ascii=False,
            )
        except Exception as e:
            return json.dumps({"error": str(e)}, ensure_ascii=False)

    @mcp.tool()
    def aggregatable_fields() -> str:
        """集計（aggregate, view_field など）に使用できるフィールドの一覧を返す"""
        try:
            engine = get_engine()
            result = engine.aggregatable_fields()
            return json.dumps({"fields": result}, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)}, ensure_ascii=False)

    @mcp.tool()
    def fields_summary() -> str:
        """全フィールドのカバレッジ・ユニーク数・例示値などの統計サマリーを返す"""
        try:
            engine = get_engine()
            result = engine.fields_summary()
            return str(result)
        except Exception as e:
            return json.dumps({"error": str(e)}, ensure_ascii=False)
