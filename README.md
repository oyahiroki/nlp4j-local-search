# nlp4j-local-search

[![PyPI](https://img.shields.io/pypi/v/nlp4j-local-search)](https://pypi.org/project/nlp4j-local-search/)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Java](https://img.shields.io/badge/java-21%2B-orange)
![Lucene](https://img.shields.io/badge/Apache%20Lucene-10-blue)
[![License](https://img.shields.io/badge/license-Apache--2.0-green)](LICENSE)

**Local full-text search, vector search, and text analytics powered by Apache Lucene — from Python, the command line, or your browser.**

`nlp4j-local-search` brings Apache Lucene to Python through NLP4J and JPype. It can be used as an embedded search library or a standalone local search application, without running Elasticsearch, OpenSearch, Solr, or Docker.

It is designed for exploring local datasets, Japanese and English NLP, text mining, document search, notebooks, and retrieval-augmented generation (RAG) prototypes.

- Website: [NLP4J](https://nlp4j.org/)
- Package: [PyPI](https://pypi.org/project/nlp4j-local-search/)
- Source: [GitHub](https://github.com/oyahiroki/nlp4j-local-search)
- Documentation version: **0.10.0** (source tree; see PyPI for published releases)

## Overview

| Feature | Description |
|---|---|
| Full-text search | Lucene query syntax, Japanese and English text, exact-match filters, typed fields, ranges |
| Vector search | K-nearest-neighbor (KNN) search with supplied vectors, named vector fields, optional embedding-based semantic search |
| Text analytics | Terms aggregation, date histograms, relative rates, field summaries, automatic linguistic analysis |
| Data preparation | JSONL / JSONL.GZ loading, field selection and transformation, embedding generation, pipeline configuration |
| File indexing | CSV, JSON, JSONL and optional PDF, Word and PowerPoint parsing |
| Python API | Embedded `SearchEngine`, no HTTP service required |
| CLI | Interactive search and data preparation shells |
| Web application | Search, Data, Analysis, API and About pages |
| REST API | Versioned NLP4J JSON API and an Elasticsearch / OpenSearch-style search API subset |
| MCP server | Optional tools for search, indexing, aggregation and inspection from compatible MCP clients |
| Persistence | In-memory indexes by default; explicit save and reopen support |

## Installation

Requirements:

- Python 3.10 or later
- Java 21 or later (a JVM accessible to JPype; configure `JAVA_HOME` if necessary)
- `jpype1`, installed automatically as a Python dependency

```bash
python -m venv .venv
```

Activate the environment on Linux / macOS / WSL:

```bash
source .venv/bin/activate
```

```bash
python -m pip install nlp4j-local-search
java -version
nlp4j-local-search --version
nlp4j-local-search info
```

Optional components:

| Component | Installation |
|---|---|
| Web application and REST API | `python -m pip install "nlp4j-local-search[server]"` |
| MCP server | `python -m pip install "nlp4j-local-search[mcp]"` |
| PDF / DOCX / PPTX indexing | `python -m pip install "nlp4j-local-search[file-indexer]"` |
| Default embedding provider | `python -m pip install nlp4j-local-search-embedding` |

The `[web]` extra remains an alias for `[server]`. Install several extras together with `python -m pip install "nlp4j-local-search[server,mcp,file-indexer]"`.

The examples below use the 0.10.0 command layout. If an installed PyPI version does not yet include these commands, use the source installation described in [Development](#development).

## Quick Start — Web Application

Start the local search application:

```bash
python -m pip install "nlp4j-local-search[server]"
nlp4j-local-search serve
```

Open **http://127.0.0.1:9200/** in your browser. The application starts with an empty in-memory index. Use the Data page to import supported files, or load a structured dataset at startup as shown below.

### Load a JSONL dataset

Save the following three lines as `data.jsonl` (UTF-8, one JSON object per line):

```jsonl
{"id":"1","body":"京都は日本の歴史ある都市です。","category_s":"city"}
{"id":"2","body":"任天堂の本社は京都にあります。","category_s":"company"}
{"id":"3","body":"東京は日本の首都です。","category_s":"city"}
```

```bash
nlp4j-local-search serve --lang ja --auto-analyze --data data.jsonl
```

Search for `京都` in the browser. You can also use a field query such as `category_s:company`. Stop the previous server before starting another on the same port.

### Application pages

| Page | Features |
|---|---|
| Search | Full-text and optional semantic search, keyword field filters, result counts, keyword pagination, JSON inspection and current-page export |
| Data | Upload and index supported files; inspect field names and types |
| Analysis | Terms aggregation, date histograms (year, month, hour), relative-rate analysis |
| API | API reference and Swagger UI |
| About | Index and package information |

The application uses locally bundled Bootstrap 5.1.1, vanilla JavaScript, and the shared NLP4J design assets. Its own UI does not require a CDN. Swagger UI may load its assets from a CDN.

### Server options

```bash
# Load compressed JSONL and configure the Java heap
nlp4j-local-search serve --lang ja --data data.jsonl.gz --jvm-arg=-Xmx8g

# Open a previously saved SearchEngine index
nlp4j-local-search serve --index-dir ./saved-index

# Use a different HTTP port
nlp4j-local-search serve --port 8080

# REST API only (JSON root response)
nlp4j-local-search serve --no-webui --lang en
```

| Option | Default | Purpose |
|---|---|---|
| `--lang` | `ja` | Language (`ja` or `en`) |
| `--auto-analyze` | off | Generate NLP4J linguistic analysis fields |
| `--data` | none | Load a JSONL or JSONL.GZ dataset |
| `--index-dir` | none | Reopen a saved index, restoring its settings |
| `--index` | `default` | Index name for OpenSearch-style URLs |
| `--embedding` | off | Enable the optional default embedding provider |
| `--jvm-arg` | none | Repeatable JVM argument |
| `--host` | `127.0.0.1` | Bind address |
| `--port`, `-p` | `9200` | HTTP port |
| `--no-webui` | off | Disable the HTML application |

`--data` and `--index-dir` are mutually exclusive. Keyword search in the browser supports up to 100 results per page within a 10,000-result window. Semantic search does not support offset pagination.

See [Local Search Application](src/nlp4j_local_search/web_simple/README.md) for API details and security considerations.

## Quick Start — Python API

```python
from nlp4j_local_search import SearchEngine

with SearchEngine(lang="ja") as engine:
    engine.add("1", "京都は日本の歴史ある都市です。",
               fields={"category_s": "city"})
    engine.add("2", "任天堂の本社は京都にあります。",
               fields={"category_s": "company"})
    engine.add_json({
        "id": "3",
        "body": "東京は日本の首都です。",
        "category_s": "city",
    })
    engine.commit()

    for hit in engine.search("京都", limit=10):
        print(hit.id, hit.body, hit.score)

    # Exact-match, non-scoring field filter
    companies = engine.search("京都", filters={"category_s": "company"})
    print([hit.id for hit in companies])

    print(engine.count())
    print(engine.aggregate("category_s", size=10))
```

Call `commit()` after manual additions or deletions to make changes searchable. The context manager closes the engine when finished.

Use `add_json()` for structured documents. In addition to text and keyword fields, the engine supports typed fields (for example, `year_i` and date fields such as `created_dt`), multi-valued fields, and configured vector fields. See the [Python API guide](docs/python-api.md) for field conventions and query examples.

### Text analytics

```python
from nlp4j_local_search import SearchEngine

with SearchEngine("en", auto_analyze=True) as engine:
    engine.add("1", "Kyoto is a historic city in Japan.")
    engine.add("2", "Tokyo is a large city in Japan.")
    engine.commit()

    print(engine.aggregatable_fields())
    print(engine.fields_summary())
```

`auto_analyze=True` generates linguistic analysis fields for text mining. It is separate from the Lucene analyzer used for ordinary full-text search. Disabling auto-analysis does not disable tokenization for search.

Available analysis methods include `aggregate()`, `view()`, `date_histogram()`, `relative_rate()`, `relative_rate_lucene()` and `fields_summary()`.

### Save and reopen an index

```python
from nlp4j_local_search import SearchEngine

with SearchEngine("ja") as engine:
    engine.data("data.jsonl").load()
    engine.save_index_to("./saved-index")

with SearchEngine.open("./saved-index") as engine:
    print(engine.count())
    print(engine.search("京都"))
```

`save_index_to()` saves the index and its configuration and closes the current engine. `SearchEngine.open()` restores the saved settings, including language. The embedding provider, if required, must be supplied again when reopening.

See [Python API](docs/python-api.md) and the [examples](examples/) for more usage patterns.

## Vector and Semantic Search

### Search with your own vectors

No embedding model is necessary when document and query vectors are supplied directly. The named-vector-field API is recommended for new applications.

```python
from nlp4j_local_search import SearchEngine, VectorFieldConfig

with SearchEngine(
    lang="en",
    vector_fields={"vector3": VectorFieldConfig(dimension=3, similarity="cosine")},
) as engine:
    engine.add_json({
        "id": "1",
        "body": "Electric vehicle battery",
        "category_s": "vehicle",
        "vector3": [1.0, 0.0, 0.0],
    })
    engine.add_json({
        "id": "2",
        "body": "Computer software",
        "category_s": "software",
        "vector3": [0.0, 1.0, 0.0],
    })
    engine.commit()

    for hit in engine.search_vector([1.0, 0.0, 0.0], field="vector3", limit=5):
        print(hit.id, hit.score)
```

You can also pass `filter_query='category_s:"vehicle"'` to `search_vector()`. The legacy `vector_dimension` argument is supported for the default `vector` field.

### Search using natural language

```bash
python -m pip install nlp4j-local-search-embedding
```

```python
from nlp4j_local_search import SearchEngine

with SearchEngine("ja", embedding=True) as engine:
    engine.add("1", "京都は日本の古都です。")
    engine.add("2", "東京は日本最大の都市です。")
    engine.commit()

    for hit in engine.search_semantic("日本の歴史ある都", limit=5):
        print(hit.id, hit.score)
```

The default embedding provider uses `intfloat/multilingual-e5-large` (1,024 dimensions) via the separate `nlp4j-local-search-embedding` package. A custom `EmbeddingProvider` can also be supplied. Model initialization may require model downloads and additional compute resources.

Enable semantic search in the HTTP application using:

```bash
nlp4j-local-search serve --lang ja --embedding --data data.jsonl
```

Semantic search requires compatible document vectors and a matching query embedding provider. The HTTP API supports lexical or vector search with filters, not combined BM25/vector score fusion.

See [Vector Search](docs/vector-search.md) and [Query DSL](docs/query-dsl.md).

## REST API

The unified HTTP server exposes both API styles on the same index. Start it with a named index:

```bash
nlp4j-local-search serve --lang ja --index myindex --data data.jsonl
```

### NLP4J JSON API

```bash
curl -X POST http://127.0.0.1:9200/api/v1/search \
  -H 'Content-Type: application/json' \
  -d '{"query":"京都","limit":10,"offset":0,"mode":"keyword","filters":{"category_s":"city"}}'
```

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/v1/health` | Readiness |
| GET | `/api/v1/info` | Index and application information |
| GET | `/api/v1/count` | Document count |
| GET | `/api/v1/fields` | Field names and types |
| POST | `/api/v1/search` | Keyword or semantic search |
| POST | `/api/v1/aggregate` | Terms aggregation |
| GET | `/api/v1/aggregate/{field}` | Top field values |
| POST | `/api/v1/date_histogram` | Date histogram |
| POST | `/api/v1/relative_rate` | Relative-rate analysis |
| POST | `/api/v1/upload` | Multipart file upload and indexing |
| GET | `/api/v1/cluster` | Cluster-style metadata |

Search responses include `total`, `total_relation`, `offset`, `elapsed_ms`, and `results`. For keyword search, `total_relation` is `eq`; for semantic search, it is `returned` (the number of returned neighbors, not a total match count).

### Elasticsearch / OpenSearch-style API

```bash
curl -X POST http://127.0.0.1:9200/myindex/_search \
  -H 'Content-Type: application/json' \
  -d '{"query":{"match":{"body":"京都"}},"size":10}'

curl http://127.0.0.1:9200/myindex/_count
curl http://127.0.0.1:9200/myindex/_mapping
```

Supported operations include `_search`, `_count`, and `_mapping`. The supported Query DSL subset includes `match_all`, `match`, `term`, `range`, `query_string`, `bool`, and `knn`, with limitations for vector queries. This is **not** a complete Elasticsearch or OpenSearch implementation, nor a multi-index cluster service.

Interactive API documentation: [Swagger UI](http://127.0.0.1:9200/docs), [ReDoc](http://127.0.0.1:9200/redoc), and [OpenAPI JSON](http://127.0.0.1:9200/openapi.json) (available while the server is running).

See [REST API Server](src/nlp4j_local_search/server/README.md) and [Query DSL](docs/query-dsl.md).

## Command-Line Interfaces

### Search shell

```bash
nlp4j-local-search shell --lang ja --auto-analyze
```

```text
>> load("data.jsonl")
>> count
>> search("京都", 5)
>> fields
>> help
>> exit
```

The shell also supports semantic search with an appropriately configured embedding provider, field inspection, aggregation and file indexing. Loading a new dataset replaces the current shell index.

### Data preparation shell

```bash
nlp4j-local-search data
```

```text
>> data data.jsonl
>> attrs
>> head 1
>> rename category_s category
>> pipeline
>> write_jsonl output.jsonl
>> exit
```

The data pipeline can be used without starting a JVM when no indexing is performed:

```python
from nlp4j_local_search import data

result = (
    data("data.jsonl")
    .rename("category_s", "category")
    .write_jsonl("output.jsonl")
)
print(result)
```

Pipeline operations include removing or renaming fields, generating embedding vectors with a provider, exporting JSONL, and saving pipeline configuration. Use `engine.data(path).load()` to load structured JSONL into a search index.

### Unified command reference

| Command | Purpose |
|---|---|
| `nlp4j-local-search --help` | List commands (also shown when no arguments are supplied) |
| `nlp4j-local-search --version` | Show package version |
| `nlp4j-local-search serve --help` | HTTP server options |
| `nlp4j-local-search shell --lang ja` | Interactive search |
| `nlp4j-local-search data` | Data preparation |
| `nlp4j-local-search mcp stdio --lang ja` | MCP server |
| `nlp4j-local-search info` | Package version, Python version and expected JAR path/presence |

See [Command-Line Interfaces](src/nlp4j_local_search/cli/README.md) and [Data Processing](src/nlp4j_local_search/data/README.md).

## File Indexer

Index local files using the Python API, the search shell, MCP tools, or the HTTP application's upload facility.

| Formats | Indexing unit | Dependency |
|---|---|---|
| CSV, JSON, JSONL (also `.csv.gz`, `.json.gz`, `.jsonl.gz`) | Row or JSON record | Base package |
| PDF, DOCX, PPTX | Page or slide where available, with Markdown conversion | `[file-indexer]` (Docling) |

```bash
python -m pip install "nlp4j-local-search[file-indexer]"
```

```python
from nlp4j_local_search import SearchEngine

with SearchEngine("ja") as engine:
    result = engine.index_file("records.csv")
    print(result.pages_indexed, result.error)

    engine.index_file("report.pdf")
    engine.index_directory("./docs", pattern="*.pdf", recursive=True)

    for hit in engine.search("第3章"):
        print(hit.id, hit.score)
```

The file indexer commits by default and adds file and record/page metadata to each document:

| Fields | Meaning |
|---|---|
| `file_name_s`, `file_path_s`, `file_type_s` | File name, source path and type |
| `file_md5_s` | MD5 of file contents |
| `file_created_dt`, `file_modified_dt` | File timestamps |
| `file_size_i` | Size in bytes |
| `page_number_i`, `page_total_i` | Record/page position and count |

File-based document IDs use `{md5}_{page_number:04d}`. With an embedding provider, paragraph-level chunk documents can also be created for semantic retrieval. Browser uploads preserve the original basename and use a logical `upload://` source path.

**Structured dataset loading vs. file indexing:** `--data` and `engine.data(...).load()` ingest the original JSONL documents and their fields. `index_file()` treats records as searchable file contents and attaches file metadata; it is not a replacement for structured dataset loading. Docling conversion may fall back to document-level Markdown if page-level extraction is unavailable.

See [File Indexer](src/nlp4j_local_search/file_indexer/README.md).

## MCP Server

Expose local search and analysis tools to compatible Model Context Protocol clients, such as Claude Desktop or IBM Bob.

```bash
python -m pip install "nlp4j-local-search[mcp]"

# Standard input/output transport
nlp4j-local-search mcp stdio --lang ja --data data.jsonl

# HTTP SSE transport
nlp4j-local-search mcp sse --lang ja --data data.jsonl --port 8765
```

For an MCP client using a stdio configuration (for example, Claude Desktop):

```json
{
  "mcpServers": {
    "nlp4j-local-search": {
      "command": "nlp4j-local-search-mcp",
      "args": ["stdio", "--lang", "ja", "--data", "/absolute/path/to/data.jsonl"]
    }
  }
}
```

Use the absolute path to the installed executable if the client cannot find it on `PATH`. SSE binds to `127.0.0.1:8765` by default. Use `--index-dir` instead of `--data` to restore a saved index.

The current source registers **22 MCP tools**:

| Category | Tools |
|---|---|
| Search | `search`, `search_semantic`, `validate_query` |
| Indexing | `add_document`, `add_documents`, `delete_document`, `commit`, `load_data`, `index_file`, `index_directory` |
| Analytics | `count`, `aggregate`, `view_field`, `date_histogram`, `relative_rate` |
| Schema | `fields`, `field_info`, `aggregatable_fields`, `fields_summary` |
| System | `engine_info`, `jvm_memory`, `save_index` |

The standard MCP launcher initializes the engine with embedding disabled; although `search_semantic` is registered, it requires an embedding-enabled engine and is not available through the standard launcher as configured in this version. MCP tools can modify or save the index; connect only trusted clients.

See [MCP Server](src/nlp4j_local_search/mcp/README.md), [IBM Bob Integration](src/nlp4j_local_search/mcp/README_bob.md) and [日本語](src/nlp4j_local_search/mcp/README_ja.md).

## Architecture

```text
 Browser application        HTTP API clients
         |                          |
         +------------+-------------+
                      |
           FastAPI / Uvicorn (serve)
           NLP4J API + OpenSearch-style API
                      |
               SearchService / lock
                      |
               Python SearchEngine
                      |
                    JPype
                      |
          NLP4J LocalSearch / Lucene 10
                      |
        In-memory index or saved disk index
```

Python programs and the interactive CLI can access `SearchEngine` directly. The MCP server also initializes its own engine through the shared runtime configuration code. The Web UI and the two HTTP API styles use one app-scoped engine and a shared lock within the same HTTP process. Independent Python, CLI, HTTP and MCP processes do not automatically share their in-memory indexes.

The JVM starts once per Python process. JVM arguments such as `-Xmx8g` take effect only on the first initialization. The JVM launcher automatically adds the Lucene 10 Vector API module flag and conditionally enables native access for Java 24 and later when the Java version is detected.

## Security and operational notes

- Intended for local use. There is no built-in HTTP authentication or TLS. Keep the default loopback bind unless you provide appropriate authentication, TLS and request limits externally.
- Index only trusted local files and datasets. Browser uploads have a 100 MiB per-file copy limit, not a decompressed-size or parsing-cost limit; imports are not transactional.
- In-memory indexes are not automatically saved by the application. Save them explicitly with the Python API before closing the engine, or keep the original dataset for reloading.
- Embedding-based features and Docling parsing have additional dependencies and resource requirements.
- The package is under active development (Alpha). API behavior and supported query subsets may change.

## What's New in 0.10.0

- Unified `nlp4j-local-search` command with `serve`, `shell`, `data`, `mcp`, and `info` subcommands.
- One HTTP service for the local search application and both REST API styles.
- Search, Data, Analysis, API and About pages with locally bundled NLP4J design assets.
- Versioned `/api/v1/*` API for search, metadata, file indexing and analytics.
- Common engine initialization and synchronized access to the HTTP index.
- Legacy command entry points and successful legacy `/api/*` response shapes retained.
- Python minimum version explicitly set to 3.10.

### Compatibility with earlier versions

| Legacy command | Recommended command |
|---|---|
| `nlp4j-local-search --lang ja` | `nlp4j-local-search shell --lang ja` |
| `nlp4j-data` | `nlp4j-local-search data` |
| `nlp4j-local-search-server api --lang ja` | `nlp4j-local-search serve --no-webui --lang ja` |
| `nlp4j-local-search-web` | `nlp4j-local-search serve --port 8080 --auto-analyze` |
| `nlp4j-local-search-mcp stdio --lang ja` | `nlp4j-local-search mcp stdio --lang ja` |

The legacy web command defaults to port 8080 with auto-analysis enabled. The unified `serve` command defaults to port 9200 with auto-analysis disabled. The legacy API-only command retains its JSON root response and required `--lang` option.

Version 0.9 introduced the MCP server and file indexing. See [Migration to 0.10.0](docs/migration-0.10.0.md) and [PyPI release history](https://pypi.org/project/nlp4j-local-search/#history) for more information.

## Documentation

| Guide | Topic |
|---|---|
| [Python API](docs/python-api.md) | Indexing, searching, filtering and analytics |
| [Vector Search](docs/vector-search.md) | Named vectors, KNN and embedding providers |
| [Query DSL](docs/query-dsl.md) | Supported JSON search queries and limitations |
| [Command-Line Interfaces](src/nlp4j_local_search/cli/README.md) | Search and data shells |
| [Data Processing](src/nlp4j_local_search/data/README.md) | JSONL transformation pipelines |
| [Local Search Application](src/nlp4j_local_search/web_simple/README.md) | Web UI and versioned REST API |
| [REST API Server](src/nlp4j_local_search/server/README.md) · [日本語](src/nlp4j_local_search/server/README_ja.md) | OpenSearch-style API |
| [File Indexer](src/nlp4j_local_search/file_indexer/README.md) | File formats, metadata and chunking |
| [MCP Server](src/nlp4j_local_search/mcp/README.md) · [日本語](src/nlp4j_local_search/mcp/README_ja.md) | MCP tools and setup |
| [IBM Bob Integration](src/nlp4j_local_search/mcp/README_bob.md) | Client configuration |
| [Migration to 0.10.0](docs/migration-0.10.0.md) | Compatibility and upgrade notes |
| [Examples](examples/) | Python examples |

## Development

```bash
git clone https://github.com/oyahiroki/nlp4j-local-search.git
cd nlp4j-local-search
python -m venv .venv
source .venv/bin/activate  # Linux / macOS / WSL
python -m pip install -e ".[server]"
```

If the source distribution or checkout excludes binaries, restore the compatible NLP4J Java archive before starting the search engine or building a wheel:

```text
src/nlp4j_local_search/jars/1.8/nlp4j-localsearch.jar
```

Use `nlp4j-local-search info` to check whether the expected archive is present. Install optional extras as needed.

```bash
python -m pip install pytest httpx
python -m pytest tests/server/
```

The server tests use mocked engines. Full regression tests require the compatible JAR and Java runtime; optional feature tests may require additional dependencies. See [Build Guide](docs/development/README_build.md) and [Release Guide](docs/development/README_verup.md).

## License

Apache License 2.0. See [LICENSE](LICENSE).

Bundled Bootstrap is distributed under the MIT license; see [Bootstrap license](src/nlp4j_local_search/web_simple/static/BOOTSTRAP-LICENSE.txt).

## Author

Hiroki Oya · [GitHub](https://github.com/oyahiroki) · [NLP4J](https://nlp4j.org/)
