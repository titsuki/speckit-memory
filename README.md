# Spec Kit Memory

コードを主な根拠として `.specify/memory/` の要件・設計・任意文書を更新する
Spec Kit extension です。`specs/` は補助資料で、無くても動きます。
memory bank は以後の設計・実装で参照する資料です。

## 導入と実行

Python 3.11 以上、Spec Kit 1.0.4 以上・2.0 未満が必要です。
同期するプロジェクトのルートで、このリポジトリのローカルパスを指定します。

```bash
specify extension add /path/to/speckit-memory --dev
```

そのプロジェクトを開いたコーディングエージェントで実行します。

```text
/speckit-memory-sync
/speckit-memory-read
```

| コマンド | 正式名 | 処理 |
| --- | --- | --- |
| `/speckit-memory-sync` | `speckit.memory.sync` | コード／specs から memory bank を更新 |
| `/speckit-memory-read` | `speckit.memory.read` | memory bank をマスキングして現在の開発セッションに読み込む |

エージェントの UI によっては `$speckit-memory-sync` / `$speckit-memory-read` と入力します。
Codex / Claude の skills と Gemini の commands 登録をテスト済みです。
旧 `/speckit-memory` は廃止しました。既に導入済みのプロジェクトでは、同じパスから
`specify extension add /path/to/speckit-memory --dev --force` で更新します。

`after_implement` にも同期 hook が登録されます。自動実行が不要なら、対象プロジェクトの
`.specify/extensions.yml` で、その hook の `enabled` を `false` にします。
`constitution.md` は登録時も同期時も変更しません。

## 開発で知識を読み出す

開発セッションの開始時や設計・実装の前に `/speckit-memory-read` を実行します。

```text
/speckit-memory-read
  → 必須文書＋プラグイン文書＋既存の任意 Markdown を検出
  → 内容をマスキングして、現在のエージェントの文脈に読み込む
  → 関連する要件・設計・制約を把握
  → 続く設計・実装で現在のコードと照合して利用
```

読み出しは memory やコードを書き換えず、コード収集や同期も実行しません。
memory だけのプロジェクトでも実行できます。不足文書は必須／任意を区別して報告し、
未作成の知識を補完しません。新しいセッションでは必要に応じて再実行してください。
読み出しただけでは memory の最新性を保証しません。

既定では全文書を読みます。任意文書を絞る場合は、例えば
`/speckit-memory-read threat-modeling-stride.md` のように指定できます。
spec.md と plan.md は常に対象です。自動の開始前 hook は登録せず、他 extension が
`before_plan` / `before_implement` から `speckit.memory.read` を呼べます。

## 更新される文書

| 文書 | 扱い |
| --- | --- |
| `.specify/memory/spec.md` | 必須。実装済みの振る舞い・要件と、specs にのみある意図を区別 |
| `.specify/memory/plan.md` | 必須。実装された構成・インタフェース・処理・テスト |
| `.specify/memory/**/*.md` | 既存の任意文書を目的・見出しに沿って更新 |
| プラグインの `target` | 未作成でも自動的に同期対象に追加 |
| `constitution.md` | 対象外。どの階層でも書き換えを禁止 |

コードと specs が矛盾する場合、現在の実装の説明にはコードを優先し、
specs の未実装要件は未実装の意図として区別するようエージェントに指示します。
文書の意味的な正しさにはエージェントによる根拠の確認が必要です。

生成部分は次のマーカーの内側です。マーカーの外の手書きは保持します。
ただし既存の手書きに検出可能な機密情報がある場合、その値もマスキングします。
マーカーがない文書は既存内容を手書きとして残し、生成部分を追記します。

```markdown
<!-- speckit-memory:start -->
生成された文書と、根拠ファイルの参照一覧
<!-- speckit-memory:end -->
```

## 任意文書をプラグインで追加する

他の extension は、自身のルートに `memory-plugin.json` と文書用の指示ファイルを
同梱するだけで対応できます。本体への文書名登録や本体の更新は不要です。

```text
.specify/extensions/stride/
├── extension.yml
├── memory-plugin.json
└── instructions/stride.md
```

```json
{
  "schema_version": "1.0",
  "id": "stride",
  "documents": [
    {
      "target": "threat-modeling-stride.md",
      "instructions": "instructions/stride.md",
      "sources": ["**/*"]
    }
  ]
}
```

プロジェクト内で独自に登録する場合は `.specify/memory-plugins/*.json` に配置します。
指示ファイルは各 JSON のディレクトリからの相対パスです。

[STRIDE 拡張の動く例](examples/stride-extension/) は `after_plan` hook から
`speckit.memory.sync` を呼び、STRIDE 文書を含む bank 全体を更新します。

```bash
specify extension add /path/to/speckit-memory/examples/stride-extension --dev
python3 .specify/extensions/memory/scripts/speckit_memory.py plugins
```

インタフェース、hook の書き方、互換性の規則は [プラグイン API](docs/plugin-api.md)、
機械可読の定義は [JSON Schema](schemas/memory-plugin.schema.json) を参照してください。

## 機密情報の取り扱い

同期処理は、ローカル収集 → エージェントによる下書き → 保存前検査に分かれています。
エージェントには収集後のマスキング済み資料だけを読ませます。

- `.env`、認証ファイル、秘密鍵、ログ、隠しディレクトリ、ビルド出力などを除外。
  Git リポジトリでは `git ls-files` を使い、未追跡の Git ignore 対象も除外。
- 既知のキー形式、認証値、アカウント等の代入行、メール、一般的な電話番号、URL、
  一部のドメイン、IP、ローカル絶対パス、実行ユーザー名・ホスト名などをマスキング。
- 生成結果と最終文書を再検査。違反、対象不足、架空の根拠 ID、ソース変更があれば保存しない。
- プラグインは宣言データとして読み、Python import や外部コマンドを実行しない。
  プラグインは収集・除外・検査を無効化できない。

任意の自然文の人名や独自の識別子を、正規表現だけで完全に判別することはできません。
プロジェクト固有の情報は追加除外と完全一致マスキングで指定し、下書きでも確認します。
フィルタは保守的なので、一般的な URL や長い識別子なども伏せる場合があります。

共有設定は `.specify/memory-sync.toml` に置けます。

```toml
exclude = ["fixtures/**", "deploy/**", "*.tfvars", "**/*.tfvars"]
```

秘密の文字列は `.specify/memory-sync/local.toml` のみに置きます。
初回の `prepare` で、このディレクトリを Git ignore にする `.gitignore` が作られます。
先に手でディレクトリを作る場合は、ignore の設定も行ってください。

```toml
redact_literals = ["伏せたい人名", "固有のアカウント識別子", "環境固有の接続先"]
```

配列は共有設定とローカル設定を結合します。環境変数の全列挙、Git の remote や
ユーザー設定の読み取り、収集プログラムからのネットワーク送信は行いません。
エージェントがクラウド型の場合は、そのエージェントにマスキング済み資料が渡ります。

## CLI と処理上の制約

CLI は資料収集と検査・書き込みを担当します。要約・設計の推論は slash command の
指示に従うコーディングエージェントが担当し、CLI 単独で文書を推論生成しません。

```bash
python3 .specify/extensions/memory/scripts/speckit_memory.py read
# 任意文書を選択して読む場合（必須 2 文書も含む）
python3 .specify/extensions/memory/scripts/speckit_memory.py read --document threat-modeling-stride.md
python3 .specify/extensions/memory/scripts/speckit_memory.py prepare
# 返された context を読み、drafts/ 以下へ全 target の下書きを作成
python3 .specify/extensions/memory/scripts/speckit_memory.py commit --run RUN_ID --check
python3 .specify/extensions/memory/scripts/speckit_memory.py commit --run RUN_ID
```

`--root` はサブコマンドの前に指定できます。`--check` は memory を更新しません。
実行状態は `.specify/memory-sync/` 内に保存され、成功した run は削除されます。
失敗・中断した run は、必要な確認後にその `runs/RUN_ID/` を削除できます。
同時同期を lock で拒否します。プロセス異常終了で lock が残った場合は、
同期中の処理がないことを確認して `.specify/memory-sync/lock` を削除してください。

UTF-8 テキストのみを扱います。1 ファイル 256 KB、収集ソース合計 8 MB、
context 32 MB が上限です。大きなファイル・非テキストの除外数を返し、
合計超過時は範囲を狭めるようエラーにします。Git がない場合は通常のディレクトリ走査に
切り替わるため `.gitignore` の規則は使われず、組み込み除外と `exclude` が適用されます。
シンボリックリンクは入力・出力とも拒否します。
read は 1 文書 256 KB、合計 8 MB が上限で、超過時は対象の選択が必要です。
read は一時状態も作成せず、同期中または読み出し中の文書変更を検出した場合は再実行を求めます。

すべての文書を検査してからファイル単位の atomic replace で保存します。
通常の書き込みエラーは変更済みファイルを復元します。プロセス強制終了に対する
複数ファイル全体の原子性や、外部プロセスによる同時編集の完全な隔離は提供しません。

## 開発・検証

```bash
python3 -m unittest discover -s tests -v
```

標準ライブラリのみで実行できます。Spec Kit が PATH にある場合は、Codex / Claude / Gemini の
実際のローカルインストール、両コマンド・hook 登録、STRIDE 検出、specs なしの CLI 保存・読み出しも
検証します。エージェントによる実際の推論・hook 自動実行は、このテストの対象外です。

設計根拠: [Spec Kit Extension API](https://github.github.com/spec-kit/extensions/api.html)。
文書ではなくコードに基づく現状は [memory spec](.specify/memory/spec.md) と
[memory plan](.specify/memory/plan.md) にまとめています。
