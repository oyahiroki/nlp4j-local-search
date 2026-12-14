nlp4j-local-search/src/nlp4j_local_search/server/README.md

# nlp4j-local-search — REST API Server

An Elasticsearch / OpenSearch-style REST API server for [nlp4j-local-search](https://github.com/oyahiroki/nlp4j-local-search).

[← Project README](../../../README.md) · [Query DSL](../../../docs/query-dsl.md) · [Python API](../../../docs/python-api.md)

---

## Installation

```bash
pip install "nlp4j-local-search[server]"
```

`httpx` is also required when running the test suite:

```bash
pip install "nlp4j-local-search[server]" httpx
```

---

## Unified server (0.10.0)

```bash
nlp4j-local-search serve --lang ja --data mydata.jsonl.gz
```

Open `/` for the search application, `/docs` for Swagger UI, or call the OpenSearch-style endpoints on the same index. `serve --no-webui` retains a JSON root response. The legacy command below also retains this response and its required `--lang` option. Both modes provide the versioned NLP4J JSON API; see [application guide](../web_simple/README.md).

## Quick Start — legacy API launcher

```bash
nlp4j-local-search-server api --lang ja --index myindex --data mydata.jsonl.gz
```

The `api` subcommand is required. Options:

| Option | Default | Description |
|---|---|---|
| `--lang` | *(required)* | Language: `ja` or `en` |
| `--index` | `default` | Index name used in URL paths |
| `--data` | *(none)* | Path to a `.jsonl` or `.jsonl.gz` data file to load on startup |
| `--auto-analyze` | `false` | Enable NLP4J automatic text analysis |
| `--host` | `127.0.0.1` | Bind address |
| `--port` | `9200` | Bind port |

---

## Swagger UI

Starting the server automatically enables Swagger UI — no extra installation or configuration required.

| URL | Description |
|---|---|
| `http://localhost:9200/docs` | **Swagger UI** — browse and execute API requests in the browser |
| `http://localhost:9200/redoc` | ReDoc — alternative documentation viewer |
| `http://localhost:9200/openapi.json` | Raw OpenAPI schema (JSON) |

All endpoints (`/_search`, `/_count`, `/_mapping`) are listed in the UI and can be
called directly from the browser.

### How it works

FastAPI inspects the route definitions in `app.py` and the Pydantic models in
`models.py` at startup, then generates an OpenAPI schema automatically.
Swagger UI reads that schema to render the documentation and request forms.

```
app.py  (route definitions)
models.py  (Pydantic models)
        ↓  auto-analysed by FastAPI
OpenAPI schema  (/openapi.json)
        ↓
Swagger UI  (/docs)
```

> **Note:** Swagger UI loads its JavaScript from a CDN.
> In offline environments `/docs` may not render correctly.

---

## Endpoints

### `GET /`

Returns server info.

```json
{
  "name": "nlp4j-local-search",
  "cluster_name": "nlp4j-local-search",
  "version": { "distribution": "nlp4j-local-search" },
  "tagline": "Local Lucene search with NLP4J",
  "capabilities": {
    "embedding": false,
    "vector_fields": []
  }
}
```

---

### `GET /{index}/_mapping`

Returns field mapping for the index.

```bash
curl http://localhost:9200/myindex/_mapping
```

```json
{
  "myindex": {
    "mappings": {
      "properties": {
        "text_ja": { "type": "text" },
        "maker_s": { "type": "keyword" },
        "vector":  { "type": "dense_vector", "dims": 1024, "similarity": "cosine" }
      }
    }
  }
}
```

---

### `GET /{index}/_search?q=...&size=10&from=0`

Full-text search via query string parameter.

```bash
curl "http://localhost:9200/myindex/_search?q=fuse+replacement&size=5"
```

---

### `POST /{index}/_search`

Search using a Query DSL body.

**Response format** (all search variants):

```json
{
  "took": 3,
  "timed_out": false,
  "_shards": { "total": 1, "successful": 1, "skipped": 0, "failed": 0 },
  "hits": {
    "total": { "value": 42, "relation": "eq" },
    "max_score": 1.23,
    "hits": [
      {
        "_index": "myindex",
        "_id": "doc1",
        "_score": 1.23,
        "_source": { "body": "...", "maker_s": "NISSAN" }
      }
    ]
  }
}
```

---

### `GET /{index}/_count?q=...`

### `POST /{index}/_count`

Returns the number of matching documents.

```json
{ "count": 123, "_shards": { "total": 1, "successful": 1, "skipped": 0, "failed": 0 } }
```

---

## Query DSL

See the [Query DSL Guide](../../../docs/query-dsl.md) for supported query forms (`match_all`, `match`, `knn`, `term`, `range`, `query_string`, `bool`), `_source` filtering, pagination and current limitations.

---

## Architecture

```
REST Query DSL
      ↓
 QueryPlanner
      ↓
  SearchPlan
  ├─ LexicalSearchPlan  → SearchEngine.search()
  └─ VectorSearchPlan   → SearchEngine.search_vector()
                               ↓
                         Lucene / HNSW
```

`QueryPlanner` inspects the field type via `SearchEngine.field_kind()` (or
`field_info()` if available) and produces the appropriate plan.  The FastAPI
layer never needs to know whether a query is lexical or vector.

---

## Programmatic Usage

```python
from nlp4j_local_search import SearchEngine
from nlp4j_local_search.server import create_app, ServerConfig

config = ServerConfig(lang="ja", index_name="myindex", data_path="data.jsonl.gz")
app = create_app(config)

# Use with uvicorn:
# uvicorn.run(app, host="127.0.0.1", port=9200)
```

---

## Running Tests

```bash
pip install -e ".[server]" httpx pytest
pytest tests/server/
```

Tests in `tests/server/` are JVM-free — `SearchEngine` is mocked.
