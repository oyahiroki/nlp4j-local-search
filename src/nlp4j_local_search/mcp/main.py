"""nlp4j-local-search-mcp CLI エントリポイント。

Usage:
    nlp4j-local-search-mcp stdio --lang ja
    nlp4j-local-search-mcp stdio --lang ja --data data.jsonl.gz
    nlp4j-local-search-mcp stdio --lang ja --index-dir ./myindex
    nlp4j-local-search-mcp sse --lang ja --port 8765
"""
from __future__ import annotations

import argparse
import sys

from .engine_holder import initialize_engine
from .server import create_mcp_server


def _add_common_args(p: argparse.ArgumentParser) -> None:
    """共通オプションをサブコマンドパーサーに追加する。"""

    p.add_argument(
        "--lang",
        choices=["ja", "en"],
        default="ja",
        help="検索言語 (デフォルト: ja)",
    )

    p.add_argument(
        "--data",
        default=None,
        metavar="PATH",
        help="起動時に読み込む JSONL / JSONL.GZ ファイルのパス",
    )

    p.add_argument(
        "--index-dir",
        default=None,
        metavar="DIR",
        help="save_index_to() で保存済みのインデックスディレクトリのパス",
    )

    p.add_argument(
        "--auto-analyze",
        action="store_true",
        help="NLP4J 自動形態素解析を有効にする",
    )

    p.add_argument(
        "--jvm-arg",
        action="append",
        dest="jvm_args",
        default=[],
        metavar="ARG",
        help="JVM 起動引数（例: --jvm-arg=-Xmx8g）。複数指定可",
    )


def _add_sse_args(p: argparse.ArgumentParser) -> None:
    """SSE トランスポート固有のオプションを追加する。"""

    p.add_argument(
        "--host",
        default="127.0.0.1",
        help="バインドするホスト (デフォルト: 127.0.0.1)",
    )

    p.add_argument(
        "--port",
        type=int,
        default=8765,
        help="バインドするポート (デフォルト: 8765)",
    )


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(
        prog="nlp4j-local-search-mcp",
        description="nlp4j-local-search MCP サーバー",
    )

    subparsers = parser.add_subparsers(
        dest="transport",
        metavar="transport",
        required=True,
    )

    # stdio サブコマンド
    stdio_parser = subparsers.add_parser(
        "stdio",
        help="stdio トランスポートでサーバーを起動する（Claude Desktop など向け）",
    )
    _add_common_args(stdio_parser)

    # sse サブコマンド
    sse_parser = subparsers.add_parser(
        "sse",
        help="HTTP SSE トランスポートでサーバーを起動する",
    )
    _add_common_args(sse_parser)
    _add_sse_args(sse_parser)

    args = parser.parse_args(argv)

    # SearchEngine を初期化する
    initialize_engine(
        lang=args.lang,
        data_path=args.data,
        index_dir=args.index_dir,
        auto_analyze=args.auto_analyze,
        jvm_args=args.jvm_args if args.jvm_args else None,
        embedding=False,
    )

    mcp = create_mcp_server()

    if args.transport == "stdio":
        mcp.run(transport="stdio")
    elif args.transport == "sse":
        mcp.run(transport="sse", host=args.host, port=args.port)
    else:
        print(f"Unknown transport: {args.transport}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
