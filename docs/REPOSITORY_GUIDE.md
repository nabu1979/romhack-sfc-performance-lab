# 設計・コード・証拠の案内

[目的](../README.md) → [現在地](CURRENT_STATUS.md) → [利用手順](USAGE.md) → 必要な実装・証拠へ進む。[全技術文書](README.md) / [過去の段階](history/RESEARCH_STAGES.md)。

## どこが正本か

| 場所 | 役割・変更先 |
| --- | --- |
| [experiments/sa1-profile-runtime](../experiments/sa1-profile-runtime/README.md) | 現行の共通runtime、10 profiles、観測器、受入/比較器、194件の単体試験。共通SA-1機能はここで保守する |
| [experiments/gradius3-sa1-rom](../experiments/gradius3-sa1-rom/README.md) | 固定したGradius実ゲームOAM版の生成器・BPS・検証器。現行runtimeとのbyte回帰の基準 |
| [その他のexperiments](../experiments/README.md) | 先行kernel/partition、bsnes校正、REA/Ghidra等の独立実験。各固定条件を参照 |
| [tools](../tools/README.md) / [recipes](../recipes/README.md) | 初期Yamabuki系の診断checker・場面設定。runtimeの二重正本ではない |
| [patches](../patches/README.md) | 別の固定Yamabuki checkoutへ適用する段階差分。このrepoへ適用しない |
| [docs](README.md) | 現在の案内・設計報告・日付付き段階報告 |
| [results](../results/README.md) | 日付/実験別の集計・資源・provenance・失敗記録 |
| [checkpoints](../checkpoints/README.md) | 当時のパスとhashを保持する保存パッケージ。開発正本へ統合しない |
| [metadata](../metadata/README.md) | 固定source/patchの出典、歴史的manifest |
| [scripts](../scripts/README.md) | 現行のrepo案内検査と、初期段階用の3つの限定shell試験 |

新しいSA-1 runtime機能はruntime配下、旧診断checkerの保守はroot toolsへ置く。ゲーム定数・ABI・所有範囲は対応profile/個別checkerに置き、共通emitterへ混入させない。

## 現行runtimeの読み順

1. [適用表](SA1_APPLICABILITY_MATRIX.md)でタイトルと証拠の層を選ぶ。
2. [runtime構成・profile一覧](../experiments/sa1-profile-runtime/README.md)で受入契約と実装を読む。
3. 対応する日付資料と[集計](../results/README.md)を組にして確認する。
4. [利用手順](USAGE.md)から単体試験か私的入力を使う再現かを選ぶ。

設計は、source識別/監査 → profile受入 → worker/受渡し → 同値・実効アクセス・費用 → 元consumer公開 → 全ゲームmapper/save、の順で検証する。前半の成功から後半を省略しない。「公開」はここでは未完成bufferを消費側へ見せないためのデータ公開を指す。

## 実装と報告の対応

| 問い | 主な報告 | 集計 |
| --- | --- | --- |
| 実ゲームOAM版は何を変えたか | [Gradius](GRADIUS3_SA1_ROM_2026-10-11.md) | [live結果](../results/2026-10-11/gradius3-sa1-rom/) |
| core/profileを別タイトルへ再利用できたか | [4作共通化](SA1_FOUR_TITLE_GENERALIZATION_2026-10-11.md) | [共通化](../results/2026-10-11/sa1-generalization/README.md) |
| 動的ROM/RAMと割込みをどう扱うか | [Contra/超魔界村](SA1_DYNAMIC_AND_PUBLICATION_CONTRACTS_2026-10-11.md) | [動的・公開](../results/2026-10-11/sa1-dynamic-publication/README.md) |
| source mapperと合成saveの境界は何か | [6作契約](SA1_SIX_TITLE_SOURCE_SAVE_CONTRACTS_2026-10-11.md) | [source/save](../results/2026-10-11/sa1-six-title-contracts/README.md) |
| 自然な仕事量・RTS/DBR/pointerを扱えるか | [FF6/RS1候補](SA1_NATURAL_JOB_ADAPTERS_2026-10-11.md) | [自然job](../results/2026-10-11/sa1-natural-jobs/README.md) |
| 非連続出力・異幅helperを扱えるか | [RS1 scatter](SA1_SCATTER_JOB_ADAPTER_2026-10-11.md) | [scatter](../results/2026-10-11/sa1-scatter-jobs/README.md) |
| 最終値一致だけでは見逃す公開故障は何か | [FF6 NMI](SA1_FF6_PUBLICATION_CONTRACT_2026-10-11.md) | [5組入力・公開](../results/2026-10-11/sa1-ff6-publication/README.md) |
| HiROM配置はどこまで保持できるか | [記号検証](SA1_HIROM_LAYOUT_FEASIBILITY_2026-10-11.md) | [配置](../results/2026-10-11/sa1-hirom-layout/README.md) |

## 履歴ハッシュと複製の扱い

過去のmanifestは**対応する固定commitとファイル集合**への記録。READMEや共通coreが進んだ現在のtree全体の検証表ではない。旧hashを書き換えて成功扱いにしない。[固定版の索引](history/RESEARCH_STAGES.md)を参照する。

- `metadata/candidate-clock-2026-10-08/` の3記録は0006段階。[対応保存commit](https://github.com/nabu1979/romhack-sfc-performance-lab/tree/8f148baa4b59cada62bf155887f34991538f3a09)で確認する。内部パスは当時のrepo root/上流source基準。
- 各checkpointのSHA256SUMSはそのフォルダ内の保存対象だけを表す。第二タイトルのsource-reviewは完全build用sourceではない。
- rootとcheckpointにあるchecker/recipe/文書の複製、A/off/A結果、空ログ、前後hash、LICENSE複製は証拠の意味があるため保持する。
- `experiments/sa1-partition/verify_published_evidence.py` は歴史的manifestを照合する。現在の可変README等で実行して不一致になっても、過去の計算結果を再測定したことにはならない。[検査の範囲](USAGE.md)

今回の整理ではruntime・profile・ROM生成器・既存証拠のbyte列や配置を変えない。旧入口本文は[原文保存](history/README.md)に残す。
