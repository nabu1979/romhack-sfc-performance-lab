# 固定Yamabukiへの段階差分

このrepo自身へpatchを適用しない。別の固定Yamabuki source checkoutへ、親hash・段階の参照binary・ライセンスを確認して適用する。番号だけを見て無条件に最新全適用しない。

- 0001–0005: [metadata/upstream](../metadata/README.md) と [初期/anchor/guard報告](../docs/history/RESEARCH_STAGES.md)
- 0006: [candidate-clock manifest](../metadata/candidate-clock-2026-10-08/SOURCE-LICENSE-MANIFEST.json)
- 0007: [第二タイトル再現](../checkpoints/second-title-portability-2026-10-08/REPRODUCE.ja.md)
- 0008: [offload-cost manifest](../checkpoints/offload-cost-2026-10-08/SOURCE-AND-EVIDENCE-MANIFEST.json)
- 0009: [transfer manifest](../results/2026-10-09/sa1-transfer/manifest.json)
- 0010: [wide-group manifest](../results/2026-10-09/wide-group/manifest.json)
- 0011–0012: [candidate-access manifest](../results/2026-10-09/candidate-access/manifest.json)
- 0013: [resident再現](../experiments/sa1-resident/README.md)

詳細な親source対応表は[旧guideの固定表示](https://github.com/nabu1979/romhack-sfc-performance-lab/blob/ef273cb65301aef211c4bcce821fdabcc278dd56/docs/REPOSITORY_GUIDE.md)。現在のbsnes observer用差分は各experiment内にあり、このYamabuki chainとは別。復元先の `git apply --check` と対象stage試験が必要。今回の案内整理ではエミュレータ全連結buildを再実行していない。
