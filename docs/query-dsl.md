nlp4j-local-search/docs/query-dsl.md

# Query DSL Guide

[← Project README](../README.md) · [Python API](python-api.md) · [REST API](../src/nlp4j_local_search/server/README.md)

The project provides an **OpenSearch-inspired subset of Query DSL**, not complete API or behavioral compatibility with OpenSearch/Elasticsearch. Python callers can use `SearchEngine.search_json()` or `search_response_json()`; REST callers can submit the same style of query to `POST /{index}/_search`.

## OpenSearch Query DSL

### `search_json()` — returns `list[SearchResult]`

```python
results = engine.search_json({
    "size": 10,
    "query": {
        "bool": {
            "filter": [
                {"term": {"tags": "Japan"}},
                {"term": {"tags": "city"}},
            ]
        }
    },
})
```

### `search_response_json()` — returns the full OpenSearch response `dict`

```python
response = engine.search_response_json({
    "size": 10,
    "query": {"bool": {"filter": [{"term": {"tags": "Japan"}}]}},
})
total = response["hits"]["total"]["value"]
for hit in response["hits"]["hits"]:
    print(hit["_source"]["id"], hit["_source"].get("body"))
```

---

## Query DSL

### `match_all`

```json
{ "query": { "match_all": {} } }
```

### `match` — full-text (TEXT field)

```json
{
  "query": { "match": { "text_ja": "fuse replacement" } },
  "size": 10
}
```

### `match` — vector search (VECTOR field)

When the target field is of type `VECTOR`, the query text is automatically
passed through the configured embedding model and searched via Lucene HNSW.

```json
{
  "query": { "match": { "vector": "fuse replacement" } },
  "size": 10
}
```

With explicit `k` and `num_candidates`:

```json
{
  "query": {
    "match": {
      "vector": {
        "query": "fuse replacement",
        "k": 50,
        "num_candidates": 200
      }
    }
  },
  "size": 10
}
```

`k` controls how many candidates HNSW retrieves; `size` controls how many
results are returned to the client.  `k` must be ≥ `from + size`.

### `knn` — low-level vector search

Use when you need direct control over the query vector.

```json
{
  "query": {
    "knn": {
      "field": "vector",
      "query_text": "fuse replacement",
      "k": 10,
      "num_candidates": 100
    }
  }
}
```

Raw vector input:

```json
{
  "query": {
    "knn": {
      "field": "vector",
      "query_vector": [0.123, -0.456, 0.789],
      "k": 10
    }
  }
}
```

### `term`

```json
{ "query": { "term": { "maker_s": "NISSAN" } } }
```

### `range`

```json
{ "query": { "range": { "year": { "gte": 2020, "lte": 2025 } } } }
```

Operators: `gt`, `gte`, `lt`, `lte`. Supported field types: numeric (`int`, `float`, `long`) and date (`yyyy-MM-dd` or epoch milliseconds).

### `query_string`

```json
{ "query": { "query_string": { "query": "text_ja:fuse AND maker_s:NISSAN" } } }
```

### `bool`

```json
{
  "query": {
    "bool": {
      "must":    [ { "match": { "text_ja": "fuse" } } ],
      "filter":  [ { "term":  { "maker_s": "NISSAN" } } ],
      "must_not":[ { "term":  { "maker_s": "TOYOTA" } } ],
      "should":  [ { "term":  { "category_s": "safety" } } ]
    }
  }
}
```

**Vector search with filter:**

```json
{
  "query": {
    "bool": {
      "must":   [ { "match": { "vector": "fuse replacement" } } ],
      "filter": [ { "term":  { "maker_s": "NISSAN" } } ]
    }
  },
  "size": 10
}
```

> **v1 limitation:** `bool.should` combined with a VECTOR query, and hybrid
> BM25 + VECTOR ranking (multiple queries in `must`), are not supported yet.

---

## Source Filtering (`_source`)

```json
{ "query": { "match_all": {} }, "_source": ["title", "maker_s"] }
```

```json
{ "query": { "match_all": {} }, "_source": { "includes": ["title"], "excludes": ["body"] } }
```

```json
{ "query": { "match_all": {} }, "_source": false }
```

---

## Pagination

```json
{ "query": { "match_all": {} }, "size": 20, "from": 40 }
```

> **Note:** `from` is supported for keyword-based queries only. Vector (`knn` / `match` on a VECTOR field) queries do not support offset-based pagination — use `k` / `size` to control result count instead.

---

## More information

- [REST endpoints, response format and server startup](../src/nlp4j_local_search/server/README.md)
- [Vector search in Python](vector-search.md)
