import os
import tempfile
from pathlib import Path

from fastapi import APIRouter, HTTPException, UploadFile

from nlp4j_local_search.file_indexer import FileIndexer

from ..engine_holder import get_engine

router = APIRouter(prefix="/api")


@router.post("/upload")
async def upload_file(file: UploadFile):
    """Accept a multipart file upload, index it, and return the result."""
    engine = get_engine()
    if engine is None:
        raise HTTPException(status_code=503, detail="Search engine not initialized")

    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")

    suffix = Path(file.filename).suffix
    content = await file.read()

    tmp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            tmp.write(content)
            tmp_path = tmp.name

        result = FileIndexer().index_file(tmp_path, engine, commit=True)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)

    if result.success:
        status = "indexed"
    elif result.skipped:
        status = "skipped"
    else:
        status = "error"

    return {
        "status": status,
        "file_name": file.filename,
        "file_type": result.file_type,
        "pages_indexed": result.pages_indexed,
        "elapsed_seconds": result.elapsed_seconds,
        "error": result.error,
    }
