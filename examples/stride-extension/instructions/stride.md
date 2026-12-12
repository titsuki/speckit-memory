# STRIDE threat model

実装の信頼境界、データフロー、外部インタフェースを証拠 ID とともに示す。
Spoofing / Tampering / Repudiation / Information Disclosure / Denial of Service /
Elevation of Privilege ごとに、脅威、既存の対策、残存リスク、検証方法を表にする。
コードに存在する対策と提案を明確に分け、確認できない事項は「未確認」とする。
specs が無くてもコードから分析する。秘密値や実環境の接続先は記載しない。
