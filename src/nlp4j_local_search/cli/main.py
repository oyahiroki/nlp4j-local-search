"""Canonical command; lazy dispatch preserves old search-shell options."""
from __future__ import annotations
import argparse
import sys
from nlp4j_local_search._version import package_version


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    parser = argparse.ArgumentParser(prog='nlp4j-local-search', description='NLP4J Local Search — Apache Lucene for Python')
    parser.add_argument('--version', action='version', version=package_version())
    sub = parser.add_subparsers(dest='command', metavar='COMMAND')
    for name, desc in [('serve','Start HTTP API and search application'),('shell','Interactive search shell'),('data','Interactive data processing shell'),('mcp','Start MCP server (optional)'),('info','Show package and runtime information')]:
        sub.add_parser(name, help=desc, add_help=False)
    if not argv or argv == ['--help'] or argv == ['-h']:
        parser.print_help()
        print('\nRun COMMAND --help for options. Project: https://nlp4j.org/')
        return 0
    if argv == ['--version']:
        print(package_version()); return 0
    command, rest = argv[0], argv[1:]
    if command == 'serve':
        from ..server.main import serve
        return serve(rest)
    if command == 'shell' or command.startswith('-'):
        from .search.main import main as shell
        return shell(rest if command == 'shell' else argv)
    if command == 'data':
        p = argparse.ArgumentParser(prog='nlp4j-local-search data', description='Start the interactive data shell; type help inside the shell.')
        p.parse_args(rest)
        from .data.shell import main as data
        return data()
    if command == 'mcp':
        try:
            from ..mcp.main import main as mcp
        except ImportError as exc:
            parser.exit(1, f'MCP dependency missing: {exc}\nInstall nlp4j-local-search[mcp]\n')
        return mcp(rest)
    if command == 'info':
        import json
        import platform
        from ..jvm import default_jar_path
        p = argparse.ArgumentParser(prog='nlp4j-local-search info'); p.parse_args(rest)
        jar = default_jar_path()
        print(json.dumps({'name':'nlp4j-local-search','version':package_version(),'python':platform.python_version(),'jar':str(jar),'jar_present':jar.is_file()}, indent=2))
        return 0
    parser.error(f'unknown command: {command}')


if __name__ == '__main__':
    sys.exit(main())
