# 自然job adapter検証の集計

[結論と条件](../../../docs/SA1_NATURAL_JOB_ADAPTERS_2026-10-11.md)。

- `ff6-natural-job.json`: 自然4入力の元mapper/独立SA-1、guard/転送込み費用、ABI/実return/順序bus/save
- `captured-job-rejections.json`: 実行負例6件、copy/dispatch前拒否
- `ff6-original-publication.json`:155 roots、31監視palette更新、150完了公開と1pending
- `rs1-natural-job.json`:236原本jobs、4全RAMモデル、HDMA consumer照合。SA-1 workerなし
- `observer-noninterference.json`:最終再現のon/off比較。`ff6-observer-noninterference.json`は旧frontend→最終版の同一結果も確認
- `historical-code-regression.json`、`historical-capture-replay.json`、`synthetic-leaf-regression.json`:既存生成物・自然6入力・合成8入力の回帰
- `input-immutability.json`:6原本と追加2作のZIP/原本/正規化を再照合
- `provenance.json`、`resources/`:固定source/binary/object hashと各実行の上限/結果。argvは環境変数風のplaceholderへ正規化し、元record SHAも残す
- `failure-and-correction-log.json`:未完成採取と受入/検証器の修正を完了結果から区別

ROM、RAM、state、raw bus、画像、バイナリ、本人のsave、DriveのIDや権限情報は含めない。実測はエミュレータの限定条件であり、live FF6/RS1ゲーム移植や全場面・実機の保証ではない。

この段階のmanifest/code hashは[1c54103の固定tree](https://github.com/nabu1979/romhack-sfc-performance-lab/tree/1c54103e4291d90f81dac517f66b1774aeabf6f3)を参照。後続scatter段階の可変runtimeと混同しない。
