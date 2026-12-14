"""NLP4J JSON API for the local search application.

All operations take the same SearchService lock as the OpenSearch-style API.
Legacy /api paths keep their original response shapes.
"""
from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
import json
import logging
import re
import tempfile
import time

from fastapi import APIRouter, Depends, HTTPException, Query, Request, UploadFile
from pydantic import BaseModel, Field

from nlp4j_local_search._version import package_version
from nlp4j_local_search.errors import InvalidDocumentError, JavaSearchError
from nlp4j_local_search.file_indexer import FileIndexer
from .service import SearchService

LOG = logging.getLogger(__name__)
MAX_UPLOAD_BYTES = 100 * 1024 * 1024
MAX_WINDOW = 10000
router = APIRouter(prefix='/api/v1', tags=['NLP4J'])
legacy_router = APIRouter(prefix='/api', tags=['Legacy Web API'])
upload_router = APIRouter(tags=['File indexing'])


def get_service(request: Request) -> SearchService:
    service = getattr(request.app.state, 'service', None)
    if service is None:
        raise HTTPException(503, 'Search engine not initialized')
    return service


def _failure(exc):
    if isinstance(exc, (InvalidDocumentError, JavaSearchError, ValueError)):
        return HTTPException(400, str(exc))
    LOG.exception('Search application operation failed')
    return HTTPException(500, 'Operation failed; see server log')


def _field_rows(engine, *, keywords_only=False):
    names = engine.aggregatable_fields() if keywords_only else engine.fields()
    rows = []
    for name in names:
        kind = engine.field_kind(name)
        if not keywords_only or kind == 'KEYWORD':
            rows.append({'name': name, 'type': kind or 'UNKNOWN'})
    return rows


@router.get('/health')
def health(service: SearchService = Depends(get_service)):
    return {'status': 'ok'}


@router.get('/info')
def info(service: SearchService = Depends(get_service)):
    with service.lock:
        engine = service.engine
        return {'name': 'nlp4j-local-search', 'version': package_version(),
                'index': service.index_name, 'language': engine.lang,
                'auto_analyze': engine.auto_analyze, 'count': engine.count(),
                'embedding': engine.embedding is not None,
                'max_upload_bytes': MAX_UPLOAD_BYTES,
                'max_result_window': MAX_WINDOW}


@router.get('/count')
@legacy_router.get('/count')
def count(service: SearchService = Depends(get_service)):
    with service.lock:
        return {'count': service.engine.count()}


@router.get('/fields')
def fields(service: SearchService = Depends(get_service)):
    with service.lock:
        return {'fields': _field_rows(service.engine)}


@legacy_router.get('/fields')
def legacy_fields(service: SearchService = Depends(get_service)):
    with service.lock:
        return {'fields': _field_rows(service.engine, keywords_only=True)}


class LegacySearchRequest(BaseModel):
    query: str
    limit: int = 10


@legacy_router.post('/search')
def legacy_search(req: LegacySearchRequest, service: SearchService = Depends(get_service)):
    if not req.query.strip():
        raise HTTPException(400, 'query must not be empty')
    if req.limit < 1:
        raise HTTPException(400, 'limit must be greater than 0')
    with service.lock:
        try:
            hits = service.engine.search(req.query, limit=req.limit)
            return {'total': service.engine.count(req.query), 'results': [
                {'id': h.id, 'body': h.body, 'score': h.score} for h in hits]}
        except Exception as exc:
            raise _failure(exc) from exc


class SearchRequest(BaseModel):
    query: str = ''
    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0, le=MAX_WINDOW)
    filters: dict[str, str] = Field(default_factory=dict)
    mode: str = 'keyword'


def _validate_filters(engine, filters):
    for name in filters:
        if engine.field_kind(name) != 'KEYWORD':
            raise ValueError(f'Filter requires a KEYWORD field: {name}')


def _filter_query(filters):
    # Used only by the semantic API, whose filter is a Lucene expression.
    # Lexical search uses the engine's structured exact-match filters.
    clauses = []
    for key, value in filters.items():
        if not re.fullmatch(r'[A-Za-z0-9_.-]+', key):
            raise ValueError(f'Unsupported field name for semantic filter: {key}')
        quoted = value.replace('\\', '\\\\').replace('"', '\\"')
        clauses.append(f'{key}:"{quoted}"')
    return ' AND '.join(clauses) or None


def _hit(hit):
    data = getattr(hit, 'data', None)
    if isinstance(data, str):
        try:
            data = json.loads(data)
        except ValueError:
            pass
    return {'id': hit.id, 'body': hit.body, 'score': hit.score, 'data': data}


@router.post('/search')
def search(req: SearchRequest, service: SearchService = Depends(get_service)):
    started = time.perf_counter()
    if req.offset + req.limit > MAX_WINDOW:
        raise HTTPException(400, f'Result window must not exceed {MAX_WINDOW}')
    with service.lock:
        engine = service.engine
        try:
            _validate_filters(engine, req.filters)
            if req.mode == 'keyword':
                query = req.query.strip() or '*:*'
                # count and results are computed under a single lock.
                total = engine.count(None if query == '*:*' else query, filters=req.filters or None)
                hits = engine.search(query, limit=req.offset + req.limit, filters=req.filters or None)
                hits = hits[req.offset:req.offset + req.limit]
                relation = 'eq'
            elif req.mode == 'semantic':
                if engine.embedding is None:
                    raise ValueError('Semantic search requires --embedding')
                if not req.query.strip() or req.offset:
                    raise ValueError('Semantic search requires a query and offset=0')
                hits = engine.search_semantic(req.query, limit=req.limit, filter_query=_filter_query(req.filters))
                total = len(hits)
                relation = 'returned'  # KNN is not a total-match count.
            else:
                raise ValueError('mode must be keyword or semantic')
            return {'total': total, 'total_relation': relation, 'offset': req.offset,
                    'results': [_hit(h) for h in hits],
                    'elapsed_ms': round((time.perf_counter()-started)*1000, 2)}
        except Exception as exc:
            raise _failure(exc) from exc


def _terms(engine, field, *, size=20, query=None, filters=None):
    if engine.field_kind(field) != 'KEYWORD':
        raise ValueError(f'Field is not an aggregatable KEYWORD: {field}')
    kwargs = {'size': size}
    if query:
        kwargs['query'] = query
    if filters:
        kwargs['filters'] = filters
    data = engine.aggregate(field, **kwargs)
    return {'field': field, 'buckets': [
        {'key': str(b['key']), 'doc_count': int(b['doc_count'])}
        for b in data['aggregations'][field]['buckets']]}


@router.get('/aggregate/{field}')
@legacy_router.get('/aggregate/{field}')
def aggregate(field: str, service: SearchService = Depends(get_service)):
    with service.lock:
        try:
            return _terms(service.engine, field)
        except Exception as exc:
            raise _failure(exc) from exc


class AggregateRequest(BaseModel):
    field: str
    query: str = ''
    filters: dict[str, str] = Field(default_factory=dict)
    size: int = Field(default=20, ge=1, le=100)


@router.post('/aggregate')
def aggregate_query(req: AggregateRequest, service: SearchService = Depends(get_service)):
    with service.lock:
        try:
            _validate_filters(service.engine, req.filters)
            return _terms(service.engine, req.field, size=req.size,
                          query=req.query.strip() or None, filters=req.filters)
        except Exception as exc:
            raise _failure(exc) from exc


class HistogramRequest(BaseModel):
    field: str
    interval: str = 'month'
    query: str = ''
    filters: dict[str, str] = Field(default_factory=dict)


@router.post('/date_histogram')
def histogram(req: HistogramRequest, service: SearchService = Depends(get_service)):
    with service.lock:
        try:
            _validate_filters(service.engine, req.filters)
            if service.engine.field_kind(req.field) != 'DATE' or req.interval not in ('year','month','hour'):
                raise ValueError('Select a DATE field and year, month or hour interval')
            buckets = service.engine.date_histogram(req.field, req.interval,
                        query=req.query.strip() or None, filters=req.filters or None)
            return {'field': req.field, 'interval': req.interval, 'buckets': [asdict(b) for b in buckets]}
        except Exception as exc:
            raise _failure(exc) from exc


class RelativeRateRequest(BaseModel):
    field: str
    query: str
    candidate_size: int = Field(default=1000, ge=1, le=10000)


@router.post('/relative_rate')
def relative_rate(req: RelativeRateRequest, service: SearchService = Depends(get_service)):
    with service.lock:
        try:
            if not req.query.strip():
                raise ValueError('A Lucene query is required')
            return asdict(service.engine.relative_rate_lucene(req.query, req.field, candidate_size=req.candidate_size))
        except Exception as exc:
            raise _failure(exc) from exc


@upload_router.post('/api/v1/upload')
@upload_router.post('/api/upload')
def upload_file(file: UploadFile, service: SearchService = Depends(get_service)):
    """Spool to a private directory, preserve basename, cap stored file size."""
    name = (file.filename or '').replace('\\', '/').rsplit('/', 1)[-1]
    if name in ('', '.', '..') or '\x00' in name:
        raise HTTPException(400, 'Invalid filename')
    lower = name.lower()
    suffix = next((ext for ext in ('.csv.gz', '.json.gz', '.jsonl.gz', '.csv', '.json', '.jsonl', '.pdf', '.docx', '.pptx') if lower.endswith(ext)), None)
    if suffix is None:
        raise HTTPException(400, 'Unsupported file type')
    try:
        with tempfile.TemporaryDirectory(prefix='nlp4j-upload-') as folder:
            path = Path(folder) / ('upload' + suffix)
            size = 0
            with path.open('wb') as target:
                while chunk := file.file.read(1024 * 1024):
                    size += len(chunk)
                    if size > MAX_UPLOAD_BYTES:
                        raise HTTPException(413, 'File exceeds 100 MiB upload limit')
                    target.write(chunk)
            with service.lock:
                result = FileIndexer().index_file(path, service.engine, commit=True, source_name=name)
        return {'status': 'indexed' if result.success else ('skipped' if result.skipped else 'error'),
                'file_name': name, 'file_type': result.file_type,
                'pages_indexed': result.pages_indexed, 'elapsed_seconds': result.elapsed_seconds,
                'error': result.error}
    except HTTPException:
        raise
    except Exception as exc:
        raise _failure(exc) from exc
    finally:
        file.file.close()
