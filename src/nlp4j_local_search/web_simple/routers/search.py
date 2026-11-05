from __future__ import annotations

from typing import Any, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from nlp4j_local_search import SearchEngine
from nlp4j_local_search.errors import InvalidDocumentError, JavaSearchError

from ..engine_holder import get_engine

router = APIRouter(prefix="/api")


def _engine() -> SearchEngine:
    try:
        return get_engine()
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))


class CountResponse(BaseModel):
    count: int


class FieldInfo(BaseModel):
    name: str
    type: str


class FieldsResponse(BaseModel):
    fields: List[FieldInfo]


class Bucket(BaseModel):
    key: str
    doc_count: int


class AggregateResponse(BaseModel):
    field: str
    buckets: List[Bucket]


class SearchRequest(BaseModel):
    query: str
    limit: int = 10


class SearchHit(BaseModel):
    id: str
    body: Optional[str] = None
    score: float


class SearchResponse(BaseModel):
    total: int
    results: List[SearchHit]


@router.get("/count", response_model=CountResponse)
def count(engine: SearchEngine = Depends(_engine)) -> Any:
    try:
        return {"count": engine.count()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/fields", response_model=FieldsResponse)
def fields(engine: SearchEngine = Depends(_engine)) -> Any:
    try:
        result = []
        for name in engine.aggregatable_fields():
            kind = engine.field_kind(name)
            if kind == "KEYWORD":
                result.append({"name": name, "type": kind})
        return {"fields": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/aggregate/{field}", response_model=AggregateResponse)
def aggregate(field: str, engine: SearchEngine = Depends(_engine)) -> Any:
    try:
        kind = engine.field_kind(field)
        if kind is None:
            raise HTTPException(status_code=400, detail=f"Field not found: {field}")
        if kind != "KEYWORD":
            raise HTTPException(
                status_code=400, detail=f"Field is not aggregatable: {field}"
            )
        response = engine.aggregate(field, size=20)
        buckets = response["aggregations"][field]["buckets"]
        return {
            "field": field,
            "buckets": [
                {"key": str(b["key"]), "doc_count": int(b["doc_count"])}
                for b in buckets
            ],
        }
    except HTTPException:
        raise
    except (InvalidDocumentError, JavaSearchError) as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/search", response_model=SearchResponse)
def search(req: SearchRequest, engine: SearchEngine = Depends(_engine)) -> Any:
    if not req.query.strip():
        raise HTTPException(status_code=400, detail="query must not be empty")
    if req.limit < 1:
        raise HTTPException(status_code=400, detail="limit must be greater than 0")
    try:
        hits = engine.search(req.query, limit=req.limit)
        total = engine.count(req.query)
        return {
            "total": total,
            "results": [
                {"id": h.id, "body": h.body, "score": h.score} for h in hits
            ],
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
