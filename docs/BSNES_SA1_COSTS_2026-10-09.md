# bsnesで測った転送・同期・競合と、次に検討する配置

公式bsnesの固定版と自作の小さなプログラムで、SA-1を実際に動かす合成試験を行った。**共有メモリの使い方によって費用が大きく変わる**ことを確認できた。ただし、これはエミュレータのSA-1モデル内の測定で、実機の校正やグラディウスIIIの移植ではない。ゲームの実効計算時間と全体の同等性は引き続きunknown。

## 今回の判断に直接使える結果

通常速度のS-CPU DMAでWRAMからBW-RAMへ576 byte、逆方向に544 byteを戻す自作手順は、設定とマーカーを含めて **10,392 master cycles（MC）** だった。往路5,304、復路5,088。SA-1はこの試験ではreset保持である。転送先を最初から入力と同じ値にせず、各方向のpayload、元の入力、指定したguard領域を確認した。

さらに、SA-1の起動・完了通知を挟んだ一続きの受渡しを測った。計算本体は空で、コードは事前配置済み。

| 具体的な直列手順 | 一続きの費用 | 仮定2×の追加費用枠13,687 MCとの差 |
|---|---:|---:|
| WRAM→BW-RAM、SA-1の空処理・完了通知、BW-RAM→WRAM | 10,530 | +3,157 |
| 上記の途中にBW-RAM→I-RAM 576 byte、I-RAM→BW-RAM 544 byteを追加 | 15,266 | −1,579 |

両手順ともROM配置とI-RAM配置のSA-1コードで同じ合計になり、全payload・元入力・指定guard、A/off/Aの反復を確認した。後者はSA-1内部DMAでI-RAMへ置き直す案であり、SA-1内部DMAがS-CPU WRAMを直接読めるという意味ではない。S-CPU側DMAはBW-RAMのA-busとWRAMデータポート`$2180`のB-busを使う。

ここでの13,687は[既存の一更新の感度計算](FEASIBILITY_CRITERIA_2026-10-09.md)から来る。選択処理625,326 MCを**仮に実効2×**にでき、開始時刻・残り5,852 MC・期限332,202 MCを固定した場合の値である。10,530を実際のゲーム費用Hへ確定入力したという意味ではない。

この比較により、同じ仮定2×の直列モデルでは、I-RAMへの往復置き直しまで毎回行う今回の手順は、計算本体を加える前の追加費用枠を1,579 MC上回る。一方、BW-RAMを直接使う手順には3,157 MCの余りがあるが、疎な入力の収集、registerやstackの引継ぎ、実際の演算、並行する割込みやPPU/APUとの受渡しは未検証である。余りがあることを「移植成功」とはしない。

この値は全配置に共通する下限でも上限でもない。計算を挟むと位相や競合が変わり、並列化すればクリティカルパスも変わる。配置やタイミングを変えた案には再測定が必要。

## 共有ROMの競合を避ける意味

別の合成試験では、SA-1がBW-RAM内の576 byteを別のBW-RAM領域へCPU命令でコピーした。S-CPUは完了フラグをpollし、指定した領域を読む。下表はSA-1側の開始・終了マーカー間のMCで、S-CPUの完了検出までの時間とは区別する。

| SA-1コード配置 | S-CPUがWRAMでpoll | ROMでpoll | WRAMでpoll＋I-RAM読込み | WRAMでpoll＋BW-RAM読込み |
|---|---:|---:|---:|---:|
| ROM | 20,750 | 32,476 | 20,750 | 22,396 |
| I-RAM | 19,600 | 19,600 | 21,502 | 20,648 |

この特定の負荷では、ROM上のSA-1コードはS-CPUもROMから実行すると約56.5%長くなった。SA-1コードをI-RAMへ置くと、そのROM負荷に対する増加はなくなった。一方、S-CPUがI-RAMを読むとI-RAMコード側も遅くなる。公称クロックだけから一定倍率を決められず、**両CPUのコードとデータの配置・所有権を合わせて検討する必要がある**。

各行は特定の命令列とpoll頻度の結果で、バスを占有し続けた最大競合試験ではない。ROM対I-RAMの数値差をゲーム全体の倍率に流用しない。

SA-1内部DMAによるBW-RAM→I-RAM→BW-RAMの576 byteずつの往復は、S-CPUがWRAMでpollする場合、SA-1区間4,824 MC、S-CPU起動から完了検出まで5,022 MCだった。この手順の設定・通知を含む値である。CPUコピー表は一方向、内部DMA例は往復であることにも注意する。

## 測定方法と検証

- 固定版: [bsnes 78474e5d39f58872dc21aca18cf9eb583b147fe7](https://github.com/bsnes-emu/bsnes/tree/78474e5d39f58872dc21aca18cf9eb583b147fe7)。必要な561 source/support filesのGit blob hashを確認した。
- 独自のheadless frontendから標準のInterface・Platformを使い、通常coreをビルド。既存のゲーム用SA-1改造コードや本人のROM/state/movieは使っていない。自作SPC起動プログラムも含む。
- CPU/SA-1は100%。DelayedSync、CPU FastMath、PPU Fast、DSP Fast、Hotfixesはfalse。OpenMPは無効。DelayedSyncがtrueだとこの版の共有ROM/BW-RAM/I-RAM競合判定が無効になるため、測定中は必ずfalse。
- S-CPUは既存のMC counterの読取getter、SA-1は1 step=2 MCの累計から観測。相対同期債務であるThread::clockを経過時間として使わない。メモリ検査でbus readを再実行しない。
- 69ケースのmatrixが成功。うち8ケースは空の同期手順、1ケースはI-RAM書込み禁止の負例。負例は転送失敗を期待し、内容検査で検出した。初回と最終版の69件の時計・payload snapshotも一致。
- 通常5ケースと結合手順4ケースについて、SA-1観測counterを有効→無効→有効として、S-CPUマーカー時刻、dumpした全メモリ、bsnesの全serialized stateが一致した。これはこの合成試験の確認で、任意のゲーム状態の同等性ではない。
- 最初の全state照合ではPRNG stateの8 byteが不一致だった。Entropy=Noneでもhost clockからseedされることをsourceで確認し、実行前の明示的seed(0,0)へ修正した。比較対象byteをマスクしていない。state保存は測定終了後で、保存同期中に上流coreが一時的にDelayedSyncを使うことは測定区間へ混ぜていない。
- 生成器の6 unit testsも成功。最初のfrontendコンパイルで起きたmacro衝突と修正を含め、失敗を記録した。

各コンパイル単位・実行は1 core、nice +10、90秒、2 GiB address-space上限。上限到達も拡大もなかった。記録したbuildの最長単位は約7.34秒、最大個別child RSSは318,980 KiB。最終69ケースの実行時間合計は約33.24秒。RSSはプロセス群の同時合計ではない。GUI・実行時network・商用入力は使っていない。

[コード・再現手順](../experiments/bsnes-sa1/README.md)、[matrix](../experiments/bsnes-sa1/results/matrix.json)、[結合手順](../experiments/bsnes-sa1/results/pipeline.json)、[反復とstate一致](../experiments/bsnes-sa1/results/repeat-observer.json)、[出典・検証manifest](../experiments/bsnes-sa1/results/manifest.json)を保存した。GPLと上流依存のlicense noticeを保持し、生成ROM・state・実行binaryは収録しない。

## 配置案をどこまで絞れたか

次に優先する案は、頻繁に共有するデータをBW-RAMへ保持し、必要な小さなコードだけをI-RAMへ置き、S-CPU側の実行や受渡しと競合しないようにする方向である。毎更新の全体コピーや、理由のないI-RAM往復を最初から前提にしない。

ただしI-RAMは2 KiBしかなく、今回の合成コードは小さい。実ゲームの候補コードが収まる証明も、code/dataの配置が完成したという意味もない。以前の2,135 byteは触ったアドレス集合の和で、同時に生きている値の量・最小RAM・転送量ではない。576/544という合成転送の規模も、実ゲームの全入力・出力が連続配置で完結する証明ではない。

次の具体的課題は、観測した広い処理群とOAM作成について値の寿命・所有者・register/stack入力を調べ、どの値をBW-RAMに保持し、どれをS-CPUが受け渡す必要があるかを定義すること。その上で計算Tと追加費用Hを同じ実装で測り、`T + H <= 326,350 MC`と論理結果・通常の入力/描画/音声の時間関係を確認する。実機または対象経路を校正した測定も未了である。

SA-1演算器の結果は、このbsnes版でもトリガー書込み時に即時計算される。今回のcopy試験は演算器を使っていないため、5 SA-1 cyclesの結果待ちを検証したとはしない。将来の演算実装には資料の待ちを明示的に入れる。S-CPU側はFastMath=falseで演算edgeが実装されており、両者をまとめて「即時演算」と扱わない。

**実SA-1の有効性は引き続きunknown。ただし、未測定だった転送・完了通知・競合の一部を自分の実行結果で埋め、次の配置案を選ぶ根拠が増えた。**
