<!-- speckit-memory:start -->
# Spec Kit Memory 要件定義

## 目的と利用者

開発者が、コードを一次根拠として memory bank の要件・設計・任意文書を更新する。
memory は以後の設計・実装の参考資料とし、同期でコードや feature specs を変更しない。
文書生成の判断はコーディングエージェントが担当し、ローカル CLI は資料収集と
検査・保存を担当する。E00003 (commands/sync.md)、E00015 (speckit_memory/cli.py)。

## 実装された機能

- `/speckit-memory-sync` 用 alias と正式名 `speckit.memory.sync` を提供する。
  `after_implement` hook でも同期を呼ぶ。E00010 (extension.yml)。
- 必須文書は `.specify/memory/spec.md` と `plan.md`。
  specs がなくてもコードと通常文書から準備・保存できる。
  specs は補助的な意図として区別する。E00016 (speckit_memory/core.py)、E00003。
- 補足要件とその実装状況は文書内に要約し、元の仕様資料なしでも理解できるようにする。
  補足資料は根拠 ID のみで引用し、資料パス・リンクは下書きと保存前の最終文書で拒否する。
  根拠一覧も補足の意図という説明のみとし、コードの相対パスは保持する。E00016、E00003。
- 任意文書は既存 Markdown または document plugin の宣言で発見する。
  STRIDE 等の文書名を本体に追加する必要はない。E00016、E00009 (examples/stride-extension/memory-plugin.json)。
- 他 extension は hook と wrapper command から同期を呼べる。
  constitution.md は全階層で対象外。E00007 (examples/stride-extension/extension.yml)、
  E00006 (examples/stride-extension/commands/refresh.md)、E00016。
- 機密ファイル除外、入力マスキング、出力検査、ローカル追加マスキングを提供する。
  元データや不正値をエラーログに出さない。E00017 (speckit_memory/privacy.py)、E00015、E00016。
- 手書き領域を保持し、生成領域を置換する。既存手書きの検出可能な機密値は伏せる。
  不正なマーカー、無効な引用、対象不足、古い下書きは保存前に拒否する。E00016。

## 知識の読み出し

`/speckit-memory-read` と正式名 `speckit.memory.read` で、必須文書と任意文書を
現在の開発セッションの参考資料として読み込める。共有の provider discovery を使い、
文書の追加に利用側や本体の変更を必要としない。
E00010 (extension.yml)、E00002 (commands/read.md)、E00016。

読み出しは既存 memory をマスキングして返し、コード収集・同期・一時ファイル作成・
元文書の変更を行わない。必須の spec.md と plan.md は常に対象で、任意文書は選択できる。
不足は必須と任意を区別して報告する。memory だけの環境でも利用できる。
E00016 (speckit_memory/core.py)、E00021 (tests/test_memory.py)。

本体は before_plan / before_implement に自動読み出し hook を登録し、設計・実装前に
memory を読み込む。利用側の .specify/extensions.yml で各 hook の enabled を false に
すると無効化できる。手動コマンドによる読み込み・再読み込みも利用できる。
読み出しは鮮度を検証する処理ではなく、後続の設計・実装で現在のコードと照合する。
E00002、E00010、E00020 (tests/test_extension_integration.py)。

## 品質と検証

テストは specs なし、100 plugin、privacy 拒否、ソース変更、リンク、競合パス、
通常の保存エラーからの復元を対象とする。Codex / Claude / Gemini へ実際にインストールし、
両コマンド・hook 登録と STRIDE 文書を含む CLI 保存・読み出しを検証する。
E00021 (tests/test_memory.py)、E00020 (tests/test_extension_integration.py)。

## 制約と未確認事項

未知の人名・独自識別子を完全に自動検出するものではない。
ローカル設定と生成前後の内容確認が必要。CLI は引用 ID の存在を検査するが、
主張の意味的妥当性はエージェントの確認に依存する。E00017、E00016、E00003。

エージェントの実推論と hook の自律実行は自動テストの対象外。
強制終了時の複数ファイル全体の原子性と外部同時編集の完全隔離は未提供。
E00020、E00016。

### Evidence references

- E00002: `commands/read.md`
- E00003: `commands/sync.md`
- E00006: `examples/stride-extension/commands/refresh.md`
- E00007: `examples/stride-extension/extension.yml`
- E00009: `examples/stride-extension/memory-plugin.json`
- E00010: `extension.yml`
- E00015: `speckit_memory/cli.py`
- E00016: `speckit_memory/core.py`
- E00017: `speckit_memory/privacy.py`
- E00020: `tests/test_extension_integration.py`
- E00021: `tests/test_memory.py`
<!-- speckit-memory:end -->
