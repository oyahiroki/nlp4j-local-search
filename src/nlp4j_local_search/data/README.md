nlp4j-local-search/src/nlp4j_local_search/data/README.md

# Data Processing

[← Project README](../../../README.md) · [Command-line tools](../cli/README.md)

The `nlp4j-local-search` project includes utilities for preparing document datasets before they are indexed with Lucene. The `nlp4j-data` CLI provides an interactive workflow for inspecting and transforming JSONL files.

## Typical workflow

1. Prepare a `.jsonl` source file containing one JSON object per line.
2. Inspect the fields and preview records.
3. Apply transformations such as removing and renaming fields.
4. Export a transformed JSONL file.
5. Load the resulting file with the search CLI, or ingest it using the Python API.

For example, start the CLI with:

```bash
nlp4j-data
```

Then run:

```text
>> data sample.jsonl
>> attrs
>> head 1
>> remove unwanted_field
>> rename text body
>> pipeline
>> write_jsonl output.jsonl
>> save_config pipeline_config.json
>> exit
```

## Data shape

The Python API accepts JSON objects with `id` and `body` fields, as well as additional fields. For example:

```json
{"id":"1","body":"Kyoto is a historic city.","category":"city"}
{"id":"2","body":"Nintendo is headquartered in Kyoto.","category":"company"}
```

JSON arrays can be used for multi-valued keyword fields. See [Python API](../../../docs/python-api.md#multivalued-fields).

## Where to find command details

The documented `data`, `attrs`, `head`, `remove`, `rename`, `pipeline`, `undo`, `write_jsonl`, and `save_config` commands are covered in the [CLI guide](../cli/README.md).

---

## Python API

The `nlp4j_local_search.data` package provides a public Python API for data preparation workflows. No JVM is required for these operations.

### `data()` — load and transform without indexing

```python
from nlp4j_local_search import data

result = (
    data("input.jsonl")
        .remove("unwanted_field")
        .rename("text", "body")
        .write_jsonl("output.jsonl")
)
print(result)
# Wrote 3 documents to output.jsonl in 0.01 seconds.
```

### Integrating with `SearchEngine`

When you want to load transformed documents directly into the index, use `engine.data()`:

```python
from nlp4j_local_search import SearchEngine

with SearchEngine("en") as engine:
    engine.data("input.jsonl") \
          .remove("unwanted_field") \
          .rename("category", "category_s") \
          .load()
```

### `embedding()` — generate vectors during data preparation

Use `.embedding()` to generate and store vector embeddings into a named field before indexing or writing. An `EmbeddingProvider` with `embed_query(text: str) -> list[float]` and `.dimension: int` must be supplied.

```python
from nlp4j_local_search import data

result = (
    data("input.jsonl")
        .embedding("body", target="vector1024", provider=my_embedding)
        .write_jsonl("output_with_vectors.jsonl")
)
```

Or combined with `SearchEngine`:

```python
with SearchEngine("en", vector_fields={"vector1024": VectorFieldConfig(dimension=1024)},
                  embedding=my_embedding) as engine:
    engine.data("input.jsonl") \
          .embedding("body", target="vector1024") \
          .load()
```

### Iterating documents

```python
from nlp4j_local_search import data

for doc in data("input.jsonl").remove("unwanted_field"):
    print(doc)
```

### Key classes

| Class / function | Description |
|---|---|
| `data(path)` | Open a JSONL file and return a `DataPipeline` (no JVM needed) |
| `DataPipeline` | Immutable, chainable pipeline; builder methods return a new instance |
| `DataPipeline.remove(*fields)` | Drop one or more fields from every document |
| `DataPipeline.rename(src, dst)` | Rename a field |
| `DataPipeline.embedding(src, target, provider)` | Generate vector embeddings and store in `target` field |
| `DataPipeline.write_jsonl(path)` | Write transformed documents to a JSONL file |
| `DataPipeline.load()` | Load transformed documents into a `SearchEngine` (JVM required) |
| `DataPipeline.save_config(path)` | Save the pipeline definition as JSON and return self |
| `DataPipeline.iter_documents()` | Iterate over transformed dicts without indexing or saving |
| `DataPipeline.attrs()` | Return field names of the first transformed document |
| `DataPipeline.head(n)` | Return the first `n` transformed documents |
