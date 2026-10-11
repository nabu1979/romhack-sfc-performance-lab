# 研究段階の索引

日付付き報告は当時の観測・未達・失敗の記録。[現在地](../CURRENT_STATUS.md)を上書きする最新宣言ではない。測定codeのcommit、証拠を保存したこのrepoのcommit、manifestの親commitを区別する。

## 2026-10-07〜09: 計測から固定jobへ

| 段階 | 説明・実装 | 証拠 |
| --- | --- | --- |
| source監査・初期計測 | [SOURCE_AUDIT](../SOURCE_AUDIT.md)、[実装](../IMPLEMENTATION.md)、[再現](../REPRODUCE.md) | [2026-10-07](../../results/2026-10-07/) |
| probe・CPU時間モデル | [第2A](../PHASE2A_PROBES.md)、[第2B](../PHASE2B_CPU_MODEL.md) | [root checker](../../tools/README.md) |
| 自然な場面再現とanchor比較 | [通常再現](../REPRODUCE_SCENE.md)、[anchor](../ANCHORED_CPU_MODEL_2026-10-08.md)、[泡比較](../GRADIUS3_BUBBLE_CPU_COMPARISON_2026-10-08.md) | [bubble-cpu](../../results/2026-10-08/bubble-cpu/) |
| guard・候補時計・費用 | [guard](../GUARD_AND_CANDIDATE_EVIDENCE_2026-10-08.md)、[候補時計](../CANDIDATE_CLOCK_RESULTS_2026-10-08.md)、[費用](../OFFLOAD_COST_ASSESSMENT_2026-10-08.md) | [2026-10-08](../../results/2026-10-08/)、[checkpoint](../../checkpoints/README.md) |
| 転送・広い処理群・依存 | [転送](../SA1_TRANSFER_COST_2026-10-09.md)、[広い群](../WIDE_GROUP_EVIDENCE_2026-10-09.md)、[data](../CANDIDATE_DATA_CONSTRAINTS_2026-10-09.md)、[判定条件](../FEASIBILITY_CRITERIA_2026-10-09.md) | [2026-10-09](../../results/2026-10-09/) |
| 常駐・kernel・2-job partition | [常駐](../SA1_RESIDENT_CONTRACT_2026-10-09.md)、[kernel](../SA1_KERNEL_2026-10-09.md)、[partition](../SA1_PARTITION_2026-10-09.md) | [実験入口](../../experiments/README.md) |

固定2-jobの成功は後のlive版とは別。CPU-only 2倍モデルの58→4も、全58jobをSA-1で実行した数ではない。partition保存manifestの正確な保存版は [64da42aa](https://github.com/nabu1979/romhack-sfc-performance-lab/tree/64da42aa7a43ce9feeee18e3b9698752654d5de5)。その`base_repository_commit`は親を示し、完成後のtreeではない。

Yamabuki patch 0001–0013の親sourceと依存は[パッチ案内](../../patches/README.md)。旧guideの詳細な段階対応表は[整理前原文](docs--REPOSITORY_GUIDE.before-cleanup-2026-10-11.txt)と[固定commitの表示](https://github.com/nabu1979/romhack-sfc-performance-lab/blob/ef273cb65301aef211c4bcce821fdabcc278dd56/docs/REPOSITORY_GUIDE.md)で読める。

## 2026-10-11: live OAMから6タイトルの適用条件へ

| 段階 | 正本報告 | 保存時の固定版 |
| --- | --- | --- |
| Gradius live OAM | [実装](../GRADIUS3_SA1_ROM_2026-10-11.md)、[既存版比較](../GRADIUS3_EXISTING_SA1_COMPARISON_2026-10-11.md) | [生成器・provenance](../../experiments/gradius3-sa1-rom/README.md) |
| 4タイトル共通化 | [4作](../SA1_FOUR_TITLE_GENERALIZATION_2026-10-11.md) | [f9744300](https://github.com/nabu1979/romhack-sfc-performance-lab/tree/f97443000fbae9949858b057da35d5dd81153543) |
| 動的ROM/RAM・超魔界村公開 | [動的/公開](../SA1_DYNAMIC_AND_PUBLICATION_CONTRACTS_2026-10-11.md) | [e66dab5](https://github.com/nabu1979/romhack-sfc-performance-lab/tree/e66dab5a4fbe08ed43eaf2f2270a6f7cdba03dd7) |
| FF6/RS1 source/save | [6作](../SA1_SIX_TITLE_SOURCE_SAVE_CONTRACTS_2026-10-11.md) | [a212263](https://github.com/nabu1979/romhack-sfc-performance-lab/tree/a212263127bf8dcf172d26ef06c0ee3cd5640683) |
| 自然job・FF6 adapter | [自然job](../SA1_NATURAL_JOB_ADAPTERS_2026-10-11.md) | [1c54103e](https://github.com/nabu1979/romhack-sfc-performance-lab/tree/1c54103e4291d90f81dac517f66b1774aeabf6f3) |
| RS1 scatter worker | [scatter](../SA1_SCATTER_JOB_ADAPTER_2026-10-11.md) | [a30fa975](https://github.com/nabu1979/romhack-sfc-performance-lab/tree/a30fa975be7a6fe305471a60a9cdec4bd17b8704) |
| FF6 5組・NMI位相 | [公開契約](../SA1_FF6_PUBLICATION_CONTRACT_2026-10-11.md) | [564450d1](https://github.com/nabu1979/romhack-sfc-performance-lab/tree/564450d14e784bc4d3d266fbf58545143dcf9dac) |
| HiROM記号配置 | [配置設計](../SA1_HIROM_LAYOUT_FEASIBILITY_2026-10-11.md) | [ef273cb6](https://github.com/nabu1979/romhack-sfc-performance-lab/tree/ef273cb65301aef211c4bcce821fdabcc278dd56) |

古い37/108/156/190件のunit-test数や「RS1未対応」は段階当時の記録。現在の194件やscatter対応へ過去のhashを書き換えない。REA/Ghidraの調査・実測は[独立した実験索引](../../experiments/README.md)を参照する。
