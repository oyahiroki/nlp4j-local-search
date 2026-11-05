"""nlp4j-local-search-web CLI エントリポイント。

Usage:
    nlp4j-local-search-web
    nlp4j-local-search-web --lang ja --data data.jsonl.gz
    nlp4j-local-search-web --host 127.0.0.1 --port 8080
"""
from __future__ import annotations

import argparse

import uvicorn

from nlp4j_local_search import SearchEngine
from nlp4j_local_search.data.pipeline import DataPipeline

from .app import create_app


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="nlp4j-local-search-web",
        description="nlp4j-local-search シンプル Web UI",
    )

    parser.add_argument(
        "--lang",
        choices=["ja", "en"],
        default="ja",
        help="検索言語 (デフォルト: ja)",
    )

    parser.add_argument(
        "--data",
        default=None,
        metavar="PATH",
        help="起動時に読み込む JSONL / JSONL.GZ ファイルのパス",
    )

    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="バインドするホスト (デフォルト: 127.0.0.1)",
    )

    parser.add_argument(
        "--port",
        type=int,
        default=8080,
        help="バインドするポート (デフォルト: 8080)",
    )

    parser.add_argument(
        "--jvm-arg",
        action="append",
        dest="jvm_args",
        default=[],
        metavar="ARG",
        help="JVM 起動引数（例: --jvm-arg=-Xmx8g）。複数指定可",
    )

    parser.add_argument(
        "--auto-analyze",
        action="store_true",
        default=True,
        dest="auto_analyze",
        help="NLP4J 形態素解析を有効化して word.noun / word.verb 等のフィールドを生成する (デフォルト: 有効)",
    )

    parser.add_argument(
        "--no-auto-analyze",
        action="store_false",
        dest="auto_analyze",
        help="NLP4J 形態素解析を無効化する",
    )

    args = parser.parse_args()

    engine = SearchEngine(
        args.lang,
        auto_analyze=args.auto_analyze,
        jvm_args=args.jvm_args if args.jvm_args else None,
    )

    if args.data is not None:
        DataPipeline.from_jsonl(args.data, engine=engine).load()

    print(f"Web UI: http://{args.host}:{args.port}")

    uvicorn.run(
        create_app(engine),
        host=args.host,
        port=args.port,
        workers=1,
    )


if __name__ == "__main__":
    main()
