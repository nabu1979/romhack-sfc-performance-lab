# 4-title shared runtime evidence, 2026-10-11

[結論と適用範囲](../../../docs/SA1_FOUR_TITLE_GENERALIZATION_2026-10-11.md)。新3タイトルの結果は隔離kernel実証であり、完成ゲームROMや高速化の証拠ではない。

- `input-inventory.json` / `source-preservation.json`: 原本識別と前後の保持確認。
- `gradius-byte-preservation.json`: 完成済みv0.1 ROMとの全byte一致。
- `live-case-results.json`: 最終一括再現からの6件。実game捕捉入力、元S-CPU oracle、SA-1 interfaceの照合。
- `synthetic-case-results.json`: 明示的な合成4入力。実gameに追加観測したものではない。
- `repeat-protocol.json`: 魂斗羅/超魔界村各258回。request byte wrapを含む合成連続系列。
- `negative-execution.json`: 壊したfixtureを検出できたこと。`false`の個別checkが意図した結果。
- `noninterference.json` / `final-reproduction.json`: 観測on/offと最終frontendのRAM/画面/state同一性。
- `resources/`: 実行上限・終了値・時間・binary SHA。argvの作業pathは変数に正規化し、元recordのSHAを保持。
- `source-provenance.json`: 公式core固定版、使用object/独自frontend/共通coreの識別。
- `development-findings.json`: 初期の未到達・oracle reset scratch・hash採取順・review修正の記録。
- `audits/`: 実測前の静的監査。後の成功範囲は本集計と技術文書で更新する。

`manifest.json` は今回追加した共通実装・profile・文書・集計のwhitelist。自分自身は除外。以前のGradius ROM実装/研究snapshotのmanifestやbyte列は更新していない。
