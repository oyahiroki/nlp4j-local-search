from __future__ import annotations

import json

from mcp.server.mcpserver import MCPServer as FastMCP

from nlp4j_local_search.mcp.engine_holder import get_engine


def register_aggregate_tools(mcp: FastMCP) -> None:
    @mcp.tool()
    def count(query: str = "") -> str:
        """ドキュメント総数を返す。query を指定するとその条件にマッチする件数を返す"""
        try:
            engine = get_engine()
            result = engine.count(query if query else None)
            return json.dumps({"count": result}, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)}, ensure_ascii=False)

    @mcp.tool()
    def aggregate(field: str, size: int = 10, query: str = "") -> str:
        """指定フィールドの Terms 集計を行う"""
        try:
            engine = get_engine()
            response = engine.aggregate(
                field,
                size=size,
                query=query if query else None,
            )
            agg_name = field
            buckets = response.get("aggregations", {}).get(agg_name, {}).get("buckets", [])
            return json.dumps({"buckets": buckets}, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)}, ensure_ascii=False)

    @mcp.tool()
    def view_field(
        field: str,
        query: str = "",
        size: int = 10,
        interval: str = "",
    ) -> str:
        """フィールドの値分布を表示する。DATE フィールドは histogram、KEYWORD フィールドは上位値を返す"""
        try:
            engine = get_engine()
            resolved_interval = interval if interval else None
            # DATE フィールドは engine.view() が自動で interval="year" を設定し、
            # size を渡すと例外になるため、DATE の場合は size を渡さない
            is_date = engine.field_kind(field) == "DATE"
            result = engine.view(
                field,
                query if query else None,
                size=None if is_date else size,
                interval=resolved_interval,
            )
            return str(result)
        except Exception as e:
            return json.dumps({"error": str(e)}, ensure_ascii=False)

    @mcp.tool()
    def date_histogram(field: str, interval: str, query: str = "") -> str:
        """日付フィールドのヒストグラムを返す"""
        try:
            engine = get_engine()
            buckets = engine.date_histogram(
                field,
                interval,
                query=query if query else None,
            )
            return json.dumps(
                {"buckets": [{"key": b.key, "doc_count": b.doc_count} for b in buckets]},
                ensure_ascii=False,
            )
        except Exception as e:
            return json.dumps({"error": str(e)}, ensure_ascii=False)

    @mcp.tool()
    def relative_rate(
        lucene_query: str,
        field: str,
        candidate_size: int = 1000,
    ) -> str:
        """Lucene クエリにマッチするドキュメントに特徴的なフィールド値（特徴語）を抽出する"""
        try:
            engine = get_engine()
            result = engine.relative_rate_lucene(
                lucene_query,
                field,
                candidate_size=candidate_size,
            )
            return json.dumps(
                {
                    "buckets": [
                        {
                            "key": b.key,
                            "count": b.count,
                            "all_count": b.all_count,
                            "relative_rate": b.relative_rate,
                        }
                        for b in result.buckets
                    ]
                },
                ensure_ascii=False,
            )
        except Exception as e:
            return json.dumps({"error": str(e)}, ensure_ascii=False)
