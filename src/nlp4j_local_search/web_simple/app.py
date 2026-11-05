from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from nlp4j_local_search import SearchEngine

from .engine_holder import set_engine
from .routers.search import router as search_router
from .routers.upload import router as upload_router

_STATIC_DIR = Path(__file__).parent / "static"


def create_app(engine: SearchEngine) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        set_engine(engine)
        yield

    app = FastAPI(lifespan=lifespan)

    app.mount("/static", StaticFiles(directory=_STATIC_DIR, html=True), name="static")

    @app.get("/")
    async def index() -> FileResponse:
        return FileResponse(_STATIC_DIR / "index.html")

    app.include_router(search_router)
    app.include_router(upload_router)

    return app
