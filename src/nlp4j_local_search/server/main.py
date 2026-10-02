import argparse

import uvicorn

from .app import create_app
from .service import ServerConfig


def _add_common_args(
    p: argparse.ArgumentParser,
) -> None:
    """共通オプションをサブコマンドパーサーに追加する。"""

    p.add_argument(
        "--lang",
        choices=[
            "ja",
            "en",
        ],
        required=True,
    )

    p.add_argument(
        "--index",
        default="default",
    )

    p.add_argument(
        "--data",
        default=None,
    )

    p.add_argument(
        "--auto-analyze",
        action="store_true",
    )

    p.add_argument(
        "--host",
        default="127.0.0.1",
    )

    p.add_argument(
        "--port",
        type=int,
        default=9200,
    )


def main():

    parser = argparse.ArgumentParser(
        prog=(
            "nlp4j-local-search-server"
        ),
    )

    subparsers = parser.add_subparsers(
        dest="command",
        metavar="command",
        required=True,
    )

    _add_common_args(
        subparsers.add_parser(
            "api",
            help="REST API のみ起動",
        )
    )

    args = parser.parse_args()

    config = ServerConfig(
        lang=args.lang,
        index_name=args.index,
        auto_analyze=(
            args.auto_analyze
        ),
        data_path=args.data,
    )

    app = create_app(config)

    uvicorn.run(
        app,
        host=args.host,
        port=args.port,
        workers=1,
    )


if __name__ == "__main__":
    main()
