![Python](https://img.shields.io/badge/python-3.9%2B-blue)
![License](https://img.shields.io/badge/license-Apache--2.0-green)

# nlp4j-local-search

English | [日本語](README_ja.md)

**Use Apache Lucene from Python without running Elasticsearch, OpenSearch, Solr, or Docker.**

`nlp4j-local-search` is a lightweight in-memory Lucene-based search library for Python, with a Python API, two interactive CLIs, and an optional REST server. It is useful for NLP experiments, RAG prototypes, notebooks, and temporary search indexes.

## Why use it?

- Run local Lucene indexing and search directly inside Python.
- Search Japanese and English text.
- Combine keyword queries, filters, aggregations, and KNN vectors.
- Inspect JSONL datasets through an interactive shell.
- Expose search through an optional OpenSearch-style REST interface.

## Installation

```bash
pip install nlp4j-local-search
```

For the REST server:

```bash
pip install "nlp4j-local-search[server]"
```

Requirements: Python 3.9 or later, Java 21 or later, and `jpype1` (installed as a dependency).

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

## Quick Start — REST API

```bash
nlp4j-local-search-server --lang ja --index myindex --data mydata.jsonl.gz
```

Open Swagger UI at `http://localhost:9200/docs` after starting the server. Port 9200 is used intentionally to match the OpenSearch/Elasticsearch default.

## Documentation

| Topic | Guide |
|---|---|
| Python API: documents, search, filtering, aggregation and `view()` | [Python API](docs/python-api.md) |
| KNN, named vector fields and embedding-based text search | [Vector Search](docs/vector-search.md) |
| OpenSearch-style JSON queries | [Query DSL](docs/query-dsl.md) |
| Search CLI and JSONL transformation CLI | [Command-Line Interfaces](src/nlp4j_local_search/cli/README.md) |
| JSONL data preparation | [Data Processing](src/nlp4j_local_search/data/README.md) |
| REST server startup, endpoints and Swagger UI | [REST API Server](src/nlp4j_local_search/server/README.md) |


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
