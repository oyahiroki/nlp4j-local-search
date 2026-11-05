nlp4j-local-search/src/nlp4j_local_search/mcp/README.md

# nlp4j-local-search — MCP Server

A [Model Context Protocol (MCP)](https://modelcontextprotocol.io/) server for [nlp4j-local-search](https://github.com/oyahiroki/nlp4j-local-search).
Exposes the full search engine capability — full-text search, aggregation, CRUD, schema inspection, and JVM diagnostics — as MCP tools that any MCP-compatible client (Claude Desktop, etc.) can invoke directly.

[← Project README](../../../README.md) · [Python API](../../../docs/python-api.md) · [REST API](../server/README.md) · [日本語](README_ja.md) · [Bob Integration](README_bob.md)

---

## Installation

```bash
pip install "nlp4j-local-search[mcp]"
```

---

## Quick Start

### stdio transport (Claude Desktop and similar)

```bash
nlp4j-local-search-mcp stdio --lang ja
```

### HTTP SSE transport

```bash
nlp4j-local-search-mcp sse --lang ja --host 127.0.0.1 --port 8765
```

---

## CLI Reference

### Subcommands

| Subcommand | Transport | Use case |
|---|---|---|
| `stdio` | Standard I/O | Claude Desktop, local MCP clients |
| `sse` | HTTP Server-Sent Events | Remote clients, web integrations |

### Common options

| Option | Default | Description |
|---|---|---|
| `--lang` | `ja` | Index language: `ja` or `en` |
| `--data PATH` | *(none)* | Load a `.jsonl` / `.jsonl.gz` file into the index on startup |
| `--index-dir DIR` | *(none)* | Open a previously saved index directory (`save_index_to()`) |
| `--auto-analyze` | `false` | Enable NLP4J automatic morphological analysis |
| `--jvm-arg ARG` | *(none)* | JVM startup argument (repeatable, e.g. `--jvm-arg=-Xmx8g`) |

### SSE-only options

| Option | Default | Description |
|---|---|---|
| `--host` | `127.0.0.1` | Bind address |
| `--port` | `8765` | Bind port |

### Engine initialisation modes

Exactly one of the following modes applies at startup:

| Mode | Trigger | Behaviour |
|---|---|---|
| Load from file | `--data PATH` | Creates a fresh engine and loads the JSONL file |
| Open saved index | `--index-dir DIR` | Restores a previously saved Lucene index from disk |
| Empty engine | *(neither)* | Starts with an empty index; documents are added via `add_document` / `load_data` tools |

> **Note:** `--data` and `--index-dir` are mutually exclusive in practice — if both are provided, `--index-dir` takes precedence.

---

## Claude Desktop Configuration

Add the following entry to your `claude_desktop_config.json` (or workspace `mcp.json`):

```json
{
  "mcpServers": {
    "nlp4j-local-search": {
      "command": "nlp4j-local-search-mcp",
      "args": ["stdio", "--lang", "ja", "--data", "/path/to/data.jsonl.gz"]
    }
  }
}
```

To open a saved index instead of loading a file:

```json
{
  "mcpServers": {
    "nlp4j-local-search": {
      "command": "nlp4j-local-search-mcp",
      "args": ["stdio", "--lang", "ja", "--index-dir", "/path/to/saved-index", "--jvm-arg", "-Xmx8g"]
    }
  }
}
```

---

## Available Tools

### Search

| Tool | Description |
|---|---|
| `search` | Full-text search using Lucene Query Parser syntax |
| `search_semantic` | Semantic vector search — converts the query text via Embedding (requires `--embedding` at startup) |
| `validate_query` | Validates a Lucene query string and returns any parse errors |

#### `search`

```
query  : str        Lucene query (e.g. "高橋留美子 AND 星", "category_s:tech")
limit  : int = 10   Maximum number of results to return
```

Returns a JSON array:

```json
[
  { "id": "doc-1", "body": "...", "score": 3.14, "data": null },
  ...
]
```

#### `search_semantic`

```
query  : str        Natural-language query text
limit  : int = 10   Maximum number of results
```

Returns the same JSON array format as `search`.

#### `validate_query`

```
query  : str   Lucene query string to validate
```

```json
{ "valid": true }
{ "valid": false, "message": "Cannot parse ..." }
```

---

### CRUD

| Tool | Description |
|---|---|
| `add_document` | Add a single document to the index (does not auto-commit) |
| `add_documents` | Add multiple documents in one call (does not auto-commit) |
| `delete_document` | Delete a document by ID (does not auto-commit) |
| `commit` | Commit all pending index changes |
| `load_data` | Load a JSONL / JSONL.GZ file into the index |

#### `add_document`

```
doc_id  : str          Document ID
body    : str          Main text content
fields  : str = "{}"   Additional fields as a JSON object string
                       (e.g. '{"category_s": "tech", "year_i": 2025}')
```

```json
{ "status": "added", "id": "doc-1" }
```

#### `add_documents`

```
documents : str   JSON array string.
                  Each element: {"id": "...", "body": "...", "fields": {...}}
```

```json
{ "status": "added", "count": 5 }
```

#### `delete_document`

```
doc_id : str   ID of the document to delete
```

```json
{ "status": "deleted", "id": "doc-1" }
```

#### `commit`

No arguments.

```json
{ "status": "committed" }
```

#### `load_data`

```
path : str   Path to a .jsonl or .jsonl.gz file
```

```json
{ "status": "loaded", "read_count": 1000, "loaded_count": 1000, "elapsed_seconds": 2.34 }
```

---

### Aggregation

| Tool | Description |
|---|---|
| `count` | Return document count, optionally filtered by a Lucene query |
| `aggregate` | Terms aggregation on a KEYWORD / INTEGER / DATE field |
| `view_field` | Human-readable value distribution for a field |
| `date_histogram` | Histogram over a DATE field |
| `relative_rate` | Characteristic-term extraction for documents matching a Lucene query |

#### `count`

```
query : str = ""   Lucene filter query (empty = all documents)
```

```json
{ "count": 42 }
```

#### `aggregate`

```
field : str          Field name (must be aggregatable)
size  : int = 10     Top-N buckets to return
query : str = ""     Optional Lucene filter query
```

```json
{ "buckets": [{ "key": "tech", "doc_count": 120 }, ...] }
```

#### `view_field`

```
field    : str          Field name
query    : str = ""     Optional Lucene filter query
size     : int = 10     Number of top values to show
interval : str = ""     DATE histogram interval ("year", "month", "day")
```

Returns a formatted text table (output of `ViewResult.__str__()`).

#### `date_histogram`

```
field    : str          DATE field name
interval : str          Aggregation interval ("year", "month", "day", "hour")
query    : str = ""     Optional Lucene filter query
```

```json
{ "buckets": [{ "key": "2024", "doc_count": 300 }, ...] }
```

#### `relative_rate`

```
lucene_query   : str            Query defining the target document set
field          : str            Field to analyse
candidate_size : int = 1000     Number of candidate values to evaluate
```

```json
{
  "buckets": [
    { "key": "Nissan", "count": 42, "all_count": 120, "relative_rate": 3.5 },
    ...
  ]
}
```

---

### Schema

| Tool | Description |
|---|---|
| `fields` | List all field names in the index |
| `field_info` | Detailed type information for a single field |
| `aggregatable_fields` | List fields available for aggregation |
| `fields_summary` | Coverage, unique-value counts, and sample values for all fields |

#### `fields` / `aggregatable_fields`

```json
{ "fields": ["body", "category_s", "year_i", "created_dt", "vector"] }
```

#### `field_info`

```
field : str   Field name
```

```json
{
  "name": "category_s",
  "type": "KEYWORD",
  "stored": true,
  "aggregatable": true,
  "sortable": true,
  "range": false,
  "multi_valued": false,
  "dimension": null,
  "similarity": null,
  "model": null
}
```

#### `fields_summary`

Returns a formatted text table (output of `FieldsSummary.__str__()`).

---

### System

| Tool | Description |
|---|---|
| `engine_info` | Document count, embedding status, and JVM heap memory |
| `jvm_memory` | JVM heap memory details (max / total / used / free) |
| `save_index` | Persist the current index to disk |

#### `engine_info`

```json
{
  "document_count": 1097340,
  "embedding_enabled": false,
  "jvm_memory": {
    "max_heap_mb": 7962,
    "total_heap_mb": 512,
    "used_heap_mb": 124,
    "free_heap_mb": 388
  }
}
```

#### `jvm_memory`

```json
{ "max_heap_mb": 7962, "total_heap_mb": 512, "used_heap_mb": 124, "free_heap_mb": 388 }
```

#### `save_index`

```
path : str   Destination directory path
```

```json
{ "status": "saved", "path": "./my-saved-index" }
```

---

## Architecture

```
MCP Client (Claude Desktop, etc.)
        │  stdio or HTTP SSE
        ▼
 nlp4j-local-search-mcp
        │
        ├── main.py            CLI entry point (argparse)
        ├── engine_holder.py   SearchEngine singleton
        ├── server.py          MCPServer + tool registration
        └── tools/
            ├── search.py      search, search_semantic, validate_query
            ├── crud.py        add_document, add_documents, delete_document, commit, load_data
            ├── aggregate.py   count, aggregate, view_field, date_histogram, relative_rate
            ├── schema.py      fields, field_info, aggregatable_fields, fields_summary
            └── system.py      engine_info, jvm_memory, save_index
                    │
                    ▼
             SearchEngine (JPype / Apache Lucene)
```

### SearchEngine lifecycle

The `SearchEngine` instance is created once when the server process starts (`engine_holder.initialize_engine()`), shared across all tool calls, and never recreated.

> **JVM constraint:** The JVM can only be started once per process. The `--jvm-arg` option (e.g. `--jvm-arg=-Xmx8g`) takes effect only on the first `SearchEngine` creation. Restarting the server process is required to change JVM settings.

### Error handling

All tools catch exceptions internally and return a JSON error object rather than raising:

```json
{ "error": "SearchEngine is not initialized. Call initialize_engine() first." }
```

---

## Programmatic Usage

```python
from nlp4j_local_search.mcp.engine_holder import initialize_engine
from nlp4j_local_search.mcp.server import create_mcp_server

initialize_engine(lang="ja", data_path="data.jsonl.gz")
mcp = create_mcp_server()
mcp.run(transport="stdio")
```

---

## Related Documentation

- [Project README](../../../README.md)
- [Python API](../../../docs/python-api.md)
- [REST API Server](../server/README.md)
- [Data Processing](../data/README.md)
- [CLI Reference](../cli/README.md)
