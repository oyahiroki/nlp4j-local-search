from contextlib import asynccontextmanager
from pathlib import Path
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from nlp4j_local_search.runtime import create_engine
from nlp4j_local_search._version import package_version

from fastapi import (
    FastAPI,
    HTTPException,
    Query,
)

from nlp4j_local_search import SearchEngine
from nlp4j_local_search.errors import InvalidDocumentError

from .models import (
    CountRequest,
    SearchRequest,
)

from .query import (
    QueryError,
    UnsupportedQueryError,
)

from .service import (
    SearchService,
    ServerConfig,
)


def create_app(
    config: ServerConfig | None = None,
    *,
    webui: bool = False,
    engine: SearchEngine | None = None,
    own_engine: bool = False,
) -> FastAPI:
    """One application, one service, one engine. Legacy API root remains JSON.

    An injected engine is borrowed unless own_engine=True; created engines
    are always closed on shutdown. All routes use app-local state.
    """
    config = config or ServerConfig()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        active = engine if engine is not None else create_engine(config.engine_config(), factory=SearchEngine)
        try:
            app.state.service = SearchService(active, config.index_name)
            yield
        finally:
            app.state.service = None
            if engine is None or own_engine:
                active.close()

    app = FastAPI(
        title="NLP4J Local Search",
        description="NLP4J and Elasticsearch/OpenSearch-style REST API",
        version=package_version(),
        lifespan=lifespan,
    )

    def service() -> SearchService:
        return app.state.service

    # A single set of JSON routes, with optional static web application.
    from .browser import router as browser_router, legacy_router, upload_router
    app.include_router(browser_router)
    app.include_router(legacy_router)
    app.include_router(upload_router)
    if webui:
        static_dir = Path(__file__).parent.parent / "web_simple" / "static"
        app.mount("/static", StaticFiles(directory=static_dir), name="static")

        @app.get("/", include_in_schema=False)
        @app.get("/ui", include_in_schema=False)
        def index_page():
            return FileResponse(static_dir / "index.html")

    def check_index(
        index: str,
    ):

        try:

            service().check_index(
                index
            )

        except KeyError:

            raise HTTPException(
                status_code=404,
                detail={
                    "type":
                    "index_not_found_exception",
                    "reason":
                    f"no such index "
                    f"[{index}]",
                },
            )

    # --------------------------------------------
    # root
    # --------------------------------------------

    def root():

        with service().lock:
            caps = service().capabilities()

        return {
            "name":
            "nlp4j-local-search",
            "cluster_name":
            "nlp4j-local-search",
            "version": {
                "distribution":
                "nlp4j-local-search",
            },
            "tagline":
            "Local Lucene search "
            "with NLP4J",
            "capabilities": caps,
        }

    app.add_api_route("/api/v1/cluster", root, methods=["GET"])
    if not webui:
        app.add_api_route("/", root, methods=["GET"])

    # --------------------------------------------
    # search GET
    # --------------------------------------------

    @app.get(
        "/{index}/_search"
    )
    def search_get(
        index: str,
        q: str | None = None,
        size: int = Query(
            default=10,
            ge=0,
        ),
        offset: int = Query(
            default=0,
            alias="from",
            ge=0,
        ),
    ):

        check_index(index)

        query = None

        if q:

            query = {
                "query_string": {
                    "query": q
                }
            }

        request = SearchRequest(
            query=query,
            size=size,
            **{"from": offset},
        )

        return run_search(
            service(),
            request,
        )

    # --------------------------------------------
    # search POST
    # --------------------------------------------

    @app.post(
        "/{index}/_search"
    )
    def search_post(
        index: str,
        request: SearchRequest,
    ):

        check_index(index)

        return run_search(
            service(),
            request,
        )

    # --------------------------------------------
    # count
    # --------------------------------------------

    @app.get(
        "/{index}/_count"
    )
    def count_get(
        index: str,
        q: str | None = None,
    ):

        check_index(index)

        query = None

        if q:

            query = {
                "query_string": {
                    "query": q
                }
            }

        return run_count(
            service(),
            query,
        )

    @app.post(
        "/{index}/_count"
    )
    def count_post(
        index: str,
        request: CountRequest,
    ):

        check_index(index)

        return run_count(
            service(),
            request.query,
        )

    # --------------------------------------------
    # mapping
    # --------------------------------------------

    @app.get(
        "/{index}/_mapping"
    )
    def mapping(
        index: str,
    ):

        check_index(index)

        with service().lock:
            return service().mapping()

    return app


def run_search(
    service: SearchService,
    request: SearchRequest,
):

    try:

        with service.lock:
            return service.search(request)

    except UnsupportedQueryError as e:

        raise HTTPException(
            status_code=400,
            detail={
                "type":
                "unsupported_query_exception",
                "reason": str(e),
            },
        )

    except QueryError as e:

        raise HTTPException(
            status_code=400,
            detail={
                "type":
                "query_parsing_exception",
                "reason": str(e),
            },
        )

    except InvalidDocumentError as e:

        raise HTTPException(
            status_code=400,
            detail={
                "type":
                "invalid_argument_exception",
                "reason": str(e),
            },
        )

    except ValueError as e:

        raise HTTPException(
            status_code=400,
            detail={
                "type":
                "illegal_argument_exception",
                "reason": str(e),
            },
        )


def run_count(
    service: SearchService,
    query: dict | None,
):

    try:

        with service.lock:
            return service.count(query)

    except QueryError as e:

        raise HTTPException(
            status_code=400,
            detail={
                "type":
                "query_parsing_exception",
                "reason": str(e),
            },
        )

    except ValueError as e:

        raise HTTPException(
            status_code=400,
            detail={
                "type":
                "illegal_argument_exception",
                "reason": str(e),
            },
        )
