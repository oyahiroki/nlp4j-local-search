# NLP4J Local Search Application

A browser-based search and text analytics application backed by one local SearchEngine (FastAPI + Uvicorn). The original `web_simple` package path is retained for compatibility. HTML, vanilla JavaScript, Bootstrap 5.1.1 and NLP4J branding are bundled locally; the application makes no external network requests for its UI. The optional FastAPI Swagger UI may load its own assets from a CDN.

## Start

```bash
python -m pip install "nlp4j-local-search[server]"
nlp4j-local-search serve --lang ja --data mydata.jsonl.gz
```

Open http://127.0.0.1:9200/. Use `--auto-analyze` for NLP4J analysis fields, `--index-dir ./saved-index` instead of `--data` for a saved index, or `--jvm-arg=-Xmx8g` to set JVM options. Use `--port` to change the port. Install `nlp4j-local-search-embedding` and pass `--embedding` for semantic search (requires a compatible embedding index/model). The legacy `nlp4j-local-search-web` command defaults to 8080 and auto-analysis on. `[web]` remains an alias for the HTTP dependencies.

## Application pages

| Page | Features |
|---|---|
| Search | Lucene query or optional semantic search, exact-match KEYWORD filters, hit count and paging (keyword search only), document JSON and download current page. |
| Data | Index files (CSV/JSON/JSONL, including gzip, PDF/DOCX/PPTX) and inspect fields. PDF/Office requires `[file-indexer]`. |
| Analysis | Terms aggregation, date histogram (year/month/hour), relative rate. Analysis query is independent of Search filters. |
| API | Endpoint reference, example request and Swagger UI. |
| About | Index metadata and package version. |

An empty query in keyword mode browses all documents. Search result paging has a 10,000-document window and a maximum page size of 100. Semantic results report the returned nearest neighbors, not the total number of matching documents. Semantic facets describe the collection, not an inferred KNN total. Indexes are normally in-memory, not automatically saved by the UI. Upload uses the existing FileIndexer. JSONL and JSONL.GZ files are indexed as one structured document per nonblank line, with original field names and values (including an existing `id` and `body`). Missing IDs are generated from the file MD5 and record number; file metadata is added only for absent fields. Field types follow the existing SearchEngine schema and naming conventions. No synthetic body is generated if the record has no body. With `--embedding`, a missing vector is generated from the first nonempty string in `body`, `text`, `text_ja`, or `text_en`, when available; JSONL records are not split into chunk documents. Unlike upload, the raw dataset loader (`--data`) does not add file metadata. CSV, JSON, PDF and Office file handling is unchanged.

## Versioned REST API

| Method | Endpoint | Input / purpose |
|---|---|---|
| GET | `/api/v1/info` | Index name, language, count, package version, analysis and embedding flags |
| GET | `/api/v1/health` | Readiness |
| GET | `/api/v1/count` | Total document count |
| GET | `/api/v1/fields` | Field names and types |
| POST | `/api/v1/search` | `query`, `limit`, `offset`, `mode` (`keyword`/`semantic`), `filters` (field-value object) |
| POST | `/api/v1/aggregate` | `field`, `query`, `filters`, `size` |
| GET | `/api/v1/aggregate/{field}` | Top 20 values |
| POST | `/api/v1/date_histogram` | `field`, `interval`, `query`, `filters` |
| POST | `/api/v1/relative_rate` | `field`, `query`, `candidate_size` |
| POST | `/api/v1/upload` | Multipart form `file` |
| GET | `/api/v1/cluster` | Legacy cluster-style metadata |

```bash
curl -X POST http://127.0.0.1:9200/api/v1/search \
  -H 'Content-Type: application/json' \
  -d '{"query":"京都","limit":20,"offset":0,"mode":"keyword","filters":{}}'
```

The result includes `total`, `total_relation` (`eq` or `returned`), `offset`, `elapsed_ms`, and `results` (`id`, `body`, `score`, `data`). `data` is stored metadata, when present. Legacy `/api/count`, `/api/fields`, `/api/aggregate/{field}`, `/api/search`, `/api/upload` keep their existing response shapes on successful requests. The new fields endpoint lists all fields; the legacy endpoint lists aggregatable KEYWORD fields only. See `/docs` for the live schema. The OpenSearch-style subset (`/{index}/_search`, `_count`, `_mapping`) uses the same engine.

## Security and persistence

Use trusted local data only. The upload handler limits each file copied to its private temporary directory to 100 MiB, removes the temporary copy, and records the client basename as a logical source (`upload://...`) rather than a nonexistent permanent path. It does not limit decompressed size, parsing cost, or total multipart body size before FastAPI's parser. Imports are not transactional. The app has no built-in authentication or TLS and is intended for localhost. Use a secured reverse proxy and request limits if exposing it beyond localhost. A separate MCP or shell process creates its own engine; it does not automatically share the HTTP index.
