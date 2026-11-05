nlp4j-local-search/src/nlp4j_local_search/mcp/README_ja.md

# nlp4j-local-search — MCP サーバー

[nlp4j-local-search](https://github.com/oyahiroki/nlp4j-local-search) の [Model Context Protocol (MCP)](https://modelcontextprotocol.io/) サーバーです。
全文検索・集計・CRUD・スキーマ参照・JVM診断といった検索エンジンのすべての機能を MCP ツールとして公開し、Claude Desktop などの MCP 対応クライアントから直接呼び出せます。

[← プロジェクト README](../../../README.md) · [Python API](../../../docs/python-api.md) · [REST API](../server/README.md) · [English](README.md) · [Bob 連携](README_bob.md)

---

## インストール

```bash
pip install "nlp4j-local-search[mcp]"
```

---

## クイックスタート

### stdio トランスポート（Claude Desktop など）

```bash
nlp4j-local-search-mcp stdio --lang ja
```

### HTTP SSE トランスポート

```bash
nlp4j-local-search-mcp sse --lang ja --host 127.0.0.1 --port 8765
```

---

## CLI リファレンス

### サブコマンド

| サブコマンド | トランスポート | 用途 |
|---|---|---|
| `stdio` | 標準入出力 | Claude Desktop・ローカル MCP クライアント |
| `sse` | HTTP Server-Sent Events | リモートクライアント・Web 統合 |

### 共通オプション

| オプション | デフォルト | 説明 |
|---|---|---|
| `--lang` | `ja` | インデックス言語: `ja` または `en` |
| `--data PATH` | *(なし)* | 起動時に読み込む `.jsonl` / `.jsonl.gz` ファイルのパス |
| `--index-dir DIR` | *(なし)* | `save_index_to()` で保存済みのインデックスディレクトリのパス |
| `--auto-analyze` | `false` | NLP4J 自動形態素解析を有効にする |
| `--jvm-arg ARG` | *(なし)* | JVM 起動引数（複数指定可、例: `--jvm-arg=-Xmx8g`） |

### SSE 専用オプション

| オプション | デフォルト | 説明 |
|---|---|---|
| `--host` | `127.0.0.1` | バインドするホスト |
| `--port` | `8765` | バインドするポート |

### エンジン初期化モード

起動時に以下のいずれか1つのモードが適用されます。

| モード | 起動条件 | 動作 |
|---|---|---|
| ファイルから読み込み | `--data PATH` | 空のエンジンを作成し、JSONL ファイルを読み込む |
| 保存済みインデックスを開く | `--index-dir DIR` | ディスク上の Lucene インデックスを復元する |
| 空エンジン | *(どちらも指定なし)* | 空のインデックスで起動。ツール経由でドキュメントを追加する |

> **注意:** `--data` と `--index-dir` を同時に指定した場合は `--index-dir` が優先されます。

---

## Claude Desktop の設定

`claude_desktop_config.json`（またはワークスペースの `mcp.json`）に以下を追加してください。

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

保存済みインデックスを開く場合:

```json
{
  "mcpServers": {
    "nlp4j-local-search": {
      "command": "nlp4j-local-search-mcp",
      "args": ["stdio", "--lang", "ja", "--index-dir", "/path/to/saved-index", "--jvm-arg", "-Xmx8g"]
    }
  }
}
```

---

## 利用可能なツール

### 検索

| ツール名 | 説明 |
|---|---|
| `search` | Lucene クエリ構文による全文検索 |
| `search_semantic` | Embedding を使った意味的ベクトル検索（起動時に Embedding 設定が必要） |
| `validate_query` | Lucene クエリ構文を検証し、パースエラーを返す |

#### `search`

```
query  : str        Lucene クエリ（例: "高橋留美子 AND 星", "category_s:tech"）
limit  : int = 10   返す最大件数
```

JSON 配列を返します:

```json
[
  { "id": "doc-1", "body": "...", "score": 3.14, "data": null },
  ...
]
```

#### `search_semantic`

```
query  : str        自然言語クエリテキスト
limit  : int = 10   返す最大件数
```

`search` と同じ JSON 配列形式を返します。

#### `validate_query`

```
query  : str   検証する Lucene クエリ文字列
```

```json
{ "valid": true }
{ "valid": false, "message": "Cannot parse ..." }
```

---

### CRUD

| ツール名 | 説明 |
|---|---|
| `add_document` | 1件のドキュメントをインデックスに追加する（commit は自動で行われない） |
| `add_documents` | 複数のドキュメントを一括追加する（commit は自動で行われない） |
| `delete_document` | ID 指定でドキュメントを削除する（commit は自動で行われない） |
| `commit` | インデックスへの変更を確定する |
| `load_data` | JSONL / JSONL.GZ ファイルを読み込んでインデックスを構築する |

#### `add_document`

```
doc_id  : str          ドキュメント ID
body    : str          メインテキストコンテンツ
fields  : str = "{}"   追加フィールドの JSON オブジェクト文字列
                       （例: '{"category_s": "tech", "year_i": 2025}'）
```

```json
{ "status": "added", "id": "doc-1" }
```

#### `add_documents`

```
documents : str   JSON 配列文字列。
                  各要素の形式: {"id": "...", "body": "...", "fields": {...}}
```

```json
{ "status": "added", "count": 5 }
```

#### `delete_document`

```
doc_id : str   削除するドキュメントの ID
```

```json
{ "status": "deleted", "id": "doc-1" }
```

#### `commit`

引数なし。

```json
{ "status": "committed" }
```

#### `load_data`

```
path : str   .jsonl または .jsonl.gz ファイルのパス
```

```json
{ "status": "loaded", "read_count": 1000, "loaded_count": 1000, "elapsed_seconds": 2.34 }
```

---

### 集計

| ツール名 | 説明 |
|---|---|
| `count` | ドキュメント総数を返す（Lucene クエリで絞り込み可） |
| `aggregate` | KEYWORD / INTEGER / DATE フィールドの Terms 集計 |
| `view_field` | フィールドの値分布を整形テキストで返す |
| `date_histogram` | DATE フィールドのヒストグラム |
| `relative_rate` | Lucene クエリにマッチするドキュメントの特徴語を抽出する |

#### `count`

```
query : str = ""   Lucene フィルタークエリ（空 = 全件）
```

```json
{ "count": 42 }
```

#### `aggregate`

```
field : str          フィールド名（集計可能フィールドのみ）
size  : int = 10     返す上位 N 件
query : str = ""     Lucene フィルタークエリ（省略可）
```

```json
{ "buckets": [{ "key": "tech", "doc_count": 120 }, ...] }
```

#### `view_field`

```
field    : str          フィールド名
query    : str = ""     Lucene フィルタークエリ（省略可）
size     : int = 10     表示する上位件数
interval : str = ""     DATE ヒストグラムの間隔（"year", "month", "day"）
```

整形済みテキストテーブル（`ViewResult.__str__()` の出力）を返します。

#### `date_histogram`

```
field    : str          DATE 型フィールド名
interval : str          集計間隔（"year", "month", "day", "hour"）
query    : str = ""     Lucene フィルタークエリ（省略可）
```

```json
{ "buckets": [{ "key": "2024", "doc_count": 300 }, ...] }
```

#### `relative_rate`

```
lucene_query   : str            対象ドキュメント集合を絞り込むクエリ
field          : str            分析対象フィールド名
candidate_size : int = 1000     評価する候補値の数
```

```json
{
  "buckets": [
    { "key": "Nissan", "count": 42, "all_count": 120, "relative_rate": 3.5 },
    ...
  ]
}
```

---

### スキーマ

| ツール名 | 説明 |
|---|---|
| `fields` | インデックス内の全フィールド名一覧 |
| `field_info` | 指定フィールドの型・集計可否などの詳細情報 |
| `aggregatable_fields` | 集計に使用できるフィールドの一覧 |
| `fields_summary` | 全フィールドのカバレッジ・ユニーク数・例示値の統計サマリー |

#### `fields` / `aggregatable_fields`

```json
{ "fields": ["body", "category_s", "year_i", "created_dt", "vector"] }
```

#### `field_info`

```
field : str   フィールド名
```

```json
{
  "name": "category_s",
  "type": "KEYWORD",
  "stored": true,
  "aggregatable": true,
  "sortable": true,
  "range": false,
  "multi_valued": false,
  "dimension": null,
  "similarity": null,
  "model": null
}
```

フィールド型の一覧:

| 型 | 説明 |
|---|---|
| `TEXT` | 全文検索対象テキスト |
| `KEYWORD` | 完全一致・Terms 集計 |
| `INTEGER` / `DOUBLE` | 数値（範囲クエリ・集計可） |
| `DATE` | 日付（範囲クエリ・ヒストグラム可） |
| `VECTOR` | ベクトル（KNN 検索用） |

#### `fields_summary`

整形済みテキストテーブル（`FieldsSummary.__str__()` の出力）を返します。

---

### システム

| ツール名 | 説明 |
|---|---|
| `engine_info` | ドキュメント数・Embedding 有無・JVM ヒープメモリの複合情報 |
| `jvm_memory` | JVM ヒープメモリ詳細（最大 / 割り当て済み / 使用中 / 空き） |
| `save_index` | 現在のインデックスをディスクに保存する |

#### `engine_info`

```json
{
  "document_count": 1097340,
  "embedding_enabled": false,
  "jvm_memory": {
    "max_heap_mb": 7962,
    "total_heap_mb": 512,
    "used_heap_mb": 124,
    "free_heap_mb": 388
  }
}
```

#### `jvm_memory`

```json
{ "max_heap_mb": 7962, "total_heap_mb": 512, "used_heap_mb": 124, "free_heap_mb": 388 }
```

#### `save_index`

```
path : str   保存先ディレクトリのパス
```

```json
{ "status": "saved", "path": "./my-saved-index" }
```

---

## アーキテクチャ

```
MCP クライアント（Claude Desktop など）
        │  stdio または HTTP SSE
        ▼
 nlp4j-local-search-mcp
        │
        ├── main.py            CLI エントリポイント（argparse）
        ├── engine_holder.py   SearchEngine シングルトン管理
        ├── server.py          MCPServer + ツール登録
        └── tools/
            ├── search.py      search, search_semantic, validate_query
            ├── crud.py        add_document, add_documents, delete_document, commit, load_data
            ├── aggregate.py   count, aggregate, view_field, date_histogram, relative_rate
            ├── schema.py      fields, field_info, aggregatable_fields, fields_summary
            └── system.py      engine_info, jvm_memory, save_index
                    │
                    ▼
             SearchEngine（JPype / Apache Lucene）
```

### SearchEngine のライフサイクル

`SearchEngine` のインスタンスはサーバープロセス起動時に1度だけ作成され（`engine_holder.initialize_engine()`）、すべてのツール呼び出しで共有されます。再作成は行われません。

> **JVM の制約:** JVM はプロセス内で1度しか起動できません。`--jvm-arg=-Xmx8g` のようなヒープサイズ指定は最初の起動時にのみ有効です。JVM 設定を変更する場合はサーバープロセスの再起動が必要です。

### エラーハンドリング

すべてのツールは内部で例外をキャッチし、例外をスローせずに JSON エラーオブジェクトを返します。

```json
{ "error": "SearchEngine is not initialized. Call initialize_engine() first." }
```

---

## プログラムからの利用

```python
from nlp4j_local_search.mcp.engine_holder import initialize_engine
from nlp4j_local_search.mcp.server import create_mcp_server

initialize_engine(lang="ja", data_path="data.jsonl.gz")
mcp = create_mcp_server()
mcp.run(transport="stdio")
```

---

## フィールド命名規則

サフィックスによるフィールド型の自動認識:

| サフィックス | 型 | 例 |
|---|---|---|
| `_s` | KEYWORD（単一値） | `category_s`, `maker_s` |
| `_ms` | KEYWORD（複数値） | `tags_ms` |
| `_i` | INTEGER | `year_i`, `count_i` |
| `_d` | DOUBLE | `price_d`, `score_d` |
| `_dt` | DATE | `created_dt`, `published_dt` |

---

## 関連ドキュメント

- [プロジェクト README](../../../README.md)
- [Python API](../../../docs/python-api.md)
- [REST API サーバー](../server/README.md)
- [データ処理](../data/README.md)
- [CLI リファレンス](../cli/README.md)
