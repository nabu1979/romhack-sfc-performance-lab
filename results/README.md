# 保存結果の読み方

[現在地](../docs/CURRENT_STATUS.md) / [報告と実装の対応](../docs/REPOSITORY_GUIDE.md)。ここは測定時の集計・資源・出典・失敗を保存する場所。各manifestはその段階の対象集合と固定版に属する。

## 2026-10-11

- [Gradius live OAM](2026-10-11/gradius3-sa1-rom/)：代表場面、ABI、生成識別
- [4タイトル共通化](2026-10-11/sa1-generalization/README.md)
- [動的参照・割込み公開](2026-10-11/sa1-dynamic-publication/README.md)
- [6タイトルsource/save](2026-10-11/sa1-six-title-contracts/README.md)
- [自然job](2026-10-11/sa1-natural-jobs/README.md)
- [RS1 scatter](2026-10-11/sa1-scatter-jobs/README.md)
- [FF6 5組・公開位相](2026-10-11/sa1-ff6-publication/README.md)
- [HiROM記号配置](2026-10-11/sa1-hirom-layout/README.md)
- [repo整理の検査](2026-10-11/repository-maintenance/README.md)：新しいゲーム測定ではない

## 先行段階

- [2026-10-07](2026-10-07/)：初期計測・probe・CPUモデル
- [2026-10-08](2026-10-08/)：場面再現・guard・候補時計
- [2026-10-09](2026-10-09/)：転送・data依存・常駐・kernel・partition
- 追加の保存パッケージは[checkpoints](../checkpoints/README.md)、固定版は[段階索引](../docs/history/RESEARCH_STAGES.md)

同じ内容の反復、空のstderr、失敗したrun、負対照の不一致にも証拠の意味がある。重複に見えても削除・成功値への修正をしない。resourceのCPU/壁時計とゲーム内master cyclesは別。private raw RAM/state/busは公開せず、集計の成功だけを全場面検証と読まない。
