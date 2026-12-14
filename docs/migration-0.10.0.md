# Migration to 0.10.0 — Unified CLI and search application

## Design

The existing Python SearchEngine, data pipeline, query DSL, search shell, MCP tools and file indexer remain the core. The canonical HTTP implementation is `server/app.py`, with NLP4J routes in `server/browser.py` and OpenSearch-style routes in `server/app.py`. All use one app-scoped `SearchService` and its shared lock. `runtime.py` centralizes engine creation for HTTP and MCP. The old `web_simple` launch/factory/router paths delegate to the shared implementation. The static application is maintained under `web_simple/static/` to retain the existing package-data layout. No new JavaScript framework or template engine is used.

The main web page is a search application, not an API playground. It starts at Search, with separate Data, Analysis, API and About pages. The supplied Bootstrap 5.1.1, common CSS, PNG and ICO are reused; no Google Analytics from the website is included. The core Python search methods are unchanged; `FileIndexer.index_file` now accepts optional `source_name` to preserve uploaded filenames and logical source paths.

## Compatibility

| Legacy | Preferred 0.10.0 | Note |
|---|---|---|
| `nlp4j-local-search --lang ja` | `nlp4j-local-search shell --lang ja` | Legacy arguments still work; no-argument invocation now prints general help. |
| `nlp4j-data` | `nlp4j-local-search data` | Same shell. |
| `nlp4j-local-search-server api --lang ja` | `nlp4j-local-search serve --no-webui --lang ja` | Legacy command retains required language and JSON root. |
| `nlp4j-local-search-web` | `nlp4j-local-search serve --port 8080 --auto-analyze` | Legacy command keeps port 8080 and auto-analysis enabled. |
| `nlp4j-local-search-mcp stdio --lang ja` | `nlp4j-local-search mcp stdio --lang ja` | Independent MCP process. |
| `[web]` | `[server]` | Both install FastAPI, Uvicorn and python-multipart. |

The canonical `serve` defaults to `ja`, port 9200, loopback and auto-analysis off. It serves HTML at `/`; `--no-webui` and legacy API-only mode preserve the cluster JSON root. Existing successful OpenSearch-style and `/api/*` response shapes are retained. Error classification is improved for invalid inputs. The new NLP4J API is `/api/v1/*`.

Python minimum is 3.10 (the existing code already uses PEP 604 unions without deferred evaluation in some modules). No change to the Java JAR version or index schema is intended.

## Applying the source archive

1. Back up or commit the existing repository. Extract the archive and merge the source tree into your working copy (do not replace `.git`, local venv, datasets, or existing JAR).
2. The input ZIP excludes `src/nlp4j_local_search/jars/1.8/nlp4j-localsearch.jar`; restore that exact existing JAR before startup or packaging. Do not upload a wheel missing the JAR.
3. In the existing venv run `python -m pip install -e '.[server]'` (add `mcp,file-indexer` extras as needed).
4. Verify `nlp4j-local-search --version`, `nlp4j-local-search info`, and `nlp4j-local-search serve --help`.
5. Start `nlp4j-local-search serve --lang ja --auto-analyze --data your-data.jsonl.gz`, open `http://localhost:9200/`, and verify Search, Data, Analysis, and `/docs` against the real Java engine.
6. Run regression tests with the real Java environment before publishing.

## Validation in the preparation environment

164 selected existing and new tests passed (server, MCP engine initialization and file indexer). Seven pre-existing mock fixtures were updated to reflect the actual field-info interface; no production behavior was changed solely to satisfy those fixtures. JPype is not installed here; the test run used a minimal import-only stub outside the distributed source tree, with mocked engines. This is not real Lucene/JVM, embedding, Docling or MCP transport validation. Browser network navigation is restricted in the preparation environment; any offline preview uses mock data and is not a real engine test.

The optional MCP SDK and embedding model are not installed here. Existing tests outside the selected suite and live end-to-end startup still need verification in the target environment. The version 0.10.0 is a proposed release version, not a published PyPI release.
