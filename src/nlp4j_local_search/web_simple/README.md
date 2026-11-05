# Simple Web UI

A lightweight browser-based search interface for `nlp4j-local-search`.  
Two-tab single-page app (vanilla JS) served by FastAPI + uvicorn.

## Installation

```bash
pip install "nlp4j-local-search[web]"
```

## Quick Start

```bash
# Empty index (Japanese)
nlp4j-local-search-web

# Pre-load a JSONL dataset
nlp4j-local-search-web --lang ja --data data.jsonl.gz

# Custom host / port
nlp4j-local-search-web --host 0.0.0.0 --port 3000
```

Open the browser at `http://127.0.0.1:8080` (default).

## CLI Options

| Option | Default | Description |
|---|---|---|
| `--lang` | `ja` | Search language (`ja` or `en`) |
| `--data` | — | JSONL / JSONL.GZ file to load at startup |
| `--host` | `127.0.0.1` | Bind host |
| `--port` | `8080` | Bind port |
| `--jvm-arg` | — | Extra JVM arguments (e.g. `--jvm-arg=-Xmx8g`, repeatable) |

## UI Features

### Search Tab

- Full-text keyword search with configurable result limit.
- Displays total hit count and each result's ID, score, and body text.

### Upload Tab

- Upload a file (CSV, JSON, JSONL, PDF, Word, PowerPoint) from the browser.
- The file is indexed on the server and the result (pages indexed, elapsed time) is shown.

## REST API

The server exposes a JSON API under `/api`:

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/count` | Total document count |
| `GET` | `/api/fields` | Aggregatable KEYWORD fields |
| `GET` | `/api/aggregate/{field}` | Top-20 buckets for a KEYWORD field |
| `POST` | `/api/search` | Full-text search |
| `POST` | `/api/upload` | Upload and index a file |

### POST /api/search

Request body:

```json
{ "query": "京都", "limit": 10 }
```

Response:

```json
{
  "total": 42,
  "results": [
    { "id": "doc1", "body": "京都市には…", "score": 1.23 }
  ]
}
```

### POST /api/upload

Multipart form upload (`file` field).  
Returns `IndexFileResult` JSON:

```json
{
  "path": "/tmp/report.pdf",
  "file_type": "pdf",
  "pages_indexed": 12,
  "elapsed_seconds": 4.23,
  "skipped": false,
  "error": null
}
```

Swagger UI is available at `http://127.0.0.1:8080/docs`.

## Related

- [File Indexer](../file_indexer/README.md)
- [REST API Server](../server/README.md)
- [Python API](../../../../docs/python-api.md)
