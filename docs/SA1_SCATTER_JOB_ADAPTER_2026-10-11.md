# RS1 scatter job: 共通runtimeの次の適用条件

2026-10-11。基準は [自然job段階の固定commit](https://github.com/nabu1979/romhack-sfc-performance-lab/tree/1c54103e4291d90f81dac517f66b1774aeabf6f3)。目的は、将来の改造設計で選べる処理退避手段と、その適用条件を把握すること。

## 結論

ロマンシング サ・ガ日本版Rev1の、自然な導入画面で使うHDMA表生成を共通SA-1 workerへ隔離して移せた。自然4入力で、元CPU oracle 21,774 master clocksに対し、copy-in・dispatch・待機・guard・copybackを含むinterfaceは20,370、約6.45%短い。worker本体だけの5,596というcounter値を、そのまま全体の短縮率にしない。一度だけのruntime installは各job費用に含めない。

今回増えた再利用部品は、bank $7F を含む128 KiB WRAM転送、奇数長のbyte転送、穴を保つscatter copyback、内部helperごとのM/X幅、元Dとworker Dの分離、返すlogical pointerの変換と検査。タイトル定数はprofileへ置いた。これらを任意プログラムへ無条件に適用できる証明ではなく、監査した狭い形状に限る受入契約として実装した。

ゲーム全体への差込み、HDMAが並行している状態での結果公開、原ゲームのmapper・battery save移設は未実装。完成ゲームROMやFPS改善の成果には含めない。

## 元仕事の境界

- 入力原本 SHA-256: `c4f6339bc8ca41874cfb2922018da5ff695e9208e00c94e3abfdd7907fa04c8b`。LoROM、1 MiB、8 KiB battery SRAM、日本版Rev1。
- `$03:87C6–8823`、94 bytes、49 instruction sites。root RTS `$03:8812`、実return `$03:804D`。内部JSR helper 1種類、5回呼出し。
- 自然なcoldboot入力なし600framesで236 jobs。採取4件はframe124/244/364/484。controller poke、resume、人工的なgame-state注入は行わない。再実行oracle/workerには採取した同じ入力を渡す。
- 元entryはnative E=0、M8/X16、D=$1200、DBR=0、binary mode。helperだけM16。calleeが残すA/X/Y/P/D/DBRと実return PCを比較する。
- ROMから22 bytesの固定band tableを読む。5個のposition wordを更新し、80 wordをstride4で書く。間にある2-byte holesは所有しない。実consumerはscroll HDMAで、OAMとして扱わない。

## 共通層とprofileの契約

`scatter_contract.py` の `constant-table-banded-fill-v1` は、意味パラメータから閉じた命令形状を組み立てて原本hash・全byte・CFGと照合する。新しい形状や外部call、未宣言MMIO、ROM窓外、table wrap、領域alias、異なるwidth注釈、live policy、save領域への転送を拒否する。任意の65816 programを自動解析して変換する一般解ではない。

profileは、source mapper/hash、ROM window、DP field、position/scatterの元と移動先、内部制御operandとdata operandのrelocationを持つ。今回のfixtureは新しい1 MiB imageに必要tableだけを元mappingへコピーし、原ゲームの未証明free spaceへ注入しない。

- input: position 10 bytesをI-RAM `$0060`へ
- output: DP 15 bytes、position 10 bytes、scatter 160 bytes、合計185 bytes
- worker D=0、source/interface D=$1200。scatterはI-RAM `$0280`からstride4。code・stack・mailboxと非重複
- worker position pointer `$000060` は、全3 bytesをcopyback前に検査し、元の `$7F2B50` として返す。不一致時は出力を一切戻さず、caller ABIを復元して拒否する
- ROM tableの固定mappingとhashは必須。geometryは正の有限count、範囲内・bank wrapなしを検査する
- 合成fixtureは明示的に8 KiB battery BW-RAMを確保し、演算はI-RAMだけを使う。BW-RAMを「空の証拠」で未変更扱いにしない

このprofileはbuilder時点のentry契約を検査する隔離実証。live runtime入口の汎用guard・fallbackとしては未実装である。

## 実測と負対照

| 条件 | 結果 |
|---|---|
| 自然4入力、全WRAM/ABI/return/順序bus | 全一致 |
| 元CPU oracle / interface | 全4件 21,774 / 20,370 clocks |
| worker kernel counter | 全4件 5,596 |
| wrap/符号overflow合成入力2件 | 独立128 KiB出力・ABIモデルと一致 |
| 合成save | load/entry/exit/save/fresh reloadで8 KiB一致、save busアクセス0 |
| 実行時故障4件 | pointer不正をcopyback前拒否、table値改変・pointer復元改変・hole書込みを検出 |
| 証拠改変6件 | worker結果byte、opcode値、opcodeイベント欠落、WRAM/I-RAM/BW-RAM短縮を全検出 |
| 独立レビュー | 59 admission/context/bus負例を全拒否。自然4例・94 code bytes両CPU一致 |
| unit tests | 190 pass |

証拠改変はコピーした記録への矛盾注入であり、実行時故障4件と区別する。実行時故障はprivate派生fixtureだけに注入し、本人提供原本は変更しない。

検証器を強化し、命令の実read値も監査済みcodeと照合、worker所有出力も値まで比較、全snapshotの長さを固定する。以前はzip比較で欠落tailを落とせた。現在はWRAM128 KiB、I-RAM2 KiB、profileに宣言したBW-RAM8 KiBを各input/outputに要求する。実return PC・stack消費量と相対命令列も必須。

## 自然実行と割込み・consumerの限界

対象scatter/DP/positionだけを監視する既存観測では、全236 jobsの最中にhardware consumerアクセスは0で、最終scatter writeから次の監視HDMA readまでは104,898–355,074 clocksだった。この時間を、追加遅延を許す保証にはしない。

今回、job中のhardware transfer busを対象範囲で絞らず別に採取した。初回job/frame124だけ、対象外の別HDMAが85イベントあった。17組のデータreadと `$2126/$2127` へのwindow設定write、descriptor readである。残り235 jobsのactive窓ではこの追加traceのイベントは0。したがって「対象RAMへのアクセス0」と「すべてのhardware転送0」は違う。

初回自然境界は22,474 clocksで、隔離oracleより700長い。このHDMAと同じ窓であることは観測したが、alignment等を含む700 clocksの正確な内訳は未計測。性能比較は全4件とも同条件の隔離oracle21,774を基準にする。

unfiltered observerのon/offで、最終WRAM・画像・合成save・4件の入力/出力/ABI/busが一致。両runとも既存のpublication observerを有効にした、追加traceだけの非干渉試験。根拠は固定bsnes core上の有限実測で、実機や全場面の保証ではない。

live adapterでは `$1205` pending maskだけでなく、既に動いているHDMAとtable所有権、結果を反映する位相、deadline超過時の処置を別に定める必要がある。今回そこへ無理にhookを足していない。

## 6タイトルで何が増えたか

Gradius IIIの既存完成OAM版はそのまま保持。超魔界村のNMI公開契約、悪魔城/魂斗羅の小leaf、魂斗羅の動的ROM palette、FF6の自然palette、RS1の自然scatterを、同じworker/転送/検証基盤で扱う範囲が増えた。最高速度を得るtitle専用copy最適化は今回の優先事項ではない。

FF6自然paletteは転送込み約43–46%の短縮で、RS1の約6.45%より余地が大きい。短いleafや小さい魂斗羅palette入力では転送費用を回収しない条件も既にある。将来の追加計算も、依存RAM・転送量・同期頻度・consumer deadlineを含めて選別する。

FF6のHiROM低bank alias/boot vector、RS1のbank $70 save、battery保存は引き続き元game adapterの課題。特殊chip付きタイトルは今回の6本に含まれず、全SFCへの自動変換可能性は証明していない。

## 再現・追跡

[共通runtime手順](../experiments/sa1-profile-runtime/README.md)、[集計とprovenance](../results/2026-10-11/sa1-scatter-jobs/README.md)。`reproduce_scatter_jobs.py` は新しいprivate directoryに元600framesのon/off、4自然入力のoracle/worker、2境界、4故障、6証拠負例を出力し、原本hashを前後照合する。本人のsaveは一切入力しない。

旧6profilesの生成code/interface、完成Gradius ROM、超魔界村公開probeはbyte同一。既存自然6入力、FF6自然4入力、FF6/RS1合成leaf8入力も最終coreで回帰する。過去段階のmanifestは固定commitを参照し、今回の変更後hashに読み替えない。

公開物にはROM、ROM由来table payload、RAM、state、raw bus、画像、実行binary、本人saveを含めない。profileの数値・hash、独自code、検証集計のみを保存する。
