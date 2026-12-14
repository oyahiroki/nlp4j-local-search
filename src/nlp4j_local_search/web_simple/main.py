"""Compatibility launcher: same HTTP implementation, old port and analysis defaults."""
from nlp4j_local_search.server.main import serve


def main(argv=None):
    return serve(argv, legacy_web=True)


if __name__ == '__main__':
    main()
