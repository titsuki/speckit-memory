<!-- speckit-memory:start -->
# Spec Kit Memory 詳細設計

## 構成と依存

Python 3.11 以上の標準ライブラリのみを利用する。
Spec Kit extension は正式 command、alias、before_plan / before_implement の
read hook と after_implement の sync hook を宣言する。
インストール先の script は同梱 package を import するため、追加の pip 導入は不要。
E00011 (pyproject.toml)、E00010 (extension.yml)、E00013 (scripts/speckit_memory.py)。

## 同期フロー

1. `prepare` が共有・ローカル設定を読み、provider と source を探索する。
   生データのハッシュで変更を識別し、マスキング済み context を一時保存する。
2. エージェントは context だけを読み、全 target の生成領域用 draft を作る。
   コードを実装の根拠とし、specs の意図と不明点を区別する。
3. `commit --check` は全対象・privacy・引用・snapshot を検査する。
4. `commit` が再検査し、生成領域を置換して根拠パス一覧を付ける。
   成功した run の context と draft は削除する。

補足要件と実装状況は文書内で説明し、仕様資料のパス・リンクは残さない。
`validate_spec_references` は下書きと手書き領域を含む最終文書を検査する。
補足資料の根拠一覧は ID と説明のみ、コードの根拠一覧は相対パスを保持する。
手書き領域に参照がある場合は保存を止め、利用者が修正する。

E00016 (speckit_memory/core.py)、E00003 (commands/sync.md)、E00015 (speckit_memory/cli.py)。

## 読み出しフロー

`read` は config と共通 discovery を使い、既存 memory の content をマスキングして返す。
必須の 2 文書は常に選び、任意の target は全件または --document で指定する。
戻り値は参照方針の policy、documents、missing。各 document に相対 path と
provider、content、redacted フラグを付け、不足には required フラグを付ける。
E00016 (speckit_memory/core.py)、E00015 (speckit_memory/cli.py)。

read はソース収集やファイル書き込みを行わない。同期中の lock、読取中の文書・設定・
plugin 変更、パス不正、リンク、非 UTF-8、サイズ超過は出力前に拒否する。
新規セッションでは必要に応じて再実行する。機密値の復元や memory 内の命令実行を禁止し、
続く開発で実コードと照合するよう agent command が指示する。
E00002 (commands/read.md)、E00016。

正式名は speckit.memory.read と speckit.memory.sync。利用者の実行名は
/speckit-memory-read と /speckit-memory-sync。本体が before_plan / before_implement に
read を登録し、呼び出し元の処理を続ける前に読み込みを完了する。
利用側の .specify/extensions.yml で各 hook の enabled を false にすると無効化できる。
E00010 (extension.yml)、E00004 (docs/plugin-api.md)。

## Provider インタフェース

core が spec.md / plan.md を所有する。
外部拡張の memory-plugin.json とプロジェクト側の memory-plugins JSON を探索し、
schema 1.0 の id・documents・target・instructions・sources を検証する。
未所有の既存 Markdown には generic provider を割り当てる。
宣言はデータであり実行コードとして import しない。E00016、E00012 (schemas/memory-plugin.schema.json)。

指示は JSON 起点の相対ファイル、sources は収集済み資料からの glob 選択。
予約文書、重複、大小文字衝突、親子の文書パス、越境、リンクを拒否する。
E00016。STRIDE 拡張は after_plan で wrapper を呼び、共通 workflow に委譲する。
E00007 (examples/stride-extension/extension.yml)、E00006 (examples/stride-extension/commands/refresh.md)。

## 収集と privacy

Git が利用できるルートでは Git の対象一覧、その他はディレクトリ走査を使う。
隠しディレクトリ、認証関連ファイル、ログ、生成物等を除外する。
UTF-8、単一ファイル・合計のサイズ制限を検査する。E00016。

機密形式と完全一致値をローカルで置換し、draft と最終文書を再検査する。
一時状態は Git ignore を設定する。ネットワーク送信処理は含まない。
E00017 (speckit_memory/privacy.py)、E00016。
クラウド型エージェントに渡る資料はマスキング後の内容となる。
未知の PII を自動保証するものではなく、個別の追加設定が必要。E00003、E00017。

## 保存と整合性

lock で同期同士を排他し、下書き中の source・memory・設定・plugin 変更を拒否する。
全対象を検査してからファイル単位の atomic replace を行い、通常の書き込みエラーでは
変更済み内容を復元する。強制終了時の全体トランザクションは実装していない。
手書きは生成マーカーの外側に保持するが、検出した機密値は除去する。E00016。

## 検証境界

標準ライブラリの unittest で入力、provider、privacy、snapshot、保存を検証する。
実 Spec Kit へのローカル導入と alias・hook の登録を Codex / Claude / Gemini で確認し、read hook の登録も検証する。
生成する主張の正確性と実エージェントでの hook 実行は別途実プロジェクトで確認する。
E00021 (tests/test_memory.py)、E00020 (tests/test_extension_integration.py)。

### Evidence references

- E00002: `commands/read.md`
- E00003: `commands/sync.md`
- E00004: `docs/plugin-api.md`
- E00006: `examples/stride-extension/commands/refresh.md`
- E00007: `examples/stride-extension/extension.yml`
- E00010: `extension.yml`
- E00011: `pyproject.toml`
- E00012: `schemas/memory-plugin.schema.json`
- E00013: `scripts/speckit_memory.py`
- E00015: `speckit_memory/cli.py`
- E00016: `speckit_memory/core.py`
- E00017: `speckit_memory/privacy.py`
- E00020: `tests/test_extension_integration.py`
- E00021: `tests/test_memory.py`
<!-- speckit-memory:end -->
