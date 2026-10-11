# RS1 scatter worker集計

[結論・適用契約・未対応範囲](../../../docs/SA1_SCATTER_JOB_ADAPTER_2026-10-11.md)。

- `rs1-scatter.json`:自然4入力の元CPU/共通worker、転送込み費用、185-byte出力、ABI/return/順序bus/save
- `rs1-natural-job.json`:原本600frames/236jobs/4全RAMモデルと対象HDMA consumer
- `hardware-transfer-census.json`:job中の対象外hardware transfer85件、初回frame124だけ
- `scatter-edges.json`:合成wrap/overflow2件、独立RAM/ABIモデル
- `scatter-faults.json`:private派生fixtureの実行時故障4件
- `contradictory-artifact-controls.json`:コピーした証拠への改変6件、実行時故障とは別
- `independent-review/`:59 admission/context/bus負例、4正例、証拠欠落修正とallocationレビュー
- `observer-noninterference.json`:追加hardware transfer traceのon/off
- `historical-code-regression.json`、`historical-natural-regression.json`、`ff6-natural-regression.json`、`synthetic-leaf-regression.json`:旧成果のbyte保持と6+4+8入力回帰
- `input-immutability.json`、`source-immutability.json`:原本不変と本人save未使用
- `provenance.json`、`resources/`、`unit-tests.log`:固定source/binary/object、実行上限・結果、190 tests
- `failure-and-correction-log.json`:誤ったoff設定や未完成build、証拠checker修正を成功結果と区別

公開はcode/profile/aggregateだけ。ROM/table payload/RAM/raw bus/state/画像/binary/本人saveは含めない。原gameのlive同期・mapper・保存adapterは未実装。

このmanifestは[a30fa975の固定tree](https://github.com/nabu1979/romhack-sfc-performance-lab/tree/a30fa975be7a6fe305471a60a9cdec4bd17b8704)を参照。後続のFF6位相test frontendとはhashを区別する。
