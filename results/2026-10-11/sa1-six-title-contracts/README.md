# Six-title source/save evidence

[結果・6作比較・限界](../../../docs/SA1_SIX_TITLE_SOURCE_SAVE_CONTRACTS_2026-10-11.md)、[再現CLI](../../../experiments/sa1-profile-runtime/README.md)。

- `extracted-cases.json`: FF6/RS1各4合成入力、元mapper oracle/SA1のABI・bus・保存排除
- `source-mapping.json`: 3種mapperのmirror/alias、全physical offset往復、pinned-core bus probe
- `save-negative-controls.json`: 6種類の故障。rejected=trueが期待結果
- `historical-capture-replay.json`: 旧3作の自然入力6件を新core/frontendで再生
- `historical-regression.json`: 旧6profileのcode/image、完成Gradius、超魔界村probeのbyte一致
- `six-input-inventory.json`: 正規化6原本と新2作の元ZIP/ROMを前後照合
- `verification.json`, `unit-tests.log`: 全体集計と108 unit tests
- `source-provenance.json`, `resources/`: fixed core/frontend/binary hash、bounded execution。resource argvはprivate rootをplaceholderへ置換し原record SHAを保持
- `reproduction.json`: 新directoryでの最終CLI再実行
- `artifact-manifest.json`: 今回追加/変更text whitelist。自身は対象外

ROM、IPL、save bytes、RAM、state、raw bus logs、binaryは非公開。in-memory VFS保存試験をOSファイルや実機batteryの証明としない。前段のNMI/IRQ gameplay測定はe66dab5固定記録であり、今回再実行した範囲とは分ける。

このmanifestは[a212263の固定tree](https://github.com/nabu1979/romhack-sfc-performance-lab/tree/a212263127bf8dcf172d26ef06c0ee3cd5640683)に対する履歴。自然job adapter追加後のcode/READMEは別段階として読む。
