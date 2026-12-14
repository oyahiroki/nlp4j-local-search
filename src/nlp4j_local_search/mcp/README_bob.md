nlp4j-local-search/src/nlp4j_local_search/mcp/README_bob.md

# Bob から nlp4j-local-search MCP サーバーを使う

このドキュメントでは、[IBM Bob](https://www.ibm.com/docs/en/bob) から
`nlp4j-local-search` MCP サーバーを利用するための設定手順を説明します。

[← MCP サーバー README（英語）](README.md) · [← MCP サーバー README（日本語）](README_ja.md) · [← プロジェクト README](../../../README.md)

---

## 前提条件

- Bob がインストールされていること
- Python 3.10 以上がインストールされていること（`python --version` で確認）
- Java 21 以上がインストールされていること（`java --version` で確認）

---

## ステップ 1 — パッケージをインストールする

```bash
pip install "nlp4j-local-search[mcp]"
```

インストール後、`nlp4j-local-search-mcp` コマンドが使えることを確認します。

```bash
nlp4j-local-search-mcp --help
```

---

## ステップ 2 — Bob の MCP 設定ファイルを編集する

Bob の MCP 設定ファイルは以下の2箇所に配置できます。

| スコープ | ファイルパス | 有効範囲 |
|---|---|---|
| **グローバル** | `~/.bob/settings/mcp.json` | すべてのワークスペースで有効 |
| **ワークスペース** | `.bob/mcp.json`（プロジェクトルート直下） | そのワークスペースのみで有効 |

同名のサーバーが両方に定義されている場合は、ワークスペース設定が優先されます。

### 起動パターン A：空のエンジンで起動（ドキュメントをツールで追加）

```json
{
  "mcpServers": {
    "nlp4j-local-search": {
      "command": "nlp4j-local-search-mcp",
      "args": ["stdio", "--lang", "ja"]
    }
  }
}
```

### 起動パターン B：JSONL ファイルを起動時に読み込む（推奨）

```json
{
  "mcpServers": {
    "nlp4j-local-search": {
      "command": "nlp4j-local-search-mcp",
      "args": [
        "stdio",
        "--lang", "ja",
        "--data", "/absolute/path/to/data.jsonl.gz"
      ]
    }
  }
}
```

### 起動パターン C：保存済みインデックスを開く

```json
{
  "mcpServers": {
    "nlp4j-local-search": {
      "command": "nlp4j-local-search-mcp",
      "args": [
        "stdio",
        "--lang", "ja",
        "--index-dir", "/absolute/path/to/saved-index"
      ]
    }
  }
}
```

### 起動パターン D：大容量データセット向け（JVM ヒープを拡張）

```json
{
  "mcpServers": {
    "nlp4j-local-search": {
      "command": "nlp4j-local-search-mcp",
      "args": [
        "stdio",
        "--lang", "ja",
        "--data", "/absolute/path/to/large-data.jsonl.gz",
        "--jvm-arg", "-Xmx8g"
      ]
    }
  }
}
```

> **注意:** `--data` および `--index-dir` にはファイルシステム上の**絶対パス**を指定してください。
> 相対パスはBobのワーキングディレクトリからの相対となり、意図しないパスになる場合があります。

> **注意:** `--jvm-arg` で指定するJVMヒープサイズはプロセス起動時に一度だけ有効になります。
> 変更するにはBobを再起動してください。

---

## ステップ 3 — Bob を再起動してサーバーを接続する

設定ファイルを保存すると、Bob はホットリロードでMCPサーバーに接続を試みます。
ワークスペースフォルダーを開いた状態で Bob を使用していることを確認してください
（空のウィンドウでは MCP サーバーは接続されません）。

Bob の MCP パネルで **nlp4j-local-search** がオンラインになっていることを確認します。

---

## ステップ 4 — Bob から使ってみる

接続が確認できたら、Bob のチャットで自然言語で検索や操作を指示できます。

### 使用例

**ドキュメント数の確認:**
```
インデックスに何件のドキュメントが入っていますか？
```

**全文検索:**
```
「機械学習」についてのドキュメントを5件検索してください。
```

**フィールド一覧の確認:**
```
インデックスにどのようなフィールドがありますか？
```

**集計:**
```
category_s フィールドの上位10件の値とその件数を教えてください。
```

**ドキュメントの追加:**
```
id="doc-001", body="これはテストドキュメントです" というドキュメントを追加してコミットしてください。
```

**インデックスの保存:**
```
現在のインデックスを ./saved-index ディレクトリに保存してください。
```

---

## HTTP SSE トランスポートを使う（オプション）

`stdio` の代わりに SSE トランスポートを使うと、サーバーをプロセスとして常時起動し、
Bob がリモートで接続する構成が取れます。

### 1. サーバーを起動する

```bash
nlp4j-local-search-mcp sse --lang ja --data /path/to/data.jsonl.gz --host 127.0.0.1 --port 8765
```

### 2. Bob の MCP 設定で `url` を指定する

```json
{
  "mcpServers": {
    "nlp4j-local-search": {
      "url": "http://127.0.0.1:8765/sse"
    }
  }
}
```

> **注意:** SSE サーバーは Bob とは独立したプロセスで動作します。
> Bob を再起動してもサーバーは停止しません。必要に応じて手動で停止してください。

---

## Windows パスの記述例

Windows 環境では、パスのバックスラッシュをスラッシュに置き換えるか、
バックスラッシュを二重にしてエスケープします。

```json
{
  "mcpServers": {
    "nlp4j-local-search": {
      "command": "nlp4j-local-search-mcp",
      "args": [
        "stdio",
        "--lang", "ja",
        "--data", "C:/Users/username/data/corpus.jsonl.gz"
      ]
    }
  }
}
```

または `${workspaceFolder}` 変数でワークスペース相対パスを指定することもできます。

```json
{
  "mcpServers": {
    "nlp4j-local-search": {
      "command": "nlp4j-local-search-mcp",
      "args": [
        "stdio",
        "--lang", "ja",
        "--data", "${workspaceFolder}/data/corpus.jsonl.gz"
      ]
    }
  }
}
```

---

## トラブルシューティング

### サーバーが接続されない

1. Bob の MCP パネルでエラーメッセージを確認する
2. ターミナルで直接コマンドを実行して出力を確認する:
   ```bash
   nlp4j-local-search-mcp stdio --lang ja
   ```
3. `--data` / `--index-dir` のパスが存在するか確認する:
   ```bash
   # Windows
   Test-Path "C:\path\to\data.jsonl.gz"
   ```

### `nlp4j-local-search-mcp` コマンドが見つからない

```bash
pip install "nlp4j-local-search[mcp]"
```

を再実行し、Python の `Scripts` ディレクトリが PATH に含まれているか確認してください。

```bash
# Windows — Python の Scripts ディレクトリを確認
python -c "import sys, os; print(os.path.join(os.path.dirname(sys.executable), 'Scripts'))"
```

### Java が見つからない / JVM エラー

```bash
java --version
```

Java 21 以上がインストールされていない場合は [Adoptium](https://adoptium.net/) からインストールしてください。

### `OutOfMemoryError` / ヒープ不足

大容量のデータセットを扱う場合は `--jvm-arg=-Xmx8g` でヒープサイズを拡大してください。

```json
"args": ["stdio", "--lang", "ja", "--data", "/path/to/data.jsonl.gz", "--jvm-arg", "-Xmx8g"]
```

---

## 利用可能なツール一覧

Bob が利用できる MCP ツールの一覧です。

| ツール名 | カテゴリ | 概要 |
|---|---|---|
| `search` | 検索 | Lucene クエリ構文で全文検索 |
| `search_semantic` | 検索 | テキストをEmbeddingに変換して意味検索 |
| `validate_query` | 検索 | Lucene クエリ構文の検証 |
| `add_document` | CRUD | 1件のドキュメントを追加 |
| `add_documents` | CRUD | 複数ドキュメントを一括追加 |
| `delete_document` | CRUD | ID 指定でドキュメントを削除 |
| `commit` | CRUD | インデックスへの変更を確定 |
| `load_data` | CRUD | JSONL ファイルを読み込んでインデックス構築 |
| `count` | 集計 | ドキュメント数（絞り込み可） |
| `aggregate` | 集計 | Terms 集計 |
| `view_field` | 集計 | フィールド値の分布を表示 |
| `date_histogram` | 集計 | 日付フィールドのヒストグラム |
| `relative_rate` | 集計 | 特徴語抽出（relativeRate） |
| `fields` | スキーマ | 全フィールド名一覧 |
| `field_info` | スキーマ | フィールドの型・属性詳細 |
| `aggregatable_fields` | スキーマ | 集計可能フィールド一覧 |
| `fields_summary` | スキーマ | フィールド統計サマリー |
| `engine_info` | システム | ドキュメント数・JVMメモリ診断情報 |
| `jvm_memory` | システム | JVM ヒープメモリ詳細 |
| `save_index` | システム | インデックスをディスクに保存 |

詳細は [README_ja.md](README_ja.md) を参照してください。
