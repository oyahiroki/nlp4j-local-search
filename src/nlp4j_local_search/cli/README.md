nlp4j-local-search/src/nlp4j_local_search/cli/README.md

# Command-Line Interfaces

Command-line tools and interactive utilities for `nlp4j-local-search`.

[← Project README](../../../README.md) · [Python API](../../../docs/python-api.md) · [Data processing](../data/README.md) · [REST API](../server/README.md)

---

## Directory Structure

```text
src/nlp4j_local_search/cli/
├── __init__.py           # Package entry and re-exports
├── main.py               # Unified command dispatcher
├── README.md             # This documentation
├── commands.py           # Backward-compatibility re-export of data.commands
├── context.py            # Backward-compatibility re-export of data.context
├── shell.py              # Backward-compatibility re-export of data.shell
├── data/                 # nlp4j-data: Interactive data manipulation REPL
│   ├── __init__.py
│   ├── context.py        # DataShellContext (state & undo stack)
│   ├── commands.py       # Command implementations (Command Pattern)
│   └── shell.py          # DataShell REPL loop & main()
└── search/               # nlp4j-local-search: Local search CLI
    ├── __init__.py
    └── main.py           # CLI argument parsing & main entry point
```

---

## Command-Line Scripts

| Command | Entry Point | Description |
|---|---|---|
| `nlp4j-data` | `nlp4j_local_search.cli.data.shell:main` | Interactive REPL for inspecting, transforming, and saving JSONL datasets. |
| `nlp4j-local-search` | `nlp4j_local_search.cli.main:main` | Unified CLI: serve, shell, data, mcp, info. |

---

The canonical entry point is `nlp4j-local-search`. Run `nlp4j-local-search --help` for commands. The legacy `--lang ...` invocation still launches the search shell; `nlp4j-local-search shell --lang ja` is recommended.

## 1. Data Manipulation Shell (`nlp4j-data`)

### Overview
`nlp4j-data` allows users to interactively load JSONL datasets, inspect attributes, preview records, apply transformation operations (such as removing or renaming fields), undo operations, and export transformed data or pipeline configurations.

### Launching the Shell

```bash
nlp4j-data
```

Or via Python:

```bash
python -m nlp4j_local_search.cli.data.shell
```

### Available Commands

| Command | Syntax | Description |
|---|---|---|
| `data` | `data <path>` | Opens a JSONL file as the active data source and clears history. |
| `attrs` | `attrs` | Displays all attribute/field names of the transformed document. |
| `head` | `head [n]` | Previews the first `n` transformed documents in JSON format (default: 1). |
| `remove` | `remove <field> [field ...]` | Removes one or more fields from every document and pushes state to undo history. |
| `rename` | `rename <from> <to>` | Renames a field and pushes state to undo history. |
| `pipeline` | `pipeline` | Displays the current data source and applied transformation chain. |
| `undo` | `undo` | Reverts the last transformation step. |
| `write_jsonl` | `write_jsonl <path>` | Writes the transformed documents to a destination JSONL file. |
| `save_config`| `save_config <path>` | Exports the current pipeline configuration to a JSON file. |
| `help` / `?` | `help [command]` | Shows a list of available commands or usage help for a specific command. |
| `exit` / `quit` | `exit` or `quit` | Exits the interactive shell. |

### Usage Example

```text
>> data sample.jsonl
Loaded source: sample.jsonl
Documents: 100

>> attrs
id
title
text
unwanted_field

>> head 1
{"id": 1, "title": "First Document", "text": "Hello world", "unwanted_field": "temp"}

>> remove unwanted_field
Removed: unwanted_field
id, title, text

>> rename text body
Renamed: text -> body
id, title, body

>> pipeline
Source:
  sample.jsonl
Transforms:
  1. remove unwanted_field
  2. rename text -> body

>> write_jsonl output.jsonl
100

>> save_config pipeline_config.json
Config saved: pipeline_config.json

>> exit
```

### Programmatic Usage

```python
from nlp4j_local_search.cli.data import DataShell

shell = DataShell()
shell.execute("data sample.jsonl")
shell.execute("remove unwanted_field")
output = shell.execute("attrs")
print(output)
```

---

## 2. Search CLI (`nlp4j-local-search`)

### Overview
`nlp4j-local-search` is the command-line interface for indexing, querying, and analytics on local Lucene search engines.

### Running

```bash
nlp4j-local-search --lang ja
nlp4j-local-search --lang en --auto-analyze
nlp4j-local-search --lang ja --time-zone "Asia/Tokyo"
nlp4j-local-search --lang ja --jvm-arg=-Xmx8g
```

Or via Python:

```bash
python -m nlp4j_local_search.cli.search.main --lang ja
```

### Available Commands

| Command | Syntax | Description |
|---|---|---|
| `help` / `?` | `help` | Show help for all available commands. |
| `info` | `info` | Show engine and JVM diagnostic information (document count, language, heap memory). |
| `load` | `load("file.jsonl")` | Load a JSONL / JSONL.GZ dataset and build a local Lucene index. Optionally generate embeddings with `embedding="<field>"`. |
| `fields` | `fields` | Show a summary of all fields that contain values (type, coverage, unique count, example). |
| `aggregatable_fields` | `aggregatable_fields` | List fields available for aggregation / `view`. |
| `count` | `count` | Show the total number of loaded documents. |
| `search` | `search("query", [limit])` | Search using Lucene Query Parser syntax. |
| `semantic_search` | `semantic_search("query", [limit])` | Search by vector similarity (requires `embedding=` at load time). |
| `view` | `view("field" [, size] [, min_count])` | Show popular values of a field, or a date histogram for DATE fields. Accepts an optional Lucene query as second arg and `interval=` keyword for date histograms. |
| `exit` / `quit` | `exit` | Exit the interactive shell. |

### `info` — Engine & JVM Diagnostics

`info` displays document count, language, auto-analyze setting, and JVM heap memory.
This is useful for diagnosing memory pressure when working with large datasets.

```text
>> info

Documents:       1,097,340
Language:        ja
Auto Analyze:    False

JVM
Java:            25.0.1
Max Heap:        7,962 MB
Allocated Heap:    512 MB
Used Heap:         124 MB
Free Heap:         388 MB
```

If `Max Heap` is too small for your dataset, restart the process with a larger heap:

```bash
# Increase JVM heap to 16 GB (must be specified at first SearchEngine creation)
nlp4j-local-search --lang ja --jvm-arg=-Xmx16g
```

> **Note:** JVM can only be started once per process. The `--jvm-arg` option
> (or `jvm_args=` in Python) takes effect only on the **first** `SearchEngine` initialization.
> Subsequent calls to `SearchEngine()` with different `jvm_args` are silently ignored.

### Usage Example

```text
>> load("dataset.jsonl.gz")
Loading documents...
Loading: 1,097,340 documents | 45,000 docs/sec | 24.4s
Loaded 1,097,340 documents in 24.38 seconds (45,009 docs/sec).

>> info

Documents:       1,097,340
Language:        ja
Auto Analyze:    False

JVM
Java:            25.0.1
Max Heap:        7,962 MB
Allocated Heap:  1,024 MB
Used Heap:         820 MB
Free Heap:         204 MB

>> count
1,097,340

>> fields
...

>> search("高橋留美子", 5)
[doc-1] score=3.1415
...

>> view("category_s")
...

>> exit
bye
```


## Related documentation

- [JSONL data processing](../data/README.md)
- [Python library API](../../../docs/python-api.md)
- [Vector search](../../../docs/vector-search.md)
