from __future__ import annotations

import json

from mcp.server.mcpserver import MCPServer as FastMCP

from nlp4j_local_search.mcp.engine_holder import get_engine


def register_crud_tools(mcp: FastMCP) -> None:
    @mcp.tool()
    def add_document(doc_id: str, body: str, fields: str = "{}") -> str:
        """1件のドキュメントをインデックスに追加する（commit は自動で呼ばれない）"""
        try:
            engine = get_engine()
            engine.add(doc_id, body, fields=json.loads(fields))
            return json.dumps({"status": "added", "id": doc_id}, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)}, ensure_ascii=False)

    @mcp.tool()
    def add_documents(documents: str) -> str:
        """複数のドキュメントを一括追加する（commit は自動で呼ばれない）

        documents: JSON配列文字列。各要素は {"id": "...", "body": "...", "fields": {...}} の形式
        """
        try:
            engine = get_engine()
            docs = json.loads(documents)
            for doc in docs:
                engine.add(
                    doc["id"],
                    doc["body"],
                    fields=doc.get("fields") or {},
                )
            return json.dumps(
                {"status": "added", "count": len(docs)}, ensure_ascii=False
            )
        except Exception as e:
            return json.dumps({"error": str(e)}, ensure_ascii=False)

    @mcp.tool()
    def delete_document(doc_id: str) -> str:
        """ID指定でドキュメントをインデックスから削除する（commit は自動で呼ばれない）"""
        try:
            engine = get_engine()
            engine.delete(doc_id)
            return json.dumps({"status": "deleted", "id": doc_id}, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)}, ensure_ascii=False)

    @mcp.tool()
    def commit() -> str:
        """インデックスへの変更を確定する（add/delete 後に必ず呼ぶこと）"""
        try:
            engine = get_engine()
            engine.commit()
            return json.dumps({"status": "committed"}, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)}, ensure_ascii=False)

    @mcp.tool()
    def load_data(path: str) -> str:
        """JSONL ファイルを読み込んでインデックスを構築する"""
        try:
            engine = get_engine()
            result = engine.data(path).load()
            return json.dumps(
                {
                    "status": "loaded",
                    "read_count": result.read_count,
                    "loaded_count": result.loaded_count,
                    "elapsed_seconds": result.elapsed_seconds,
                },
                ensure_ascii=False,
            )
        except Exception as e:
            return json.dumps({"error": str(e)}, ensure_ascii=False)

    @mcp.tool()
    def index_file(path: str) -> str:
        """ファイルをインデックスに追加する。

        CSV / JSON / JSONL は docling 不要で処理できる。
        PDF / Word (.docx) / PowerPoint (.pptx) は docling が必要
        （pip install "nlp4j-local-search[file-indexer]"）。

        各ページ／レコードが個別のドキュメントとして登録され、
        file_name_s・file_md5_s・file_created_dt・file_modified_dt・
        file_size_i・file_type_s・page_number_i・page_total_i
        のメタデータフィールドが付与される。
        """
        try:
            engine = get_engine()
            result = engine.index_file(path)
            if result.skipped:
                return json.dumps(
                    {"status": "skipped", "path": result.path, "reason": result.error},
                    ensure_ascii=False,
                )
            if result.error:
                return json.dumps(
                    {"status": "error", "path": result.path, "error": result.error},
                    ensure_ascii=False,
                )
            return json.dumps(
                {
                    "status": "indexed",
                    "path": result.path,
                    "file_type": result.file_type,
                    "pages_indexed": result.pages_indexed,
                    "elapsed_seconds": result.elapsed_seconds,
                },
                ensure_ascii=False,
            )
        except Exception as e:
            return json.dumps({"error": str(e)}, ensure_ascii=False)

    @mcp.tool()
    def index_directory(
        directory: str,
        pattern: str = "*",
        recursive: bool = False,
    ) -> str:
        """ディレクトリ内のファイルを一括インデックスに追加する。

        pattern にはグロブパターンを指定できる（例: "*.pdf", "*.csv"）。
        recursive=True でサブディレクトリも再帰的に処理する。

        各ファイルは index_file と同じメタデータフィールドで登録される。
        """
        try:
            engine = get_engine()
            dir_result = engine.index_directory(
                directory, pattern=pattern, recursive=recursive
            )
            return json.dumps(
                {
                    "status": "indexed",
                    "directory": dir_result.directory,
                    "total_files": dir_result.total_files,
                    "indexed_files": dir_result.indexed_files,
                    "skipped_files": dir_result.skipped_files,
                    "failed_files": dir_result.failed_files,
                    "total_pages": dir_result.total_pages,
                },
                ensure_ascii=False,
            )
        except Exception as e:
            return json.dumps({"error": str(e)}, ensure_ascii=False)
