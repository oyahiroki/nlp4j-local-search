"""Unified HTTP launcher and legacy API command."""
from __future__ import annotations

import argparse
from .service import ServerConfig
from nlp4j_local_search._version import package_version


def add_server_args(parser, *, lang='ja', port=9200, analyze=False, required_lang=False):
    parser.add_argument('--lang', choices=['ja', 'en'], default=lang, required=required_lang)
    parser.add_argument('--index', default='default', help='Index name for OpenSearch-style API')
    data = parser.add_mutually_exclusive_group()
    data.add_argument('--data', help='Load JSONL or JSONL.GZ at startup')
    data.add_argument('--index-dir', help='Open a saved SearchEngine index (restores its settings)')
    parser.add_argument('--auto-analyze', action=argparse.BooleanOptionalAction, default=analyze)
    parser.add_argument('--jvm-arg', action='append', dest='jvm_args', help='Repeatable; e.g. --jvm-arg=-Xmx8g')
    parser.add_argument('--embedding', action='store_true', help='Enable optional nlp4j-local-search-embedding provider')
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('-p', '--port', type=int, default=None, help=f'HTTP port (default: {port})')
    parser.add_argument('port_pos', nargs='?', type=int, help='Optional positional port')
    parser.add_argument('--version', action='version', version=package_version())
    parser.set_defaults(default_port=port)


def launch(args, parser, *, webui):
    if args.port is not None and args.port_pos is not None:
        parser.error('Specify the port only once')
    port = args.port if args.port is not None else args.port_pos
    port = args.default_port if port is None else port
    if not 1 <= port <= 65535:
        parser.error('Port must be between 1 and 65535')
    if not args.index or '/' in args.index:
        parser.error('Index name must be non-empty and contain no slash')
    try:
        import uvicorn
        from .app import create_app
        app = create_app(ServerConfig(
            lang=args.lang, index_name=args.index, auto_analyze=args.auto_analyze,
            data_path=args.data, index_dir=args.index_dir,
            jvm_args=args.jvm_args, embedding=args.embedding,
        ), webui=webui)
    except ImportError as exc:
        parser.exit(1, f'HTTP server dependency missing: {exc}\nInstall nlp4j-local-search[server]\n')
    if args.host not in ('127.0.0.1', 'localhost', '::1'):
        print('WARNING: No built-in authentication or TLS. Use only a trusted network.', flush=True)
    host = '127.0.0.1' if args.host == '0.0.0.0' else args.host
    host = f'[{host}]' if ':' in host else host
    print(f'NLP4J Local Search {package_version()} — http://{host}:{port}/', flush=True)
    if webui:
        print(f'Web UI: http://{host}:{port}/', flush=True)
    print(f'API documentation: http://{host}:{port}/docs', flush=True)
    uvicorn.run(app, host=args.host, port=port, workers=1)
    return 0


def serve(argv=None, *, legacy_web=False):
    parser = argparse.ArgumentParser(prog='nlp4j-local-search-web' if legacy_web else 'nlp4j-local-search serve', description='Start the local search application and REST API')
    add_server_args(parser, port=8080 if legacy_web else 9200, analyze=legacy_web)
    parser.add_argument('--no-webui', action='store_true', help='Serve API only; root returns JSON')
    args = parser.parse_args(argv)
    return launch(args, parser, webui=not args.no_webui)


def main(argv=None):
    parser = argparse.ArgumentParser(prog='nlp4j-local-search-server')
    sub = parser.add_subparsers(dest='command', required=True)
    add_server_args(sub.add_parser('api', help='Start API only (legacy root JSON)'), required_lang=True, lang='en')
    return launch(parser.parse_args(argv), parser, webui=False)


if __name__ == '__main__':
    main()
