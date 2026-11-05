# File Indexer

Index CSV, JSON, JSONL, PDF, Word, and PowerPoint files into a `SearchEngine` with a single call.

## Installation

```bash
# Data files only (CSV, JSON, JSONL) — no extra install
pip install nlp4j-local-search

# Document files (PDF, Word, PowerPoint)
pip install "nlp4j-local-search[file-indexer]"
```

## Quick Start

```python
from nlp4j_local_search import SearchEngine

with SearchEngine("ja") as engine:
    # Data files — no extra install required
    engine.index_file("records.csv")
    engine.index_file("dataset.jsonl")

    # Document files — requires pip install "nlp4j-local-search[file-indexer]"
    engine.index_file("report.pdf")   # indexed page by page
    engine.index_file("slides.pptx")

    # Entire directory
    engine.index_directory("./docs", pattern="*.pdf", recursive=True)

    # Search across all indexed content
    for result in engine.search("第3章"):
        print(result.id, result.score)
        # result.id format: {md5}_{page_number:04d}
```

## Supported Formats

| Extension | Format | Dependency |
|---|---|---|
| `.csv` | CSV (one row = one document) | none |
| `.json` | JSON array (one object = one document) | none |
| `.jsonl` | JSON Lines (one line = one document) | none |
| `.jsonl.gz` | Gzip-compressed JSONL | none |
| `.pdf` | PDF (one page = one document) | `docling` |
| `.docx` | Word (one page = one document) | `docling` |
| `.pptx` | PowerPoint (one slide = one document) | `docling` |

## Python API

### `engine.index_file(path, *, commit=True)`

Index a single file.

```python
result = engine.index_file("report.pdf")
print(result.file_type)      # "pdf"
print(result.pages_indexed)  # 12
print(result.elapsed_seconds)
print(result.skipped)        # True if file was skipped
print(result.error)          # None or error message
```

### `engine.index_directory(directory, *, pattern="*", recursive=False, commit=True)`

Index all matching files in a directory.

```python
result = engine.index_directory("./docs", pattern="*.pdf", recursive=True)
print(result.total_files)    # total files matched
print(result.indexed_files)  # files successfully indexed
print(result.skipped_files)  # files skipped
for r in result.results:
    print(r.path, r.pages_indexed)
```

### Direct `FileIndexer` usage

```python
from pathlib import Path
from nlp4j_local_search import SearchEngine
from nlp4j_local_search.file_indexer import FileIndexer

with SearchEngine("ja") as engine:
    indexer = FileIndexer(embedding_max_chars=500)
    result = indexer.index_file(Path("report.pdf"), engine)
    print(result)
```

## Metadata Fields

Every indexed page or record is stored with the following fields:

| Field | Type | Description |
|---|---|---|
| `file_name_s` | KEYWORD | Filename (e.g. `report.pdf`) |
| `file_path_s` | KEYWORD | Absolute file path |
| `file_md5_s` | KEYWORD | MD5 hex digest of the file |
| `file_created_dt` | DATE | File creation time (UTC) |
| `file_modified_dt` | DATE | File modification time (UTC) |
| `file_size_i` | INTEGER | File size in bytes |
| `file_type_s` | KEYWORD | `pdf`, `docx`, `pptx`, `csv`, `json`, `jsonl` |
| `page_number_i` | INTEGER | Page / record number (1-based) |
| `page_total_i` | INTEGER | Total pages / records in the file |

Document ID format: `{md5}_{page_number:04d}`

## Embedding Mode

When `engine.embedding` is set, paragraph-level chunk documents are also added alongside each page document.

```python
from nlp4j_local_search import SearchEngine
from nlp4j_local_search.file_indexer import FileIndexer

with SearchEngine("ja", embedding=my_embedding_model) as engine:
    indexer = FileIndexer(embedding_max_chars=500)  # default: 500 chars/chunk
    indexer.index_file("report.pdf", engine)
```

Additional fields on chunk documents:

| Field | Type | Description |
|---|---|---|
| `page_text_s` | KEYWORD | Full page text (first 500 chars) |
| `chunk_index_i` | INTEGER | Chunk number within the page (1-based) |
| `chunk_total_i` | INTEGER | Total chunks in the page |
| `vector` | VECTOR | Embedding vector |

Chunk document ID format: `{md5}_{page_number:04d}_p{chunk_index:04d}`

## Search CLI

```text
>> index_file("report.pdf")
Indexed  /abs/path/report.pdf  [pdf]  12 pages  4.23s

>> index_directory("./docs", pattern="*.pdf", recursive=True)
Directory : /abs/path/docs
Total     : 10 files
Indexed   : 9 files  (423 pages)
Skipped   : 1 files
```

## Related

- [Python API](../../../../docs/python-api.md)
- [Vector Search](../../../../docs/vector-search.md)
- [Search CLI](../cli/README.md)
