# web-simple Plan

## Overview

`src/nlp4j_local_search/web_simple/` として、ローカル専用のシンプルなWebアプリケーションを追加する。

**目的:** ファイルアップロードとLucene検索をブラウザから操作できる最小限のUI。  
**起動コマンド:** `nlp4j-local-search-web`  
**アーキテクチャ:** FastAPI (API only) + 静的HTMLファイル (SPA, vanilla JS) + SearchEngine。

### 制約
- ローカルホスト専用（デフォルト: `127.0.0.1:8080`）
- インメモリインデックスのみ（再起動で消える）
- フロントエンドは純粋なHTML + vanilla JS（外部JSライブラリ不使用）
- 新しい optional dependency グループ `[web]` に `fastapi>=0.115` と `uvicorn>=0.30` を追加
- `jinja2` は使わない（HTMLは静的ファイルとして `web_simple/static/` に配置）

---

## Sub-Tasks

---

### Sub-Task 1: パッケージ骨格とCLIエントリポイント

**Intent:** `web_simple` モジュールの骨格を作り、`nlp4j-local-search-web` コマンドで起動できる状態にする。

**Expected Outcomes:**
- `src/nlp4j_local_search/web_simple/__init__.py` が存在する
- `src/nlp4j_local_search/web_simple/main.py` が argparse + uvicorn.run を持つ
- `pyproject.toml` の `[project.scripts]` に `nlp4j-local-search-web` が追加される
- `pyproject.toml` の `[project.optional-dependencies]` に `web` グループが追加される（`fastapi>=0.115`, `uvicorn>=0.30`）

**Todo List:**
1. `src/nlp4j_local_search/web_simple/__init__.py` を作成（空または簡単なexport）
2. `src/nlp4j_local_search/web_simple/main.py` を作成
   - argparse: `--lang` (default: `ja`), `--data` (optional JSONL path), `--host` (default: `127.0.0.1`), `--port` (default: `8080`), `--jvm-arg` (append)
   - `initialize_engine()` 相当の処理（SearchEngine生成 + DataPipeline読み込み）
   - `uvicorn.run(app, host=host, port=port, workers=1)` 呼び出し
   - 起動時にURLを表示: `print(f"Web UI: http://{host}:{port}")`
3. `pyproject.toml` に `nlp4j-local-search-web` スクリプトエントリを追加
4. `pyproject.toml` に `[web]` optional dependency グループを追加

**Relevant Context:**
- `src/nlp4j_local_search/server/main.py` — 既存CLIエントリポイントのパターン
- `src/nlp4j_local_search/mcp/engine_holder.py` — SearchEngine初期化パターン
- `pyproject.toml` — 既存スクリプトと依存関係の定義

**Status:** `[x] done`

---

### Sub-Task 2: FastAPI アプリケーションとエンジンホルダー

**Intent:** SearchEngine を保持するシングルトンホルダーとFastAPIアプリファクトリを実装する。

**Expected Outcomes:**
- `src/nlp4j_local_search/web_simple/engine_holder.py` — `set_engine()`, `get_engine()` 関数
- `src/nlp4j_local_search/web_simple/app.py` — `create_app(engine)` 関数、静的ファイルのマウント、lifespan対応
- `GET /` → `static/index.html` を返す
- FastAPIのlifespan内でエンジンをホルダーにセット

**Todo List:**
1. `engine_holder.py` を作成: `set_engine(engine)` / `get_engine()` の2関数（MCPの `engine_holder.py` と同パターン）
2. `app.py` を作成:
   - `create_app(engine) -> FastAPI` 関数
   - lifespan内で `set_engine(engine)` を呼ぶ
   - `app.mount("/static", StaticFiles(...), name="static")` で静的ファイルをマウント
   - `GET /` エンドポイント: `static/index.html` を返す（`FileResponse`）
   - ルーターを `include_router` で登録（後続サブタスクで実装）

**Relevant Context:**
- `src/nlp4j_local_search/server/app.py` — FastAPIアプリファクトリパターン
- `src/nlp4j_local_search/mcp/engine_holder.py` — エンジンホルダーパターン

**Status:** `[x] done`

---

### Sub-Task 3: 検索・フィールド情報APIルーター

**Intent:** フロントエンドから呼ばれる検索・スキーマ情報API（Luceneクエリ検索、フィールド一覧、集計）を実装する。

**Expected Outcomes:**
- `src/nlp4j_local_search/web_simple/routers/search.py` が以下を提供:
  - `POST /api/search` — `{"query": str, "limit": int}` → SearchResultのリスト
  - `GET /api/fields` → aggregatable KEYWORDフィールドの一覧（フィールド名+型）
  - `GET /api/aggregate/{field}` → 指定フィールドの上位値リスト（`engine.aggregate()` 利用）
  - `GET /api/count` — 全ドキュメント数

**Todo List:**
1. `src/nlp4j_local_search/web_simple/routers/` ディレクトリと `__init__.py` を作成
2. `routers/search.py` を作成:
   - `APIRouter(prefix="/api")` を使用
   - `POST /search`: `engine.search(query, limit)` を呼ぶ。結果を `[{id, body, score}]` のJSONで返す
   - `GET /fields`: `engine.aggregatable_fields()` でKEYWORDフィールドを返す（`field_kind()` で型フィルタ）
   - `GET /aggregate/{field}`: `engine.aggregate(field, size=20)` でバケットを返す
   - `GET /count`: `engine.count()` を返す
   - エンジン未初期化・エラー時は適切なHTTPエラーを返す

**Relevant Context:**
- `src/nlp4j_local_search/server/service.py` — 既存の検索サービスパターン
- `src/nlp4j_local_search/engine.py` — `search()`, `aggregatable_fields()`, `aggregate()`, `count()`, `field_kind()` メソッド

**Status:** `[x] done`

---

### Sub-Task 4: ファイルアップロードAPIルーター

**Intent:** ブラウザからファイルをアップロードしてインメモリインデックスに追加するAPIを実装する。

**Expected Outcomes:**
- `routers/upload.py` が以下を提供:
  - `POST /api/upload` — multipart/form-data でファイルを受け取り、一時ファイルに書き出して `FileIndexer.index_file()` に渡す
  - 処理結果（インデックス件数、ファイル名、経過時間）をJSONで返す
  - 一時ファイルは処理後に削除する
  - Pythonの `tempfile` モジュールを使う

**Todo List:**
1. `routers/upload.py` を作成:
   - `POST /api/upload`: `UploadFile` を受け取る
   - `tempfile.NamedTemporaryFile` に書き込み
   - `FileIndexer().index_file(tmp_path, engine, commit=True)` を呼ぶ
   - `IndexFileResult` の情報を `{"status", "file_name", "pages_indexed", "elapsed_seconds", "error"}` として返す
   - 一時ファイルは `finally` で削除

**Relevant Context:**
- `src/nlp4j_local_search/file_indexer/indexer.py` — `FileIndexer.index_file()` シグネチャ
- `src/nlp4j_local_search/file_indexer/result.py` — `IndexFileResult` フィールド
- FastAPI `UploadFile` の使い方

**Status:** `[x] done`

---

### Sub-Task 5: フロントエンド HTML/JS

**Intent:** ブラウザで操作できるSPA（シングルページアプリ）を実装する。vanilla JS のみ使用。

**Expected Outcomes:**
- `src/nlp4j_local_search/web_simple/static/index.html` が存在し、以下を提供:
  - 2タブUI: 「🔍 検索」「📁 ファイルアップロード」
  - **検索タブ:**
    - Luceneクエリテキストボックス（メインクエリ入力）
    - `GET /api/fields` でフィールド一覧を取得し、KEYWORDフィールドのドロップダウンを動的に生成
    - 各ドロップダウン選択時に `GET /api/aggregate/{field}` で値候補を取得して値ドロップダウンを表示
    - フィールド + 値を選択すると `field:value` 形式のLuceneクエリがメインテキストボックスに追加される
    - 検索ボタンで `POST /api/search` を呼び、結果をテーブル表示
    - ドキュメント件数（`GET /api/count`）を常に表示
  - **アップロードタブ:**
    - ファイル選択 + アップロードボタン
    - `POST /api/upload` に multipart で送信
    - 結果（成功/失敗、ページ数）を表示

**Todo List:**
1. `src/nlp4j_local_search/web_simple/static/` ディレクトリを作成
2. `index.html` を作成:
   - タブ切り替えロジック（CSS + vanilla JS）
   - 検索タブ: テキストボックス、フィールドドロップダウン群、結果テーブル
   - アップロードタブ: ファイル入力、結果表示エリア
   - `fetch` API でバックエンドと通信
   - スタイルはインライン `<style>` タグ（外部CSSなし）
   - 日本語UIテキスト

**Relevant Context:**
- `src/nlp4j_local_search/web_simple/routers/search.py` — APIエンドポイント定義（前サブタスク）
- `src/nlp4j_local_search/web_simple/routers/upload.py` — アップロードエンドポイント（前サブタスク）

**Status:** `[x] done`

---

### Sub-Task 6: `pyproject.toml` パッケージ設定の確認と tests

**Intent:** 新モジュールが正しくパッケージに含まれ、既存テストが壊れていないことを確認する。

**Expected Outcomes:**
- `setuptools` の `find_packages` 設定で `web_simple` が自動検出される（`src` ディレクトリ方式なので追加設定不要のはず）
- `pyproject.toml` の `[project.optional-dependencies]` に `web` グループが追加済み（Sub-Task 1で実施済み）
- `static/index.html` が `package_data` に含まれる（`pyproject.toml` の `[tool.setuptools.package-data]` を更新）
- 既存テスト（`tests/mcp/`, `tests/file_indexer/`）が引き続き全パス

**Todo List:**
1. `pyproject.toml` の `[tool.setuptools.package-data]` を確認・更新し、`web_simple/static/*` を含める
2. `python -m pytest tests/` で既存テスト全パスを確認

**Relevant Context:**
- `pyproject.toml` — 現在の `package-data` 設定（`jars/*.jar` のみ）

**Status:** `[x] done`

---

## Notes

- `web_simple` は `server` モジュールとは独立。`server` のコードは再利用しない（全文検索特化のシンプルUIのため）
- フロントエンドへの外部リソース読み込み（CDN等）は使わない（オフライン環境対応）
- `static/index.html` の `<script>` と `<style>` はすべてインライン（1ファイル完結）
