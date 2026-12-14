"""Compatibility factory; callers retain ownership of injected engines."""
from nlp4j_local_search import SearchEngine
from nlp4j_local_search.server.app import create_app as create_http_app


def create_app(engine: SearchEngine):
    return create_http_app(webui=True, engine=engine)
