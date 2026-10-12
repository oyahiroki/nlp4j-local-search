nlp4j-local-search/docs/python-api.md

# Python API Guide

[← Project README](../README.md) · [Vector search](vector-search.md) · [Query DSL](query-dsl.md)

Use `SearchEngine` directly from Python to create local Lucene indexes, add documents, search, and inspect results. Run `engine.commit()` after indexing; prefer `with SearchEngine(...) as engine:` to ensure resources are closed.

> **Scope:** This guide documents APIs shown in the project README. Consult the installed version when using optional functionality.

## Recommended Usage

Using `SearchEngine` as a context manager is recommended.

```python
from nlp4j_local_search import SearchEngine

with SearchEngine("ja") as engine:
    engine.add("1", "東京都は日本の都道府県のひとつです")
    engine.add("2", "京都は日本の都市です。")
    engine.add("3", "京都市には任天堂の本社があります")
    engine.add_json({"id": "4", "body": "京都府は広いです"})

    engine.commit()

    for r in engine.search("京都", limit=10):
        print(r.id, r.body, r.score)
```

Example output:

```text
2 京都は日本の都市です。 0.18059490621089935
4 京都府は広いです 0.18059490621089935
3 京都市には任天堂の本社があります 0.16212496161460876
```

---

## Adding Documents

You can add a document by specifying an ID and body text.

```python
engine.add("1", "Kyoto is a historical city in Japan.")
```

You can also attach extra fields to a document for later filtering.

```python
engine.add("1", "Kyoto is a historical city in Japan.",
           fields={"category": "city", "country": "Japan"})
engine.add("2", "Nintendo is headquartered in Kyoto.",
           fields={"category": "company", "country": "Japan"})
```

`fields` values must be strings and are stored as keyword fields (exact-match, not analyzed).
The field names `id`, `body`, and `vector` are reserved and cannot be used as custom field names.
Names that merely start with `vector` (e.g. `vector3`, `vector1024`) are **not** reserved and can be used freely as named vector fields.

---

## Adding JSON Documents

You can also add a document as a Python dictionary.

```python
engine.add_json({
    "id": "1",
    "body": "Kyoto is a historical city in Japan.",
    "category": "city",
    "country": "Japan"
})
```

Or as a JSON string.

```python
engine.add_json("""
{
  "id": "2",
  "body": "Osaka is a large city in western Japan.",
  "category": "city",
  "country": "Japan"
}
""")
```

Any JSON key other than `id` and `body` is automatically registered as a keyword field.

---

## Searching

```python
results = engine.search("Kyoto")
```

You can specify the maximum number of results.

```python
results = engine.search("Kyoto", limit=10)
```

Each result has the following attributes:

```python
r.id    # str
r.body  # Optional[str]  — None when the document has no body text
r.score # float
r.data  # Optional[str]  — raw JSON string of the original document (add_json only)
```

---

## Field Filtering

Use the `filters` keyword argument to narrow results by exact field values.
Multiple filters are combined with AND.

```python
# Single filter
results = engine.search("Kyoto", limit=10, filters={"category": "city"})

# Multiple filters (AND)
results = engine.search("Kyoto", limit=10,
                        filters={"category": "city", "country": "Japan"})

# Field-only filter (match_all + filter)
results = engine.search("", limit=10, filters={"country": "Japan"})
```

---

## MultiValued Fields

When a field value in `add_json()` is a JSON array, each element is indexed as an independent keyword value.
One document can appear in multiple aggregation buckets.

```python
engine.add_json({"id": "1", "body": "Kyoto is a historic city.",
                 "tags": ["city", "tourism", "Japan"]})
engine.add_json({"id": "2", "body": "Nintendo is headquartered in Kyoto.",
                 "tags": ["company", "Japan"]})
```

You can filter by any element of a MultiValued field using the standard `filters` argument:

```python
# Returns documents where tags contains "Japan"
results = engine.search("", limit=10, filters={"tags": "Japan"})
```

---

## Aggregation

Use `aggregate()` to count documents per field value (terms aggregation).

```python
with SearchEngine("en") as engine:
    engine.add_json({"id": "1", "body": "Kyoto is a historic city.",
                     "tags": ["city", "tourism", "Japan"]})
    engine.add_json({"id": "2", "body": "Nintendo is headquartered in Kyoto.",
                     "tags": ["company", "Japan"]})
    engine.add_json({"id": "3", "body": "Tokyo is the capital city of Japan.",
                     "tags": ["city", "capital", "Japan"]})
    engine.commit()

    # Count by tags
    response = engine.aggregate("tags", size=10)
    for bucket in response["aggregations"]["tags"]["buckets"]:
        print(bucket["key"], bucket["doc_count"])

    # Pre-filter with full-text query before aggregating
    response = engine.aggregate("tags", size=10, query="Kyoto")
```

`aggregate()` parameters:

| Parameter | Type | Description |
|---|---|---|
| `field` | `str` | Field to aggregate on |
| `name` | `str` (optional) | Aggregation name (defaults to `field`) |
| `size` | `int` (default `10`) | Maximum number of buckets to return |
| `query` | `str` (optional) | Full-text query to pre-filter documents |
| `filters` | `dict[str, str]` (optional) | Field filters to pre-filter documents |

For direct JSON control, use the low-level `aggregate_json()`:

```python
response = engine.aggregate_json({
    "name": "tags",
    "field": "tags",
    "size": 10,
    "query": "Kyoto",
})
```

---

## `view()` — Inspect Index Content

`view()` is an inspection API for browsing what is stored in the index.

**Count mode** — no Lucene query:

```python
from nlp4j_local_search import SearchEngine

with SearchEngine("en", auto_analyze=False) as engine:
    engine.add_json({"id": "1", "body": "...", "maker": "Nissan", "part": "door mirror"})
    engine.add_json({"id": "2", "body": "...", "maker": "Nissan", "part": "door mirror"})
    engine.add_json({"id": "3", "body": "...", "maker": "Nissan", "part": "battery"})
    engine.add_json({"id": "4", "body": "...", "maker": "Toyota", "part": "brake"})
    engine.commit()

    # Overview — top 3 values per aggregatable field
    print(engine.view())

    # Single field — top 10 values in table form
    print(engine.view("maker"))
```

**Relative-rate mode** — with a Lucene query:

```python
    # How distinctive is each part value for Nissan documents vs. all documents?
    print(engine.view("part", "maker:Nissan"))
```

**Chain methods** — `sort_by()` and `filter()` return a new `ViewResult`:

```python
    result = engine.view("part", "maker:Nissan")
    filtered = result.filter(min_relative_rate=1.5)
    sorted_asc = result.sort_by("count", descending=False)
```

`view()` parameters:

| Parameter | Type | Description |
|---|---|---|
| `field` | `str` (optional) | Field to inspect. Omit for overview of all aggregatable fields. |
| `lucene_query` | `str` (optional) | Lucene query to pre-filter documents. Activates relative-rate mode. |
| `size` | `int` (optional) | Number of buckets to display. Default: 3 (overview) or 10 (single field). |
| `candidate_size` | `int` (default `1000`) | Top candidates for relative-rate computation. |

---

## `field_info()` — Schema Metadata

```python
info = engine.field_info("vector3")
# FieldInfo(name='vector3', type='VECTOR', stored=False, aggregatable=False,
#           sortable=False, range=False, multi_valued=False,
#           dimension=3, similarity='cosine', model='demo-3d')

info = engine.field_info("category_s")
# FieldInfo(name='category_s', type='KEYWORD', ...)

engine.field_info("nonexistent")  # None
```

---

## Language Settings

Japanese:

```python
engine = SearchEngine("ja")
```

English:

```python
engine = SearchEngine("en")
```

### `auto_analyze` parameter

By default (`auto_analyze=True`), the engine automatically applies the configured language analyzer to full-text fields.
Set `auto_analyze=False` to disable automatic analysis — useful when you want to control tokenization yourself or inspect raw indexed terms.

```python
engine = SearchEngine("en", auto_analyze=False)
```

---

## Japanese Analyzer Example: Avoiding Noisy Substring Matches

Japanese text search is different from simple substring matching.

For example, if you search for `京都` using simple substring matching, a sentence containing `東京都` may also match because `東京都` contains the characters `京都`.

However, with Japanese full-text analysis, `東京都` and `京都` can be treated as different terms.

```python
from nlp4j_local_search import SearchEngine

with SearchEngine("ja") as engine:
    engine.add("1", "東京都は日本の都道府県のひとつです")
    engine.add("2", "京都は日本の都市です")
    engine.add("3", "京都市には任天堂の本社があります")

    engine.commit()

    for r in engine.search("京都", limit=10):
        print(r.id, r.body, r.score)
```

---

## English Analyzer Example

When using `SearchEngine("en")`, English text is analyzed with an English analyzer.

This means that search can handle common English word variations such as:

- `search` / `searches` / `searched` / `searching`
- `document` / `documents`

```python
from nlp4j_local_search import SearchEngine

with SearchEngine("en") as engine:
    engine.add("1", "Developers are searching documents with a local search engine.")
    engine.add("2", "A developer searched many documents yesterday.")
    engine.add("3", "This tool searches local JSON documents.")
    engine.commit()

    for r in engine.search("search", limit=10):
        print(r.id, r.body, r.score)
```

---

## Japanese Search Example

```python
from nlp4j_local_search import SearchEngine

with SearchEngine("ja") as engine:
    engine.add("1", "東京都は日本の都道府県のひとつです")
    engine.add("2", "京都は日本の都市です")
    engine.add("3", "京都市には任天堂の本社があります")
    engine.add("4", "大阪は関西の大都市です")
    engine.commit()

    for r in engine.search("京都", limit=10):
        print(r.id, r.body, r.score)
```

## Related guides

- [Vector search](vector-search.md)
- [OpenSearch-style Query DSL](query-dsl.md)
- [Search CLI](../src/nlp4j_local_search/cli/README.md)
