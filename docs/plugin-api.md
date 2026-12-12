# Document Plugin API 1.0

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
| `schema_version` | はい | 文字列 `1.0`。未知バージョンはエラー |
| `id` | はい | `[a-z0-9-]+` の一意 ID。`core` は予約 |
| `documents` | はい | 1 件以上の宣言 |
| `documents[].target` | はい | memory ディレクトリからの相対 `.md` パス |
| `documents[].instructions` | はい | JSON と同じディレクトリを起点とする UTF-8 指示ファイル |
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

core → 宣言プラグイン → 未所有の既存 Markdown 用 generic provider の順に所有権を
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

プラグイン固有のコードの実行、プロセス間 JSON-RPC、外部 API 呼び出しはありません。
すべての生成は共通のエージェント workflow を通り、共通 writer だけが memory を更新します。
インストールする他 extension 自体のコードは信頼済みとして扱う必要があります。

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
2. 各 document の `guidance`、`existing`、`evidence` を使う。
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
ソース・既存 memory・設定・プラグインが変わると下書きは無効です。

## 互換性確認

```bash
python3 .specify/extensions/memory/scripts/speckit_memory.py plugins
python3 .specify/extensions/memory/scripts/speckit_memory.py prepare
```

`plugins` は全宣言の構造、重複、パス、指示の存在を検査します。
[JSON Schema](../schemas/memory-plugin.schema.json) はエディタ等で利用でき、
実行時の追加制約は schema の `$comment` と本書に記載しています。
1.0 はここで示す構造を維持します。将来の非互換変更には別 schema_version を使います。
