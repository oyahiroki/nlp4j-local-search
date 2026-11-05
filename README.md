![Python](https://img.shields.io/badge/python-3.9%2B-blue)
![License](https://img.shields.io/badge/license-Apache--2.0-green)

# nlp4j-local-search

English | [日本語](README_ja.md)

**Use Apache Lucene from Python without running Elasticsearch, OpenSearch, Solr, or Docker.**

`nlp4j-local-search` is a lightweight in-memory Lucene-based search library for Python, with a Python API, two interactive CLIs, an optional REST server, an MCP server, and a file indexer. It is useful for NLP experiments, RAG prototypes, notebooks, and temporary search indexes.

## Why use it?

- Run local Lucene indexing and search directly inside Python.
- Search Japanese and English text.
- Combine keyword queries, filters, aggregations, and KNN vectors.
- Inspect JSONL datasets through an interactive shell.
- Expose search through an optional OpenSearch-style REST interface.
- **[0.9]** Connect any MCP client (Claude Desktop, IBM Bob, …) directly to your local search engine.
- **[0.9]** Index CSV, JSON, JSONL, PDF, Word, and PowerPoint files with a single call.

## Installation

```bash
pip install nlp4j-local-search
```

For the REST server:

```bash
pip install "nlp4j-local-search[server]"
```

For the MCP server:

```bash
pip install "nlp4j-local-search[mcp]"
```

For PDF / Word / PowerPoint indexing (via [docling](https://github.com/DS4SD/docling)):

```bash
pip install "nlp4j-local-search[file-indexer]"
```

Requirements: Python 3.9 or later, Java 21 or later, and `jpype1` (installed as a dependency).

> **Note:** The MCP server (`pip install "nlp4j-local-search[mcp]"`) requires **Python 3.10 or later** due to the MCP SDK dependency.

## Quick Start — Python

```python
from nlp4j_local_search import SearchEngine

with SearchEngine("ja") as engine:
    engine.add("1", "東京都は日本の都道府県のひとつです")
    engine.add("2", "京都は日本の都市です")
    engine.add("3", "京都市には任天堂の本社があります")
    engine.commit()
    for result in engine.search("京都", limit=10):
        print(result.id, result.body, result.score)
```

→ Full API reference: [Python API](docs/python-api.md)

## Quick Start — Search CLI

```bash
nlp4j-local-search --lang ja
```

```text
>> load("data.jsonl.gz")
>> count
>> search("京都", 5)
>> exit
```

→ Full reference: [Command-Line Interfaces](src/nlp4j_local_search/cli/README.md)

## Quick Start — Data CLI

```bash
nlp4j-data
```

```text
>> data sample.jsonl
>> attrs
>> head 1
>> exit
```

→ Full reference: [Data Processing](src/nlp4j_local_search/data/README.md)

## Quick Start — REST API

```bash
nlp4j-local-search-server api --lang ja --index myindex --data mydata.jsonl.gz
```

Open Swagger UI at `http://localhost:9200/docs` after starting the server. Port 9200 is used intentionally to match the OpenSearch/Elasticsearch default.

→ Full reference: [REST API Server](src/nlp4j_local_search/server/README.md)

## Quick Start — MCP Server  *(0.9)*

Connect Claude Desktop or IBM Bob to your local search engine over the Model Context Protocol.

```bash
# stdio transport (Claude Desktop / IBM Bob)
nlp4j-local-search-mcp stdio --lang ja --data mydata.jsonl.gz

# HTTP SSE transport
nlp4j-local-search-mcp sse --lang ja --data mydata.jsonl.gz --port 8765
```

**Claude Desktop** — add to `claude_desktop_config.json`:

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

The server exposes **20 MCP tools** covering search, CRUD, aggregation, schema inspection, and JVM diagnostics.

→ Full reference: [MCP Server](src/nlp4j_local_search/mcp/README.md) · [Bob Integration](src/nlp4j_local_search/mcp/README_bob.md) · [日本語](src/nlp4j_local_search/mcp/README_ja.md)

## Quick Start — File Indexer  *(0.9)*

Index CSV, JSON, JSONL files without any extra dependency.
Index PDF, Word (.docx), and PowerPoint (.pptx) files with docling.

```python
from nlp4j_local_search import SearchEngine

with SearchEngine("ja") as engine:
    # Data files — no extra install required
    engine.index_file("records.csv")
    engine.index_file("dataset.jsonl")

    # Document files — requires pip install "nlp4j-local-search[file-indexer]"
    engine.index_file("report.pdf")       # indexed page by page
    engine.index_file("slides.pptx")

    # Entire directory
    engine.index_directory("./docs", pattern="*.pdf", recursive=True)

    # Search across all indexed content
    for result in engine.search("第3章"):
        print(result.id, result.score)
        # result.id format: {md5}_{page_number:04d}
```

Each indexed page is stored with the following metadata fields:

| Field | Type | Description |
|---|---|---|
| `file_name_s` | KEYWORD | Filename (e.g. `report.pdf`) |
| `file_path_s` | KEYWORD | Absolute file path |
| `file_md5_s` | KEYWORD | MD5 of the file content |
| `file_created_dt` | DATE | File creation time (UTC) |
| `file_modified_dt` | DATE | File modification time (UTC) |
| `file_size_i` | INTEGER | File size in bytes |
| `file_type_s` | KEYWORD | `pdf`, `docx`, `pptx`, `csv`, `json`, `jsonl` |
| `page_number_i` | INTEGER | Page / record number (1-based) |
| `page_total_i` | INTEGER | Total pages / records in the file |

→ Full reference: [File Indexer](src/nlp4j_local_search/file_indexer/README.md) · [Python API](docs/python-api.md)

From the **Search CLI**:

```text
>> load("base.jsonl")
>> index_file("report.pdf")
Indexed  /abs/path/report.pdf  [pdf]  12 pages  4.23s

>> index_directory("./docs", pattern="*.pdf", recursive=True)
Directory : /abs/path/docs
Total     : 10 files
Indexed   : 9 files  (423 pages)
...
```

## Quick Start — Simple Web UI

```bash
nlp4j-local-search-web --lang ja --data mydata.jsonl.gz
```

Open `http://127.0.0.1:8080` in your browser. The UI has two tabs:

- **Search** — full-text keyword search with hit count and scored results.
- **Upload** — upload CSV / JSON / JSONL / PDF / Word / PowerPoint files to index them on the server.

```bash
pip install "nlp4j-local-search[web]"
```

→ Full reference: [Simple Web UI](src/nlp4j_local_search/web_simple/README.md)

## Documentation

| Topic | Guide |
|---|---|
| Python API: documents, search, filtering, aggregation and `view()` | [Python API](docs/python-api.md) |
| KNN, named vector fields and embedding-based text search | [Vector Search](docs/vector-search.md) |
| OpenSearch-style JSON queries | [Query DSL](docs/query-dsl.md) |
| Search CLI and JSONL transformation CLI | [Command-Line Interfaces](src/nlp4j_local_search/cli/README.md) |
| JSONL data preparation | [Data Processing](src/nlp4j_local_search/data/README.md) |
| REST server startup, endpoints and Swagger UI | [REST API Server](src/nlp4j_local_search/server/README.md) · [日本語](src/nlp4j_local_search/server/README_ja.md) |
| **File Indexer — CSV, JSON, JSONL, PDF, Word, PowerPoint** | [File Indexer](src/nlp4j_local_search/file_indexer/README.md) |
| **Simple Web UI — browser search and upload** | [Simple Web UI](src/nlp4j_local_search/web_simple/README.md) |
| **MCP server — Claude Desktop / IBM Bob integration** | [MCP Server](src/nlp4j_local_search/mcp/README.md) · [日本語](src/nlp4j_local_search/mcp/README_ja.md) |
| **MCP server — IBM Bob specific setup** | [Bob Integration](src/nlp4j_local_search/mcp/README_bob.md) |

## What's New

### 0.9.0 — MCP Server and File Indexer

**MCP Server** (`pip install "nlp4j-local-search[mcp]"`)

- New command `nlp4j-local-search-mcp` with `stdio` and `sse` transport subcommands.
- 20 MCP tools: `search`, `search_semantic`, `validate_query`, `add_document`, `add_documents`, `delete_document`, `commit`, `load_data`, `count`, `aggregate`, `view_field`, `date_histogram`, `relative_rate`, `fields`, `field_info`, `aggregatable_fields`, `fields_summary`, `engine_info`, `jvm_memory`, `save_index`.
- Engine initialisation via `--data`, `--index-dir`, or empty engine.
- IBM Bob integration guide: [`src/nlp4j_local_search/mcp/README_bob.md`](src/nlp4j_local_search/mcp/README_bob.md).

**File Indexer** (`pip install "nlp4j-local-search[file-indexer]"` for PDF/Word/PowerPoint)

- New `engine.index_file(path)` and `engine.index_directory(path, pattern=, recursive=)` Python API.
- Data files (`.csv`, `.json`, `.jsonl`) — no extra dependencies; each row/record is one document.
- Document files (`.pdf`, `.docx`, `.pptx`) — converted page-by-page to Markdown via [docling](https://github.com/DS4SD/docling).
- File-level metadata fields (`file_name_s`, `file_md5_s`, `file_created_dt`, `file_modified_dt`, `file_size_i`, `file_type_s`) and page-level metadata fields (`page_number_i`, `page_total_i`) attached to every document.
- `index_file` and `index_directory` commands added to the **Search CLI** and **Data CLI**.
- `index_file` and `index_directory` MCP tools added.

### Earlier versions

See [PyPI release history](https://pypi.org/project/nlp4j-local-search/#history) for details.

## Design

Indexes are in memory by default: convenient for temporary experiments, notebooks, tests, and proof-of-concept workflows. They are not saved to disk automatically. The implementation uses Java and Apache Lucene internally; the public library interface is Python-first.

## Google Colab

```python
!pip install nlp4j-local-search
```

Then follow the Python Quick Start above. The in-memory index is lost if the notebook runtime is reset.

## Project status

The project is evolving; API details may change between versions. For the current release, see [PyPI](https://pypi.org/project/nlp4j-local-search/).

## Development

```bash
git clone https://github.com/oyahiroki/nlp4j-local-search.git
cd nlp4j-local-search
pip install -e .
```

## License

Apache License 2.0.

## Author

Hiroki Oya · [GitHub](https://github.com/oyahiroki)
