nlp4j-local-search/docs/vector-search.md

# Vector Search Guide

[← Project README](../README.md) · [Python API](python-api.md) · [Query DSL](query-dsl.md)

`nlp4j-local-search` supports KNN vector search backed by Apache Lucene. The **named-vector-field API** (`vector_fields` and `VectorFieldConfig`) is recommended for new integrations; `vector_dimension` is retained for compatibility.

A text-query vector search requires a configured embedding provider; merely defining a vector field does not configure an embedding model.

## Vector Search — Legacy API (`vector_dimension`)

Pass `vector_dimension` to enable KNN vector search using the default `"vector"` field.

```python
from nlp4j_local_search import SearchEngine

with SearchEngine("en", vector_dimension=2) as engine:
    engine.add("1_East",  [1.0,  0.0])
    engine.add("2_North", [0.0,  1.0])
    engine.add("3_West",  [-1.0, 0.0])
    engine.commit()

    results = engine.search_vector([0.9, 0.1], limit=10)
    for r in results:
        print(r.id, r.score)
```

Results are returned in descending cosine-similarity order.

---

## Vector Search — Named Field API (`vector_fields`)

Use `VectorFieldConfig` and `vector_fields=` to define one or more named KNN vector fields.
This is the recommended API for new projects.

```python
from nlp4j_local_search import SearchEngine, VectorFieldConfig

with SearchEngine(
    lang="en",
    vector_fields={
        "vector3": VectorFieldConfig(
            dimension=3,
            similarity="cosine",
            model="demo-3d",
        )
    },
) as engine:

    engine.add_json({
        "id": "1",
        "text_en": "Electric vehicle battery",
        "category_s": "vehicle",
        "vector3": [1.0, 0.0, 0.0],
    })
    engine.add_json({
        "id": "2",
        "text_en": "Computer software",
        "category_s": "software",
        "vector3": [0.0, 1.0, 0.0],
    })
    engine.commit()

    # Vector field metadata
    info = engine.field_info("vector3")
    print(info.type)        # VECTOR
    print(info.dimension)   # 3
    print(info.model)       # demo-3d

    # KNN search on a named field
    results = engine.search_vector(
        [1.0, 0.0, 0.0],
        field="vector3",
        limit=10,
    )

    # KNN search with a Lucene query filter
    results = engine.search_vector(
        [1.0, 0.0, 0.0],
        field="vector3",
        limit=10,
        filter_query='category_s:"vehicle"',
    )

    # List all VECTOR fields
    print(engine.vector_fields())  # ['vector3']
```

`VectorFieldConfig` parameters:

| Parameter | Type | Default | Description |
|---|---|---|---|
| `dimension` | `int` | *(required)* | Number of dimensions. Must be > 0. |
| `similarity` | `str` | `"cosine"` | Similarity function: `cosine`, `dot_product`, `euclidean`, `maximum_inner_product`. |
| `model` | `str` | `None` | Optional embedding model identifier stored in the schema. |

---

## Vector Search with Text Query (`search_vector_by_text`)

When an `EmbeddingProvider` is configured, you can search by text directly.

```python
from nlp4j_local_search import SearchEngine, VectorFieldConfig
from my_embedding import MyEmbeddingProvider

embedding = MyEmbeddingProvider()  # must implement embed_query(text: str) -> list[float] and .dimension: int

with SearchEngine(
    lang="ja",
    vector_fields={
        "vector1024": VectorFieldConfig(dimension=1024),
    },
    embedding=embedding,
) as engine:

    # ... add documents ...
    engine.commit()

    results = engine.search_vector_by_text(
        "ヒューズの交換",
        field="vector1024",
        limit=10,
        filter_query='maker_s:"ニッサン"',
    )
```

---

## Vector Search with Field Filters (Legacy)

The legacy `filters=` dict is supported for the default `"vector"` field only.
For named fields use `filter_query=` instead.

```python
with SearchEngine("en", vector_dimension=2) as engine:
    engine.add("1", [1.0, 0.0], fields={"category": "tech"})
    engine.add("2", [0.0, 1.0], fields={"category": "travel"})
    engine.commit()

    results = engine.search_vector(
        [0.9, 0.1], limit=10, filters={"category": "tech"}
    )
```

## Vector queries through REST

For `match` on VECTOR fields and `knn` requests, see the [REST API server documentation](../src/nlp4j_local_search/server/README.md).
