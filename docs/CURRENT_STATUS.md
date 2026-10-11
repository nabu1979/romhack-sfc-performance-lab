# 現在地と研究の完了条件

2026-10-11。技術成果の基準commitは `ef273cb65301aef211c4bcce821fdabcc278dd56`。その後の案内整理は測定結果やruntimeを変更しない。[タイトル別の到達層](SA1_APPLICABILITY_MATRIX.md) / [利用手順](USAGE.md)。

## 目的と判定

目的は、将来の改造で選べる処理退避手段を増やし、使える条件と使えない条件を把握すること。6タイトルによるこの基礎研究の有限な完了条件は満たした。保存地点に到達したためではなく、次の組を実装・実測・負対照で対応付けられたためである。

1. **異なる入力条件を識別:** 6つのROM hash/revision、LoROM/HiROM、Slow/FastROM、保存RAMあり/なしを区別。特殊chip併用は対象外と明示した。
2. **共通部を実際に再利用:** worker・転送・同期・ABI・受入guardをprofileと分離し、別タイトルの自然入力と異なる仕事の形へ適用。Gradiusの固定完成版も保持した。
3. **役に立つ仕事量と不適合を比較:** FF6 palette、RS1 scatter等の転送込み費用と、小仕事の逆効果を測定。同値性だけで高速化成功と判定しない。
4. **結果の公開と保存を独立検査:** 元consumerの所有権・割込み公開・途中終了・save alias/extentを調べ、早期公開や証拠欠落を故意の負例で検出した。
5. **再現可能な根拠と拒否条件を保存:** 入力識別、固定source、実行上限、観測器の対照、失敗記録、機械可読集計と再現CLIがある。未知のlive条件は受入を解除していない。

この目的に対する必須の追加エミュレータ実験は残っていない。以下は適用範囲の限界であり、特定の完成移植を作る場合には改めて必須になる。

## 実装済み共通部

[現行runtime](../experiments/sa1-profile-runtime/README.md) が正本。

- 固定ROM・kernel・CFG・入口/出口ABIの受入、所有範囲と配置のguard
- worker起動、request/complete、入力転送・出力回収・実return PCの照合
- immutable ROM descriptorと動的範囲、限定的なRTS/JSR・DBR/pointer変換、有限scatter形状
- 元CPU oracleとSA-1の全snapshot/ABI/命令・data bus比較、転送込み費用
- source mapperとfixture mapperの分離、8KiB合成save・battery/alias検査
- title adapterを通す公開/回収、観測器の非干渉、途中jobと故意の故障の拒否

任意65816プログラムを自動変換するコンパイラではない。ROM内位置、D/DBR/M/X、pointer、buffer所有権、MMIO、公開flag、consumerの意味はprofile/個別adapterで監査する。

## 証拠の層

| 層 | 保証できる範囲 | 追加では保証しないもの |
| --- | --- | --- |
| 静的・記号検査 | 指定したcode形状、mapper関係、有限な境界 | 自然な到達、起動、timing |
| 隔離job比較 | 採取入力での計算/ABI/アクセス、測った転送費用 | 元ゲームへのlive組込み、FPS |
| 公開protocol試験 | 指定位相での元consumer、無効化/回収/公開、負対照 | 全位相のdeadline、全場面、他タイトルのflag意味 |
| live移植 | Gradius OAM版の起動・操作・代表場面 | 全game logic移植、全場面/実機保証 |

FF6のNMI位相試験は元CPU処理へ明示した遅延を入れた試験であり、SA-1 worker入りのlive版ではない。超魔界村は限定公開probeで、高速化完成ROMとは呼ばない。

## 既知の未対応

- FF6/RS1の全ゲーム起動配置、通常.sfcのboard/header判定、原save adapter
- FF6 workerを含むlive copyback、RS1のlive HDMA位相/deadline
- 超魔界村の大きいculling/OAM、悪魔城の混在ROM/RAM DBRなど追加形状
- SA-1以外の特殊chip併用、全SFC/全場面、実機timingの独立校正
- PPU表示/転送上限やAPU等、SA-1計算を増やしても変わらない制約

HiROMのMMC設定後の主要ROM窓保持は記号的に成立したが、40–7Dの元ROM alias、reset/bootstrap、コピーheaderによるExHiROM判定、保存RAMは別gate。[HiROM資料](SA1_HIROM_LAYOUT_FEASIBILITY_2026-10-11.md)

## この先を選ぶとき

具体的な改造や完成ROMを対象にするなら、[次の問いと完了判定](../ROADMAP.md)から一つの有限な対象を選ぶ。今回の探索を無期限に続ける必要はない。一方で「完成移植も済んだ」と読み替えて未対応guardを外してはならない。
