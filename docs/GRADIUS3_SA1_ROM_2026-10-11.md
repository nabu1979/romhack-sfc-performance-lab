# Gradius III 日本版 SA-1 OAM ROM v0.1

2026-10-11。通常起動してゲーム中の OAM 生成を SA-1 に委任する ROM を、本人提供の日本版から生成しました。[ビルダー・再現手順](../experiments/gradius3-sa1-rom/README.md)。従来の2つの固定 job を使う研究から、新たに実ゲームで毎回の入力を受ける実装へ進んだ段階です。

## 実装範囲

元 ROM の `$00:8EF1–9196`、678 bytes の OAM 生成 routine 全体を対象にしました。314 instruction sites と M/X 状態の静的制御フローを追跡し、全678 bytesを重複なく解釈できること、全 call と return の幅状態、内部 branch/call/jump を確認しました。これは構造の全探索であり、任意ゲーム状態で全分岐が意味的に妥当という証明ではありません。

- OAM 本体は SA-1 I-RAM `$0400–06A5`、自作 worker は `$0700` から95 bytes。SA-1 stack と mailbox は別領域です。
- 元の `$00:82A2` の呼出しを自作 interface へ接続。毎回の実 WRAM 5,664 bytesを BW-RAM へ渡し、処理後578 bytesを返します。過去の snapshot を ROM に埋め込みません。
- 元の `$7E` bank を BW-RAM `$40` へ、direct page を `$6000` へ変換します。内部call/jumpとlong data operandを含む28 bytesの限定 relocation です。
- S-CPU が PPU/APU/controller、NMI、元のゲームロジックと tail、busy flag を所有します。SA-1 は OAM の計算だけを実行し、PPU/APU に触れません。
- interface は転送・同期・DMA0 register 7 bytesの退避/復元を含みます。A/X/Y/P は実際の SA-1 計算の戻り値を返し、S/D/DBR/E を維持します。
- 正常 startup へ戻る115-byte bootstrap、438-byte interface、1 MiB ROM header と checksum を生成します。SA-1 cartridge の自動検出は標準 header に従いますが、今回の runtime frontend は明示した SA-1 manifest を用いました。

ゲームロジック全体を SA-1 に移してはいません。広い処理群の先行研究は引き続き将来の増分候補です。今回は静的に閉じた routine を実ゲームへ接続し、必要な実効差を確認する構成を選びました。先行する人間の Gradius III 移植コードは実装に使用していません。

## 検証

### 元 ROM と通常操作

固定 bsnes 上で本物の SPC IPL から cold boot しました。開始入力を与えた600-frame終端のタイトル画面は、元 LoROM と候補で全 pixel 一致。音声 callback も継続しました。音声波形の全同等性検証ではありません。

その後の600-frame武器選択区間では双方536回の OAM 呼出しがあり、元処理の OAM 区間合計134,193,406 master cyclesに対し候補73,148,640、45.5%減でした。一方、空の OAM が多い boot 区間ではコピーの固定費で候補の合計が増えました。全場面で同率、あるいは常に高速とはしません。

実際の stage1 と stage2 を通常の処理経路で進め、連続プレイを確認しました。場面を早く用意するためのstage-select、コナミ power-up 入力、無敵RAM設定は後述の検証 setup に限り、生成 ROM にチートは含みません。

### 泡場面の同一開始状態比較

泡が実際に表示される第2面の同一開始stateから、600 video framesを測定しました。場面維持のため、双方に同じ無敵設定 `$0346=2, $0350=2` をframe後に与えています。これは ROM 改造内容に含まれず、無加工プレイ全体へ一般化しません。

| 指標 | 元S-CPU OAM対照 | SA-1 OAM版 |
| --- | ---: | ---: |
| busy flag=1 による更新拒否 | 301 | 250 |
| 受け付けたゲーム更新 | 299 | 350 |
| 完了したOAM呼出し | 299 | 350 |
| 意図的待機による拒否 | 0 | 0 |
| OAM区間合計 master cycles | 58,650,906 | 41,592,734 |

busy拒否は16.9%減り、同じ600 frames中のゲーム更新は17.1%増えました。進行が異なるため、区間合計を同一の全job集合の費用比とは扱いません。SA-1版にも250回のbusy拒否が残り、処理落ちを解消し切ったという結果ではありません。

追加で無敵書換えを行わない600-frame窓も測定し、busy拒否143→117、更新437→463でした。この窓には自機破壊と画面転換が入るため、主たる泡負荷比較は上の維持条件です。さらに候補を300 frames進め、次の自機によるゲーム復帰を画面・更新300回・音声callbackで確認しました。

対照カートは候補と同じ SA-1 hardware layout/bootstrap/worker/interface を持ち、OAM call だけ元 S-CPU 処理に戻したものです。ROM 差分は call operand 3 bytes と header checksum 4 bytes のみ。通常 LoROM と SA-1 の state format が異なるため、この対照により同一 CPU/PPU/APU/RAM 状態から比較しました。この数値を元 LoROM 実物の同一 state 測定と呼び替えません。

同じ video frame 数で処理が速くなると、ゲーム更新回数や敵の位置が変わります。したがって終端画面の全面一致ではなく、update/busy件数と同じ入力データの OAM 結果を別々に検証します。PPU の sprite/tile limit は変更していません。

### 計算・ABI・観測器

- live入力の spot check を元 S-CPU OAM routine に与えて、全578 output bytesと A/X/Y/P/D/DBR/E が一致しました。独立fixtureの stack位置は異なるため、live caller の S/return は別確認です。
- メニュー/開始場面の最大入力では元288,702→SA-1 interface148,790 master cycles、stage1入力では179,448→114,190でした。SA-1側は転送込み。fixture区間とlive区間で入口/時計位相が完全同一という主張ではありません。
- 最終の泡比較では、HDMA有効のOAM実行instruction数、DMA0の7byte復元差、S/D/DBR/E復元差は双方とも0でした。SA-1版は350呼出しで確認。
- 泡場面の最大live入力も、元S-CPUで全578bytes/register一致。242,808→134,564 master cyclesで、転送込み44.6%減でした。
- 同一泡anchorの24-frame on/off/on試験で、WRAM・I-RAM・画面・同期serialized stateが全てhash一致しました。出力1byteを故意に変えたnegative controlは照合失敗を検出しました。
- Python の11 testsは全pass。未知ROM、壊れた内部call、誤M/X、未承認relocation、壊れたBPS、誤sourceを拒否するnegative checksを含みます。
- BPSはclean sourceからのroundtripが生成 ROM と全byte一致。890 bytes、うち650 bytesの元コードはSourceCopy参照です。
- 各プロセスは1core、nice +10、90秒、2GiB。GUI/runtime networkなし。測定時計は32-bit差分をmoduloで計算し、約200秒のwrapによる異常値を防ぎます。

## 作業中に修正・切り分けた点

- 初期 interface の監査で incoming P の明示的な受け渡しを追加し、元 routine の状態条件を保ちました。納品候補はこの修正後の byte 列です。
- 最初のstage-select書込みは開始操作より遅く、第1面のままでした。RAMのlevel indexと画面を照合して判別し、その実行は第1面smoke testとして扱いました。第2面はtitle stateへ戻り、開始前からstage-selectを与えて再準備しています。
- bsnes の同期serializationが少し実行を進めるため、最終harnessは測定・画面・RAMを先に確定してからstateを保存します。最終menu・泡比較は修正後harnessで再測定しました。
- passive clockが32bitである点をレビューし、wrapをまたぐ差分のunderflowを防ぎました。HDMA有効、DMA0復元、S/D/DBR/E復元のlive guardも追加しました。
- 無敵書換えを止めた窓の終端は暗転になったため、そのまま異常終了と判断せず300 framesを追加し、通常の自機復帰と更新継続を確認しました。

## 再現条件と識別値

- 元 ROM: headerless Japanese revision、524288 bytes、SHA-256 `47ddf3204dc99421f6029eaaed4eaa1a6660b5ddf2f07a5c2cd5879c70ca9043`
- 生成 ROM: 1048576 bytes、SHA-256 `d3be649c1e26c62cab0f3091dfa80cb7107169646526df3c3bbfd55183b9e124`
- BPS: 890 bytes、SHA-256 `3f93f90d58365af27b85e630b219289976e995a6cdfae55c1c6a96137d7ee5a8`
- 公式 bsnes: `78474e5d39f58872dc21aca18cf9eb583b147fe7`、既存研究の passive hooks
- CPU/SA-1とも100%、FastMath/DelayedSync/Hotfixes無効、accurate PPU/DSP

公開集計は [results](../results/2026-10-11/gradius3-sa1-rom/)。元ROM不変、改造ROMは私的受け渡し、repoにはsource/patch生成器/集計だけを保存します。

## 残る制約

全場面網羅は今回の完了条件ではありません。実機・別emulatorでの検証、全ゲームの画面/音声同等性、全分岐の意味的正しさは未確認です。1 MiB化により以前のROM mirrorとなっていた範囲の一部が追加codeへ変わる点、WRAM portの不可読な内部addressをscratchとして利用する点も、全場面保証の限界として保持します。今回の観測経路では競合は見つかっていません。

同じ runtime 契約をそのまま他タイトルへ適用できるとはしません。hash指定、CFG/MX監査、live入力/出力契約、same-input oracle、DMA/HDMA所有権、cold boot、busy計測、noninterference検証の工程を再利用します。

## REA/Ghidra等の基礎研究

[一次資料の比較](research/RETRO_REVERSE_TOOLS_2026-10-10.md)と[実行した自作fixture追補](../experiments/retro-re-tools-poc/POC_2026-10-10.md)を保存しました。REAのMCP接続機能とCPU/format/mapper対応を区別し、65816のM/X・PLP/RTI、PS1/N64のloader条件を確認しています。自作fixtureでS-CPU/SA-1の14項目とnegative controlは実測成功。その後の [Ghidra 12.1.4 + SNES拡張実測](../experiments/ghidra-snes-poc/GHIDRA_POC_2026-10-11.md)ではCPYの8/16bit演算幅不整合を再現し、CPX対照は一致しました。意味解析の成功と取り違えず、今回のROM正当性の根拠は既存trace/実CPU比較のままにしています。[REA 6.3.0の自作ELF実測](../experiments/rea-native-poc/README.md)ではCLI起動とGhidra自動解析に到達しましたが、Unix socketの環境制約でbridgeが停止し、REAによる関数/byte/snapshot照合は未完了です。
