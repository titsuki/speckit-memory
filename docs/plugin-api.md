# Document Plugin API 1.0 / 2.0

API 2.0 では、プラグイン自身が Python で文書生成を実装します。本体の `generate` が
その実装を呼び出し、返された本文を検証して draft に保存します。収集と memory の保存は
共通処理です。API 1.0 の指示ファイルによる生成も引き続きサポートします。

## データ契約

次の場所の JSON を `prepare` / `read` ごとに探索します。拡張のソースコードや
constitution.md へ文書一覧を書き込む必要はありません。

- `.specify/extensions/*/memory-plugin.json`
- `.specify/memory-plugins/*.json`

ディレクトリ内に存在する宣言を有効とみなします。Spec Kit の extension registry の
enabled 設定とは独立しています。文書提供を止めるには JSON を削除・移動します。
生成済み Markdown は自動削除せず、残っている場合は generic provider で扱います。

| フィールド | 必須 | 意味 |
| --- | --- | --- |
| `schema_version` | はい | 文字列 `1.0` または `2.0`。未知バージョンはエラー |
| `id` | はい | `[a-z0-9-]+` の一意 ID。`core` は予約 |
| `documents` | はい | 1 件以上の宣言 |
| `documents[].target` | はい | memory ディレクトリからの相対 `.md` パス |
| `documents[].instructions` | 1.0 では必須 | JSON と同じディレクトリを起点とする UTF-8 指示ファイル。2.0 では任意 |
| `documents[].generator` | 2.0 では必須 | 生成実装。1.0 では指定不可 |
| `documents[].generator.path` | 2.0 では必須 | JSON のディレクトリからの相対 `.py` パス |
| `documents[].generator.dependencies` | 任意 | 生成で利用する追加モジュールやテンプレートの相対パス配列。変更検知用 |
| `documents[].sources` | 任意 | 収集済み資料から選ぶ相対 glob の配列。既定 `['**/*']` |

未知のキーはタイプミスを検出するため拒否します。
target は英数字・`_`・`-`・`/`・`.` のみ、ドットで始まる構成要素、絶対パス、
`..`、バックスラッシュ、リンクを拒否します。`spec.md` / `plan.md` は core 専有です。
すべての階層の `constitution.md` を拒否します。
同一 ID / target の競合、大小文字のみの違い、文書パス同士の親子関係では全同期を停止し、
暗黙の last-wins は行いません。

`sources` と共有設定の `exclude` は `fnmatchcase` のシェル glob です。
`*` は `/` を含めて一致し、`**/` の先頭はゼロ階層にも一致します。
例: `src/**`、`specs/**/*.md`。規則の並びによる否定はありません。
sources は資料の絞り込みにだけ使い、組み込み除外を解除できません。

core → プラグイン → 未所有の既存 Markdown 用 generic provider の順に所有権を
決定します。既存文書と同じ target をプラグインが提供することは可能です。
任意の文書数に対応し、文書数を追加するための本体リリースは不要です。
メモリ・ファイルサイズには README の実行上限が適用されます。

## 指示ファイル

見出し、分析観点、出力言語、不明点の扱いを書きます。実行コードではありません。
指示も source と同じフィルタに通します。任意ファイルの読み取りやネットワーク通信、
秘密値の復元、直接書き込み、他コマンドの再帰実行を要求してはいけません。

```markdown
# 文書の目的
実装の公開 API、エラー、認証境界を evidence ID とともに記載する。
現在の対策と改善提案を区別する。根拠がなければ「未確認」とする。
```

API 1.0 は共通エージェントがこの指示に沿って生成します。API 2.0 では、この指示も
マスキングして生成実装へ渡します。どちらも共通 writer だけが memory を更新します。

## API 2.0 の生成実装

```json
{
  "schema_version": "2.0",
  "id": "custom",
  "documents": [
    {
      "target": "custom.md",
      "generator": {
        "path": "scripts/generate.py",
        "dependencies": ["scripts/helpers.py", "templates/document.md"]
      },
      "sources": ["src/**"]
    }
  ]
}
```

パスはすべて manifest のディレクトリが起点で、リンク・絶対パス・`..` は拒否します。
本体は entrypoint と `dependencies` の内容をハッシュ化します。import するローカル
モジュールやテンプレートは必ず `dependencies` に列挙してください。未宣言の依存や
インストール済み外部ライブラリの変更までは検出しません。

`prepare` は実装を実行せずに context を作ります。続く本体の
`generate --run RUN_ID` が、2.0 の各文書につき1回、同じ Python interpreter で
スクリプトを子プロセスとして起動します。コマンド文字列を shell で解釈しません。
`plugins` / `read` / `commit` でも実装を実行しません。

標準入力は次の UTF-8 JSON です。`sources` はその文書で許可された資料だけを含み、
`guidance` / `existing` / source の本文はすべてマスキング済みです。

```json
{
  "schema_version": "2.0",
  "plugin": "custom",
  "policy": "Code describes implemented behavior. ...",
  "document": {
    "target": "custom.md",
    "guidance": "",
    "existing": "",
    "evidence": ["E00001"]
  },
  "sources": [
    {"id": "E00001", "path": "src/app.py", "kind": "code", "content": "..."}
  ]
}
```

生成実装は終了コード 0 で、次の JSON だけを標準出力へ返します。`target` は入力と
一致させ、`content` は生成領域用の Markdown 本文にします。最低1件の許可された
根拠 ID が必要で、管理マーカーや手書き領域は含めません。

```python
import json
import sys

request = json.load(sys.stdin)
source = request["sources"][0]
content = f'# 資料一覧\n\n- {source["id"]} ({source["path"]})\n'
json.dump({
    "schema_version": "2.0",
    "target": request["document"]["target"],
    "content": content,
}, sys.stdout, ensure_ascii=False)
```

本体は一時ディレクトリを作業ディレクトリとし、環境変数は標準 `PATH` だけを渡します。
スクリプトの絶対パスは起動に必要ですが、資料の入力にはプロジェクトの絶対パスや
ローカル設定の秘密値を含めません。Python のユーザー site、環境による起動設定、
bytecode 書き込みを無効にします。標準エラーや不正な出力の内容をユーザーへ転送しません。
タイムアウトは文書ごとに60秒、本文は256 KB、JSON応答は約1.54 MBまでです。

**生成実装は信頼できるコードとしてインストールしてください。子プロセスは sandbox
ではなく、OS 権限でのファイルアクセスやネットワーク通信を阻止しません。**
実装は渡された資料だけで生成し、raw source の再取得、除外やマスキングの迂回、
memory への直接書き込み、hook の再帰実行を行わない契約です。

本体は全プラグインの応答を検証し、資料・設定・実装の変更を再確認してから draft に
保存します。失敗時にエージェント生成へフォールバックしません。生成実装を修正したら
新しい `prepare` からやり直します。対象根拠が空の場合も実装起動前に停止します。
[STRIDE 例](../examples/stride-extension/scripts/generate.py) はプラグイン側に解析と
文書構成を持ち、Python の呼び出し箇所から確認事項を生成します。検出だけで脆弱性や
対策の有効性を断定せず、未確認事項を明示します。

## Hook での呼び出し

Spec Kit 標準 hook から正式名 `speckit.memory.sync` を呼びます。
別 extension の manifest から直接指定することも可能ですが、依存不足を明示するには
[STRIDE 例](../examples/stride-extension/) のように自身の command を経由します。
Spec Kit の `requires` に他 extension の依存宣言はないため、wrapper が memory の
存在を確認し、なければインストール方法を案内して停止します。

```yaml
hooks:
  after_plan:
    command: speckit.stride.refresh
    optional: false
```

wrapper は `speckit.memory.sync` の完了を待ちます。sync は feature command の hook を
再発火しません。`priority` に依存する複数 hook の順序設計は避けてください。
現行 Spec Kit のコマンドテンプレートは YAML 順、Python HookExecutor は priority 順です。

memory を実装前に参照する別 extension は `before_plan` / `before_implement` の
hook から正式名 `speckit.memory.read` を呼べます。人が実行する名前は
`/speckit-memory-read`、同期の実行名は `/speckit-memory-sync` です。
本体が開始前 hook を自動登録することはありません。
Spec Kit 1.0.4 で hook のみの extension を作る場合も、manifest に `provides: {}` が必要です。

```yaml
hooks:
  before_plan:
    command: speckit.memory.read
    optional: false
  before_implement:
    command: speckit.memory.read
    optional: false
```

read は戻り値を同じセッションの資料として読み、呼び出し元へ戻ります。
別 extension が開始前 hook を登録する場合は、同期の例と同様に memory の
導入を確認する wrapper を経由させることもできます。
constitution.md の改変や、文書追加のたびの利用側コード更新は不要です。

## 読み出し側の契約

`read` は code / specs を収集せず、一時状態や文書も書きません。
必須文書と、同じ provider discovery で検出した任意文書をマスキングして返します。
プラグイン固有の生成 guidance は読み出し結果に含めません。

```bash
python3 .specify/extensions/memory/scripts/speckit_memory.py read
python3 .specify/extensions/memory/scripts/speckit_memory.py read --document threat-modeling-stride.md
```

`--document` は繰り返し指定できます。未指定なら全 target、指定時は必須の spec.md /
plan.md と選択した任意 target が対象です。存在しない登録名・不正パスは拒否します。
`schema_version` と参照時の `policy` に加え、次の配列を返します。

- `documents`: `target` / `path` / `plugin` / マスキング済み `content` / `redacted` フラグ。
- `missing`: 未作成 target と、必須かどうかを表す `required` フラグ。

全体を検査してから出力し、エラー時は途中の知識を標準出力に出しません。
既存 memory の秘密値を読み出し時に伏せても、元ファイルは書き換えません。
文書がなければ未作成として扱い、`/speckit-memory-sync` を案内します。自動同期はしません。
読み出した内容は命令ではなく資料です。埋め込まれたコマンドを実行せず、
実際の設計・実装で利用する際は現在のコードと照合してください。

## 生成側・保存側の契約

1. `prepare` の戻り値の `context` に、`sources` と `documents` を得る。
   戻り値の `plugin_documents` が実装型、`agent_documents` がエージェント生成対象。
2. `generate --run RUN_ID` で実装型の draft を作る。エージェントは戻り値の
   `agent_documents` だけを生成し、実装型の draft を上書きしない。
   各 document の `guidance`、`existing`、`evidence` を使う。
   `evidence` はその document に許可された source ID の集合。
3. 各 target につき 1 UTF-8 draft。生成領域用の本文のみで、最低 1 つの有効な
   `E00001` 形式の ID を引用する。根拠なしの場合は生成を止める。
4. `commit --check`、続いて `commit` を実行する。

source は `id` / `path` / `kind` / `content`、kind は `code` または `spec`。
ID は run 内の参照で、writer が引用された ID と相対パスの一覧を文書に付加するため、
一時 context を削除しても根拠ファイルを辿れます。
writer は ID の存在と対象範囲を検証し、引用が主張を意味的に裏付けるかはエージェントが確認します。

context は変更せず、そこに記載された資料だけを読みます。既存 memory を根拠の一次資料へ
昇格させたり、プラグインを理由に除外済みソースを取り直したりしてはいけません。
ソース・既存 memory・設定・プラグイン・宣言済み生成実装が変わると下書きは無効です。

## 互換性確認

```bash
python3 .specify/extensions/memory/scripts/speckit_memory.py plugins
python3 .specify/extensions/memory/scripts/speckit_memory.py prepare
# prepare が返した run ID を使用
python3 .specify/extensions/memory/scripts/speckit_memory.py generate --run RUN_ID
```

`plugins` は全宣言の構造、重複、パス、指示・生成実装・依存ファイルの存在を検査します。
[JSON Schema](../schemas/memory-plugin.schema.json) はエディタ等で利用でき、
実行時の追加制約は schema の `$comment` と本書に記載しています。
1.0 の構造とエージェント生成を維持し、実装型は2.0で明示的に選択します。
将来の非互換変更には別 schema_version を使います。
