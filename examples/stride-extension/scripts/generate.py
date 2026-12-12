#!/usr/bin/env python3
"""Generate a conservative STRIDE review from supplied evidence only.

This example owns its generation logic and needs no agent or external service.
Python call sites identify review points; their presence is not a vulnerability
finding, and this intentionally does not infer mitigations from missing matches.
"""

import ast
import json
import sys


REVIEW_POINTS = {
    "input": ("Spoofing", "外部入力の呼び出し。入力元の認証と検証を確認する。"),
    "open": ("Tampering", "ファイルアクセスの呼び出し。操作モード、パス検証、権限を確認する。"),
    "print": ("Information Disclosure", "出力の呼び出し。機密値の混入と出力先を確認する。"),
    "eval": ("Elevation of Privilege", "動的評価の呼び出し。入力の信頼性と実行権限を確認する。"),
    "exec": ("Elevation of Privilege", "動的実行の呼び出し。入力の信頼性と実行権限を確認する。"),
    "subprocess.run": ("Elevation of Privilege", "子プロセス起動の呼び出し。引数と実行権限を確認する。"),
    "subprocess.Popen": ("Elevation of Privilege", "子プロセス起動の呼び出し。引数と実行権限を確認する。"),
}
CATEGORIES = ("Spoofing", "Tampering", "Repudiation", "Information Disclosure", "Denial of Service", "Elevation of Privilege")


def call_name(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return call_name(node.value) + "." + node.attr
    return ""


def generate(request):
    sources = request["sources"]
    rows = {category: [] for category in CATEGORIES}
    inventory, unparsed = [], []
    for source in sources:
        citation = source["id"] if source["kind"] == "spec" else f'{source["id"]} ({source["path"]})'
        inventory.append(f'- {citation}: {"実装資料" if source["kind"] == "code" else "補足の意図（実装済みとは扱わない）"}')
        if source["kind"] != "code" or not source["path"].endswith(".py"):
            continue
        try:
            tree = ast.parse(source["content"])
        except (SyntaxError, ValueError, RecursionError):
            unparsed.append(citation)
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and call_name(node.func) in REVIEW_POINTS:
                category, observation = REVIEW_POINTS[call_name(node.func)]
                rows[category].append(f'{observation} {citation} L{node.lineno}')
    lines = ["# STRIDE threat model", "", "## 分析範囲", "",
             "マスキング済み資料のPython構文から確認箇所を抽出する。呼び出しの存在だけでは脆弱性と断定しない。",
             "信頼境界、データフロー、別名による呼び出し、認証・認可の実効性は未確認。Python以外は資料一覧のみ。", "",
             *inventory, "", "## 脅威と確認事項", "",
             "| 分類 | 観測した確認箇所 | 現在の対策・残存リスク | 検証方法 |",
             "| --- | --- | --- | --- |"]
    for category in CATEGORIES:
        # Bound the report for large corpora without dropping the evidence list.
        observations = "<br>".join(rows[category][:20]) or "この解析で具体的な確認箇所を特定できず。安全性は未確認。"
        if len(rows[category]) > 20:
            observations += f"<br>ほか {len(rows[category]) - 20} 件（表示省略）。"
        lines.append(f"| {category} | {observations} | 未確認 | 根拠コードと運用条件を個別レビューする。 |")
    lines.extend(["", "## 不明点と制約", "", "対策の有無、攻撃可能性、監査ログ、リソース上限は追加確認が必要。"])
    if unparsed:
        lines.append("構文解析できなかった資料（マスキングの影響を含む）: " + ", ".join(unparsed))
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    request = json.load(sys.stdin)
    response = {"schema_version": "2.0", "target": request["document"]["target"], "content": generate(request)}
    json.dump(response, sys.stdout, ensure_ascii=False)
