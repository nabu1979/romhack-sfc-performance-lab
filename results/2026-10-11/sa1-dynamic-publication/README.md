# Dynamic range / interrupt publication evidence

[結論と限界](../../../docs/SA1_DYNAMIC_AND_PUBLICATION_CONTRACTS_2026-10-11.md)・[再現CLI](../../../experiments/sa1-profile-runtime/README.md)。

- `verification.json`: 77 unit tests、4動的入力、17実行時拒否、公開/戻り/非干渉の集計
- `dynamic-positive-final.json`: 最終v06 observerでのoracle/SA-1比較。元ゲーム入力はv05で自然採取し、WMDATAを含まないこのkernelの全順序付きdataアクセスをv06で再照合
- `dynamic-runtime-rejections.json`: 不正入力をdispatch/copyback前に拒否
- `chou-chain-{0,1,2}.json`: v06でcold bootからタイトル/導入/第1面へ進めた3区間
- `chou-publication-gameplay.json`: 第1面600 frames、326回収、元公開点、NMI/IRQ中の所有権検査
- `chou-gameplay-boundaries.json`: 326 native入口・exit register/stack・実戻り先PC
- `chou-copy_preemption.json`: 部分回収で割込みを起こす対照。未完了tailも安全性検査する
- `chou-negative_late_invalidation.json`: 先行無効化を故意に削除した負例。`passed=false`が期待結果であり、正常実装の失敗ではない
- `wram-port-observer-control.json`: `$2180`readを意図的に追加し、内側のWRAMアドレスが見えることを検査
- `noninterference.json`: 同じ試験ROM/state/inputのobserver on/offでWRAM・画面・全state一致
- `gradius-preservation.json` / `original-preservation.json`: 既存Gradius完成版と提供6入力のhash保持
- `source-provenance.json` / `resources/`: 固定source・binary hash、入力パスを正規化した資源記録。元record hashも保持
- `artifact-manifest.json`: この追加保存のtext artifact whitelist。自身はhash対象外

生ROM、IPL、game RAM、画面、state、実行binaryは含めない。ジョブ別bus値はprivateに保持し、公開物にはカウント・判定・hashを残す。

古いv01–v05の公開所有権ログにはWRAM-port内側の観測漏れがあった。ここで公開するpublication集計はv06で再取得したもの。過去の4タイトルcheckpointはcommit f9744300に固定して参照し、以前のmanifestを現在のcore hashとして読まない。

このartifact-manifestは [e66dab5の固定tree](https://github.com/nabu1979/romhack-sfc-performance-lab/tree/e66dab5a4fbe08ed43eaf2f2270a6f7cdba03dd7) に対する履歴。6タイトルsource/save拡張後のcore/READMEは後続成果なので、旧hash対象と混同しない。
